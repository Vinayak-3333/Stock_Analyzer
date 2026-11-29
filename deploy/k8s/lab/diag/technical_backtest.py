"""
Every rule of hybrid.technical_score, backtested the way the code ACTUALLY
scores it, against next 5/10/20-session excess returns. Read-only; same VM
steps as oversold_backtest.py:

    git show origin/alt-approach:deploy/k8s/lab/diag/technical_backtest.py | $K python - > ~/techbt.txt 2>&1

Universe each day: stocks with 20-session avg traded value >= Rs 1 Cr.
Returns: raw_ohlcv closes (Yahoo, adjusted), excess over the same day's
universe mean. IC = daily cross-sectional Spearman of the rule's POINTS.

Known code defects reproduced on purpose (so the test measures what runs):
  * rs_vs_nifty is a ratio ~1.0 but scored on a 100-scale (< 80 -> -8): every
    stock gets -8. Also tested: the intended 100-scale RS (stock vs universe
    median, 120 sessions — labelled, not what the code does).
  * MACD histogram thresholds are absolute rupees (+-0.5).
  * roc_5d compares to close.iloc[-5], i.e. 4 sessions back.
Data limits: raw_ohlcv starts 2025-10-27, so SMA200-based rules (golden
cross, ADX direction) exist only for the last ~3 months; 'days' shows it.
Caveats: survivorship, overlapping windows, one ~13-month span.
"""
import duckdb
import numpy as np
import pandas as pd
import ta

pd.set_option("display.width", 200)
lk = duckdb.connect("/tmp/lk.duckdb", read_only=True)
df = lk.execute("""SELECT symbol, date, high, low, close, volume FROM raw_ohlcv
                   WHERE close > 0 AND high > 0 AND low > 0 ORDER BY symbol, date""").df()
df = df.drop_duplicates(["symbol", "date"])
df["date"] = pd.to_datetime(df.date)
print(f"raw_ohlcv: {len(df):,} rows, {df.symbol.nunique()} symbols, {df.date.min():%Y-%m-%d} .. {df.date.max():%Y-%m-%d}")

# NIFTY for the RS rule exactly as the code computes it (ratio of returns
# from the start of the frame, scaled x100 as DN-43 now does).
import yfinance as yf
nf = yf.download("^NSEI", start=str(df.date.min().date()), progress=False, auto_adjust=False)
nclose = (nf["Close"].iloc[:, 0] if isinstance(nf.columns, pd.MultiIndex) else nf["Close"]).rename("nifty")
nclose.index = pd.to_datetime(nclose.index)
print(f"NIFTY from Yahoo: {len(nclose)} sessions")

H = (5, 10, 20)
out = []
for sym, g in df.groupby("symbol", sort=False):
    if len(g) < 60:
        continue
    g = g.set_index("date")
    c, hi, lo, v = g.close, g.high, g.low, g.volume
    f = pd.DataFrame(index=g.index)
    f["symbol"] = sym
    f["rsi"] = ta.momentum.RSIIndicator(c, window=14).rsi()
    f["macd"] = ta.trend.MACD(c, window_slow=26, window_fast=12, window_sign=9).macd_diff()
    f["adx"] = ta.trend.ADXIndicator(hi, lo, c, window=14).adx()
    f["pb"] = ta.volatility.BollingerBands(c, window=20, window_dev=2).bollinger_pband()
    f["k"] = ta.momentum.StochasticOscillator(hi, lo, c, window=14, smooth_window=3).stoch()
    f["roc"] = (c / c.shift(4) - 1) * 100                      # as coded: iloc[-5]
    f["smar"] = c.rolling(50).mean() / c.rolling(200).mean()
    f["volr"] = v / v.rolling(20).mean()
    hi52 = pd.concat([c.rolling(252, min_periods=60).max(), hi.rolling(252, min_periods=60).max()], axis=1).max(axis=1)
    f["near"] = (hi52 - c) / hi52 * 100 <= 3
    f["atrp"] = ta.volatility.AverageTrueRange(hi, lo, c, window=14).average_true_range() / c * 100
    f["ret120"] = c / c.shift(120) - 1
    n_al = nclose.reindex(c.index).ffill()
    f["rs_code"] = (c / c.iloc[0]) / (n_al / n_al.dropna().iloc[0]) * 100 if n_al.notna().any() else np.nan
    # weekly HH/HL over the last 4 completed weeks + the current partial week
    wk = c.resample("W").agg(["max", "min"]).dropna()
    hh = (wk["max"] > wk["max"].shift()).astype(int) + (wk["min"] > wk["min"].shift()).astype(int)
    done3 = hh.rolling(3).sum()                                 # 3 transitions among completed weeks
    week = c.index.to_period("W").end_time.normalize()         # Sunday label, as resample("W")
    pmax = c.groupby(week).cummax(); pmin = c.groupby(week).cummin()
    prev = wk.shift(1).reindex(week).set_axis(c.index)          # last completed week before this one
    f["hhhl"] = (done3.shift(1).reindex(week).set_axis(c.index).fillna(0)
                 + (pmax > prev["max"]).astype(int) + (pmin > prev["min"]).astype(int))
    f["adv"] = (c * v).rolling(20).mean() / 1e7
    for h in H:
        f[f"r{h}"] = c.shift(-h) / c - 1
    out.append(f.reset_index())
d = pd.concat(out, ignore_index=True)
d = d[(d.adv >= 1) & d.rsi.notna()]
for h in H:
    d[f"x{h}"] = d[f"r{h}"] - d.groupby("date")[f"r{h}"].transform("mean")
