"""
DN-41 dry run: effect of the news / liquidity / stochastic fixes on the
LATEST run, before they reach live. Read-only (SQLite opened mode=ro, lake
from a copy).

From the VM, in ~/Stock_Analyzer after `git pull`:

    K="sudo k3s kubectl -n stockradar exec -i deploy/stockradar-backend --"
    $K sh -c 'rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal; \
              cp /app/backend/data/lake.duckdb /tmp/lk.duckdb; \
              [ -f /app/backend/data/lake.duckdb.wal ] && cp /app/backend/data/lake.duckdb.wal /tmp/lk.duckdb.wal; true'
    $K python - < deploy/k8s/lab/diag/dn41_dryrun.py > ~/dn41.txt 2>&1
    $K rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal

Method
  * Old risk factor is rebuilt from its stored inputs (today's volume =
    live_volume, pledge, market cap, ATR) with and without the -20 news
    penalty; whichever reproduces the stored risk factor says whether a news
    event fired. This gives the cause of EVERY disqualification, not just the
    ones visible in the top-5 reasons.
  * Sanity gate: the rebuilt OLD inputs must reproduce the stored signals.
  * New: liquidity from the 20-session average volume (raw_ohlcv, completed
    sessions), no news penalty/disqualification, Stochastic %K computed.
  * Headlines are not stored, so the tightened keyword list cannot be
    replayed. Bounds: LOW = every flagged stock keeps its sentiment
    penalty; HIGH = none does.
"""
import inspect
import json
import sqlite3
from collections import Counter

import duckdb
import pandas as pd

W = {"fundamental": .30, "technical": .25, "institutional": .15,
     "sentiment": .10, "sector": .10, "risk": .10}
clamp = lambda v: max(0.0, min(100.0, v))


def sig(adj):
    return "BUY" if adj >= 75 else "WATCH" if adj >= 60 else "HOLD" if adj >= 40 else "SELL"


def liq(av):
    if av < 50_000: return -30, True
    if av < 200_000: return -15, False
    if av > 1_000_000: return 10, False
    return 0, False


def liq_value(adv_cr):
    """DN-41 final rule: average daily traded value, Rs Cr."""
    if adv_cr is None: return 0, False
    if adv_cr < 1: return -30, True
    if adv_cr < 5: return -15, False
    if adv_cr > 50: return 10, False
    return 0, False


def rest(pledge, mcap, atr):
    d, dq = 0, False
    if pledge > 50: d -= 25; dq = True
    elif pledge > 30: d -= 15
    elif pledge > 15: d -= 5
    elif pledge == 0: d += 5
    if mcap < 500: d -= 20; dq = True
    elif mcap < 2000: d -= 8
    elif mcap > 20000: d += 8
    elif mcap > 5000: d += 4
    if atr > 6: d -= 10
    elif atr > 4: d -= 5
    elif atr < 1.5: d += 5
    return d, dq


def num(v, default):
    try:
        v = float(v)
        return default if v != v else v
    except (TypeError, ValueError):
        return default


# ── Stochastic: confirm the library's argument name ─────────────────────────
import ta  # noqa: E402
print("ta", getattr(ta, "__version__", "?"), inspect.signature(ta.momentum.StochasticOscillator))

c = sqlite3.connect("file:/app/backend/data/stockradar.db?mode=ro", uri=True)
rid, rt, rj = c.execute("SELECT id, run_time, results_json FROM runs ORDER BY id DESC LIMIT 1").fetchone()
R = json.loads(rj)
print(f"run {rid} at {rt}: {len(R)} rows")

lk = duckdb.connect("/tmp/lk.duckdb", read_only=True)
h = lk.execute("""
    SELECT regexp_replace(symbol, '\\.NS$', '') sym, date, high, low, close, volume
    FROM (SELECT *, row_number() OVER (PARTITION BY symbol ORDER BY date DESC) rn
          FROM raw_ohlcv WHERE close > 0) WHERE rn <= 30
""").df().sort_values(["sym", "date"])
hist = {s: g for s, g in h.groupby("sym")}

