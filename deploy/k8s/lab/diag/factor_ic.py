"""
Lab diagnostic (next-session item 3, 2026-11-29): which factor turns the
composite's IC negative at 5d/10d, and why BUY is the worst signal.

Read-only, against a COPY of the lake (DuckDB won't open a file the backend
holds). From the VM, in ~/Stock_Analyzer after `git pull`:

    K="sudo k3s kubectl -n stockradar exec -i deploy/stockradar-backend --"
    $K sh -c 'rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal; \
              cp /app/backend/data/lake.duckdb /tmp/lk.duckdb; \
              [ -f /app/backend/data/lake.duckdb.wal ] && cp /app/backend/data/lake.duckdb.wal /tmp/lk.duckdb.wal; true'
    $K python - < deploy/k8s/lab/diag/factor_ic.py > ~/factor_ic.txt 2>&1
    $K rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal

The questions, in order:
  A. Does the pooled IC reproduce /api/factor-ic? (sanity: 5d -0.090, 10d -0.122)
  B. Pooled vs per-entry-point (cross-sectional) IC. The API pools every
     entry point into one Spearman, which mixes stock selection with market
     timing: the regime multiplier (0.85/1.00/1.10) moves every score on a
     day together, so if high-multiplier days were followed by a falling
     market, the pooled IC goes negative even when each day's ranking is
     right. Cross-sectional IC asks only "on this day, did higher-ranked
     stocks beat lower-ranked ones?".
  C. Per-entry-point context: implied multiplier, BUY count, universe return.
  D. Which factor drives the composite's ranking (variance share of each
     weighted, day-demeaned factor) — a factor with a big share and a
     negative IC is what inverts the composite.
  E. Leave-one-out: composite IC with each factor removed (weights renormalised).
  F. Quintile spread per factor on day-demeaned returns.
  G. BUY: raw vs same-day excess return, and its factor profile vs its day.

Caveats printed with the numbers: overlapping windows (consecutive days'
labels share sessions) and few entry points, so t-stats are overstated.
"""
import json

import duckdb
import numpy as np
import pandas as pd

pd.set_option("display.width", 180)
pd.set_option("display.max_rows", 200)
pd.set_option("display.max_columns", 30)

# Mirror core/scoring/hybrid.py and core/backtest/labels.py — keep in sync.
WEIGHTS = {"fundamental": 0.30, "technical": 0.25, "institutional": 0.15,
           "sentiment": 0.10, "sector": 0.10, "risk": 0.10}
FACTORS = tuple(WEIGHTS)
HORIZONS = (5, 10)          # 20d has ~one cohort and no BUY rows (DN-38 notes)
IST = pd.Timedelta(hours=5, minutes=30)
CLOSE_MIN = 15 * 60 + 30
MIN_GROUP = 20              # rows an entry point needs for a cross-sectional IC
WINDOW_DAYS = 90            # same default window as /api/factor-ic

c = duckdb.connect("/tmp/lk.duckdb", read_only=True)

ver = c.execute("SELECT value FROM lake_meta WHERE key = 'label_version'").fetchone()
print(f"label_version in lake_meta: {ver[0] if ver else None} (expect 2)")

df = c.execute(f"""
    SELECT symbol, scored_at, score, signal, factor_scores_json,
           label_5d_return l5, label_10d_return l10
    FROM score_history
    WHERE scored_at >= CAST(now() AS TIMESTAMP) - {WINDOW_DAYS} * INTERVAL 1 DAY
      AND label_5d_return IS NOT NULL
""").df()
n_raw = len(df)

# Same dedup as compute_factor_ic: one row per symbol per entry point.
ist = pd.to_datetime(df["scored_at"]) + IST
df["day"] = ist.dt.normalize()
df["post"] = (ist.dt.hour * 60 + ist.dt.minute) >= CLOSE_MIN
df = df.sort_values("scored_at").drop_duplicates(["symbol", "day", "post"], keep="last")
df["ep"] = df["day"].dt.strftime("%Y-%m-%d") + np.where(df["post"], " pm", " am")

