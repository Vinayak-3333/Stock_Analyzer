"""
DN-43 dry run on the LATEST run: technical rules (MACD / ROC / HH-HL out,
RS scale fixed), DN-42 (FII/DII out, missing delivery neutral) and
rank-based signals. Read-only (SQLite mode=ro, lake copy, new hybrid.py
loaded from /tmp).

From the VM, in ~/Stock_Analyzer after `git fetch`:
    K="sudo k3s kubectl -n stockradar exec -i deploy/stockradar-backend --"
    $K sh -c 'rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal; cp /app/backend/data/lake.duckdb /tmp/lk.duckdb; \
              [ -f /app/backend/data/lake.duckdb.wal ] && cp /app/backend/data/lake.duckdb.wal /tmp/lk.duckdb.wal; true'
    git show origin/alt-approach:core/scoring/hybrid.py | $K sh -c 'cat > /tmp/hybrid_new.py'
    git show origin/alt-approach:deploy/k8s/lab/diag/dn43_dryrun.py | $K python - > ~/dn43.txt 2>&1
    $K rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal /tmp/hybrid_new.py

Technical inputs are rebuilt from raw_ohlcv with the pod's own
compute_technical_features (no live bar; the run was on a Sunday, so the
live bar was Friday's close anyway). Sanity gate: the OLD rules on the
rebuilt inputs must reproduce the stored technical factor.
"""
import importlib.util
import json
import os
import sqlite3
import sys
from collections import Counter

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, "/app")
from core.features.technical import compute_technical_features   # noqa: E402
from core.scoring import hybrid as old                            # noqa: E402

spec = importlib.util.spec_from_file_location("hybrid_new", "/tmp/hybrid_new.py")
new = importlib.util.module_from_spec(spec); spec.loader.exec_module(new)

pd.set_option("display.width", 180)
W = old.WEIGHTS
clamp = lambda v: max(0.0, min(100.0, v))
FII, DII = float(os.environ.get("FII3D", 11957)), float(os.environ.get("DII3D", 9093))


def tech_inputs(t, scale_rs):
    rs = t.get("rs_vs_nifty")
    return {"rsi": t.get("rsi_14"), "macd_hist": t.get("macd_histogram"), "adx": t.get("adx"),
            "bb_pct": t.get("bb_pct"), "stoch_k": t.get("stoch_k"), "roc_5d": t.get("roc_5d"),
            "sma_ratio_50_200": t.get("sma_ratio"), "volume_ratio": t.get("volume_ratio"),
            "rs_vs_nifty": (rs * 100 if scale_rs and isinstance(rs, (int, float)) else rs),
            "is_52w_breakout": t.get("breakout_52w"), "hh_hl_count": t.get("hh_hl_count"),
            "atr_pct": t.get("atr_pct")}


def fii_pts(f, d):
    p = 15 if f > 3000 else 8 if f > 1000 else 3 if f > 0 else -15 if f < -3000 else -8 if f < -1000 else -3 if f < 0 else 0
    return p + (8 if (d > 2000 and f < 0) else 4 if d > 1000 else -5 if d < -1000 else 0)


c = sqlite3.connect("file:/app/backend/data/stockradar.db?mode=ro", uri=True)
rid, rt, rj = c.execute("SELECT id, run_time, results_json FROM runs ORDER BY id DESC LIMIT 1").fetchone()
R = json.loads(rj)
print(f"run {rid} at {rt}: {len(R)} rows")

lk = duckdb.connect("/tmp/lk.duckdb", read_only=True)
lk.register("want", pd.DataFrame({"s": [r["symbol"] for r in R]}))
h = lk.execute(r"""SELECT regexp_replace(o.symbol, '\.NS$', '') AS symbol, o.date, o.open, o.high, o.low, o.close, o.volume
                   FROM raw_ohlcv o JOIN want w ON regexp_replace(o.symbol, '\.NS$', '') = w.s
                   ORDER BY 1, 2""").df()
print(f"histories: {len(h):,} rows for {h.symbol.nunique()} of {len(R)} symbols "
      f"(raw_ohlcv symbol sample: {lk.execute('SELECT symbol FROM raw_ohlcv LIMIT 3').fetchall()})")
if h.symbol.nunique() < 0.9 * len(R):
    raise SystemExit("too few histories matched - stop, the technical comparison would be meaningless")
nifty = lk.execute("SELECT date, open, high, low, close, volume FROM raw_ohlcv WHERE symbol = '^NSEI' ORDER BY date").df()
if nifty.empty:
    import yfinance as yf
    nifty = yf.download("^NSEI", period="1y", progress=False, auto_adjust=False).reset_index()
    nifty.columns = [str(c[0] if isinstance(c, tuple) else c).lower() for c in nifty.columns]
    print("NIFTY from Yahoo (not in raw_ohlcv)")