rs_med = d.groupby("date")["ret120"].transform("median")
d["rs100"] = (1 + d.ret120) / (1 + rs_med) * 100
print(f"liquid universe: {len(d):,} stock-days, {d.date.nunique()} days, {d.symbol.nunique()} symbols")

sel = np.select
P = pd.DataFrame(index=d.index)
P["rsi"] = sel([d.rsi < 30, d.rsi < 45, d.rsi > 75, d.rsi > 60], [12, 6, -12, -5], 0)
P["macd"] = sel([d.macd > .5, d.macd > 0, d.macd < -.5, d.macd < 0], [8, 4, -8, -4], 0)
up, dn = d.smar > 1, d.smar < 1
P["adx"] = np.where(d.smar.isna(), np.nan, sel([(d.adx > 30) & up, (d.adx > 30) & dn, (d.adx > 20) & up, (d.adx > 20) & dn], [10, -10, 5, -5], 0))
P["bb"] = sel([d.pb < .15, d.pb < .35, d.pb > .85, d.pb > .65], [12, 6, -12, -6], 0)
P["stoch"] = sel([d.k < 20, d.k > 80], [8, -8], 0)
P["roc"] = sel([d.roc > 5, d.roc > 2, d.roc < -5, d.roc < -2], [8, 4, -8, -4], 0)
P["sma"] = np.where(d.smar.isna(), np.nan, sel([d.smar > 1.02, d.smar > 1, d.smar < .98, d.smar < 1], [8, 3, -8, -3], 0))
P["vol"] = sel([d.volr > 3, d.volr > 2, d.volr > 1.5, d.volr < .5], [10, 6, 3, -5], 0)
P["rs_as_coded"] = -8                                          # ratio ~1.0 < 80, always
P["rs_intended"] = np.where(d.rs100.isna(), np.nan, sel([d.rs100 > 130, d.rs100 > 110, d.rs100 < 80, d.rs100 < 90], [10, 5, -8, -4], 0))
P["rs_fixed_code"] = np.where(d.rs_code.isna(), np.nan, sel([d.rs_code > 130, d.rs_code > 110, d.rs_code < 80, d.rs_code < 90], [10, 5, -8, -4], 0))
P["breakout"] = np.where(d.near & (d.volr > 2), 15, 0)
P["hhhl"] = sel([d.hhhl >= 3, d.hhhl >= 1], [6, 3], 0)
P["atr"] = sel([d.atrp > 5, d.atrp > 3], [-5, -2], 0)
rules = [c for c in P.columns if c not in ("rs_intended", "rs_fixed_code")]
P["TOTAL_as_coded"] = 50 + P[rules].fillna(0).sum(axis=1)
mr = ["rsi", "bb", "stoch"]
P["TOTAL_minus_meanrev"] = 50 + P[[r for r in rules if r not in mr]].fillna(0).sum(axis=1)
P["TOTAL_minus_meanrev_rs_fixed"] = (P["TOTAL_minus_meanrev"] + 8 + P["rs_intended"].fillna(0))
# DN-43 exactly as coded: MACD / ROC / HH-HL out, RS on NIFTY x100, clamp 0-100
kept = ["rsi", "adx", "bb", "stoch", "sma", "vol", "breakout", "atr"]
P["TOTAL_DN43"] = (50 + P[kept].fillna(0).sum(axis=1) + P["rs_fixed_code"].fillna(0)).clip(0, 100)
P["TOTAL_DN43_no_oversold"] = (50 + P[[k for k in kept if k not in mr]].fillna(0).sum(axis=1)
                               + P["rs_fixed_code"].fillna(0)).clip(0, 100)
dates = np.sort(d.date.unique()); half = dates[len(dates) // 2]

rows = []
for col in P.columns:
    s_all = pd.concat([d[["date"] + [f"x{h}" for h in H]], P[col].rename("p")], axis=1).dropna(subset=["p"])
    frac_fire = (s_all.p != (0 if not col.startswith("TOTAL") else 50)).mean() * 100
    for h in H:
        x = f"x{h}"
        s = s_all.dropna(subset=[x]).groupby("date").apply(
            lambda g: g.p.rank().corr(g[x].rank()) if len(g) >= 30 and g.p.nunique() > 1 else np.nan).dropna()
        if s.empty:
            rows.append(dict(rule=col, h=h, days=0, fires_pct=round(frac_fire), mean_ic=np.nan)); continue
        mon = s.groupby(pd.to_datetime(s.index).to_period("M")).mean()
        t = mon.mean() / (mon.std(ddof=1) / np.sqrt(len(mon))) if len(mon) > 2 else np.nan
        rows.append(dict(rule=col, h=h, days=len(s), fires_pct=round(frac_fire), mean_ic=round(s.mean(), 4),
                         pct_pos=round((s > 0).mean() * 100), months=len(mon), t_monthly=round(t, 2),
                         first_half=round(s[s.index < half].mean(), 4), second_half=round(s[s.index >= half].mean(), 4)))
print("\nDaily cross-sectional IC of each rule's points (fires_pct = % of stock-days with non-zero points)")
print(pd.DataFrame(rows).to_string(index=False))
tot = P["TOTAL_DN43"]
print(f"\nTOTAL_DN43 level: mean {tot.mean():.1f}, at 100: {(tot >= 100).mean():.1%}, at 0: {(tot <= 0).mean():.1%}")
print("\nrs_as_coded has no variance (every stock -8): IC undefined, it only lowers every score by 2 composite points.")
