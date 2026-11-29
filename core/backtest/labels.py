"""
Forward-Return Labels + Factor IC Report
=========================================
Closes the scoring feedback loop:

1. ``backfill_labels()`` — fills ``label_5d_return`` / ``label_10d_return`` /
   ``label_20d_return`` on ``score_history``: the return from the stored
   entry price to the close N *market sessions* later. Rules (DN-38):

   * **Sessions** are NSE's — the dates in ``raw_bhavcopy`` with a full
     market file — never a symbol's own price rows, so a gap in one symbol's
     data can't stretch its window.
   * **Counting** depends on when the score was taken (IST). Scored at or
     after the 15:30 close, the entry is that day's close and session 1 is
     the next one. Scored earlier (the 09:15 run, a pre-open run), the entry
     is the previous close or an intraday price, so that day *is* session 1.
     The old rule always started the next day, which stretched every
     morning label by about one session.
   * **Final only.** A horizon is labelled once its exit session's bhavcopy
     is in the lake *and* ``CONFIRM_SESSIONS`` more sessions have followed
     (so a split on the exit day can be confirmed). The old code labelled as
     soon as any price existed, often a provisional Yahoo close for a session
     NSE hadn't published yet, then froze it (9–11% of labels, 2026-11-29).
   * **Prices:** NSE's bhavcopy close (actual traded, like the entry), with
     Yahoo's ``raw_ohlcv`` only for sessions the bhavcopy has no row for.
   * **Splits/bonus issues:** entry and exit are both unadjusted, so a
     corporate action inside the window is corrected with the persistent
     step in Yahoo(adjusted) / NSE(unadjusted) close (see
     ``_adjustment_steps``). Blind where Yahoo has no rows.

   Labels are written once and never overwritten — except that bumping
   ``LABEL_VERSION`` makes the next backfill recompute every row, which is
   how a rule change reaches existing labels.

2. ``compute_factor_ic()`` — measures, per horizon, the Spearman rank
   information coefficient of each factor sub-score (and the composite
   score) against realised forward returns, plus per-signal hit rates.
   This is the evidence for whether the hand-set WEIGHTS deserve their
   values. Repeat scores of one symbol at one entry point (lab test runs,
   re-triggers) count once.
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd

log = logging.getLogger("stockradar.labels")

HORIZONS = (5, 10, 20)
FACTOR_KEYS = ("fundamental", "technical", "institutional", "sentiment", "sector", "risk")

# Bump to recompute every stored label on the next backfill (rule changes).
# 1 = original COALESCE-forever rules; 2 = DN-38.
LABEL_VERSION = 2

MIN_XS_GROUP = 20             # rows an entry point needs for a cross-sectional IC
CONFIRM_SESSIONS = 2          # sessions after the exit before a label is final
MIN_SESSION_ROWS = 500        # a bhavcopy date with fewer rows is not a session
# Smallest corporate action worth correcting: a 1:10 bonus moves the price
# ~9.1%. Day-to-day Yahoo-vs-NSE close noise is ~1%; ordinary dividends
# stay below this and are left alone.
STEP_THRESHOLD = math.log(1.08)

# India has no DST, so a fixed offset is exact and needs no tz database.
# score_history.scored_at is naive UTC (events/store.py writes utcnow()).
_IST_OFFSET = pd.Timedelta(hours=5, minutes=30)
_OPEN_MIN = 9 * 60 + 15
_CLOSE_MIN = 15 * 60 + 30

# Owned here: labels are the only reader/writer, and /api/factor-ic can run
# before the pipeline's init_schema() has.
_META_DDL = "CREATE TABLE IF NOT EXISTS lake_meta (key VARCHAR PRIMARY KEY, value VARCHAR)"

_LABEL_COLS = tuple(f"label_{h}d_return" for h in HORIZONS)


# ── Prices, sessions, corporate actions ─────────────────────────────────────

def _load_prices(conn, since):
    """Session calendar plus NSE and Yahoo closes on those sessions."""
    bhav = conn.execute(
        "SELECT symbol, date, close FROM raw_bhavcopy WHERE close > 0 AND date >= ?",
        [since],
    ).df()
    bhav["date"] = pd.to_datetime(bhav["date"]).astype("datetime64[ns]")
    rows = bhav.groupby("date").size()
    cal = np.sort(rows[rows >= MIN_SESSION_ROWS].index.to_numpy(dtype="datetime64[ns]"))
    bhav = bhav[bhav["date"].isin(cal)]

    yh = conn.execute(
        r"""SELECT regexp_replace(symbol, '\.NS$', '') AS symbol, date, close
            FROM raw_ohlcv WHERE close > 0 AND date >= ?""",
        [since],
    ).df()
    yh["date"] = pd.to_datetime(yh["date"]).astype("datetime64[ns]")
    yh = yh[yh["date"].isin(cal)].drop_duplicates(["symbol", "date"])
    return cal, bhav, yh


def _adjustment_steps(bhav: pd.DataFrame, yh: pd.DataFrame) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """
    Corporate actions per symbol as (ex-dates, log factors).

    Yahoo's closes are adjusted for every later split/bonus/dividend, NSE's
    are not, so log(yahoo / nse) is flat with ~1% noise and steps on an
    ex-date by the adjustment. Three filters:

    1. Candidate: the median of the 3 sessions after differs from the 3
       before by more than STEP_THRESHOLD (rejects one-day glitches).
    2. Two candidates that cancel (log factors sum to ~0) are a multi-day
       Yahoo glitch, not two corporate actions — both dropped. Lab
       2026-11-29: BANSALWIRE x0.2 then x5 ten sessions later, SHIVAMAUTO,
       SMLMAH, BONLON. A fixed look-around window can't catch these; they
       last 7–10+ sessions.
    3. What remains must persist: every observation from the step to the
       next candidate stays within STEP_THRESHOLD/2 of the new level. Real
       actions are flat to the paisa (Yahoo's .NS close = NSE's); BONLON's
       0.8927 block for 11-16..11-23, back to 1.0 on 11-25, is not.

    Blind spots: a glitch in the last few sessions that hasn't reversed
    yet; a one-day glitch right after a real action drops its correction.

    The factor exp(step) multiplies an unadjusted price after the ex-date
    back onto the pre-ex-date basis (KMEW 1:5 → 5.0).
    """
    m = bhav.merge(yh, on=["symbol", "date"], suffixes=("_nse", "_y"))
    if m.empty:
        return {}
    m = m.sort_values(["symbol", "date"])
    m["lr"] = np.log(m["close_y"] / m["close_nse"])
    jump = m.groupby("symbol")["lr"].diff().abs()
    candidates = m.loc[jump > STEP_THRESHOLD, "symbol"].unique()

    out: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for sym, g in m[m["symbol"].isin(candidates)].groupby("symbol"):
        lr = g["lr"].to_numpy()
        dates = g["date"].to_numpy()
        cand: list[list] = []           # [index, log step, post level]
        for i in np.flatnonzero(np.abs(np.diff(lr)) > STEP_THRESHOLD) + 1:
            after = lr[i:i + 3]
            if len(after) < 2:          # too recent to tell from a glitch
                continue
            pre, post = np.median(lr[max(0, i - 3):i]), np.median(after)
            step = post - pre
            if abs(step) <= STEP_THRESHOLD or np.sign(step) != np.sign(lr[i] - lr[i - 1]):
                continue
            cand.append([i, step, post])

        keep = [True] * len(cand)
        for a in range(len(cand)):
            for b in range(a + 1, len(cand)):
                if keep[a] and keep[b] and abs(cand[a][1] + cand[b][1]) < STEP_THRESHOLD / 2:
                    keep[a] = keep[b] = False
        cand = [c for c, k in zip(cand, keep) if k]

        # Every observation after the step, up to the next one, must hold
        # the new level — a median let BONLON's 6-day block (reverting on
        # its last Yahoo row) through.
        bounds = [c[0] for c in cand[1:]] + [len(lr)]
        accepted = [c for c, j in zip(cand, bounds)
                    if np.max(np.abs(lr[c[0]:j] - c[2])) < STEP_THRESHOLD / 2]
        if accepted:
            out[sym] = (np.array([dates[c[0]] for c in accepted], dtype="datetime64[ns]"),
                        np.array([c[1] for c in accepted]))
    return out


# ── Label computation ───────────────────────────────────────────────────────

def compute_labels(conn, scope: str = "pending") -> pd.DataFrame:
    """
    Compute labels without writing them. ``scope="pending"`` = rows missing
    any label; ``"all"`` = every row with an entry price (recompute).
    Returns columns ``id`` + ``label_{h}d_return``; NaN = not final yet.
    """
    where = "price IS NOT NULL AND price > 0"
    if scope == "pending":
        where += " AND (" + " OR ".join(f"{c} IS NULL" for c in _LABEL_COLS) + ")"
    s = conn.execute(f"SELECT id, symbol, scored_at, price FROM score_history WHERE {where}").df()
    out = pd.DataFrame({"id": s["id"]})
    for c in _LABEL_COLS:
        out[c] = np.nan
    if s.empty:
        return out

    ist = pd.to_datetime(s["scored_at"]) + _IST_OFFSET
    day = ist.dt.normalize().to_numpy(dtype="datetime64[ns]")
    minutes = (ist.dt.hour * 60 + ist.dt.minute).to_numpy()
    # 120 days back: entry bases need the sessions before the first score,
    # and the step detector needs both halves of a glitch pair.
    since = (day.min() - np.timedelta64(120, "D")).astype("datetime64[D]").item()

    cal, bhav, yh = _load_prices(conn, since)
    n_cal = len(cal)
    if n_cal == 0:
        return out

    # Session 1 = the scoring day itself when scored before the close (the
    # entry predates that day's close), else the next session.
    left = np.searchsorted(cal, day, side="left")
    right = np.searchsorted(cal, day, side="right")
    first = np.where(minutes >= _CLOSE_MIN, right, left)
    # Basis = the session whose price level the entry is on: the scoring day
    # once trading has opened, otherwise the previous session.
    on_session = right > left
    basis_idx = np.where(on_session & (minutes >= _OPEN_MIN), left, left - 1)
    basis = np.where(basis_idx >= 0, cal[np.clip(basis_idx, 0, n_cal - 1)],
                     np.datetime64("1970-01-01", "ns"))

    nse_close = bhav.set_index(["symbol", "date"])["close"]
    y_close = yh.set_index(["symbol", "date"])["close"]
    steps = _adjustment_steps(bhav, yh)
    symbols = s["symbol"].to_numpy()
    price = s["price"].to_numpy(dtype=float)
    last_final = n_cal - 1 - CONFIRM_SESSIONS

    for h, col in zip(HORIZONS, _LABEL_COLS):
        xi = first + h - 1
        final = xi <= last_final
        exit_date = cal[np.clip(xi, 0, n_cal - 1)]
        key = pd.MultiIndex.from_arrays([symbols, exit_date])
        nse = nse_close.reindex(key).to_numpy(dtype=float)
        yah = y_close.reindex(key).to_numpy(dtype=float)

        factor = np.ones(len(s))
        for sym, (ex, logk) in steps.items():
            mask = symbols == sym
            if not mask.any():
                continue
            inside = (ex[None, :] > basis[mask][:, None]) & (ex[None, :] <= exit_date[mask][:, None])
            factor[mask] = np.exp((inside * logk[None, :]).sum(axis=1))

        # Yahoo is already adjusted, so no factor on its closes.
        close = np.where(np.isnan(nse), yah, nse * factor)
        ret = np.round((close / price - 1) * 100, 3)
        out[col] = np.where(final, ret, np.nan)
    return out


def _write_labels(conn, labels: pd.DataFrame, overwrite: bool) -> None:
    """UPDATE score_history from *labels*. NaN is written as NULL, never NaN."""
    if labels.empty:
        return
    sets = ", ".join(
        f"{c} = " + (f"CASE WHEN isnan(n.{c}) THEN NULL ELSE n.{c} END" if overwrite
                     else f"COALESCE(score_history.{c}, CASE WHEN isnan(n.{c}) THEN NULL ELSE n.{c} END)")
        for c in _LABEL_COLS
    )
    conn.register("_new_labels", labels)
    try:
        conn.execute(f"UPDATE score_history SET {sets} FROM _new_labels n WHERE score_history.id = n.id")
    finally:
        conn.unregister("_new_labels")
    conn.commit()


def _label_cells(conn) -> int:
    return conn.execute(
        "SELECT " + " + ".join(f"count({c})" for c in _LABEL_COLS) + " FROM score_history"
    ).fetchone()[0]


def _stored_version(conn) -> int:
    conn.execute(_META_DDL)
    row = conn.execute("SELECT value FROM lake_meta WHERE key = 'label_version'").fetchone()
    return int(row[0]) if row else 1


def recompute_all(conn) -> dict[str, Any]:
    """
    Recompute every label under the current rules, overwrite the stored ones
    and record LABEL_VERSION. Returns a per-horizon before/after summary.
    Run by backfill_labels() when the stored version is older; the lab's
    diag/label_recompute.py runs it on a copy of the lake as a dry run.
    """
    old = conn.execute("SELECT id, symbol, scored_at, price, " + ", ".join(_LABEL_COLS)
                       + " FROM score_history").df()
    new = compute_labels(conn, scope="all")
    merged = old.merge(new, on="id", how="left", suffixes=("_old", ""))

    summary: dict[str, Any] = {"rows": int(len(old)), "horizons": {}}
    for col in _LABEL_COLS:
        o, n = merged[f"{col}_old"], merged[col]
        both = o.notna() & n.notna()
        d = (n - o).abs()
        top = merged[both].assign(diff=d[both]).nlargest(10, "diff")
        summary["horizons"][col] = {
            "stored": int(o.notna().sum()),
            "recomputed": int(n.notna().sum()),
            "changed_gt_0_01": int((both & (d > 0.01)).sum()),
            "changed_gt_1pp": int((both & (d > 1)).sum()),
            "changed_gt_10pp": int((both & (d > 10)).sum()),
            "now_null": int((o.notna() & n.isna()).sum()),
            "newly_filled": int((o.isna() & n.notna()).sum()),
            "largest_changes": top[["symbol", "scored_at", "price", f"{col}_old", col]]
                               .astype({"scored_at": str}).round(3).to_dict("records"),
        }

    _write_labels(conn, new, overwrite=True)
    conn.execute(_META_DDL)
    conn.execute("INSERT OR REPLACE INTO lake_meta VALUES ('label_version', ?)", [str(LABEL_VERSION)])
    conn.commit()
    return summary


def backfill_labels(conn=None) -> int:
    """
    Fill forward-return labels on score_history. Returns the number of label
    values that appeared (after a version bump: the recomputed total).
    """
    if conn is None:
        from core.lake.manager import get_lake
        conn = get_lake()

    if _stored_version(conn) < LABEL_VERSION:
        summary = recompute_all(conn)
        log.warning(
            "Labels recomputed under version %d: %s", LABEL_VERSION,
            {c: {k: v for k, v in h.items() if k != "largest_changes"}
             for c, h in summary["horizons"].items()},
        )
        return sum(h["recomputed"] for h in summary["horizons"].values())

    before = _label_cells(conn)
    labels = compute_labels(conn, scope="pending")
    _write_labels(conn, labels, overwrite=False)
    added = _label_cells(conn) - before
    log.info("Label backfill: %d new label values over %d pending rows", added, len(labels))
    return int(added)


# ── Factor IC report ────────────────────────────────────────────────────────

def _spearman(a: pd.Series, b: pd.Series) -> float | None:
    """Spearman rank correlation without a scipy dependency."""
    mask = a.notna() & b.notna()
    if mask.sum() < 3 or a[mask].nunique() < 2 or b[mask].nunique() < 2:
        return None
    return float(a[mask].rank().corr(b[mask].rank()))


def compute_factor_ic(days: int = 90, min_sample: int = 30, conn=None) -> dict[str, Any]:
    """
    Factor information-coefficient report over the last *days* of labelled
    score history.

    For each horizon (5/10/20 trading days):
      * ``ic_cross_sectional`` — **the selection measure; read this first.**
                          Per entry point, the Spearman IC of each factor
                          (and the composite) against the returns of stocks
                          scored at that same moment; reported as the mean
                          over entry points and the % of them above zero.
      * ``ic``          — pooled Spearman IC over every row at once. Kept for
                          continuity, but it mixes selection with **market
                          timing**: the regime multiplier and market-wide
                          inputs (FII/DII, sector momentum) move every score
                          on a day together, so a high-score day followed by
                          a falling market drags it negative even when each
                          day's ranking was right (2026-11-29: pooled 5d
                          −0.090 vs cross-sectional +0.021).
      * ``timing_corr`` — correlation, across entry points, of the average
                          score with the universe's forward return. Strongly
                          negative = the pooled ``ic`` is a timing artefact.
      * ``signals``     — per-signal sample size, mean forward return, hit
                          rate, excess vs the whole-window universe, and the
                          excess / hit rate vs stocks scored the **same** entry
                          point (``excess_vs_same_day_pct``), which strips out
                          when the signal was issued.

    One row per symbol per entry point (IST date + before/after the close):
    the latest wins. Overlapping windows (consecutive days' 20d labels share
    most of their sessions) remain, so the effective sample is smaller than n.
    """
    if conn is None:
        from core.lake.manager import get_lake
        conn = get_lake()

    df = conn.execute(
        """
        SELECT symbol, scored_at, score, signal, factor_scores_json,
               label_5d_return, label_10d_return, label_20d_return
        FROM score_history
        WHERE scored_at >= CAST(now() AS TIMESTAMP) - ? * INTERVAL 1 DAY
          AND label_5d_return IS NOT NULL
        """,
        [int(days)],
    ).df()

    rows_before_dedup = int(len(df))
    if not df.empty:
        ist = pd.to_datetime(df["scored_at"]) + _IST_OFFSET
        df["_day"] = ist.dt.normalize()
        df["_post_close"] = (ist.dt.hour * 60 + ist.dt.minute) >= _CLOSE_MIN
        df = (df.sort_values("scored_at")
                .drop_duplicates(["symbol", "_day", "_post_close"], keep="last"))

    report: dict[str, Any] = {
        "generated_at": datetime.now().isoformat(),
        "window_days": int(days),
        "labelled_rows": int(len(df)),
        "rows_before_dedup": rows_before_dedup,
        "label_version": LABEL_VERSION,
        "min_sample": int(min_sample),
        "how_to_read": (
            "ic_cross_sectional = stock selection (did higher scores beat "
            "lower ones scored at the same time). ic = pooled, mixes in "
            "market timing; trust it only when timing_corr is near 0. "
            "Windows overlap, so the independent sample is far smaller than n."
        ),
        "horizons": {},
    }
    if df.empty:
        report["note"] = (
            "No labelled rows yet — a label needs its exit session's bhavcopy "
            f"plus {CONFIRM_SESSIONS} more sessions. Keep the scheduler running."
        )
        return report

    # Expand factor_scores_json → one numeric column per factor
    parsed = df["factor_scores_json"].map(lambda s: json.loads(s) if s else {})
    for key in FACTOR_KEYS:
        df[key] = pd.to_numeric(parsed.map(lambda d, k=key: d.get(k)), errors="coerce")
    df["score"] = pd.to_numeric(df["score"], errors="coerce")

    for h in HORIZONS:
        col = f"label_{h}d_return"
        sub = df[pd.to_numeric(df[col], errors="coerce").notna()].copy()
        if sub.empty:
            continue
        sub[col] = pd.to_numeric(sub[col], errors="coerce")

        ics: dict[str, Any] = {}
        for key in (*FACTOR_KEYS, "score"):
            ic = _spearman(sub[key], sub[col])
            if ic is not None:
                ics["composite" if key == "score" else key] = round(ic, 4)

        # Cross-sectional view: one group per entry point.
        ep_keys = ["_day", "_post_close"]
        sub["_excess"] = sub[col] - sub.groupby(ep_keys)[col].transform("mean")
        groups = [g for _, g in sub.groupby(ep_keys) if len(g) >= MIN_XS_GROUP]
        ics_xs: dict[str, Any] = {}
        for key in (*FACTOR_KEYS, "score"):
            vals = [v for v in (_spearman(g[key], g[col]) for g in groups) if v is not None]
            if vals:
                ics_xs["composite" if key == "score" else key] = {
                    "mean": round(float(np.mean(vals)), 4),
                    "pct_positive": round(float(np.mean([v > 0 for v in vals]) * 100), 1),
                    "entry_points": len(vals),
                }

        by_ep = sub.groupby(ep_keys).agg(avg_score=("score", "mean"), univ=(col, "mean"))
        timing = by_ep["avg_score"].corr(by_ep["univ"]) if len(by_ep) >= 3 else None
        timing = None if timing is None or pd.isna(timing) else round(float(timing), 3)

        universe_mean = float(sub[col].mean())
        signals: dict[str, Any] = {}
        for sig, grp in sub.groupby("signal"):
            rets = grp[col]
            signals[str(sig)] = {
                "n": int(len(grp)),
                "entry_points": int(grp.groupby(ep_keys).ngroups),
                "avg_return_pct": round(float(rets.mean()), 3),
                "hit_rate_pct": round(float((rets > 0).mean() * 100), 1),
                "excess_vs_universe_pct": round(float(rets.mean()) - universe_mean, 3),
                "excess_vs_same_day_pct": round(float(grp["_excess"].mean()), 3),
                "hit_rate_vs_same_day_pct": round(float((grp["_excess"] > 0).mean() * 100), 1),
            }

        report["horizons"][f"{h}d"] = {
            "n": int(len(sub)),
            "entry_points": int(len(by_ep)),
            "reliable": bool(len(sub) >= min_sample),
            "universe_avg_return_pct": round(universe_mean, 3),
            "ic_cross_sectional": ics_xs,
            "ic": ics,
            "timing_corr": timing,
            "signals": signals,
        }

    return report
