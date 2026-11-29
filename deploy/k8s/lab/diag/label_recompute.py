"""
Lab dry run of the DN-38 label rules (core/backtest/labels.py, LABEL_VERSION 2)
against a COPY of the lake, before the new image is deployed.

The real recompute needs no script: once the new image runs, the first
backfill_labels() (next deep run, or GET /api/factor-ic) sees the stored
label_version < 2 and recomputes every row. This shows what that will do.

From the VM, in ~/Stock_Analyzer after `git pull`:

    K="sudo k3s kubectl -n stockradar exec -i deploy/stockradar-backend --"
    $K sh -c 'cp /app/backend/data/lake.duckdb /tmp/lk.duckdb; \
              [ -f /app/backend/data/lake.duckdb.wal ] && cp /app/backend/data/lake.duckdb.wal /tmp/lk.duckdb.wal; true'
    $K sh -c 'cat > /tmp/labels_new.py' < core/backtest/labels.py
    $K python - < deploy/k8s/lab/diag/label_recompute.py > ~/label_recompute.txt 2>&1

Writes only to /tmp/lk.duckdb (the copy). Delete it afterwards:
    $K rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal /tmp/labels_new.py
"""
import datetime
import importlib.util
import json
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, "/app")
pd.set_option("display.width", 160)

spec = importlib.util.spec_from_file_location("labels_new", "/tmp/labels_new.py")
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)
print(f"labels_new LABEL_VERSION={L.LABEL_VERSION} CONFIRM_SESSIONS={L.CONFIRM_SESSIONS}")

c = duckdb.connect("/tmp/lk.duckdb")
assert c.execute("SELECT current_database()").fetchone()[0] == "lk", "not the copy"


def ic_table(rep):
    rows = []
    for h, v in rep["horizons"].items():
        sig = v["signals"]
        rows.append({
            "h": h, "n": v["n"], "composite_ic": v["ic"].get("composite"),
            **{f"{s}_avg": sig.get(s, {}).get("avg_return_pct") for s in ("BUY", "WATCH", "HOLD", "SELL")},
            **{f"{s}_hit": sig.get(s, {}).get("hit_rate_pct") for s in ("BUY", "SELL")},
        })
    return pd.DataFrame(rows).to_string(index=False)


before = L.compute_factor_ic(days=365, conn=c)
print(f"\n=== IC on STORED labels (new dedup: {before['rows_before_dedup']} -> {before['labelled_rows']} rows)")
print(ic_table(before))

# Corporate actions the detector accepts (lab check: KMEW, CONCORDBIO, ... expected;
# BANSALWIRE / BONLON / SHIVAMAUTO glitch pairs should be absent).
s_min = c.execute("SELECT min(CAST(scored_at AS DATE)) FROM score_history").fetchone()[0]
cal, bhav, yh = L._load_prices(c, s_min - datetime.timedelta(days=120))
print(f"\nsessions: {len(cal)} ({pd.Timestamp(cal[0]).date()} .. {pd.Timestamp(cal[-1]).date()}), "
      f"last final exit = {pd.Timestamp(cal[-1 - L.CONFIRM_SESSIONS]).date()}")
steps = L._adjustment_steps(bhav, yh)
print(f"accepted corporate-action steps: {sum(len(v[0]) for v in steps.values())} in {len(steps)} symbols")
for sym, (ex, k) in sorted(steps.items()):
    print(f"  {sym:12s} " + ", ".join(f"{pd.Timestamp(d).date()} x{np.exp(v):.4f}" for d, v in zip(ex, k)))

summary = L.recompute_all(c)
print(f"\n=== recompute over {summary['rows']} score rows")
for col, h in summary["horizons"].items():
    top = h.pop("largest_changes")
    print(f"\n{col}: " + json.dumps(h))
    print(pd.DataFrame(top).to_string(index=False))

after = L.compute_factor_ic(days=365, conn=c)
print(f"\n=== IC on RECOMPUTED labels ({after['rows_before_dedup']} -> {after['labelled_rows']} rows)")
print(ic_table(after))

# Idempotence: a second pass must add nothing and change nothing.
snap = c.execute("SELECT id, label_5d_return, label_10d_return, label_20d_return FROM score_history").df()
added = L.backfill_labels(conn=c)
snap2 = c.execute("SELECT id, label_5d_return, label_10d_return, label_20d_return FROM score_history").df()
m = snap.merge(snap2, on="id", suffixes=("", "_2"))
changed = sum(int(((m[col] - m[f"{col}_2"]).abs() > 1e-9).sum()
                  + (m[col].isna() != m[f"{col}_2"].isna()).sum())
              for col in ("label_5d_return", "label_10d_return", "label_20d_return"))
nan_cells = c.execute("SELECT count(*) FROM score_history WHERE isnan(label_5d_return) "
                      "OR isnan(label_10d_return) OR isnan(label_20d_return)").fetchone()[0]
print(f"\nsecond backfill: added={added} changed={changed} (both expect 0); NaN cells stored: {nan_cells} (expect 0)")

# BONLON: run 2 kept a lone x0.8927 step on 2026-11-16; the 11-29 audit saw a
# self-cancelling pair. Dump its Yahoo/NSE ratio to decide glitch vs real.
m = bhav[bhav.symbol == "BONLON"].merge(yh[yh.symbol == "BONLON"], on=["symbol", "date"],
                                       how="outer", suffixes=("_nse", "_y")).sort_values("date")
m["ratio"] = (m.close_y / m.close_nse).round(4)
print("\nBONLON Yahoo/NSE ratio by session:")
print(m[["date", "close_nse", "close_y", "ratio"]].to_string(index=False))