nifty_df = nifty.rename(columns=str.title).set_index("Date")
nifty_df.index = pd.to_datetime(nifty_df.index)

rows, diffs = [], []
for r in R:
    g = h[h.symbol == r["symbol"]]
    f = {k: float((r.get("factor_scores") or {}).get(k, 50) or 50) for k in W}
    t_new = f["technical"]
    if len(g) >= 20:
        df = g.drop(columns="symbol").rename(columns=str.title).set_index("Date")
        df.index = pd.to_datetime(df.index)
        t = compute_technical_features(df, nifty_df)
        t_old_re = old.technical_score(tech_inputs(t, False))[0]
        t_new_re = new.technical_score(tech_inputs(t, True))[0]
        diffs.append(t_old_re - f["technical"])
        t_new = clamp(f["technical"] + (t_new_re - t_old_re))
    d5 = r.get("delivery_pct_5d") or r.get("delivery_pct")
    miss = d5 is not None and float(d5) == 0.0
    inst = clamp(f["institutional"] - fii_pts(FII, DII) + (8 if miss else 0))
    f2 = dict(f, technical=t_new, institutional=inst)
    rows.append({"symbol": r["symbol"], "mcap": r.get("market_cap_cr") or 0, "old": r.get("signal"),
                 "is_disqualified": bool(r.get("is_disqualified")), "regime_multiplier": r.get("regime_multiplier"),
                 "score": round(clamp(sum(f2[k] * W[k] for k in W)), 1), "tech_old": f["technical"], "tech_new": t_new})

dd = pd.Series(diffs)
print(f"sanity (old rules on rebuilt inputs vs stored technical): n={len(dd)}  |diff|<=1: {(dd.abs() <= 1).mean():.0%}  "
      f"<=5: {(dd.abs() <= 5).mean():.0%}  median {dd.median():+.1f}")
D = pd.DataFrame(rows)
print(f"technical factor: mean {D.tech_old.mean():.1f} -> {D.tech_new.mean():.1f}; "
      f"rank corr old vs new {D.tech_old.rank().corr(D.tech_new.rank()):.2f}")

print("\nsignal counts under rank-based rules (disqualified always SELL)")
for buy, sell in ((0.05, 0.10), (0.10, 0.15), (0.15, 0.20)):
    os.environ.update(SIGNAL_BUY_PCT=str(buy), SIGNAL_SELL_PCT=str(sell))
    os.environ.pop("SIGNAL_BUY_PCT_BULL", None)
    recs = D.to_dict("records"); new.assign_rank_signals(recs)
    cnt = Counter(x["signal"] for x in recs)
    print(f"  BUY {buy:.0%} / SELL {sell:.0%}: {dict(cnt)}")
os.environ.update(SIGNAL_BUY_PCT="0.10", SIGNAL_SELL_PCT="0.15")
recs = D.to_dict("records"); new.assign_rank_signals(recs)
X = pd.DataFrame(recs)
print("\nold -> new signal (BUY 10% / WATCH 25% / SELL 15%)")
print(pd.crosstab(X.old, X.signal, margins=True).to_string())
print("\nnew BUY list (10%):")
print(X[X.signal == "BUY"].sort_values("score", ascending=False)[["symbol", "mcap", "score", "old", "tech_old", "tech_new"]]
      .round(1).to_string(index=False))

# Past evidence for X: same-day excess of the top X% by stored score (old scoring, v2 labels)
lab = lk.execute("""SELECT symbol, scored_at, score, label_5d_return l5, label_10d_return l10
                    FROM score_history WHERE label_5d_return IS NOT NULL""").df()
ist = pd.to_datetime(lab.scored_at) + pd.Timedelta(hours=5, minutes=30)
lab["ep"] = ist.dt.strftime("%Y-%m-%d") + np.where(ist.dt.hour * 60 + ist.dt.minute >= 930, "pm", "am")
lab = lab.sort_values("scored_at").drop_duplicates(["symbol", "ep"], keep="last")
lab["pct"] = lab.groupby("ep").score.rank(pct=True)
print(f"\npast labels: {len(lab)} rows, {lab.ep.nunique()} entry points (old scoring; thin, one market phase)")
for hcol in ("l5", "l10"):
    sub = lab.dropna(subset=[hcol]).copy()
    sub["ex"] = sub[hcol] - sub.groupby("ep")[hcol].transform("mean")
    print(f"  {hcol}: " + "  ".join(f"top {int(q*100)}%: {sub[sub.pct > 1 - q].ex.mean():+.2f}pp "
                                    f"(hit {(sub[sub.pct > 1 - q].ex > 0).mean():.0%})" for q in (0.05, 0.10, 0.15, 0.25)))
