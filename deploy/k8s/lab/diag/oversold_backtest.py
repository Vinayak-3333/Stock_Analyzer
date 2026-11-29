"""
Does "oversold" predict anything here? Read-only backtest of the three
mean-reversion rules in hybrid.technical_score — RSI(14), Bollinger %B(20,2),
Stochastic %K(14) — over every daily bar in the lake's raw_ohlcv.

From the VM (lake copy as for the other diag scripts):
    K="sudo k3s kubectl -n stockradar exec -i deploy/stockradar-backend --"
    $K sh -c 'rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal; cp /app/backend/data/lake.duckdb /tmp/lk.duckdb; \
              [ -f /app/backend/data/lake.duckdb.wal ] && cp /app/backend/data/lake.duckdb.wal /tmp/lk.duckdb.wal; true'
    $K python - < deploy/k8s/lab/diag/oversold_backtest.py > ~/oversold.txt 2>&1
    $K rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal

Method
  * Points exactly as technical_score awards them (RSI <30 +12, <45 +6, >60 -5,
    >75 -12; %B <0.15 +12, <0.35 +6, >0.65 -6, >0.85 -12; %K <20 +8, >80 -8).
  * Universe each day: stocks with 20-session avg traded value >= Rs 1 Cr
    (the live liquidity rule).
  * Forward 5/10/20-session returns from raw_ohlcv closes (Yahoo, adjusted),
    measured as EXCESS over the same day's universe mean — selection, not timing.
  * Daily cross-sectional Spearman IC per rule and for the sum of the three
    ("oversold points"); stability shown by month and by first/second half.
Caveats: survivorship (only symbols in today's lake), overlapping windows
(t-stats on monthly means, still optimistic), Yahoo data quality.
"""
import duckdb
import numpy as np
import pandas as pd
import ta

pd.set_option("display.width", 180)
lk = duckdb.connect("/tmp/lk.duckdb", read_only=True)
df = lk.execute("""SELECT symbol, date, high, low, close, volume FROM raw_ohlcv
                   WHERE close > 0 AND high > 0 AND low > 0 ORDER BY symbol, date""").df()
df = df.drop_duplicates(["symbol", "date"])
print(f"raw_ohlcv: {len(df):,} rows, {df.symbol.nunique()} symbols, {df.date.min()} .. {df.date.max()}")

H = (5, 10, 20)
out = []
for sym, g in df.groupby("symbol", sort=False):
    if len(g) < 60:
        continue
    g = g.reset_index(drop=True)
    c, hi, lo = g.close, g.high, g.low
    rsi = ta.momentum.RSIIndicator(c, window=14).rsi()
    pb = ta.volatility.BollingerBands(c, window=20, window_dev=2).bollinger_pband()
    k = ta.momentum.StochasticOscillator(hi, lo, c, window=14, smooth_window=3).stoch()
    adv = (c * g.volume).rolling(20).mean() / 1e7
    f = pd.DataFrame({"symbol": sym, "date": g.date, "rsi": rsi, "pb": pb, "k": k, "adv": adv})
    for h in H:
        f[f"r{h}"] = c.shift(-h) / c - 1
    out.append(f)
d = pd.concat(out, ignore_index=True)
d = d[(d.adv >= 1) & d.rsi.notna() & d.pb.notna() & d.k.notna()]

d["p_rsi"] = np.select([d.rsi < 30, d.rsi < 45, d.rsi > 75, d.rsi > 60], [12, 6, -12, -5], 0)
d["p_bb"] = np.select([d.pb < .15, d.pb < .35, d.pb > .85, d.pb > .65], [12, 6, -12, -6], 0)
d["p_k"] = np.select([d.k < 20, d.k > 80], [8, -8], 0)
d["p_all"] = d.p_rsi + d.p_bb + d.p_k
d["n_oversold"] = (d.rsi < 30).astype(int) + (d.pb < .15).astype(int) + (d.k < 20).astype(int)
for h in H:
    d[f"x{h}"] = d[f"r{h}"] - d.groupby("date")[f"r{h}"].transform("mean")
print(f"after liquidity filter: {len(d):,} stock-days, {d.date.nunique()} days, "
      f"{d.symbol.nunique()} symbols")

d["month"] = pd.to_datetime(d.date).dt.to_period("M")
dates = np.sort(d.date.unique()); half = dates[len(dates) // 2]


def daily_ic(frame, col, h):
    x = f"x{h}"
    s = frame.dropna(subset=[x]).groupby("date").apply(
        lambda g: g[col].rank().corr(g[x].rank()) if len(g) >= 30 and g[col].nunique() > 1 else np.nan)
    return s.dropna()


print("\n[1] Daily cross-sectional IC (points vs next-h-session excess return)")
rows = []
for col in ("p_rsi", "p_bb", "p_k", "p_all"):
    for h in H:
        s = daily_ic(d, col, h)
        mon = s.groupby(pd.to_datetime(s.index).to_period("M")).mean()
        t = mon.mean() / (mon.std(ddof=1) / np.sqrt(len(mon))) if len(mon) > 2 else np.nan
        e1, e2 = s[s.index < half].mean(), s[s.index >= half].mean()
        rows.append(dict(rule=col, h=h, days=len(s), mean_ic=round(s.mean(), 4),
                         pct_pos=round((s > 0).mean() * 100), months=len(mon),
                         t_monthly=round(t, 2), first_half=round(e1, 4), second_half=round(e2, 4)))
print(pd.DataFrame(rows).to_string(index=False))

print("\n[2] Mean excess return (pp) by how many of the three oversold flags fire")
g = d.groupby("n_oversold")
tab = pd.DataFrame({"stock_days": g.size(), "days": g.date.nunique()})
for h in H:
    tab[f"x{h}_pp"] = (g[f"x{h}"].mean() * 100).round(2)
    tab[f"hit{h}"] = (g[f"x{h}"].apply(lambda s: (s.dropna() > 0).mean() * 100)).round(1)
print(tab.to_string())

print("\n[3] Same, by month (10-session excess, pp): oversold on all three vs none")
m = d.pivot_table(index="month", columns="n_oversold", values="x10", aggfunc="mean") * 100
print(m.round(2).to_string())