parsed = df["factor_scores_json"].map(lambda s: json.loads(s) if s else {})
for k in FACTORS:
    df[k] = pd.to_numeric(parsed.map(lambda d, k=k: d.get(k)), errors="coerce")
df["score"] = pd.to_numeric(df["score"], errors="coerce")
for h in HORIZONS:
    df[f"l{h}"] = pd.to_numeric(df[f"l{h}"], errors="coerce")

# Reconstruct the pre-multiplier blend (missing factor = 50, as combine does)
# and the implied regime multiplier. Disqualified rows (capped at 30) and
# clamped rows give a junk ratio, so only trust it near 0.85 / 1.00 / 1.10.
df["blend"] = sum(df[k].fillna(50.0) * w for k, w in WEIGHTS.items())
ratio = df["score"] / df["blend"]
df["mult"] = np.select([ratio.sub(0.85).abs() < 0.02, ratio.sub(1.0).abs() < 0.02,
                        ratio.sub(1.10).abs() < 0.02], [0.85, 1.00, 1.10], np.nan)

print(f"rows {n_raw} -> {len(df)} after dedup; entry points {df['ep'].nunique()}; "
      f"days {df['day'].min():%Y-%m-%d} .. {df['day'].max():%Y-%m-%d}")
print("missing factor values:", {k: int(df[k].isna().sum()) for k in FACTORS})
print("implied multiplier:", df["mult"].value_counts(dropna=False).to_dict())


def spearman(a, b):
    m = a.notna() & b.notna()
    if m.sum() < 3 or a[m].nunique() < 2 or b[m].nunique() < 2:
        return np.nan
    return float(a[m].rank().corr(b[m].rank()))


def xs_ic(frame, col, ret):
    """Per-entry-point Spearman IC → (mean, median, %>0, k, naive t)."""
    ics = [spearman(g[col], g[ret]) for _, g in frame.groupby("ep") if len(g) >= MIN_GROUP]
    ics = pd.Series(ics).dropna()
    if ics.empty:
        return dict(mean=np.nan, median=np.nan, pos=np.nan, k=0, t=np.nan)
    sd = ics.std(ddof=1) if len(ics) > 1 else np.nan
    t = ics.mean() / (sd / np.sqrt(len(ics))) if sd and sd > 0 else np.nan
    return dict(mean=round(ics.mean(), 3), median=round(ics.median(), 3),
                pos=round((ics > 0).mean() * 100), k=len(ics), t=round(t, 2))


