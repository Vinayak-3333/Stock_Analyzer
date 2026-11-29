"""
Lab check of the new /api/factor-ic report (cross-sectional IC, timing_corr,
same-day excess) against a COPY of the lake, before the image is deployed.
Read-only: compute_factor_ic only SELECTs.

From the VM, in ~/Stock_Analyzer after `git pull`:

    K="sudo k3s kubectl -n stockradar exec -i deploy/stockradar-backend --"
    $K sh -c 'rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal; \
              cp /app/backend/data/lake.duckdb /tmp/lk.duckdb; \
              [ -f /app/backend/data/lake.duckdb.wal ] && cp /app/backend/data/lake.duckdb.wal /tmp/lk.duckdb.wal; true'
    $K sh -c 'cat > /tmp/labels_new.py' < core/backtest/labels.py
    $K python - < deploy/k8s/lab/diag/factor_ic_api_check.py > ~/factor_ic_api.txt 2>&1
    $K rm -f /tmp/lk.duckdb /tmp/lk.duckdb.wal /tmp/labels_new.py

Expected (diag/factor_ic.py, 2026-11-29): 5d composite xs mean +0.021 (83%
positive, 23 entry points), pooled -0.090, timing_corr -0.585, BUY
excess_vs_same_day -0.22 (hit 46.3); 10d xs +0.066, timing -0.728, BUY -0.16.
"""
import importlib.util
import json
import sys

import duckdb

sys.path.insert(0, "/app")
spec = importlib.util.spec_from_file_location("labels_new", "/tmp/labels_new.py")
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

c = duckdb.connect("/tmp/lk.duckdb", read_only=True)
rep = L.compute_factor_ic(days=90, conn=c)
print(json.dumps(rep, indent=1, default=str))