# Check a manual %K against ta's own, on one symbol
probe = next(iter(hist.values()))
k_ta = ta.momentum.StochasticOscillator(probe.high, probe.low, probe.close, window=14,
                                        smooth_window=3).stoch().iloc[-1]

def pct_k(g):
    if len(g) < 14: return None
    t = g.tail(14); hh, ll = t.high.max(), t.low.min()
    return None if hh == ll else 100 * (g.close.iloc[-1] - ll) / (hh - ll)

print(f"%K check on one symbol: manual {pct_k(probe):.2f} vs ta {k_ta:.2f}")

rows, recon_fail, old_sig_mismatch = [], 0, 0
cause = Counter()
for r in R:
    f = {k: num((r.get("factor_scores") or {}).get(k), 50.0) for k in W}
    m = num(r.get("regime_multiplier"), 1.0)
    pledge, mcap = num(r.get("pledged_pct"), 0), num(r.get("market_cap_cr"), 1000)
    atr = num(r.get("atr_pct"), 2)
    d_rest, dq_rest = rest(pledge, mcap, atr)
    l_old, dq_liq_old = liq(num(r.get("live_volume"), 100_000))

    gov = None
    for g in (0, -20):
        if abs(round(clamp(70 + l_old + d_rest + g), 1) - f["risk"]) < 0.15:
            gov = g; break
    if gov is None:
        recon_fail += 1; gov = 0
    news = gov == -20
    dq_old = dq_liq_old or dq_rest or news

    blend_old = sum(f[k] * W[k] for k in W)
    adj = round(clamp(min(blend_old * m, 30) if dq_old else blend_old * m), 1)
    if sig(adj) != r.get("signal"):
        old_sig_mismatch += 1
    if dq_old:
        cause.update([x for x, on in (("today-volume ILLIQUID", dq_liq_old), ("news event", news),
                                      ("pledge/mcap", dq_rest)) if on])

    g = hist.get(r.get("symbol"))
    val = (g.close * g.volume).tail(20) if g is not None else None
    adv = float(val.mean()) / 1e7 if val is not None and len(val) >= 5 else None
    l_new, dq_liq_new = liq_value(adv)
    risk_new = clamp(70 + l_new + d_rest)
    k = pct_k(g) if g is not None else None
    tech_new = clamp(f["technical"] + (8 if k is not None and k < 20 else -8 if k is not None and k > 80 else 0))
    dq_new = dq_liq_new or dq_rest

    out = {"symbol": r.get("symbol"), "mcap": mcap, "old": r.get("signal"), "news": news,
           "illiq_today": dq_liq_old, "illiq_avg20": dq_liq_new, "k": k}
    for tag, sent_back in (("low", 0), ("high", 12 if news else 0)):
        f2 = dict(f, risk=risk_new, technical=tech_new, sentiment=clamp(f["sentiment"] + sent_back))
        b = sum(f2[x] * W[x] for x in W)
        a = round(clamp(min(b * m, 30) if dq_new else b * m), 1)
        out[tag] = sig(a); out[tag + "_score"] = round(clamp(min(b, 30) if dq_new else b), 1)
    rows.append(out)

d = pd.DataFrame(rows)
print(f"\nsanity: risk rebuild failed {recon_fail}/{len(R)}; old signal mismatches {old_sig_mismatch}/{len(R)}"
      "  (both should be ~0 before trusting anything below)")
print("old disqualified by cause (a stock can have several):", dict(cause))
print("ILLIQUID: today's volume (shares)", int(d.illiq_today.sum()), "-> 20-session traded value < Rs 1 Cr", int(d.illiq_avg20.sum()))
ks = d.k.dropna()
print(f"Stochastic %K: n={len(ks)}  <20: {(ks < 20).sum()}  >80: {(ks > 80).sum()}")

for tag in ("low", "high"):
    print(f"\nold -> new signal ({tag.upper()} bound)")
    print(pd.crosstab(d.old, d[tag], margins=True).to_string())

ch = d[d.old != d.low].sort_values("mcap", ascending=False)
print(f"\nchanged under LOW bound: {len(ch)}; largest 30 by market cap:")
print(ch.head(30)[["symbol", "mcap", "old", "low", "low_score", "high", "news", "illiq_today", "illiq_avg20"]]
      .to_string(index=False))