for h in HORIZONS:
    r = f"l{h}"
    d = df[df[r].notna()].copy()
    d["ex"] = d[r] - d.groupby("ep")[r].transform("mean")      # same-day excess
    print("\n" + "=" * 100)
    print(f"HORIZON {h}d — n={len(d)}, entry points={d['ep'].nunique()}")
    print("=" * 100)

    # A + B
    rows = []
    for k in (*FACTORS, "blend", "score"):
        x = xs_ic(d, k, r)
        rows.append(dict(factor=k, weight=WEIGHTS.get(k, ""),
                         pooled_ic=round(spearman(d[k], d[r]), 3),
                         pooled_ic_on_excess=round(spearman(d[k], d["ex"]), 3),
                         xs_mean=x["mean"], xs_median=x["median"], xs_pct_pos=x["pos"],
                         xs_k=x["k"], xs_t_naive=x["t"]))
    print("\n[A/B] IC — pooled (what the API reports) vs cross-sectional per entry point")
    print("      'blend' = weighted factors before the regime multiplier; 'score' = composite")
    print(pd.DataFrame(rows).to_string(index=False))

    # C
    ctx = d.groupby("ep").agg(n=(r, "size"), mult=("mult", "median"),
                              buy=("signal", lambda s: int((s == "BUY").sum())),
                              sell=("signal", lambda s: int((s == "SELL").sum())),
                              avg_score=("score", "mean"), univ_ret=(r, "mean"))
    ctx["score_ic"] = [spearman(g["score"], g[r]) for _, g in d.groupby("ep")]
    print("\n[C] per entry point (score_ic only meaningful with n >= %d)" % MIN_GROUP)
    print(ctx.round(3).to_string())
    print("corr(avg_score, univ_ret) across entry points:",
          round(ctx["avg_score"].corr(ctx["univ_ret"]), 3),
          "  <- strongly negative = timing, not selection, drives the pooled IC")

    # D: who drives the composite's cross-sectional ranking
    contrib = pd.DataFrame({k: WEIGHTS[k] * (d[k].fillna(50) - d.groupby("ep")[k].transform(
        lambda s: s.fillna(50).mean())) for k in FACTORS})
    total = contrib.sum(axis=1)
    share = {k: round(float(np.cov(contrib[k], total)[0, 1] / total.var()) * 100, 1) for k in FACTORS}
    print("\n[D] share of the blend's within-day variance (%; sums to 100) — the big ones set the ranking")
    print(share)
    print("    pairwise corr of day-demeaned factors:")
    dm = pd.DataFrame({k: d[k] - d.groupby("ep")[k].transform("mean") for k in FACTORS})
    print(dm.corr(method="spearman").round(2).to_string())

    # E: leave-one-out composite
    print("\n[E] leave-one-out blend (weights renormalised): xs mean IC / pooled IC")
    full = xs_ic(d, "blend", r)["mean"]
    print(f"    all six: xs {full}   pooled {round(spearman(d['blend'], d[r]), 3)}")
    for k in FACTORS:
        rest = {j: w for j, w in WEIGHTS.items() if j != k}
        tot = sum(rest.values())
        d["_loo"] = sum(d[j].fillna(50) * w / tot for j, w in rest.items())
        print(f"    without {k:<14} xs {xs_ic(d, '_loo', r)['mean']}   "
              f"pooled {round(spearman(d['_loo'], d[r]), 3)}")

    # F: quintile spread on same-day ranks / excess returns
    print("\n[F] mean same-day excess return (pp) by within-day quintile (Q1 low .. Q5 high)")
    qrows = []
    for k in (*FACTORS, "score"):
        pct = d.groupby("ep")[k].rank(pct=True, method="average")
        q = np.ceil(pct * 5).clip(1, 5)
        m = d.groupby(q)["ex"].mean()
        qrows.append({"factor": k, **{f"Q{int(i)}": round(v, 2) for i, v in m.items()},
                      "Q5-Q1": round(m.get(5, np.nan) - m.get(1, np.nan), 2)})
    print(pd.DataFrame(qrows).to_string(index=False))

    # G: BUY
    print("\n[G] signals: raw return vs same-day excess (excess removes market timing)")
    sig = d.groupby("signal").agg(n=(r, "size"), eps=("ep", "nunique"), raw=(r, "mean"),
                                  hit=(r, lambda s: (s > 0).mean() * 100), excess=("ex", "mean"),
                                  hit_excess=("ex", lambda s: (s > 0).mean() * 100))
    print(sig.round(2).to_string())
    b = d[d["signal"] == "BUY"]
    if not b.empty:
        print("    BUY rows by entry point:", b.groupby("ep").size().to_dict())
        prof = (b[list(FACTORS)].mean() - d.loc[d["ep"].isin(b["ep"]), list(FACTORS)].mean())
        print("    BUY factor profile minus its days' average (points):", prof.round(1).to_dict())
        print("    top BUY reasons are in score_history.reasons_json if a factor needs unpacking")

print("\nCaveat: windows overlap (consecutive entry points share most sessions) and there")
print("are few entry points in one market regime, so naive t-stats overstate certainty.")
