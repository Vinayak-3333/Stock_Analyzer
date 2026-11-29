"""
DN-41 liquidity calibration: how many of the latest run's stocks fall under
each average-daily-TRADED-VALUE cut-off, versus the current 50k-share rule.
Read-only (SQLite mode=ro, lake from a copy). Same VM steps as dn41_dryrun.py:

    git show origin/alt-approach:deploy/k8s/lab/diag/dn41_liquidity.py | $K python - > ~/dn41_liq.txt 2>&1

Traded value = close x volume per session, mean of the last 20 completed
sessions in raw_ohlcv (Yahoo daily, shares). Rs Cr = 1e7.
"""
import json
import sqlite3

import duckdb
import pandas as pd

pd.set_option("display.width", 180)
c = sqlite3.connect("file:/app/backend/data/stockradar.db?mode=ro", uri=True)
rid, rt, rj = c.execute("SELECT id, run_time, results_json FROM runs ORDER BY id DESC LIMIT 1").fetchone()
R = pd.DataFrame(json.loads(rj))
print(f"run {rid} at {rt}: {len(R)} rows")

lk = duckdb.connect("/tmp/lk.duckdb", read_only=True)
h = lk.execute("""
    SELECT regexp_replace(symbol, '\\.NS$', '') symbol,
           avg(close * volume) / 1e7 AS adv_cr, avg(volume) AS adv_sh, count(*) n
    FROM (SELECT *, row_number() OVER (PARTITION BY symbol ORDER BY date DESC) rn
          FROM raw_ohlcv WHERE close > 0 AND volume IS NOT NULL) WHERE rn <= 20
    GROUP BY 1
""").df()
d = R[["symbol", "signal", "market_cap_cr", "price"]].merge(h, on="symbol", how="left")
print("no history (would get the neutral default):", int(d.adv_cr.isna().sum()))
print("\naverage daily traded value, Rs Cr: quantiles")
print(d.adv_cr.describe(percentiles=[.05, .1, .25, .5, .75]).round(2).to_string())

print("\nstocks under each cut-off (of", d.adv_cr.notna().sum(), "with history)")
print(f"  current rule  <50k shares/day (20-session avg): {(d.adv_sh < 50_000).sum()}")
for cut in (0.25, 0.5, 1, 2, 5):
    under = d[d.adv_cr < cut]
    big = under[under.market_cap_cr.fillna(0) > 10_000]
    print(f"  < Rs {cut:>4} Cr/day: {len(under):>3}   of which mcap > Rs 10,000 Cr: {len(big):>2} "
          f"{', '.join(big.symbol.head(8))}")

print("\nflagged by the 50k-share rule, with their traded value (largest mcap first):")
s = d[d.adv_sh < 50_000].sort_values("market_cap_cr", ascending=False)
print(s.head(30)[["symbol", "signal", "market_cap_cr", "price", "adv_sh", "adv_cr"]].round(2).to_string(index=False))
