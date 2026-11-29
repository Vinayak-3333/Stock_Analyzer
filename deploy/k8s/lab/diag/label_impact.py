"""
Lab diagnostic: how much do splits/bonus issues corrupt the forward-return labels?

Runs INSIDE the backend pod, reading a copy of the lake (DuckDB won't open a
file the backend holds). From the VM:

    sudo k3s kubectl -n stockradar exec deploy/stockradar-backend -- \
        sh -c 'cp /app/backend/data/lake.duckdb /tmp/lk.duckdb; \
               [ -f /app/backend/data/lake.duckdb.wal ] && cp /app/backend/data/lake.duckdb.wal /tmp/lk.duckdb.wal; true'
    sudo k3s kubectl -n stockradar exec -i deploy/stockradar-backend -- \
        python - < ~/Stock_Analyzer/deploy/k8s/lab/diag/label_impact.py > ~/label_impact.txt 2>&1

Method: Yahoo's raw_ohlcv is split/dividend-adjusted, NSE's bhavcopy is not, so
yahoo_close / nse_close is flat until an ex-date and steps there by the
adjustment ratio. (NSE's bhavcopy prev_close is NOT adjusted on ex-dates —
verified on KMEW 2026-11-06 and CONCORDBIO 2026-11-04 — so it can't be used.)
Blind spot: symbols/dates with no Yahoo rows.
"""
import duckdb
import numpy as np
import pandas as pd

pd.set_option("display.width", 160)
c = duckdb.connect("/tmp/lk.duckdb", read_only=True)

s = c.execute("""SELECT id, symbol, scored_at, price, signal, score,
     label_5d_return l5, label_10d_return l10, label_20d_return l20
     FROM score_history WHERE label_5d_return IS NOT NULL AND price > 0""").df()
ts = pd.to_datetime(s.scored_at)
s["d"] = ts.dt.normalize()
s["utc_hour"] = ts.dt.hour

b = c.execute("SELECT symbol, date, close FROM raw_bhavcopy WHERE close > 0").df()
b["date"] = pd.to_datetime(b.date)
b = b.sort_values(["symbol", "date"])

o = c.execute(r"""SELECT regexp_replace(symbol, '\.NS$', '') symbol, date, close yclose
     FROM raw_ohlcv WHERE close > 0 AND date >= DATE '2026-09-01'""").df()
o["date"] = pd.to_datetime(o.date)
o = o.drop_duplicates(["symbol", "date"])

# Detector: step change in Yahoo(adjusted) / NSE(unadjusted)
m = b.merge(o, on=["symbol", "date"]).sort_values(["symbol", "date"])
m["f"] = m.yclose / m.close
m["ratio"] = m.f / m.groupby("symbol").f.shift()
steps = m[(m.ratio > 1.1) | (m.ratio < 0.9)][["symbol", "date", "ratio"]]
print(f"split/bonus-like steps (Yahoo/NSE ratio jump >10%): {len(steps)} in {steps.symbol.nunique()} symbols")
print(steps.assign(ratio=steps.ratio.round(4)).to_string(index=False, max_rows=80))
print(f"\nscored symbols with no Yahoo rows (detector blind): "
      f"{len(set(s.symbol) - set(o.symbol))} of {s.symbol.nunique()}")

bs = {k: (g.date.values, g.close.values) for k, g in b.groupby("symbol")}
st = {k: (g.date.values, g.ratio.values) for k, g in steps.groupby("symbol")}
rows = []
for r in s.itertuples():
    if r.symbol not in bs:
        continue
    dates, closes = bs[r.symbol]
    d = r.d.to_datetime64()
    i = np.searchsorted(dates, d, side="right")   # first session after the scoring date
    j = np.searchsorted(dates, d, side="left")
    out = {"id": r.id,
           "prev_close": closes[j - 1] if j > 0 else np.nan,
           "same_close": closes[j] if j < len(dates) and dates[j] == d else np.nan}
    for h in (5, 10, 20):
        if i + h - 1 < len(dates):
            fd, fc = dates[i + h - 1], closes[i + h - 1]
            k = 1.0
            if r.symbol in st:
                sd, sr = st[r.symbol]
                k = float(np.prod(sr[(sd > d) & (sd <= fd)]))
            out[f"raw{h}"] = (fc / r.price - 1) * 100
            out[f"adj{h}"] = (fc * k / r.price - 1) * 100
    rows.append(out)
df = s.merge(pd.DataFrame(rows), on="id")

for h in (5, 10, 20):
    l, a = f"l{h}", f"adj{h}"
    if a not in df:
        continue
    sub = df[df[l].notna() & df[a].notna()]
    if sub.empty:
        continue
    diff = (sub[a] - sub[l]).abs()
    print(f"\n=== {h}d: n={len(sub)}  unique symbol-days={len(sub[['symbol', 'd']].drop_duplicates())}")
    print(f"stored == recomputed-unadjusted: {(abs(sub[l] - sub[f'raw{h}']) < 0.01).mean():.1%}"
          "  (rest = Yahoo fallback or other)")
    print(f"rows changed >1pp by adjustment: {(diff > 1).sum()}  (>10pp: {(diff > 10).sum()})")
    print(f"composite IC  stored {sub.score.rank().corr(sub[l].rank()):.4f}"
          f"   corrected {sub.score.rank().corr(sub[a].rank()):.4f}")
    g = sub.groupby("signal").agg(
        n=(l, "size"), stored_avg=(l, "mean"), corrected_avg=(a, "mean"),
        stored_hit=(l, lambda x: (x > 0).mean() * 100),
        corrected_hit=(a, lambda x: (x > 0).mean() * 100))
    print(g.round(2).to_string())
    top = sub.assign(diff=diff).nlargest(10, "diff")[["symbol", "d", "price", "signal", l, a]]
    print(top.round({"price": 2, l: 2, a: 2}).to_string(index=False))

print("\n=== entry price vs NSE closes, by UTC hour of scoring (03 = 09:15 IST, 10 = 15:30 IST)")
df["eq_prev"] = (df.price - df.prev_close).abs() < 0.005
df["eq_same"] = (df.price - df.same_close).abs() < 0.005
print(df.groupby("utc_hour").agg(
    n=("id", "size"), entry_eq_prev_close=("eq_prev", "mean"),
    entry_eq_same_day_close=("eq_same", "mean")).round(3).to_string())
