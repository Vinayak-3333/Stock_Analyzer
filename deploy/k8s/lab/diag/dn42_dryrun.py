"""
DN-42 dry run: drop market-wide FII/DII from the institutional factor and
score missing delivery as unknown, applied to the LATEST run. Read-only.

    sudo k3s kubectl -n stockradar exec -i deploy/stockradar-backend -- python - \
        < deploy/k8s/lab/diag/dn42_dryrun.py > ~/dn42.txt 2>&1

FII/DII 3-day values are not stored per result; they are market-wide and the
run log prints them ("Institutional features for X: FII_3d=… DII_3d=…").
Defaults are run 49's (2026-11-29 20:27); override with FII3D / DII3D env.
"""
import json
import os
import sqlite3
from collections import Counter

import pandas as pd

FII = float(os.environ.get("FII3D", 11957))
DII = float(os.environ.get("DII3D", 9093))
W = {"fundamental": .30, "technical": .25, "institutional": .15,
     "sentiment": .10, "sector": .10, "risk": .10}
clamp = lambda v: max(0.0, min(100.0, v))
sig = lambda a: "BUY" if a >= 75 else "WATCH" if a >= 60 else "HOLD" if a >= 40 else "SELL"


def fii_dii_points(f, d):          # mirrors the removed block of hybrid.institutional_score
    p = 15 if f > 3000 else 8 if f > 1000 else 3 if f > 0 else -15 if f < -3000 else -8 if f < -1000 else -3 if f < 0 else 0
    p += 8 if (d > 2000 and f < 0) else 4 if d > 1000 else -5 if d < -1000 else 0
    return p


c = sqlite3.connect("file:/app/backend/data/stockradar.db?mode=ro", uri=True)
rid, rt, rj = c.execute("SELECT id, run_time, results_json FROM runs ORDER BY id DESC LIMIT 1").fetchone()
R = json.loads(rj)
fp = fii_dii_points(FII, DII)
print(f"run {rid} at {rt}: {len(R)} rows | assumed FII_3d={FII:,.0f} DII_3d={DII:,.0f} -> {fp:+d} institutional for every stock")

rows, mism, clamped = [], 0, 0
for r in R:
    f = {k: float((r.get("factor_scores") or {}).get(k, 50) or 50) for k in W}
    m = float(r.get("regime_multiplier") or 1.0)
    dq = bool(r.get("is_disqualified"))
    b = sum(f[k] * W[k] for k in W)
    if sig(round(clamp(min(b * m, 30) if dq else b * m), 1)) != r.get("signal"):
        mism += 1
    if f["institutional"] in (0.0, 100.0):
        clamped += 1
    d5 = r.get("delivery_pct_5d")
    d5 = r.get("delivery_pct") if d5 in (None, 0, 0.0) and r.get("delivery_pct") else d5
    missing_del = d5 is not None and float(d5) == 0.0
    inst = clamp(f["institutional"] - fp + (8 if missing_del else 0))
    f2 = dict(f, institutional=inst)
    b2 = sum(f2[k] * W[k] for k in W)
    a2 = round(clamp(min(b2 * m, 30) if dq else b2 * m), 1)
    rows.append({"symbol": r.get("symbol"), "mcap": r.get("market_cap_cr") or 0, "old": r.get("signal"),
                 "new": sig(a2), "new_score": round(clamp(min(b2, 30) if dq else b2), 1),
                 "missing_delivery": missing_del})

d = pd.DataFrame(rows)
print(f"sanity: old signal mismatches {mism}/{len(R)} (should be 0); institutional at a clamp bound: {clamped}")
print("missing delivery scored as 0% (gets +8 back):", int(d.missing_delivery.sum()), list(d[d.missing_delivery].symbol))
print("\nold -> new signal")
print(pd.crosstab(d.old, d.new, margins=True).to_string())
ch = d[d.old != d.new].sort_values("mcap", ascending=False)
print(f"\nchanged: {len(ch)}; largest 25 by market cap:")
print(ch.head(25).to_string(index=False))
