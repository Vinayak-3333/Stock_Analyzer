"""
Lab diagnostic: why do ~9-11% of stored forward-return labels differ from a
recompute over the same raw_bhavcopy? (label_impact.py, 2026-11-29)

For each mismatched row, tests which price/session rule reproduces the stored
value. Run the same way as label_impact.py (copy the lake to /tmp first):

    sudo k3s kubectl -n stockradar exec -i deploy/stockradar-backend -- \
        python - < ~/Stock_Analyzer/deploy/k8s/lab/diag/label_mismatch.py > ~/label_mismatch.txt 2>&1
"""
import collections

import duckdb
import numpy as np
import pandas as pd

pd.set_option("display.width", 160)
c = duckdb.connect("/tmp/lk.duckdb", read_only=True)

s = c.execute("""SELECT id, symbol, scored_at, price,
     label_5d_return l5, label_10d_return l10, label_20d_return l20
     FROM score_history WHERE label_5d_return IS NOT NULL AND price > 0""").df()
s["d"] = pd.to_datetime(s.scored_at).dt.normalize()   # same as CAST(scored_at AS DATE)

b = c.execute("SELECT symbol, date, close FROM raw_bhavcopy WHERE close > 0").df()
b["date"] = pd.to_datetime(b.date)
o = c.execute(r"""SELECT regexp_replace(symbol, '\.NS$', '') symbol, date, close
     FROM raw_ohlcv WHERE close > 0""").df()
o["date"] = pd.to_datetime(o.date)
o = o.drop_duplicates(["symbol", "date"])
# labels.py price source: bhavcopy, Yahoo only where the bhavcopy has no row
u = pd.concat([b, o.merge(b[["symbol", "date"]], on=["symbol", "date"], how="left", indicator=True)
                  .query("_merge == 'left_only'").drop(columns="_merge")])

def by_symbol(df):
    df = df.sort_values(["symbol", "date"])
    return {k: (g.date.values, g.close.values) for k, g in df.groupby("symbol")}

B, O, U = by_symbol(b), by_symbol(o), by_symbol(u)
cal = np.array(sorted(b.date.unique()))
weekend_yahoo = o[o.date.dt.weekday >= 5]
print(f"market sessions in bhavcopy: {len(cal)}  ({pd.Timestamp(cal[0]).date()} .. {pd.Timestamp(cal[-1]).date()})")
print(f"weekend-dated Yahoo rows in raw_ohlcv: {len(weekend_yahoo)} "
      f"(dates: {sorted(set(weekend_yahoo.date.dt.date.astype(str)))[:10]})")


def nth(series, sym, d, h, inclusive=False):
    if sym not in series:
        return np.nan
    dates, closes = series[sym]
    i = np.searchsorted(dates, d, side="left" if inclusive else "right")
    k = i + h - 1
    return closes[k] if 0 <= k < len(dates) else np.nan


def on_date(series, sym, day):
    if sym not in series:
        return np.nan
    dates, closes = series[sym]
    k = np.searchsorted(dates, day)
    return closes[k] if k < len(dates) and dates[k] == day else np.nan


def pct(close, entry):
    return round((close / entry - 1) * 100, 3) if close == close else np.nan


CANDS = ["bhav", "union(labels.py)", "yahoo", "bhav h-1", "bhav h+1", "calendar", "scoring day = session 1"]

for h in (5, 10, 20):
    l = f"l{h}"
    sub = s[s[l].notna()]
    rows = []
    for r in sub.itertuples():
        d = r.d.to_datetime64()
        k = np.searchsorted(cal, d, side="right") + h - 1
        cal_day = cal[k] if k < len(cal) else None
        cand = {
            "bhav": pct(nth(B, r.symbol, d, h), r.price),
            "union(labels.py)": pct(nth(U, r.symbol, d, h), r.price),
            "yahoo": pct(nth(O, r.symbol, d, h), r.price),
            "bhav h-1": pct(nth(B, r.symbol, d, h - 1), r.price),
            "bhav h+1": pct(nth(B, r.symbol, d, h + 1), r.price),
            "calendar": pct(on_date(B, r.symbol, cal_day), r.price) if cal_day is not None else np.nan,
            "scoring day = session 1": pct(nth(B, r.symbol, d, h, inclusive=True), r.price),
        }
        stored = getattr(r, l)
        if abs(stored - cand["bhav"]) < 0.002:
            continue                                  # matches the plain recompute
        # did the symbol miss any market session inside the window?
        gap = False
        if r.symbol in B and cal_day is not None:
            dates = B[r.symbol][0]
            need = cal[(cal > d) & (cal <= cal_day)]
            gap = not np.isin(need, dates).all()
        matches = [n for n in CANDS if cand[n] == cand[n] and abs(stored - cand[n]) < 0.002]
        rows.append({"symbol": r.symbol, "d": r.d.date(), "price": r.price, "stored": stored,
                     **cand, "gap": gap, "match": matches[0] if matches else "NONE",
                     "all_matches": ",".join(matches)})
    mm = pd.DataFrame(rows)
    print(f"\n=== {h}d: {len(mm)} of {len(sub)} stored labels differ from the plain bhavcopy recompute")
    if mm.empty:
        continue
    print("first matching rule:", dict(collections.Counter(mm.match).most_common()))
    print(f"symbol missing a market session in the window: {mm.gap.mean():.1%} of mismatches")
    print("mismatches by scoring date (top 12):")
    tot = sub.groupby(sub.d.dt.date).size()
    cnt = mm.groupby("d").size()
    print((pd.DataFrame({"mismatch": cnt, "of": tot}).dropna()
           .assign(rate=lambda x: (x.mismatch / x["of"]).round(3))
           .sort_values("mismatch", ascending=False).head(12).to_string()))
    cols = ["symbol", "d", "price", "stored", "bhav", "union(labels.py)", "yahoo", "gap", "all_matches"]
    print("examples with NO matching rule:")
    print(mm[mm.match == "NONE"][cols].head(12).to_string(index=False))
    print("examples by rule:")
    print(mm[mm.match != "NONE"].groupby("match").head(2)[cols].to_string(index=False))
