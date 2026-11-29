# Daily Notes

Running record of what changed, day by day, and **why** — so a new session (or a
future you) can pick up without re-deriving context.

**Conventions**
- Newest entry first. One `##` heading per working day, ISO date.
- Each entry: **Shipped** (what changed), **Decisions** (choices worth
  remembering, with reasoning), **Found** (surprises/bugs), **Open** (carried
  forward).
- Decisions get a stable ID `DN-nn` and are indexed below. These are *project*
  decisions; the OIDC design doc keeps its own `D-1..D-4` for IdP/session/
  topology choices — different series, don't mix them.
- Record the reasoning, not just the outcome. A decision without its "why"
  gets silently reversed six weeks later.
- This file is the narrative. Durable architectural facts belong in
  `CLAUDE.md`; the security plan lives in `docs/security/`.

## Decision index

| ID | Date | Decision |
|----|------|----------|
| [DN-01](#dn-01) | 2026-10-24 | Regime payload reads the keys `regime.py` actually emits; trend normalised at the payload boundary |
| [DN-02](#dn-02) | 2026-10-24 | Market Pulse shows a 1-day NIFTY change; label corrected rather than the value changed |
| [DN-03](#dn-03) | 2026-10-24 | CSRF validated header-vs-**session**, not cookie-vs-header |
| [DN-04](#dn-04) | 2026-10-24 | No code branch for deployment topology — dev is cross-origin but same-site |
| [DN-05](#dn-05) | 2026-10-24 | Middleware order is load-bearing: CORS outermost, RateLimit inside Session |
| [DN-06](#dn-06) | 2026-10-24 | `require_user` must precede `require_csrf` in `dependencies=[]` |
| [DN-07](#dn-07) | 2026-10-24 | Hand-rolled rate limiter instead of slowapi |
| [DN-08](#dn-08) | 2026-10-24 | Delete all unreachable code, including built-but-unwired features |
| [DN-09](#dn-09) | 2026-10-24 | Keep `httpx` and the ML stack in requirements despite appearing unused |
| [DN-10](#dn-10) | 2026-10-24 | Cherry-pick the regime fix to `master` instead of waiting for the Phase 6 merge |
| [DN-11](#dn-11) | 2026-10-24 | `.env` is the single config source; no backfill from any example file |
| [DN-12](#dn-12) | 2026-10-24 | Defer Phase 6 — `master` stays unauthenticated **by choice** |
| [DN-13](#dn-13) | 2026-10-25 | Secrets: revoke the leaked credential, don't rotate the live one; decline the history rewrite |
| [DN-14](#dn-14) | 2026-10-25 | Keep a daily notes file in the repo, with a decision index |
| [DN-15](#dn-15) | 2026-10-25 | Deploy to Oracle Always Free, not AWS — AWS micro RAM and 12-month expiry don't fit |
| [DN-16](#dn-16) | 2026-10-25 | One HTTPS origin behind Caddy; drop the split-Vercel idea |
| [DN-17](#dn-17) | 2026-10-25 | Build images on the instance instead of pulling from ghcr |
| [DN-18](#dn-18) | 2026-10-25 | DuckDNS for the hostname; reserve the Oracle public IP |
| [DN-19](#dn-19) | 2026-10-25 | Oracle signup blocked → Tailscale Funnel now, cloud VM later |
| [DN-20](#dn-20) | 2026-10-25 | Trust `X-Forwarded-For` behind Funnel — verified unspoofable, not assumed |
| [DN-21](#dn-21) | 2026-10-25 | GCP `e2-micro` + Funnel (not Caddy) as the always-on host |
| [DN-22](#dn-22) | 2026-10-25 | Pull CI images rather than build on 1 GB; `TIER2_WORKERS=4` + 2 GB swap |
| [DN-23](#dn-23) | 2026-10-25 | Phase 6 — merged `alt-approach` to `master`; `master` is no longer unauthenticated |
| [DN-24](#dn-24) | 2026-10-26 | Download each symbol's Yahoo history once; quotes come from the 1y frame |
| [DN-25](#dn-25) | 2026-10-26 | Store FII/DII every run, keyed by NSE's trading date, not `date.today()` |
| [DN-26](#dn-26) | 2026-10-27 | Kubernetes on a separate k3s lab VM; the live VM is not touched until cutover |
| [DN-27](#dn-27) | 2026-10-27 | Lab backend strips the scheduler at startup and has no Gmail secret, rather than a code flag or a custom image |
| [DN-28](#dn-28) | 2026-10-28 | Keep the live VM on `e2-micro` — ~27 min per run is acceptable for two runs a day |
| [DN-29](#dn-29) | 2026-10-29 | Date the live bar by NSE's timestamp, never the wall clock; keep it out of `raw_ohlcv` |
| [DN-30](#dn-30) | 2026-10-29 | Intraday refresh re-scores only price-driven factors; the rest stay from the deep run |
| [DN-31](#dn-31) | 2026-10-29 | Refresh writes a one-row `live_snapshot`, never `runs`; route 404s while the token is unset |
| [DN-32](#dn-32) | 2026-10-30 | Names and industries from NSE `getSymbolData`, Tier 2 only, cached 30 days in the lake |
| [DN-33](#dn-33) | 2026-10-30 | Sector keyword rules match whole words over the full NSE classification |
| [DN-34](#dn-34) | 2026-10-30 | `raw_ohlcv` stays Yahoo; labels take NSE's bhavcopy first, gap-filled each run |
| [DN-35](#dn-35) | 2026-10-30 | Date bhavcopy rows by the file's `DATE1`, never the URL |
| [DN-36](#dn-36) | 2026-11-06 | Sector factor: per-stock sector-index momentum vs NIFTY; crude/rupee rules keyed on the regime's trend strings |
| [DN-37](#dn-37) | 2026-11-28 | Derive a sector index from NSE's sector/industry when NSE gives none; NSE's own index always wins |
| [DN-38](#dn-38) | 2026-11-29 | Labels: final-only (exit bhavcopy + 2 sessions), NSE session calendar, IST-aware counting, split correction; versioned full recompute; IC dedups instead of excluding lab runs |
| [DN-39](#dn-39) | 2026-11-29 | Regime multiplier moves the signal thresholds, not the score; signals unchanged, score regime-neutral |
| [DN-40](#dn-40) | 2026-11-29 | The k3s VM becomes the live host (email on, tailnet-only); old e2-micro stays as an unemailed fallback; pins from `master` only |
| [DN-41](#dn-41) | 2026-11-29 | News never disqualifies (sentiment only, adverse whole-word phrases); Stochastic fixed; liquidity to move to rupee traded value after calibration |
| [DN-42](#dn-42) | 2026-11-29 | Market-wide FII/DII out of the stock score; missing delivery = unknown (pending dry run) |
| [DN-43](#dn-43) | 2026-11-29 | Rank-based signals within each run; technical drops MACD/ROC/HH-HL, RS scale fixed (pending dry run) |

---

## 2026-11-29 (late evening) — first live email reviewed: false SELLs, dead Stochastic

### Found (verified)
- Run 48 (first live email): **79 SELLs, all at the disqualified cap 30**.
  Dry run `diag/dn41_dryrun.py` rebuilt the old risk factor from stored
  inputs and reproduced **400/400 risk factors and 400/400 signals**, so
  its causes are exact: pledge/market cap 45, **news keyword 26**,
  today's-volume ILLIQUID 13 (a Sunday run; the 09:15 count is higher —
  inference, matches the IC diag's morning SELL spike: 10-29 am 487 vs pm
  136). EICHERMOT, PNB, MCX were forced to SELL by one headline keyword.
- `_detect_event` counted substrings: "sebi", "regulatory", "compliance"
  (and "regulatory approval" — good news for pharma), "default"; one hit
  disqualified the stock **and** cost −12 sentiment (double count).
- **Stochastic never computed:** `StochasticOscillator(..., smooth_d=3)`;
  the library's argument is `smooth_window` (signature printed on the VM).
  Every call raised, the except returned 50 for all 400 stocks.
- **Liquidity input was today's volume so far** (`quote.totalTradedVolume`)
  under a 50k-**share** rule.

### Decisions

#### <a id="dn-41"></a>DN-41 — News never disqualifies; liquidity by rupee value (pending calibration)
User's calls, 2026-11-29 (evening):
- **News never disqualifies or touches the risk factor**; it counts once,
  in sentiment. Event words cut to adverse phrases, matched as whole words.
  Professional standard: hard disqualification rests on checkable data.
  In run 48 the remaining −12 changed no signal (low = high bound).
- **Stochastic fixed** to spec. Effect: 81 stocks %K < 20 (+8 technical),
  75 > 80 (−8) → ±2 composite; moved KOTAKBANK, HCLTECH, SOLARINDS, GLAND
  BUY → WATCH. Judgment: the rule is mean-reversion inside a technical
  score that also rewards momentum, and technical IC is weak; whether it
  helps is untested — check the technical IC after a few weeks.
- **Liquidity: measure average daily traded VALUE (₹), cut-off chosen from
  data.** The 20-session average under the 50k-share rule flagged **85/400**
  (HATSUN ₹23,800 Cr, ISGEC, ETHOSLTD) — shares penalise high-priced
  stocks. No official NSE/SEBI cut-off is known to me. Until calibrated,
  the pipeline keeps today's volume (known morning over-flagging);
  `t_avg_volume_20` is exported for the change. Calibration script:
  `diag/dn41_liquidity.py`.
- **Shipped now** without the liquidity change: news, Stochastic, email
  (SELL list capped at 12, footer "IST IST").

### Liquidity calibration (`diag/dn41_liquidity.py`, run 48)
- Avg daily traded value (20 sessions, Yahoo daily volume × close): median
  ₹17.6 Cr; 25% < ₹2.8 Cr; 10% < ₹0.36 Cr; 5% < ₹0.07 Cr.
- Under ₹0.25 / 0.5 / 1 / 2 / 5 Cr: 35 / 46 / 63 / 83 / 128 stocks; no
  company > ₹10,000 Cr until ₹5 Cr (HATSUN, ₹2.66 Cr).
- The 50k-share rule flagged PTCIL (₹42.5 Cr/day at ₹25,465/share),
  SHRIPISTON ₹18.6 Cr, DYNAMATECH ₹17.7 Cr, ETHOSLTD ₹13.1 Cr — shares
  are blind to price.
- **User chose ₹1 Cr/day** (fits orders up to ~₹1–2 lakh at ~1–2% of daily
  value — rule-of-thumb judgment, no official NSE/SEBI cut-off known).
  Bands: < ₹1 Cr −30 + disqualified; ₹1–5 Cr −15; ₹5–50 Cr 0; > ₹50 Cr
  +10. Unknown → neutral. Same cut-off now drives the risk engine's
  ILLIQUID flag / `is_tradeable` (was today's shares vs 100k).
- Unverified: Yahoo volumes vs NSE's own.

### Final dry run (₹1 Cr rule, run 48) — released
- Deployed 2026-11-29 ~20:20 IST (`b0e3217` → images `d81d377`). Correction:
  in chat I twice said it was Monday and live had run on old code — it
  was Sunday evening (VM clock 20:25 IST); no scheduled run happened
  between the cutover and this deploy.
- Sanity 0/400 again. ILLIQUID 63 (was 13 on today's volume, 85 on
  shares). WATCH→SELL 13 (was 35); no large cap disqualified.
- SELL 79 → 69, BUY 40 → 51–53; **79/400 signals change**.
- Low ≠ high bound for 2 stocks (EICHERMOT WATCH 67.3 vs BUY): decided by
  whether its headlines still hit the tightened words — unknown until live.
- **Signal series break on the deploy date of this change**: BUY/SELL hit
  rates across it mix two rule sets; within-day IC is unaffected.
- Judgment: more BUYs from a model with no demonstrated edge — the email
  caveat stays as is.

### Open
- Risk engine flags pledge > 30% while risk_score disqualifies > 50% —
  inconsistent thresholds, not addressed.
- **First run on DN-41 code** (manual, 2026-11-29 20:27–20:32 IST): healthy,
  400 in 100 s, email sent; 62 BUY / 83 SELL / 226 WATCH. Stochastic live
  (19 / 8 / 17 on the detailed three), SELL list capped, footer fixed.
  Verify query (signals, news-reason rows, traded value present) not yet run.
- **BUY now tilts to falling stocks** (RRKABEL, BAJAJCON "↓ Downtrend",
  APLAPOLLO −28.9%/5d rose to #3, LLOYDSME RSI 23): an oversold stock
  collects RSI-oversold +12, lower-BB +12 and Stoch<20 +8 in
  `technical_score` — three correlated readings of one fact. Fixing
  Stochastic added the third. Proposed test: a read-only backtest of each
  oversold rule over the lake's ~1y of daily prices (cross-sectional
  forward returns 5/10/20d), before touching weights.
- **Market-wide FII/DII inside the institutional factor** (fact, log +
  code): every stock had FII_3d=11,957 / DII_3d=9,093 → +15 +4 for all →
  +2.85 composite (+3.1 under bull) — the BUY line moves to a 65.4 blend
  on such days. Same timing mechanism as the regime multiplier; matches
  institutional xs IC ≈ 0 vs pooled −0.21/−0.31.
- **Missing delivery scored as 0% → −8** (fact): HFCL, STLTECH (the known
  bhavcopy gaps), MINDSPACE (REIT), SIGMAADV logged `del=0.0%`;
  `institutional_score` gives −8 below 25%. Missing should be unknown → 0.

#### <a id="dn-42"></a>DN-42 — FII/DII out of the stock score; missing delivery = unknown
User's calls, 2026-11-29 night. **Code on `alt-approach` only — not
deployed until `diag/dn42_dryrun.py` is reviewed.**
- `hybrid.institutional_score` and `features.institutional` no longer score
  FII/DII 3-day flows (identical for every stock → shifts the list, can't
  rank it). Stays in the market payload/email as context.
- Delivery with no data stays `None` (neutral 40 in scoring, "—" on the
  dashboard) instead of `0.0` (−8 "speculative").
- Expected (judgment): on FII-buying days every stock loses ~2.85
  composite → fewer BUYs; on FII-selling days the reverse.
- Also queued: `diag/oversold_backtest.py` — the three mean-reversion rules
  vs next 5/10/20-session excess returns over the lake's full raw_ohlcv
  history, liquid universe (≥ ₹1 Cr/day). Runs inside the backend pod
  (2.5 GiB limit shared): not during a deep run.

### DN-42 dry run + oversold backtest (2026-11-29 night)
- DN-42 dry run on run 49: sanity 0/400; 4 missing-delivery stocks get
  +8 back (no signal change); **BUY 62 → 23** — 39 BUYs sat within ~3 pts
  of the line and were carried by the market-wide +2.85. **User: hold
  DN-42** (stays on `alt-approach`).
- `oversold_backtest.py`: raw_ohlcv 2025-10-27..2026-11-27, 250 days, 1,512
  liquid symbols, 299k stock-days. Daily xs IC: RSI +0.002..0.005, BB
  +0.008..0.012, Stoch +0.002..0.007, combined +0.006..0.009; monthly t
  −0.5..+0.85 — **no reliable edge**. Triple-oversold: +0.47/+0.88/+0.83 pp
  mean excess but 48–51% hit (skewed), positive in only 7 of 13 months.
- **New defects (fact, code):** `rs_vs_nifty` is a ratio ≈ 1.0 scored on
  a 100-scale (`< 80 → −8`), so **every stock always gets −8 technical**
  (−2 composite), silently (no reason text); MACD thresholds are absolute
  rupees (±0.5); `roc_5d` compares to 4 sessions back.
- User: backtest **all** technical rules before changing the factor —
  `diag/technical_backtest.py` (rules as the code actually scores them,
  plus an intended 100-scale RS vs the universe median, labelled).

### Technical backtest result (`technical_backtest.py`, 250 days, 1,512 liquid symbols)
Daily xs IC of each rule's points, 5 / 10 / 20 sessions (fact):
- **Whole technical score as coded: +0.005 / +0.008 / +0.007, t < 0.4 — no
  edge at 25% weight.** Without the 3 oversold rules it gets slightly
  *worse* (≈ 0) — correction: the oversold rules are not what hurts.
- Wrong-signed: **MACD −0.015 / −0.014 / −0.022** (34–39% days positive, t
  −2.0 / −0.9 / −3.0), ROC −0.017 / −0.015 / −0.012, HH/HL −0.011..−0.015.
- Right-signed: **volume +0.005 / +0.014 / +0.017** (t 2.7 / 2.4 at 10/20,
  both halves), **ATR penalty +0.036 / +0.031 / +0.021** (t 1.9 / 1.5),
  oversold +0.002..+0.012 (t < 1).
- ADX / SMA cross / intended RS: only 50–144 days (SMA200 needs history
  the lake lacks) — not judgeable. Breakout fires 1% — irrelevant.
- Judgment: momentum rules point the wrong way at 5–20 sessions
  (short-term reversal, small/mid-cap universe — interpretation, one year);
  39 tests → ~2 |t| > 2 expected by chance; MACD and volume hold in both
  halves → moderate confidence.
- **Structural finding:** with absolute BUY/SELL cut-offs, BUY count is
  driven by level constants (regime ×1.10, FII/DII +2.85 [DN-42 held], RS
  bug −2.0, sector neutral 58 → +0.8). Each fix swings BUY by dozens while
  the within-day ranking — the only measured skill — is untouched.
  Cross-sectional (rank-based) signals would be immune to all of them.

#### <a id="dn-43"></a>DN-43 — Rank-based signals; technical factor pruned
User's calls, 2026-11-29 night. **On `alt-approach` only, not deployed.**
- **Signals by rank within the run** (`hybrid.assign_rank_signals`):
  disqualified → SELL (not ranked); of the rest, top `SIGNAL_BUY_PCT`
  BUY, next `SIGNAL_WATCH_PCT` WATCH, bottom `SIGNAL_SELL_PCT` SELL, rest
  HOLD; `score_rank_pct` per result. Placeholders 10 / 25 / 15% until the
  user picks from the dry run. **Supersedes DN-39's regime thresholds:** a
  constant multiplier cannot change ranks, so the regime only matters if
  `SIGNAL_BUY_PCT_<BULL|NEUTRAL|BEAR>` differ — user's call.
- Ranking runs after Tier 2, before the risk engine (which reads BUY), in
  the deep run and the live refresh. **`score_history` is now written
  after ranking** (it was written per symbol during Tier 2, i.e. the
  pre-rank signal).
- Technical: MACD, 5-day ROC and weekly HH/HL no longer score
  (wrong-signed in the backtest). `rs_vs_nifty` ×100 in `_technical_inputs`
  (was a ratio on a 100-scale → −8 for every stock).
- **Includes the held DN-42 code** (same branch). Under rank signals its
  +2.85 level shift no longer changes any signal; only the missing-
  delivery +8 can. Deploying DN-43 deploys DN-42 — user to confirm.
- Signal series breaks again (after DN-39, DN-41).
- Dry run: `diag/dn43_dryrun.py`. First run matched 0 histories (query bug,
  fixed `d23c756`) — it tested only ranking + DN-42. Second run (run 49):
  - Rebuild matches production loosely: old rules on rebuilt inputs within
    ±1 of stored technical for 22%, ±5 for 53%, median −3.5 (live bar, frame
    length, NIFTY source) — technical numbers are approximate.
  - Technical mean 59.6 → 65.5; rank corr old/new 0.61; new BUYs gained
    +15..+30 technical (SOTL 70→100, APLAPOLLO 78→92). Removing ROC/MACD
    removed the penalties on falling stocks, so the **oversold tilt grows**
    and technical drives more of the BUY list; some stocks hit the 100 cap.
  - Rank counts: BUY 5/10/15% → 16/32/48. Past labels (thin, old scoring):
    top 10% by score +1.22 pp vs same day at 10d (58% hit), +0.18 pp at 5d;
    best of 5/10/15/25%. Top-10% by rank beat old threshold BUYs at 5d
    (+0.18 vs −0.22 pp).
  - **Not deployed: the exact DN-43 technical combination was never
    backtested** (only "minus oversold" variants were). Added `TOTAL_DN43`
    (kept rules + RS vs NIFTY ×100 as coded, clamped) to
    `technical_backtest.py`. Caveat: its RS frame expands from the lake's
    first bar (2025-10-27) instead of production's rolling 1y.
- **Backtest of the exact combination** (`techbt2`, 250 days): current
  technical +0.006 / +0.008 / +0.007 → **TOTAL_DN43 +0.025 / +0.028 /
  +0.034** (62–71% days positive, monthly t 2.45 / 1.40 / 2.48, both halves
  positive); without oversold +0.027 / +0.034 / +0.040 (t 1.89 / 1.82 /
  1.35); RS vs NIFTY alone (fixed) +0.023 / +0.026 / +0.034. Level mean
  52.4, 0.3% at 100. Judgment: most of the gain is the RS bug fix (chosen
  on logic); dropping MACD/ROC/HH-HL was selected on this data → expect
  shrinkage. Pattern: ~1y momentum works, 5-day momentum reverses.
  Survivorship may flatter momentum.
- **User's calls:** BUY 10% / WATCH 25% / SELL 15% (code defaults); same
  BUY share in all regimes (no `SIGNAL_BUY_PCT_<REGIME>` set); **remove
  the oversold rules** (RSI / BB / Stochastic no longer score — the
  tested `TOTAL_DN43_no_oversold`); **deploy: hold** (DN-43 + DN-42 stay
  on `alt-approach`).
- **Email shows more per section** (user): BUY 25 / SELL 25 / WATCH 15
  (were 12 / 12 / 5), env `EMAIL_MAX_BUY|SELL|WATCH`; cut-off sections say
  "showing N of M". Built on `master` (`92b2ece`, no DN-42/43), CI green,
  live pin `d067c04`; cherry-picked to `alt-approach`.
- **SELL reason column** (user): `risk_score` records short disqualify
  reasons (`illiquid ₹x Cr/day`, `pledge x%`, `mcap ₹x Cr`) → result
  `disqualify_reasons`; SELL rows end `| DQ: …` or `| Low score: <most
  negative reason>`. Rows from older runs show `DQ: disqualified`. Scores
  unchanged. On `master` `3c38b76` (CI green), live pin
  `f1f0e9d`; cherry-picked to `alt-approach`.

### Next session (agreed 2026-11-29, end of day)
1. Confirm the live deploy of `f1f0e9d` (email 25/25/15 + SELL reasons) and
   check the Mon 2026-11-30 09:15 email: "showing N of M" headers,
   `| DQ: …` / `| Low score: …` on SELL rows, one email only.
2. Pending verify query on the DN-41 code (news-reason rows 0, traded value
   present, ILLIQUID ≈ under-₹1 Cr count) — on the 09:15 run.
3. **DN-42 + DN-43 held on `alt-approach`** (FII/DII out, missing delivery
   neutral, rank signals 10/25/15, technical: RS fixed, MACD/ROC/HH-HL and
   oversold removed). User to say what evidence they want before deploying
   (e.g. dry run on a trading-day run, side-by-side for a few days).
4. Still open: GCP region move + billing before 2027-01-23 (live host now);
   APLAPOLLO −28.9%/5d unexplained; pledge threshold mismatch (risk engine
   30% vs scoring 50%); `docs/DEPLOYMENT.md` / `docs/k8s/PLAN.md` still call
   the cluster a lab.
- `volume_ratio` also uses today's partial bar vs the 20-day mean, so
  09:15 runs read "low volume" everywhere (technical −; same root cause).
- APLAPOLLO −28.9% in 5d as BUY: real or data artefact — unverified.
- The "Trend: ↑ Uptrend" email line is `golden_cross` only (lagging).

---

## 2026-11-29 (cutover) — the k3s VM becomes live

### Decisions

#### <a id="dn-40"></a>DN-40 — The k3s VM is the live host
User's call, 2026-11-29, answers recorded as given:
- **Live = `stockradar-k8s`** (the k3s "lab"). `deploy/k8s/lab/` keeps its
  name so commands and runbooks still work.
- **Email on:** both deep-run CronJobs call `/internal/run?email=true`;
  Gmail keys (`GMAIL_SENDER`, `GMAIL_APP_PASSWORD`, `RECIPIENT_EMAIL`) go
  into the `stockradar-secrets` Secret, set by hand on the VM.
- **Access stays tailnet-only** (`tailscale serve`, no Funnel) — the user
  is the only user.
- **Old e2-micro = fallback, unemailed.** Fact: it runs the 2026-10-27
  `master` image, which predates `SCHEDULER_ENABLED`, so its 09:15/15:30
  runs cannot be switched off by env; blanking `GMAIL_APP_PASSWORD` makes
  its `send_gmail` fail at login, so no email leaves it. Its runs still
  happen there, harmlessly. Not pulled to new code: the first run on new
  code is heavy for 1 GB (full v2 label recompute, 45-day bhavcopy
  gap-fill, ~400 `getSymbolData` calls).
- **Pins come from `master` builds only.** Every pin is now a production
  deploy and there is no separate test cluster. Risky changes get a
  dry run on a lake copy (`deploy/k8s/lab/diag/`) first.
- **Branches:** `alt-approach` merged to `master`; the VM's checkout
  follows `master` from here.

**Order matters (risk: two emails from two code versions):** blank the
old VM's Gmail first, then add Gmail to the cluster. Next scheduled run:
Mon 2026-11-30 09:15 IST.

**What this costs (judgment):** the lab was the safety net — every
change of the last month was dry-run or deployed there before live. That
net is gone. Not decided: whether to rebuild a small test environment
later; for now diag scripts on lake copies stand in.

### Cutover verified (2026-11-29 evening)
- Old e2-micro: `GMAIL_APP_PASSWORD` blank in the container; still on the
  2026-10-26 image (not pulled).
- k3s VM: checkout on `master` `65e88c3`; Gmail keys in the pod; backend
  rolled out on `52b02f6`; 0915 CronJob `email=true` (1530 `configured` in
  the same apply, not checked separately).
- Manual run `cutover-check-1` emailed at 18:22 IST: 400 analysed, 40 BUY /
  79 SELL / 242 WATCH, caveat above the BUY list. Subject and "only one
  email" awaiting the user's confirmation.

### Found in that email (to verify before any fix)
1. **All 79 SELLs score exactly 30.0 — the disqualified cap**, and include
   large liquid names (EICHERMOT, PNB, AJANTPHARM, MCX, KAJARIACER).
   `risk_score` disqualifies on avg volume < 50k, pledge > 50%, mcap <
   ₹500 Cr or a fraud/regulatory event. Which fired is unknown — candidates
   (unverified): volume-unit mix-up (stocksTraded volume is in lakhs), or
   news tagging SEBI/RBI stories "regulatory". Affects the email's "EXIT"
   list and every SELL label/IC figure; may explain the 35% of rows with
   no clean implied multiplier.
2. **APLAPOLLO BUY after −28.9% in 5 days** (RSI 18.7, below lower BB,
   MACD bearish) shown as "↑ Uptrend" — that line is `golden_cross` only
   (SMA50 > SMA200), a lagging flag. Real fall vs data artefact (split
   mismatch Yahoo vs NSE): unknown.
3. **Stoch=50 on all three detailed stocks** — 50.0 is the code's fallback
   (`technical.py:93,195`, `pipeline.py:583`); likely not computed.
4. SELL section uncapped (79 rows vs 12 BUY); footer prints "IST IST".

### Open
- Diagnose 1 and 3 from the latest run's `results_json` (query handed to
  the user), then decide fixes.
- GCP trial ends 2027-01-23 — now covers the live host itself.
- `docs/DEPLOYMENT.md` and `docs/k8s/PLAN.md` still describe the cluster
  as a lab; update when convenient.

---

## 2026-11-29 (close) — ranked pending list, next-session order

Ranked risk first, per the working method (restate → risk first → label
fact / judgment / assumption → ask, don't guess). Done or not, items 4 and
the user-side actions are **as far as these notes record** — not checked.

### Corrections to earlier entries today
- "Risk's strength may be low-risk stocks holding up in a fall" is an
  **assumption**: `risk_score` has not been read, so what it rewards is
  unknown.
- "~85% of BUY's underperformance is timing" holds for **5d only**
  (−1.31% raw vs −0.22% same-day ≈ 83%); 10d is ≈ 92% (−1.96 vs −0.16).
  Both rest on ~3–4 independent windows in one market phase: a direction,
  not a measured share. Low confidence.

### Pending, ranked

| # | Item | Status (fact / judgment / unknown) | Why it matters |
|---|---|---|---|
| 1 | **Live emails send BUY signals with no demonstrated edge** | Fact: BUY 5d hit 38%, avg −1.31% (v2 labels, lab). Judgment: within-day edge is small (+0.02..+0.07 IC), sample thin | Real-user risk: anyone acting on the email acts on an unproven signal. Open question to the user: add an "unvalidated, low-confidence" note to the email? |
| 2 | Live VM ~1 month behind | Fact: `master` last built 2026-10-27 (`8916899`). Assumption: live runs it — confirm with the VM check before merging | Users see old scoring (no v2 labels, names/industries, sector factor) |
| 3 | First live run after the merge is heavy on 1 GB | Fact: full v2 label recompute, ≤45-day bhavcopy gap-fill, ≤400 `getSymbolData` calls. Judgment: OOM risk, swap the only buffer | Crash mid-run → partial/missing run, possibly a missed email. Deploy out of hours, trigger by hand, watch memory — not the 09:15 cron |
| 4 | GCP trial ends 2027-01-23 (region move + billing upgrade) | Per notes; done or not: unknown — ask the user | Hard deadline; both VMs stop |
| 5 | Risk factor (strongest, IC +0.12 / +0.18) not understood | Unknown what it rewards or whether it holds outside a falling market | If it is "low volatility wins in a sell-off", up-weighting it fails in the next rally. Read `risk_score`, then split its IC by phase (10-27..11-05 vs 11-06..) |
| 6 | Neutral sector score is 58, not 50 | Fact per 2026-11-28; cause unverified | Shifts every stock ~+0.8 pts — small silent bias |
| 7 | HFCL / STLTECH missing from the bhavcopy; PASHUPATI −58% label | Flagged; cause unknown | Possible wrong labels — data integrity |
| 8 | Morning runs score 5–10 pts below afternoon runs | Fact (factor_ic diag [C]); cause unknown | If a 09:15 data-freshness gap, morning signals differ systematically |
| 9 | Regime effect revisit; 7 empty tables; k8s plan steps 2–5; lab VM cost (~₹80/day); Tailscale key expiry 2027-04-24 | In notes | Low risk / housekeeping / design |

### Decisions
- **No factor reweighting on current evidence** — including boosting risk
  or cutting fundamental. One sell-off would be overfit.
- **Merge `alt-approach` → `master`: yes, but deploy live by hand** out of
  market hours, first run triggered manually with memory watched.

### Answers (same evening)
1. GCP region move / billing upgrade: **not done** — item 4 stays open,
   deadline 2027-01-23.
2. Email caveat: **added** (`Analyzer.py` `SIGNAL_CAVEAT`), above the BUY
   list. Wording is static and **dated** ("As of 29 Nov 2026"), quoting only
   measured lab figures (5d BUY −1.3%, 38% hit, ≈ −0.2% vs same day), so it
   cannot silently go stale-false; it says the sample is small and that the
   list is a research screen. Chose static over per-email live numbers: no
   extra compute in the email path on the 1 GB live VM. Reaches users only
   with the `master` merge (the lab has no Gmail). Update or drop it only
   when `/api/factor-ic` shows a different track record.
3. Email subject: the 📈/📉 (it only compared BUY vs SELL counts, and
   reads as market direction) replaced by **`Regime BULLISH|NEUTRAL|
   BEARISH`**. Label comes from the results' `regime_multiplier` — what
   actually set the thresholds — not from `market`, which is fetched after
   the run while the regime is cached 1 h and can disagree. Fallback:
   `market["market_trend"]`, then `UNKNOWN`. Judgment: the label is a
   lagging trend classification (it flipped BULL on 11-06 near a top), not
   a forecast; the subject says "Regime", not "Market".

### Next session, in this order
1. Live VM check (branch, image, `free -h`) → merge to `master` → manual
   out-of-hours deploy and first run (items 2–3).
2. ~~Item 1 decision~~ — caveat added; ships with the merge.
3. Item 4: plan the GCP region move + billing upgrade (not done).
4. Item 5 (read `risk_score`, phase split), then 6–8.

### Suggestions
- Rerun the IC check weekly so evidence accumulates across market
  conditions instead of being judged once.

---

## 2026-11-29 (night) — regime multiplier moved to the thresholds

### Decisions

#### <a id="dn-39"></a>DN-39 — The regime moves the thresholds, not the score
`combine_factor_scores` now returns the regime-neutral blend as the score
and takes the signal from score × multiplier against the usual 75/60/40, so
a bull-regime BUY needs a blend ≥ 68.2 and a bear one ≥ 88.2.

**This does not fix BUY bunching on bull days, and was chosen knowing that.**
`score × 1.10 ≥ 75` is the same test as `score ≥ 68.2`, so signals are
identical — checked against the previous `hybrid.py` over 308,002 cases
(random factors, all regimes, disqualified, ML blend, and a 1e-4 sweep
around both boundaries): 0 mismatches. I had offered this option without
saying so; the user chose it once that was clear. The gain is measurement:
the stored score no longer shifts every stock together when the regime
flips, so pooled IC and score deltas stop mixing in market timing, and
the regime's effect on signals can be measured on its own before deciding
to remove or shrink it (rejected for now: dropping the regime, a smaller
fixed shift — both rest on one observed regime flip).

Storage: `_regime_multiplier` goes into `factor_scores_json`, not a new
column — DuckDB can refuse `ALTER TABLE` on a table with an index, and
`score_history` has one. The key also marks a row as regime-neutral.

### Shipped
- `core/scoring/hybrid.py`: `signal_for()` + `_finish()`; the live refresh
  uses the same `combine_factor_scores`, so it follows automatically.
- `core/features/store.py`: `composite_score` (the fallback when
  `final_score` is missing) is regime-neutral too; the pipeline fallback
  applies the multiplier to the label only.
- `Analyzer.py`: removed `MIN_SCORE = 60` from the email's BUY/WATCH
  sections and subject. It could never bite under the old scores (a WATCH
  implied ≥ 60) but would have silently dropped bull-regime WATCHes scoring
  54.5–60 under the new ones.
- `core/events/store.py`: writes `_regime_multiplier`.

### Verified on the lab (`10f8708`, test run 2026-11-29 12:21–12:25)
- 400 new `score_history` rows, all with `_regime_multiplier` 1.1;
  BUY 43 / WATCH 242 / HOLD 34 / SELL 81; max score 73.8.
- Re-deriving the signal from the **stored** score gave 1 mismatch, which
  is the check's error, not the code's: blend 54.45 × 1.1 = 59.895 → 59.9 →
  HOLD (old code: HOLD too), but the stored score is rounded to 54.5, and
  54.5 × 1.1 = 60.0 → WATCH. **Anything re-deriving a signal from a stored
  score must allow ±0.06 at the boundary, or recompute from the factors.**

### Expect after deploy
- In a bull regime scores read ~9% lower than before for the same signals.
- The first run logs a one-off burst of score-change events vs the old
  multiplied scores; regime flips no longer cause such bursts.
- Pooled `ic` spans old and new rows until the window rolls past them
  (~90 days); `ic_cross_sectional` is unaffected (constant per entry point).

### Open
- ~~Dashboard score colour~~ — fixed: the score ring and bar take the
  signal's colour (same as `.signal-pill`), falling back to the score bands
  only without a signal. First lab run's max score was 73.8, so under the
  score bands no bull-regime BUY was green. Side effects: SELL is always
  red (was grey for 26–39), HOLD always grey (was blue for 55–59). Factor
  bars keep the score bands — factor values are regime-independent.
- Lab screenshot confirmed the colours, and showed the **score bars had no
  fill at all** — pre-existing since `1df9326`: `ScoreBar` appended hex
  alpha (`${color}99`) to a CSS variable, giving `var(--green)99`, so the
  browser dropped the background. Fixed with `color-mix()`.
- Revisit removing or shrinking the regime effect once labels span more
  than one regime flip.

---

## 2026-11-29 (late) — item 3: why BUY underperforms

Ran `deploy/k8s/lab/diag/factor_ic.py` on a copy of the lab lake (v2 labels,
10,026 deduped rows, 23 entry points 2026-10-27..11-18; 10d: 6,030 / 13).

### Found
- **The negative composite IC is market timing, not stock selection.**
  Pooled IC (what `/api/factor-ic` reports): 5d −0.090, 10d −0.122. Within
  each entry point the composite ranks correctly: mean cross-sectional IC
  5d +0.021 (83% of days > 0), 10d +0.066 (100%). Across entry points,
  avg score vs universe return correlates −0.59 (5d) / −0.73 (10d).
- **Mechanism: the regime multiplier.** It went 1.00 → **1.10 on 11-06**,
  right as forward universe returns turned from ~+2% to ~−2%. A ×1.10 lifts
  every score that day, so BUY (≥75, i.e. blend ≥68.2) appears almost only
  on 1.10 days — 485 of 488 5d BUY rows. BUY raw −1.31% (38% hit) but
  **same-day excess only −0.22% (46%)**; at 10d −1.96% raw vs −0.16% excess
  (55% hit). ~85% of BUY's underperformance is the day it was issued on.
- **Per factor, cross-sectional (5d / 10d mean IC):** risk **+0.115 /
  +0.176** (96% / 100% of days > 0, Q5−Q1 +1.5 / +2.9pp) — the only strong
  one, at 10% weight. Sentiment +0.034 / +0.048, technical +0.012 / +0.030,
  fundamental **−0.026 / −0.004**, institutional −0.022 / −0.024, sector ~0.
- **Fundamental sets the ranking without predicting it:** 62–64% of the
  blend's within-day variance (30% weight, widest spread). Leave it out and
  cross-sectional IC rises 0.025 → 0.080 (5d), 0.071 → 0.122 (10d). It is
  also what makes a BUY: BUYs sit +22 pts above their day on fundamental,
  +20 on risk.
- Institutional's pooled −0.21 / −0.31 and sector's +0.33 (10d) are almost
  entirely day-level (cross-sectional ~0): market-wide FII/DII and sector
  momentum move every stock together, so they act as timing inputs.
- Unexplained: 35% of rows give no clean implied multiplier (score / blend
  not ≈ 0.85/1.00/1.10) — likely the disqualified cap at 30, not checked.
  Morning runs score ~5–10 pts lower than the afternoon ones on the same
  days, and the early ones scored ~600–700 rows vs ~400.

### Judgment, not proven
- Sample is thin: ~3.5 weeks, one rally-then-fall, overlapping windows
  (~3–4 independent 5d windows). Naive t-stats are meaningless here.
- Fundamental near zero at 5–10d is expected — it is a months-horizon
  factor. That is a horizon mismatch, not proof it is broken. Risk's
  strength may be phase-specific (low-risk stocks holding up in a fall);
  not yet split by phase.

### Decisions
- **No weight changes on this evidence.** Rerun once 20d labels have
  several cohorts.

### Shipped (same session)
- **`/api/factor-ic` reports selection separately from timing** (`184cbf2`):
  per horizon `ic_cross_sectional` (mean / % positive / entry points, groups
  ≥ `MIN_XS_GROUP` = 20 rows), `timing_corr`, `entry_points`; per signal
  `excess_vs_same_day_pct` and `hit_rate_vs_same_day_pct`. Existing keys
  unchanged (the label diag scripts read `ic`). No frontend reads this
  route — only the API. Verified on a lake copy
  (`diag/factor_ic_api_check.py`): matches `diag/factor_ic.py` exactly.
  Lab pinned to `184cbf2` and deployed; the live lab route returned the
  same numbers (2026-11-29 11:59). With one 20d entry point, its `pct_positive`
  is 0 or 100 by construction — read `entry_points` first.

### Open
- Regime multiplier design (scales absolute scores → BUY count tracks the
  regime label, which flipped BULL near a top). Options: drop it, move it to
  the thresholds, or make signals cross-sectional. User's call.
- ~~`/api/factor-ic` headlines the pooled IC~~ — done, `184cbf2`.
- Split the risk factor's IC by phase (10-27..11-05 vs 11-06..).

---

## 2026-11-29 (later) — CLAUDE.md drift, last env backfill removed

### Shipped
- **CLAUDE.md brought up to date** (item 1 of the next-session list):
  auth is on both branches (DN-23); `.env` is the only config source
  (DN-11); Deployment now describes CI on `master` + `alt-approach`, the
  live GCP `e2-micro` + Funnel host and the k3s lab with its pin order;
  run commands are the live/lab ones instead of `start.bat` / NAS compose;
  dev machine is Linux. The Windows-only bits in `api.py` (`PYTHONUTF8`,
  `WinError 10054` filter) are described as harmless leftovers, not removed.
- **`core/pipeline.py` no longer backfills env from `.env.nas.example`**
  (item 2). DN-11 removed it from `api.py` only.

### Found
- The removed backfill was behaviour-neutral, checked rather than assumed:
  the only keys it supplied that `.env` lacks are `DEEP_ANALYSIS_COUNT=400`
  and `FUNDAMENTALS_CACHE_TTL_DAYS=7`, both identical to the code defaults.
  The file is gitignored and CI builds from a git checkout, so it never
  reached the live or lab images — only local runs ever read it.

### Decisions
- Left `start.bat`, `docker-compose.nas.yml`, `docker-compose.cloud.yml` and
  `frontend/vercel.json` in the repo, listed in CLAUDE.md as leftovers
  rather than deleted. Deleting them is a separate cleanup; not in scope.

### Open
- The pipeline change builds an `alt-approach` `:<sha>` image; no lab pin
  for it on its own — it rides along with the next pin.
- Next: item 3 (per-factor IC on the v2 labels), then the master merge.

---

## 2026-11-29

Audited the forward-return labels (`core/backtest/labels.py`) on the lab
lake for split/bonus corruption, ran `label_mismatch.py`, then rewrote the
label rules (DN-38). **Not yet run anywhere:** no pandas/duckdb on the dev
machine, so the code is only syntax-checked; `diag/label_recompute.py` is
the test, on a lake copy, before deploy.

### Shipped (uncommitted)
- `core/backtest/labels.py` rewritten in pandas (DN-38): `compute_labels`,
  `recompute_all`, `_adjustment_steps`; `backfill_labels(conn=None)` and
  `compute_factor_ic(..., conn=None)` keep their call signatures.
  `LABEL_VERSION = 2` in a new `lake_meta` table triggers a one-off full
  recompute on the first backfill after deploy.
- `deploy/k8s/lab/diag/label_recompute.py`: dry run of the new rules on a
  copy of the lake (old vs new labels, IC before/after, steps accepted,
  idempotence and no-NaN checks).

### Found — `label_mismatch.py` (lab, 12,294 5d / 8,287 10d / 1,525 20d labels)
- **Mismatches cluster by exit date, not scoring date.** ~35–38% of rows
  mismatch for scoring dates whose horizon ends on **11-20, 11-26, 11-27**
  (5d: 11-13/18/19; 10d: 11-05/11/12; 20d: 10-28 at 20%); a smaller cluster
  ends 11-06. Every other date is 0–5%. (Exit dates counted on the
  bhavcopy calendar by hand.)
- 30% of mismatches equal a Yahoo-only recompute (5d 331/1,119; 20d
  138/161); the rest match no rule. **Cause (inference):** a run on or
  just after the exit day found no bhavcopy for it yet, used Yahoo's close
  for that session, and COALESCE froze it. The unmatched rows are the same
  thing after `_store_ohlcv`'s `INSERT OR REPLACE` rewrote those Yahoo rows.
- Small: "h-1" (23/19) fits labels counted while a phantom weekend
  bhavcopy row existed (pre-DN-35); "h+1" (5/3) fits a session gap-filled
  later. Missing sessions in a window explain only 1–2%; no weekend Yahoo
  rows exist.
- HFCL and STLTECH have **no bhavcopy rows at all** — their labels are
  pure Yahoo. Not investigated.

### Found (verified on lab data unless marked)
- **Splits/bonus issues do corrupt labels.** Entry (`score_history.price`,
  NSE live) and exit (bhavcopy close) are both unadjusted; nothing adjusts
  them. KMEW 1:5 on 11-06: stored 5d **−78.5%**, real ≈ **+7.5%**.
  CONCORDBIO 1:2 on 11-04: −48.3% vs ≈ +3.4%.
- **NSE's bhavcopy `prev_close` is NOT adjusted on ex-dates** (KMEW,
  CONCORDBIO), so it can't detect corporate actions. CCAVENUE (10×,
  10-19) was the exception. Two earlier detectors built on that premise
  were wrong and were discarded.
- **Working detector:** step in Yahoo(adjusted)/NSE(unadjusted) close.
  Found 15 steps / 12 symbols: 7 clean (AASTHA, BLSE, BUILDPRO,
  CONCORDBIO, JSWDULUX, KMEW, MOLDTKPAC), 3 self-cancelling pairs
  (BANSALWIRE, BONLON, SHIVAMAUTO — judgment: Yahoo glitches), 2 drops
  on the last date (GEOJITFSL, SOLARWORLD — unknown). A fix must accept
  only non-reversing steps. Blind where Yahoo has no rows (PASHUPATI
  −58% on 11-13 unexplained — needs NSE corporate-actions check).
- **Impact is small in aggregate:** labels off >10pp: 10 (5d), 7 (10d),
  2 (20d); IC and signal averages move ≤0.05pp. Severity **medium**, not
  high as first judged.
- **Bigger unknown: 9–11% of stored labels ≠ a bhavcopy-only recompute**
  (e.g. GFLLIMITED +0.5 vs +18.8, OAL −12.0 vs +6.4, not splits). Cause
  unverified: Yahoo-fill rows, or labels frozen (COALESCE) before
  `backfill_bhavcopy` completed sessions. `diag/label_mismatch.py`
  written to decide.
- **Morning-run horizon bias:** 09:15 entries are intraday (7.2% are
  still the previous close), but counting starts the next session, so a
  "5d" morning label spans ~5.9 sessions vs ~5 for 15:30 runs (estimate).
  Late-night lab runs are correct only because `scored_at` is UTC.
- **Duplicates:** 12,244 5d rows = 8,634 unique symbol-days (two runs a
  day + ~2,700 lab test-run rows), and windows overlap — effective sample
  is much smaller than n.
- One session between 11-06 and 11-09 is missing from `raw_bhavcopy`
  (~875 stocks' 11-09 `prev_close` ≠ 11-06 close). Assumed, not
  verified: the Muhurat session (Sun 11-08) dropped by DN-35's
  weekend filter. Missing weekdays 10-02, 10-20, 11-10, 11-24 look like
  holidays — verify against NSE's 2026 list.
- **Outside the label question, flag:** at 5d/10d, BUY averaged −1.25% /
  −1.90% with 39–41% hit rate, below HOLD and SELL; composite IC −0.08 /
  −0.12 (20d +0.12, no BUY rows). Low–moderate confidence (one regime,
  overlapping samples). Revisit after labels are fixed.

### Decisions
#### <a id="dn-38"></a>DN-38 — Label rules: final-only, NSE calendar, IST counting, split correction
- **Final only.** A horizon is written once its exit session's bhavcopy is
  in the lake and 2 more sessions (`CONFIRM_SESSIONS`) have followed. This
  is the fix for the mismatch above: never label from a provisional close.
  The extra 2 sessions let a split *on* the exit day be confirmed. Cost:
  every label arrives 2 sessions later — irrelevant for IC.
- **Sessions = bhavcopy dates with ≥500 rows**, not each symbol's own rows,
  so one symbol's data gap can't stretch its window; a missing exit price
  gives NULL. Yahoo fills only sessions the calendar has (settled EOD).
  The Muhurat session stays out of the calendar (DN-35 drops weekend rows)
  — unverified whether NSE publishes a bhavcopy for it.
- **IST-aware counting.** `scored_at` is naive UTC; +5:30 is exact (no
  DST, no tz database). Scored ≥15:30 IST → session 1 is the next session;
  earlier (09:15, pre-open, early-morning lab runs) → the scoring day is
  session 1. Removes the ~1-session stretch on morning labels and the
  UTC-date error for runs between 00:00 and 05:30 IST.
- **Split/bonus correction** from persistent steps in log(Yahoo/NSE)
  close: >8% (a 1:10 bonus is 9.1%), median of 3 sessions each side; two
  steps that cancel are a Yahoo glitch and both are dropped; a survivor
  must persist to the latest data. (First version used a fixed 3–8
  session look-around; dry run 1 showed BANSALWIRE / SHIVAMAUTO / SMLMAH
  glitches last 7–10+ sessions and slipped through. Detector now reads
  120 days so both halves of a pair like BONLON's are visible.) Applied to NSE exit prices with ex-date in (entry basis,
  exit]. Rejected: NSE `prev_close` (not adjusted on ex-dates), NSE's
  corporate-actions API (another endpoint to keep alive; revisit for the
  Yahoo-blind cases like PASHUPATI). Dividends <8% are not corrected.
- **Recompute via `LABEL_VERSION`**, not a manual script: the backend holds
  the DuckDB lock, so an external writer can't run, and the version check
  works on the lab and the live VM alike. The old labels are wrong and
  fully derivable from raw tables, so overwriting loses nothing useful.
- **Dedup in the IC report instead of excluding lab runs.** There is no
  marker for a lab test run, and their labels aren't wrong — the problem
  was double counting. One row per symbol per (IST date, before/after the
  close), latest wins. Overlapping windows remain.

### Open
- Dry run 1 (lab): crashed writing `lake_meta` (created only by
  `backfill_labels`; fixed) after accepting 13 steps — the 7 genuine ones
  with the right factors (KMEW x5, CONCORDBIO x2, JSWDULUX x10 …) plus
  glitch pairs (fixed, see DN-38). Stored-label IC with dedup
  12,294 → 11,220 rows: 5d −0.086, 10d −0.123, 20d +0.107.
- Dry run 2 (lab): steps now 8 — the 7 genuine + AASTHA (09-28 x2,
  visible with the 120-day window) + **BONLON 11-16 x0.8927 still alone**
  (partner not found; ratio dump added to decide). Recompute: 5d 12,294 →
  11,100 (1,197 now NULL awaiting confirmation, 4,197 changed — mostly
  the morning-horizon shift, >10pp: 33); KMEW 5d −78.5 → +3.5,
  CONCORDBIO −48 → +3.5. 20d: 741 unchanged, 784 pending.
  **IC on recomputed labels barely moves:** 5d −0.090, 10d −0.122; BUY
  still worst (5d −1.31%, 38% hit; 10d −1.96%, 44%). The BUY problem is
  not a label artefact. 20d (+0.179, n=633, ~one cohort, no BUY) is not
  evidence either way.
  Then crashed in the second-pass `backfill_labels`: ambiguous column in
  the COALESCE update — would have failed every backfill after deploy.
  Fixed (`score_history.` prefix).
- Dry run 3 (lab): **clean** — second pass added=0 changed=0, NaN 0;
  same recompute numbers as run 2. BONLON ratio dump: exactly 1.0000
  09-15..11-13, **0.8927 for 11-16..11-23, 1.0000 on 11-25**, no Yahoo
  rows after. A real action shifts every earlier row and persists, so
  this is a Yahoo glitch whose reversal sat on the last Yahoo row (too
  recent to be a candidate) while a 3-point end median still read the
  glitch. Persistence now needs *every* point after a step within
  STEP_THRESHOLD/2 (real ones are flat to the paisa). Trade-off: a one-day
  glitch just after a real split drops that correction — a missed
  correction is the safer failure.
- Dry run 4 (lab, `bc9cb57`): **clean.** 7 steps — AASTHA, BLSE,
  BUILDPRO, CONCORDBIO, JSWDULUX, KMEW, MOLDTKPAC, all integer factors;
  BONLON gone. Recompute counts identical to runs 2/3 (BONLON's step
  touched no stored label); second pass added=0 changed=0 NaN=0. IC on
  recomputed labels unchanged: 5d −0.090, 10d −0.122, BUY still worst.
  Remaining >10pp movers (HMAAGRO, BALAXI) are morning-run horizon shifts
  on volatile smallcaps, not corporate actions — not checked one by one.
  Note: the copy step must `rm -f` the old `/tmp/lk.duckdb.wal` first, or
  a stale WAL survives when the live lake has none.
- **Deployed to the lab** (pin `801e17f` → images `bc9cb57`). Backend log
  2026-11-29 01:51:41: `Labels recomputed under version 2`, counts
  identical to dry run 4 (5d 12,294 → 11,100; 10d 8,287 → 7,104; 20d
  1,525 → 741, 784 pending). Live VM not yet moved.
- **Next session, in this order** (agreed 2026-11-29; items 1–2 done later the same day):
  1. ~~CLAUDE.md drift~~: auth line still says `master` is unauthenticated
     (wrong since DN-23); `.env.nas.example` backfill sentence (wrong since
     DN-11); "Development happens on Windows" (now Linux dev machine, GCP
     VMs); Deployment section is Vercel/NAS (Vercel dropped in DN-16; CI
     builds `master` + `alt-approach`; live = GCP e2-micro + Funnel,
     DN-21/22; lab = k3s, DN-26); `start.bat` / NAS compose as run commands.
  2. ~~Code~~: `core/pipeline.py:33-39` still backfills env from the gitignored
     `.env.nas.example` — DN-11 removed it from `api.py` only. Delete it.
  3. ~~BUY underperformance~~ (done — timing via the regime multiplier, see 2026-11-29 late): per-factor IC breakdown on the v2 labels to find
     which factor inverts the composite at 5d/10d.
- **Merge `alt-approach` → `master` (live VM) deferred** until the pending
  items above are done — user's call, 2026-11-29. `alt-approach` is 46+
  commits ahead. Confirm which branch the live VM runs before merging.
- (folded into item 3 above) Re-check the BUY-underperforms finding on the recomputed labels.
- HFCL/STLTECH missing from the bhavcopy; PASHUPATI −58% unexplained.

---

## 2026-11-28

Closed the open option from 11-06: stocks with no sectoral index now get
one derived from NSE's classification (`5e2f3ef`), verified on the lab.

### Shipped
- **`_resolve_sector_index`** (`core/pipeline.py`): NSE's own
  `pdSectorInd` wins when it is a real sector; otherwise the index comes
  from `(sector, industry)` splits, then sector-wide maps, then
  sector-rest maps. The reason string names the index and tags it
  `mapped` when derived (`hybrid.py`). Lab classification data: 707 of
  the 1,059 stocks without an index now get one.
- Lab pinned to `5e2f3ef` in `2f1228f`.

### Found
- **The pin wasn't live at first.** Run 43 (11-27 15:34 cron) and the
  first check job `sector-check-4` ran on `972bc3f`: the pin was pushed
  but not `git pull` + `apply -k`'d on the VM. Check the deployed image
  (`get deploy … -o jsonpath=…image`) before reading a check run.
  `sector-check-4` left no run row of its own. Assumed (not verified)
  that the rollout restarted the backend before or during its run.
- **Lab run 12 (`sector-check-5`, run id 44, 11-28 22:24–22:27 IST, on
  `5e2f3ef`) verifies DN-37**: 400/1,951 in ~3 min, no errors. Compared
  with run 43:
  - stocks on the neutral sector score (58): **247 → 86**
  - sector reasons in top-5 lists: **68 → 209, of which 104 `mapped`**
    (a lower bound: only the top 5 reasons are stored)
  - largest mapped groups: CHEMICALS 29, PHARMA 18, AUTO 13, IT 11,
    CAPITAL MARKETS 8, REALTY 6, INDIA DEFENCE 5. No unknown index name
    showed up, so every map target matched an `allIndices` name.
  - signals BUY 43 → 33, SELL 91 → 85, HOLD 25 → 39. Not attributable to
    DN-37 alone: run 44 is on a different (non-trading) day and NIFTY 50's
    1-month change was +12.8% (run 11: +8.8%). Of the indices the log line
    prints, only BANK (+16.2) and FMCG (+14.8) beat it; FIN SERVICES,
    REALTY and CAPITAL MARKETS also beat it per the reasons, but the log
    doesn't print them. The score at 43 grew 31 → 131 as many sectors lag.
    Judgment: consistent with a large-cap-led month, not a bug.
- `Index 1m change` logs twice per run (22:24:02 in Tier 2, 22:27:07
  after it, presumably the market-conditions call re-reading `allIndices`).
  Harmless; an extra cached call at most.

### Decisions
#### <a id="dn-37"></a>DN-37 — Derive a sector index from NSE's classification
- **Why now:** ~74% of the shortlist had no real sector index (blank or a
  broad index after DN-36), so the 10% sector factor was neutral for most
  stocks: run 43 had 247 of 400 on one value.
- **NSE's own index always wins**, even when it looks wrong (Capital
  Goods → NIFTY METAL). This only fills gaps; it doesn't overrule NSE.
- **Left neutral on purpose:** Capital Goods outside defence (the nearest
  index, NIFTY INDIA MANUFACTURING, mixes autos, pharma and metals),
  Textiles, commercial services, Forest Materials, Telecom, Diversified,
  Utilities and non-cement building materials. There is no honest sector
  index for these, and a wrong index is worse than neutral.
- The mapping was reviewed against the lab's 1,427 classified stocks.
  Every target is a live `allIndices` name, and run 12 confirmed it.

### Open
- The neutral sector score is 58, not 50. Unverified guess: one of the
  breadth/crude/rupee rules shifts every stock together. Check which rule
  (or whether the base isn't 50) in `sector_score` when convenient.
- Seven removed tables are still in the lakes (carried over from 11-06).

---

## 2026-11-06

Fixed the sector factor, which run 7 showed was a constant (every stock 65.0),
then cleared four small carried-over items.

### Shipped
- **Momentum is now per stock.** `regime.py` emits `index_change_1m`
  (every NSE index's 1-month % change from `allIndices`, `last` vs
  `oneMonthAgoVal`, NSE's `perChange30d` as fallback). Tier 2 carries each
  stock's `sector_index` (already fetched by `getSymbolData`, previously
  dropped) into the quote, and `pipeline._sector_momentum` gives the
  sector index's 1-month return minus NIFTY 50's, in percentage points.
  No sectoral index, or NSE down → `None` → neutral.
- **Crude:** `sector_score` now reads `'RISING'` / `'FALLING'` instead of
  comparing the string to `1` / `-1`.
- **Rupee:** reads `usdinr_trend` (`'WEAKENING'` → exporters +5, importers
  −5) instead of the never-emitted `usdinr_regime`.
- The ±7 momentum steps and the falling-crude / importer rules now add a
  reason, so the dashboard shows why a sector score moved.
- `index_change_1m` is kept out of the `r_*` features and out of the
  market payload stored with each run (~100 indices, scoring-only).

**Cleanups**
- Dropped the unused `sector_1m_return` read from `sector_score`.
- `store.py`'s fallback composite: sector part is now a plain neutral 50.
  It was the all-sector 1-day average — market mood, the same for every
  stock, already covered by the regime multiplier — and was the value
  mis-fed to the scorer as momentum. Only used when `final_score` is
  missing.
- **Lake schema: removed the 7 tables nothing writes** (`raw_options`,
  `raw_news`, `raw_macro`, `raw_fundamentals`, `feature_snapshots`,
  `backtest_runs`, `alert_history`) and their 3 indexes, per DN-08.
  Re-grepped first: no reader or writer anywhere. **No `DROP`** —
  existing lakes keep the empty tables; dropping blind on the lab / VM
  lakes, which can't be inspected from here, wasn't worth the risk.
  `raw_options_summary` stays: the 10-26 note called it never-written, but
  `nse.run_full_collection()` (the module's manual CLI) does write it;
  scheduled runs don't. Commented as such.
- README architecture diagram: lake box lists the real tables; collector
  box no longer names the four collectors deleted on 10-24.
- **`.gitattributes`** (`* text=auto eol=lf`, `.bat`/`.cmd` CRLF). The
  index was already all LF; four files (`Analyzer.py`, `CLAUDE.md`,
  `nse.py`, `institutional.py`) showed 3,000+ changed lines that were
  pure CRLF from a Windows save (diff ignoring CR: empty). Stripped the
  CRs, and git now normalises on commit regardless of editor.

### Found
- **The constant had a fourth cause, worse than the three listed on
  10-30.** `market_for_score["sector_momentum"]` was `features["sector_score"]`,
  the *0–100 score* `store.py` makes (`50 + avg × 5`), not a % change. The
  rule's `> 3` was therefore always true: +15 for every stock, every run
  (50 + 15 = 65, the run-7 value). The all-sector average was never the
  bug that mattered.
- Verified with a stdlib harness over the real functions (no deps or NSE
  on this machine): IT with a sector +3.8pp ahead of NIFTY, rising crude and
  a weakening rupee → 75; a bank whose sector lags 3.8pp → 35; auto with
  rising crude → 39; refiner with a weakening rupee → 45; "Capital Markets"
  no longer matches the IT rule → 50.

- **Lab check run `sector-check-1` (00:53 IST) crashed before scoring**:
  `TypeError: type str doesn't define __round__ method` in
  `fetch_traded_quotes`. NSE's `live-analysis-stocksTraded` now sends
  `totalTradedVolume` as a **string**; `"1.2" * 100_000` is string
  repetition, so `round()` failed and the whole run died after symbol
  resolution. Not caused by DN-36 — any run would have hit it (the
  intraday refresh too). Fixed with `_nse_number()`: every numeric field
  of that feed is parsed (commas, `"-"`, strings), never trusted by JSON
  type. Same lesson as the 10-30 `meta` drop: NSE changes its payloads
  without notice.

- **Lab run 10 (`sector-check-2`, on `900d039`) verified DN-36**: 400
  results, sector factor now takes 6 values (35/43/47/50/57/65) instead
  of a constant 65; 142 "Sector beat/lagged NIFTY" reasons in top-5 lists.
  Per index: IT +7.2pp → 65, Metal −8.0, FMCG −4.5, Bank −3.2, Pharma −3.1
  → 35; Infra / Fin Services / Auto at 47 (lagged 0–1pp). Every
  `pdSectorInd` name matched an `allIndices` name — no mapping needed.
  Crude and rupee were both STABLE, so those rules didn't fire.
- **But 82 of 400 had `NIFTY 500` as their "sector index"** — a broad
  index — and all got −15 (NIFTY 500 vs NIFTY 50 = mid/small vs large
  caps). 191 had no index at all. Fixed: broad/size indices
  (`NIFTY 50/100/200/500`, `NEXT 50`, `MIDCAP*`, `SMALLCAP*`, `MICROCAP*`,
  `LARGEMIDCAP*`, `TOTAL MARKET`) count as no sector → neutral. The run
  also now logs `Index 1m change: …` once, to see the raw numbers (NIFTY
  500 and PHARMA both showed −3.1pp in run 10 — probably coincidence,
  the log will tell).

- **Lab run 11 (`sector-check-3`, on `972bc3f`) verified the broad-index
  fix**: all 85 `NIFTY 500` stocks now 50 (were 35); real sectors
  unchanged. Run took ~3 min, prices NSE-only (764 index + 1,050
  traded). `Index 1m change: NIFTY 50 +8.8% | 500 +5.7 AUTO +8.6 BANK
  +5.6 FMCG +4.2 IT +16.0 METAL +0.8 PHARMA +5.7`. The 500/Pharma tie is
  a coincidence: raw `last`/`oneMonthAgoVal` differ (23224.7/21971.6 vs
  27607.6/26117.1 → 5.70 vs 5.71, matching NSE's `perChange30d`). This
  also confirms `oneMonthAgoVal` is the live field name.

### Decisions
#### <a id="dn-36"></a>DN-36 — Sector factor: own sector index vs NIFTY; trend strings drive crude/rupee
- **Momentum = sector index 1-month return − NIFTY 50's.** The rule's
  thresholds (±1, ±3) suit a relative monthly return; a 1-day change
  would be noise, and an absolute return would just repeat the market
  regime the multiplier already applies. Source is `allIndices`, which the
  regime already fetches every run, so this costs no extra call. Stocks
  whose `pdSectorInd` is blank or `NIFTY 50` get neutral, not a guess.
- **Crude trend stands in for the price level.** The rules were written
  for crude above 90 / below 70; the regime gives the 1-month direction
  (±5%). Used the direction rather than adding a level: what moves Indian
  input costs and sentiment is the change, and the 90/70 dollar levels
  date from a different price range. Revisit if a level rule is wanted.
- **Broad indices are "no sector", not a size signal** (user's call,
  2026-11-06). Rejected for now: deriving a sector index from NSE's
  `sector` field for the ~270 stocks with none — a bigger change to the
  scores, would need a mapping table reviewed first. Stays open.
- **No `STRENGTHENING` rupee rule** — the original had only the weak-rupee
  branch; kept it one-sided rather than invent a new rule in a bug fix.

### Open
- Lab pinned to `6327c3e` in `f1d3fc6`, then to `900d039` (stocksTraded fix) after
  the check run crashed, then to `972bc3f` (broad indices neutral). Applied
  with `kubectl apply -k deploy/k8s/lab` once the pin was on `alt-approach`.
- Option: derive a sector index from NSE's `sector` field for the ~270 of
  400 stocks with no real sector index (they're neutral today).
  **Done** — DN-37, verified in run 12 (2026-11-28).
- **Every score moves** on the next deep run (the sector factor is 10%,
  and it was +15 for everyone). Verify on the lab: sector factors spread
  instead of all 65; the `Sector beat/lagged NIFTY` reasons appear; no
  `allIndices gave no 1-month values` warning. **Done** — runs 10/11.
- The seven removed tables still exist, empty, in the lab and live-VM
  lakes. Drop them by hand if wanted (`DROP TABLE IF EXISTS …`) after
  checking they're empty.

---

## 2026-10-30

Fixed audit defect #2 (every result: `company_name == symbol`,
`industry == "Unknown"`). Earlier the same day: lab verification of the
live refresh and the 09:15 / 15:30 race fix, recorded under 2026-10-29.

### Found
- **The defect was bigger than display.** The company name is also the
  news-search query (`analyse_symbol` → sentiment), so sentiment has been
  searching Google News by ticker. And the industry string feeds the sector
  factor's crude/rupee rules, which never fired because it was always empty.
- **The fallbacks never fired either:** with `meta` gone, `companyName`
  defaulted to the symbol, which is truthy, so
  `quote.get("companyName") or features.get("f_company_name")` threw away
  the Yahoo `longName` that Tier 2 had already fetched.
- **`quote-equity` answers 403** on a session that works for every other NSE
  endpoint, so the endpoint is retired. It was only the live fallback for
  delivery %: the bhavcopy in the lake supplies it (400/400 in run 6), so
  nothing visible broke. A symbol missing from the bhavcopy now gets no
  delivery %. Not fixed; `getSymbolData` carries delivery too if it's ever
  needed.
- **The old substring rules would have mis-scored once industry was
  filled:** "IT" matched "Capital Markets" (CDSL) and "Utility Vehicles"
  (Maruti, +5 as an IT exporter).
- `sector_momentum` (the sector factor's largest term, ±15) is the
  **average of all sector indices**, not the stock's own sector
  (`store.py`). Now that `symbol_meta.sector_index` is stored (e.g.
  `NIFTY IT`), it could be per-stock. Not changed: it would move every
  sector score.

### Shipped
- `get_symbol_meta()` (`core/collectors/nse.py`) + lake table
  `symbol_meta`: company name, macro, sector, industry, basic industry and
  sector index per symbol. Called once before Tier 2 for the shortlist and
  merged into the quotes, so the result, news search and scoring all see it.
  Tested against live NSE: cold 5 symbols in 3.1 s, warm all cached; unknown
  symbols are skipped and keep the fallbacks (Yahoo `longName`, then the
  symbol; industry "Unknown").
- Quote builders leave `companyName` empty instead of the symbol, so the
  fallback chain works.
- `sector_score` gets `classification` (`sector / industry / basic
  industry`) and matches whole words.
- `_verify_security.py` 62/62.

### <a id="dn-32"></a>DN-32 — `getSymbolData`, Tier 2 only, cached 30 days
NSE's quote-page API (`NextApi/apiClient/GetQuoteApi?functionName=getSymbolData`)
has the real name and NSE's own four-level classification. **Rejected:**
`EQUITY_L.csv`, which is already downloaded each run and has names but no
industry. Yahoo's `info` sector/industry is US-style ("Technology") and
doesn't match the NSE vocabulary or the sector indices. Only the ~400 Tier-2
symbols are fetched, because only they reach results and news. That's ~400
calls on the first run, then only shortlist newcomers.
`SYMBOL_META_TTL_DAYS` (default 30) because a classification rarely changes.

### <a id="dn-33"></a>DN-33 — Whole-word keyword rules over the full classification
The rules match `sector / industry / basic industry` joined, because a
single level loses information: Dabur's industry "Personal Products" says
nothing about FMCG, its sector does. Matching is whole-word to stop the
substring hits above. Keyword lists were mapped onto NSE's vocabulary
("Fast Moving Consumer Goods" = FMCG, "Airline" = aviation) and otherwise
kept as written, including the low-crude bonus leaving aviation out.
**Scores change by design:** stocks in matching sectors now get the
±5–8 crude/rupee adjustments to the sector factor (10% weight), which no
stock has received since NSE dropped `meta`.

### Audit defect #3 (`raw_ohlcv` is 100% Yahoo)
**Found**
- The defect as written wasn't the problem. `raw_ohlcv` holds the Yahoo
  histories the indicators run on, fetched with `auto_adjust=True`
  (dividend/split-adjusted, rewritten on every corporate action). The only
  `nse_live` writer, `run_full_collection`, dated live quotes by the wall
  clock: enabling it would have put unfinished bars into the labels.
- **The real problem was the labels.** They took `MAX(close)` over the
  bhavcopy and Yahoo. Yahoo vs bhavcopy on 2,919 overlapping rows (local
  lake): 89.4% within 0.5%, 3.1% off by ≥2% (splits: MWL −90%, GOODLUCK
  −66.7%, TDPOWERSYS −50%), Yahoo lower in 23% (dividends), **higher in
  62 rows (up to +5.6%), which `MAX` picked**. And the bhavcopy only had
  the sessions a run happened to save: 5 dates locally, 2 on the lab.
- **Phantom bhavcopy sessions.** NSE serves the previous session's file
  under some non-trading days' URLs (Sun 25 Oct → 23 Oct data, holiday
  2 Oct → 1 Oct). A missing file returns HTML with status 200, not a 404.
  `fetch_bhavcopy` stamped rows with the URL date, so a Monday 09:15 run
  (today's file not out yet, walk back to Sunday) stored Friday's prices
  as a Sunday session in `raw_bhavcopy` and `raw_delivery`. That shifts
  the trading-day count behind every label. Likely on the live VM (26 Oct
  09:15 run); the lab has none.
- `raw_bhavcopy.series` was stored space-padded (`' EQ'`). Harmless:
  every reader stripped it.

**Shipped**
- `_bhavcopy_file()`: dates rows by `DATE1` and treats an HTML body as
  missing. `fetch_bhavcopy` uses it.
- `backfill_bhavcopy()`, run before `backfill_labels()` each deep run in its
  own `try`: drops weekend-dated rows, normalises the series, and fetches
  every missing weekday in `BHAVCOPY_BACKFILL_DAYS` (default 45). A file
  holding a different session means a holiday and is skipped.
- Labels: bhavcopy close first, Yahoo only where it has no row.
- `run_full_collection` no longer writes `raw_ohlcv`.
- Tested on a copy of the local lake with a planted Sunday phantom: the
  phantom was dropped from both tables, 18 sessions were added in 5 s, the
  holidays 2 Oct and 20 Oct were skipped, and a second call added 0. 15 of
  53,928 label prices changed in the last 30 days; labels and factor IC run.
  `_verify_security.py` 62/62.

#### <a id="dn-34"></a>DN-34 — `raw_ohlcv` stays Yahoo; labels take the bhavcopy first
A label is a return from the scored price (NSE's actual live price) to a
later close, so the later close must also be an actual price. That is the
bhavcopy. Yahoo's adjusted series stays where it fits, as indicator input.
**Rejected:** writing NSE live quotes into `raw_ohlcv` (unfinished bars),
and switching the histories to `auto_adjust=False` (splits would then break
every indicator window). Gap-filling 45 days costs ~1 small archive
download per missing session on the first run, then about none; holidays in
the window are re-fetched each run (2 files today).

#### <a id="dn-35"></a>DN-35 — Date bhavcopy rows by `DATE1`, never the URL
Same principle as DN-25 and DN-29: date data by the source's own clock.
The URL is only a request; NSE answers it with whatever session it holds.

### Open
- **Labels already filled stay as they are**: `backfill_labels` never
  overwrites, so labels computed from `MAX(close)` or across a phantom
  Sunday keep those values. Decided to clear the lab's last 45 days, but
  there was nothing to clear: the lab's `score_history` starts 26 Oct and
  has **0 labels filled** (2,348 rows), so all of them get the new rule.
  The live VM's older labels are untouched; revisit at cutover.
- Lab pinned to `afbdf2f` (`f11f2a7`), so the 09:15 run tests defects #2 and #3
  together.

### Verified on the lab — manual run 7 (00:58–01:07 IST)
Started with `kubectl create job --from=cronjob/stockradar-analysis-0915 manual-check-1`.
Universe 1,823, Tier 2 400/400 in 134 s, 8m14s total.
- **#2:** `Symbol meta: 395/400 (0 cached, 395 fetched from NSE, 5 unavailable)`,
  ~40 s. Results: name == symbol **0/400** (run 6: 400), industry
  "Unknown" **5/400** (run 6: 400). E.g. OFSS → "Oracle Financial Services
  Software Limited" / "IT - Software". `symbol_meta` holds 395 rows.
- **#3:** `Bhavcopy backfill: 28 missing sessions added` in 4 s, 15 Sep–29 Oct,
  2 Oct and 20 Oct skipped as holidays. No weekend rows, series all `EQ`
  (83,076 rows). Labels still 0/2,748: the oldest score is 26 Oct and a
  5-day label needs 5 sessions, so the first fill is expected from ~2 Nov.

### Found in run 7 — the sector factor is a constant
**Every stock got the same sector factor** in both runs: 55.0 for all 400 in
run 6, 65.0 for all 400 in run 7. No crude/rupee reason appeared anywhere.
So DN-33's "scores change by design" did **not** happen. The industry is now
right, but the rules it feeds are dead for two more reasons, both the same
class of bug as DN-01 (producer and consumer disagree on keys/types):
- `crude_regime` arrives as `'RISING'`/`'STABLE'`/`'FALLING'` (`regime.py`),
  and `sector_score` compares it with `1`/`-1`: never true.
- `usdinr_regime` is never emitted; `regime.py` emits `usdinr_trend`
  (`'STRENGTHENING'`/`'WEAKENING'`/`'STABLE'`). It reads as 0.
- `sector_momentum` is the all-sector average (Found above), the same for
  every stock.

Net effect: the sector factor (10% weight) currently ranks no stock above
another. Not fixed. Fixing it changes every score, and "RISING crude" vs the
rule's "crude > 90" are different conditions, so the mapping is a decision.
- A split or bonus between scoring and the label date still gives a wrong
  label from either source; it needs a corporate-actions adjustment.
- Lab runs `25d4c3b` since 00:39 IST (pin `25b31ff`, clean startup). The
  09:15 deep run is the first with the fix: compare its names / industries /
  sector factors with run 6, and check the `Symbol meta:` log line (~400
  fetched on this first run).
- Per-stock `sector_momentum` from `sector_index` (see Found).

---

## 2026-10-29

Made the dashboard live during market hours. Before today, scores and prices
were a snapshot from the 09:15 / 15:30 deep runs, and ~1,240 of the ~2,000
stocks were priced from the last row of a Yahoo daily history, which can be
a session old. Four commits on `alt-approach`.

### Shipped
- **Live NSE prices for the whole universe** (`c76c65f`). NIFTY 500 and
  NIFTY SMALLCAP 500 added to the index list (353 → 763 stocks with full
  index quotes). Every other stock is now priced from NSE's
  `live-analysis-stocksTraded` feed: one call, ~2,900 EQ/BE rows. Its
  volume arrives in **lakhs** and is converted to shares. Yahoo still
  supplies the 1y histories, and its quote is the fallback when NSE has no
  row. Local check with Yahoo stubbed: universe 2,000 = `nse_live` 763 +
  `nse_traded` 1,237, none priced from Yahoo.
- **Today's live bar in every indicator, plus a live regime** (`f696d38`).
  New `core/features/live_bar.py`: `with_live_bar()` replaces or appends the
  session's row in a daily history from NSE's live quote, so indicator
  windows keep their meaning and the last bar is "now". It is applied to
  Tier 1/Tier 2 histories and the NIFTY relative-strength frame. The regime
  gets NIFTY and India VIX live bars from NSE `allIndices` on top of Yahoo
  daily history, and sectors come live from NSE; its cache dropped from 1 h
  to 60 s and it carries NSE's `as_of`. Checked against NSE: NIFTY 1d/5d,
  VIX and stock closes match exactly.
- **5-minute intraday live refresh** (`ec6b9d0`). `core/live_refresh.py`
  re-scores the latest deep run's ~400 stocks on live data: ~30 NSE calls,
  no per-stock Yahoo calls, **48 s for 400/400** on a real run. Served
  through `POST /internal/refresh` (same bearer token as `/internal/run`),
  and `/api/latest` returns it with `live.as_of`. It is skipped while a deep
  run is active, and only one refresh runs at a time. Lab CronJob
  `stockradar-live-refresh` runs `*/5` from 09:00 to 15:55 IST, Mon–Fri.
  `combine_factor_scores()` and `_price_and_technical_fields()` are now
  shared by the deep run and the refresh; both were checked identical to the
  old code on 500 random inputs. Results gain `is_disqualified` and
  `price_as_of`. The dashboard adds a "Live · NSE <time>" badge, the deep
  run's own time, per-stock "Price as of", and labels delivery % as
  previous session. `_verify_security.py` 62/62 (12 new).
- **CLAUDE.md data-freshness re-audit** (`554aa78`): describes the two
  speeds, how the live bar is dated, the three NSE live sources and what
  stays EOD-only. Audit defect #5 (NSE timestamps discarded) marked fixed.

### <a id="dn-29"></a>DN-29 — Date the live bar by NSE's timestamp; keep it out of `raw_ohlcv`
The bar is dated by NSE's own `lastUpdateTime` / response timestamp, not the
server clock. A wall-clock date would append a phantom bar after the close
or on a holiday, adding a session that never traded to every indicator
window. Spliced frames carry `attrs["live_bar"]`, and `_store_ohlcv` drops
that row because it is an unfinished session: storing it would feed a
partial close into the forward-return labels behind `/api/factor-ic`.

### <a id="dn-30"></a>DN-30 — Refresh re-scores only the price-driven factors
The refresh recomputes price, every technical indicator, the technical
factor, the regime multiplier, final score/signal and stop-loss/target. It
keeps the fundamental, institutional, sentiment, sector and risk factors
from the deep run. Those inputs don't change intraday (fundamentals are
quarterly, FII/DII and delivery are EOD), and re-fetching them would mean
per-stock Yahoo / Screener / news calls every 5 minutes — the thing that
makes a deep run take 8–27 minutes. Sharing `combine_factor_scores()`
between both paths keeps them from drifting apart, so a refreshed score is
comparable to a deep-run score.

### <a id="dn-31"></a>DN-31 — Separate `live_snapshot`, never `runs`; 404 while untokened
The refresh overwrites a single-row `live_snapshot` table and never writes
`runs` or `raw_ohlcv`. That keeps run history one row per deep run (84 a
day would swamp `/api/history` and the score-history labels). The route
reuses `INTERNAL_TRIGGER_TOKEN` and 404s while it is unset, so the live VM,
which doesn't set it, is unaffected until the k8s cutover. Only the lab
runs the refresh.

### Verified on the lab (checked 2026-10-30)
Lab runs `ec6b9d0` (pin committed in `499b805`). First full market day of
the refresh CronJob: **82 of 84** slots from 09:00 to 15:55 refreshed, typically
in 31–36 s, with 397–400/400 stocks re-scored (348/400 at 09:15, right after
the open). The two missing slots, 09:20 and 15:35, fell inside deep runs and
were skipped by design. The endpoint returns `skipped` without logging, so
those slots show up only as gaps. `live_snapshot` holds `run_id` 6 (the 15:30
deep run), `as_of` 15:55:02, NEUTRAL / VIX 15.2 / NIFTY +1.05%.

### Found
- **The refresh and the deep run race at 09:15 and 15:30.** Both CronJobs
  fire in the same second. The refresh was accepted ~0.1 s before the run
  started, so the "deep run active" guard passed and both ran together
  against NSE: the 15:30 refresh took **234 s** instead of ~32 s. The result
  is still correct, because the snapshot is tagged with the run it refreshed
  and `/api/latest` ignores a snapshot of an older run. The cost is
  duplicated NSE load at the two busiest moments. **Fixed 2026-10-30:** the
  refresh schedule moved to `2-57/5` (09:02 … 15:57), so it always arrives
  after a deep run has started and gets `skipped`. Chosen over a code change
  ("deep run cancels a running refresh") as the smallest fix. Remaining
  edge: a deep-run Job that starts more than 2 min late
  (`startingDeadlineSeconds: 600`) could still coincide with a refresh.

### Open
- New refresh schedule applied to the lab 2026-10-30 (only
  `stockradar-live-refresh` changed). Confirm on the next market day that
  no `internal_refresh.accepted` appears at 09:17 or 15:32 (a skip is not
  logged, only a gap) and the first refresh after each deep run is of the
  new run.
- Audit defects #2 (`company_name == symbol`, `industry == "Unknown"`) and
  #3 (`raw_ohlcv` 100% Yahoo) are still open.
- Carried over: region move + billing upgrade before 2027-01-23; k8s plan
  next step is a shared run lock; lab VM `stockradar-k8s` still running.

---

## 2026-10-28

Measured the live `e2-micro` with the DN-24 fix across all four scheduled
runs since the 01:58 IST deploy on 27 Oct, closing the decision deferred
yesterday. Read-only: `docker logs` on the VM, nothing changed there.

### Measured
Stage boundaries from the backend log markers (`Fetching Yahoo quotes for N
supplementary symbols` → `Yahoo bulk history` → `Tier-1 histories` → `Tier 1:
screened` → `Tier 2 finished` → `Analysis job done`).

| Stage | 27 Oct 09:15 | 27 Oct 15:30 | 28 Oct 09:15 | 28 Oct 15:30 | Lab 27 Oct |
|---|---|---|---|---|---|
| Yahoo 1y histories, supplement | 7m56s | 7m18s | 10m12s | 9m11s | 3m25s |
| Yahoo 1y histories, NSE-live symbols | 1m45s | 4m18s | 2m36s | 2m25s | 0m47s |
| Tier 1 scoring (CPU-bound) | 5m13s | 4m58s | 5m27s | 4m44s | 0m33s |
| Tier 2, top 400 | 5m55s | 7m42s | 7m22s | 7m09s | 2m16s |
| **Total** | **22m47s** | **26m42s** | **28m30s** | **26m43s** | **7m40s** |
| Universe | 1,807 | 1,809 | 1,803 | 1,793 | 1,806 |

All four fired on time, Tier 2 got 400/400 every time, and the universe is
back at ~1,800 (vs 357 with the NaN-Close bug). Down from 38m55s on the old
code. Tier 1 is ~9× slower than the lab, the network-bound stages 2–3×,
matching the burst-credit explanation from yesterday.

### Found
- **FII/DII accumulating as designed (DN-25):** the window went from
  `1 of 3` on 27 Oct to `2 of 3` on 28 Oct.
- VM at rest: 451 Mi RAM used of 953, **421 Mi in swap**. Tight but stable.
- Log noise: a pandas warning at `quotes.sort_index(inplace=True)` repeats
  many times per run, and yfinance logs a `TzCache` folder warning
  (`File exists`). Both harmless; they bury the stage markers. Not fixed.

### <a id="dn-28"></a>DN-28 — Keep the live VM on `e2-micro`
~27 min (22–29 min range) is well inside the gap between two runs a day, and
nothing reads results mid-run. `e2-small` would roughly halve Tier 1 for
~₹1,250/mo; `e2-medium` gets 7m40s for ~₹2,400/mo. Neither buys anything the
user needs, while the micro can be free after the planned move to a US region
before the trial ends (~2027-01-23). Revisit if `DEEP_ANALYSIS_COUNT` or the
universe grows, or if the analysis moves to the k8s cluster.

### Shipped
- **"Email sent" now reflects the real outcome** (the 2026-10-27 finding).
  `send_gmail` returns `True` only when Gmail accepts the message, logs
  failures through `logging` instead of `print` (which the container
  buffered), and skips the attempt with a warning when the credentials are
  missing — the lab pod's case. `analysis_job` stores that result, so the
  `runs.email_sent` column was also wrong before: it was `True` for every run
  that tried to email. Tested with mocked SMTP: no credentials, auth failure
  and network error give `False`; success gives `True`.
- **yfinance log noise silenced** (`core/pipeline.py`), both from yfinance
  1.7.0, not our code:
  - `sort_index(inplace=True)` deprecation (pandas 3.1, `yfinance/utils.py`):
    **8,086** copies in the live container's log since 27 Oct. Ignored by a
    filter scoped to `module="yfinance"` on that message only — the same
    deprecation raised from our code still shows (tested both ways).
  - `TzCache ... File exists` was **not just noise**: yfinance creates its
    cache folder with a non-idempotent `makedirs`, parallel download threads
    race on it on the first run after a container start, and the loser
    **disables the tz cache for the rest of the process** — extra Yahoo
    lookups every run until restart. Fixed by creating the folder and calling
    `yf.set_tz_cache_location` at import, before any thread. Tested with a
    fresh folder and 16 concurrent threads: all got the real cache.
- **`SCHEDULER_ENABLED`** (`backend/api.py`, default `true`, so the live VM
  is unchanged). `false` skips the 09:15/15:30 jobs; the scheduler still
  starts so `/api/status` keeps its shape and manual runs still work. The lab
  now sets it instead of DN-27's `add_job` monkeypatch, and runs the image's
  own CMD. Startup log: `Scheduler started with no jobs — SCHEDULER_ENABLED=false`.
- **CI builds `alt-approach` too, SHA tag only.** Correction to DN-27: CI
  already tagged `:<sha>` on every `master` build (24 tags in ghcr); the real
  gap was that branch commits never got an image. Now `master` → `:latest` +
  `:<sha>`, `alt-approach` → `:<sha>` only. Docs, `*.md` and `deploy/k8s/`
  changes no longer trigger a build. First branch build `672b285`, run
  `40725373944`; `:latest` verified unmoved (backend still `26785ec5`, what
  the live VM runs).
- **Lab pinned to `672b285`** via kustomize `images:`, `IfNotPresent`
  instead of `Always`. So the lab now has today's email and yfinance fixes.
  The 894 MB backend image took **5 min** to pull on the lab VM — the
  rollout's default timeouts are too short for a fresh SHA; allow ~6 min.

- **Kubernetes plan written down** — [`docs/k8s/PLAN.md`](k8s/PLAN.md)
  (`ee7e00e`). The cluster is a **learning lab** for now; production is
  revisited before 2027-01-23.
- **Plan step 1 done: CronJobs start the lab's scheduled runs** (`7f424e6`,
  lab pinned in `a8d44ce`). New `POST /internal/run`, bearer token
  `INTERNAL_TRIGGER_TOKEN`, outside `/api/` so nginx never forwards it, and
  **404 while the token is unset — the live VM's case**. Two CronJobs
  (09:15, 15:30 IST) POST to it with `email=false`; the token is in its own
  Secret `stockradar-internal`. `_verify_security.py` 50/50 (10 new).
  On the lab: public URL → nginx 405, in-cluster without token → 401, a Job
  from the 09:15 CronJob → accepted, run 3 saved with `email_sent=0` in 8m15s (universe 1,806, Tier 2 400/400). The lab's run 2 from 27 Oct reads `email_sent=1` with no Gmail credentials — the bug fixed in `da1f469`, caught in the data. Design and the reasons
  behind each choice are in the plan.

### Found
- Git Bash `curl` on this laptop returns `000` (exit 23/43) whenever `-o` or
  `-w` is used, although the request succeeds. Probe with `curl -sI` instead.

### Open
- Region move + billing upgrade before 2027-01-23.
- Kubernetes plan now written down: [`docs/k8s/PLAN.md`](k8s/PLAN.md). The
  cluster is a **learning lab** for now (production revisited before
  2027-01-23). Step 1 (CronJob) done; next: a shared run lock, then lab
  hardening.
- Lab VM `stockradar-k8s` left **running** (~₹80/day).

---

## 2026-10-27

Started the Kubernetes track on a new VM, ran the app there, and the first lab
run exposed a bug in yesterday's DN-24 fix that would have shrunk the live
09:15 run to ~350 stocks. Fixed and deployed before the run. Work was done
between ~00:30 and ~02:05 IST.

### Shipped
| Commit | What |
|---|---|
| — | **New VM `stockradar-k8s`** (`e2-medium`, 2 vCPU / 4 GB, 40 GB `pd-balanced`, Ubuntu 24.04, `asia-south1-c`), on trial credit. Tailscale `100.78.101.61` / `stockradar-k8s.tail7679a0.ts.net`; k3s `v1.36.5+k3s1` (single node, Traefik + local-path) |
| `7731acd` | `deploy/k8s/lab/` — Kustomize manifests: backend (1 replica, `Recreate`, 5 Gi local-path PVC), frontend (2 replicas), Traefik ingress, namespace `stockradar` |
| `cff2b5f` | Lenient backend probes (liveness 10 × 30 s) so a CPU-bound run isn't restarted mid-way |
| `8d5ede0` | **Fix:** quote supplementary symbols from the last row that has a Close (see Found) |
| `8916899` | Merged to `master`; CI run `40394708363` green; **live VM backend updated ~01:58 IST** (image `26785ec5`) — fix confirmed in the container, 09:15/15:30 jobs armed, public health OK, `/auth/me` 401. Frontend not restarted |

Lab access: `https://stockradar-k8s.tail7679a0.ts.net` (tailnet only, via
`tailscale serve` → Traefik :80). Laptop `kubectl` v1.37.1 (winget) with
`~/.kube/config` context `stockradar-k8s`; Docker Desktop's v1.34 is shadowed
by `~/bin/kubectl` (Git Bash) and an alias in the PowerShell profile. Google
login: added the lab redirect URI to the OAuth client, which lives in GCP
project **`sigma-sector-481906-p8`**, not `stock-radar-512711` (a client ID
starts with its owning project's number).

### Found
- **DN-24 bug: the Yahoo supplement collapsed to 4 symbols.** Multi-ticker
  `yf.download` now ends each frame with a row that has Volume but a **NaN
  Close** (here: 26 Oct, fetched at 01:30 IST). `_quote_from_history` read that
  row and returned `None`, so 1,450 downloaded histories gave 4 quotes and the
  universe was 357 instead of 2,000. DN-24's 100-symbol check passed because
  it ran in daytime, when the last row was complete. Fix drops NaN-Close rows
  first: 10-symbol live check 0/10 → 10/10. Side effect: when the newest row
  is blank, the quote is one session old for supplement symbols.
- **The live VM never ran with the bug.** It was deployed 22:03 on 26 Oct and
  fixed ~01:58 on 27 Oct, with no scheduled run in between.
- **"Email sent" is logged unconditionally.** `send_gmail` swallows SMTP
  errors and reports via `print` (buffered in the container), so the log
  claimed an email for the lab run although the pod has no Gmail credentials.
  Checked inside the pod: no `GMAIL_*` vars, no `/app/.env`. Not fixed.
- Lab run (01:30–01:37 IST, 357-symbol universe): 7m17s, peak 345 Mi, no
  restarts. **Not comparable** with the VM's 39 min because of the bug above.
- **Full lab run with the fix (02:07–02:15 IST) confirms it end to end** on
  the image the live VM now runs: Yahoo quotes 1,453/1,647, universe 1,806,
  Tier 1 1,797, Tier 2 400/400, `FII/DII window has 1 of 3`. **7m40s**, peak
  325 Mi, no restarts. 1,806 rather than 2,000 is DN-24's < 60-row skip, not a
  loss: Tier 2 still gets its full 400. One `database is locked` for
  `SHRADDHA.NS` came from yfinance's own sqlite cache; the run carried on.
- NSE (live quotes, bhavcopy, FII/DII) answers from the GCP VM's address —
  it wasn't certain a cloud IP would be allowed.
- k3s's API (6443) listens on all interfaces. The GCP default firewall blocks
  it publicly (checked: timeout on the external IP; `401` over Tailscale), but
  `default-allow-internal` lets other VMs in the VPC reach it. Accepted for a lab.
- Traefik's Helm install fails twice on first boot, then succeeds — normal.

### `e2-micro` (live) vs `e2-medium` (lab)
Not like-for-like yet: the live number is the old code (duplicate download),
at market open, from an IP Yahoo already sees twice a day; the lab ran at
2 AM from a fresh IP. Today's 09:15 run gives the fair micro number.

| | `e2-micro` | `e2-medium` |
|---|---|---|
| Sustained CPU | 0.25 vCPU (bursts to 2, briefly) | 1 vCPU (bursts to 2) |
| Memory | 1 GB + 2 GB swap | 4 GB |
| ~Cost, Mumbai | ~$7–8/mo (~₹650) | ~$27–30/mo (~₹2,400) |
| Free after the trial | yes, in a US region | no |

| Stage | Live 26 Oct (old code) | Lab 27 Oct (fixed) | Speed-up |
|---|---|---|---|
| Yahoo 5d quotes (duplicate, now removed) | 10m08s | — | removed by DN-24 |
| Yahoo 1y histories | 13m48s | 3m25s + 0m47s | ~3× |
| Tier 1 scoring (CPU-bound) | 4m34s | 0m33s | **~8×** |
| Tier 2, top 400 | 7m58s | 2m16s | ~3.5× |
| **Total** | **38m55s** | **7m40s** | ~5× |

The 40-minute run outlasts the micro's burst credits, after which it is held to
0.25 vCPU. That's why CPU-bound Tier 1 shows the largest gap, while
the network-bound stages gain less. Expected micro time with DN-24: **~25–30
min** (estimate). Peak memory 325 Mi, so 4 GB is far more than needed.
Options if speed matters: `e2-small` (0.5 vCPU, 2 GB, ~₹1,250/mo) as a middle
step, or run the analysis on the k8s cluster. Decision deferred until the
09:15 number is in. Keep the micro if 25–30 min is acceptable, since it can be
free after the region move.

### <a id="dn-26"></a>DN-26 — Kubernetes on a separate k3s lab VM
The user's rule: **don't disturb the live deployment, its scheduler or its
analysis** until the Kubernetes setup is complete. So the cluster gets its own
VM, nothing project-wide changes (no firewall, network or IAM edits), and it is
reachable only over the tailnet (`tailscale serve`, never Funnel).

k3s on one `e2-medium` rather than GKE Autopilot: the same manifests, no
control-plane or load-balancer charge, and 4 GB is enough room for a run
without swap. About ₹2,300/month of trial credit; stopping the VM leaves only
the disk charge. Scaling the backend still waits on Phase 0 of the plan: move
the scheduler out to a CronJob and the shared tables to Postgres. DuckDB's
single writer and the in-process APScheduler both forbid a second replica.

### <a id="dn-27"></a>DN-27 — Lab backend: scheduler stripped, no Gmail secret
`api.py` has no switch for the scheduler. The lab overrides the container
command to replace `BaseScheduler.add_job` with a no-op before importing the
app, so it starts with `jobs: []` (checked in the log after every restart).
This avoids a code change and, more importantly, a custom image: CI tags only
`:latest`, the tag the live VM pulls. The secret has OIDC + session + the
allow-list only, so even a manual lab run can't email. Lab-only; the real fix
is a `SCHEDULER_ENABLED` flag or the CronJob split.

### Open
- **Check 09:15 on the live VM** — the first run with all three fixes:
  `Yahoo quotes from history` should be ~1,400+/1,647, universe ~2,000; run
  time vs the ~29 min estimate; `FII/DII window has N of 3`.
- Compare the 09:15 micro time with the lab's 7m40s, then decide on the
  machine size (keep micro / `e2-small` / analysis on k8s).
- **Tailscale key expiry** for `stockradar-k8s` (expires 2027-04-24) — disable
  in the admin console. The user's action.
- `alt-approach` notes commit for this entry needs pushing; `master` lags by it.
- Phase 0 of the Kubernetes plan (scheduler → CronJob, shared tables →
  Postgres, run lock) when the user wants to continue.
- Make "Email sent" reflect the real outcome (have `send_gmail` return a bool).

---

## 2026-10-26

First weekday on the GCP VM. Verified the scheduler, found the VM is billed
(but covered by trial credit), sped up the run, and fixed a silent
institutional-score bug that turned up while mapping the pipeline.

### Shipped
| Commit | What |
|---|---|
| `0634c41` | Single Yahoo history download per run (DN-24) |
| `2edeac6` | FII/DII stored each run so the 3-day window is real (DN-25) |
| `726bb3d` | Merged to `master`; CI build green; **deployed to the VM 22:03 IST** (image `589df4c4`) — both fixes confirmed in the container, 09:15/15:30 jobs re-armed, public health OK, `/auth/me` 401 |
| `9d4317d` | Architecture diagram added as [`docs/ARCHITECTURE.html`](ARCHITECTURE.html) |
| `48c6fb2` | Merged `alt-approach` → `master` (docs only: today's notes + the diagram) and pushed. CI rebuilt the images (run `40378066400`) with no code change, so the VM was left as is |

Also: an architecture map of the pipeline (sources → stages → stores →
feedback loop, with measured timings). The repo copy is
[`docs/ARCHITECTURE.html`](ARCHITECTURE.html): one self-contained file, so open
it in a browser (GitHub shows the source). Both fixes are marked deployed. The
same page is also published as a private claude.ai page:
https://claude.ai/artifact/1ruFdmZBtBH8hDbp6m5dmi. Keep the two in step when
the pipeline changes.

### Found
- **Both scheduled runs fired on time on the VM** — 09:15:02 (finished
  09:53:57) and 15:30:02 (finished 16:05:37), 400/400 Tier-2, email sent.
  **The July sleep-freeze thread is closed**: a VM doesn't sleep, so
  `ec4c043`'s nudge is no longer load-bearing.
- **The VM is in `asia-south1-c` (Mumbai), outside the always-free regions.**
  `e2-micro` and `pd-standard` are correct, but free only in three US regions.
  Billing console: **free-trial account**, ₹34.11 spent in ~1.5 days, all
  covered by credit (₹28,768 left, 89 days). When the trial ends (~**23 Jan
  2027**) Google *stops every trial resource* unless the account is upgraded —
  so the site goes down that day regardless of region. Also: Google requires
  account verification by **22 Feb 2027**.
- **Where the 39 minutes went** (09:15 run): Yahoo 5d quotes 10m08s, Tier-1
  1y download 13m48s, Tier-1 scoring 4m34s, Tier 2 7m58s, rest ~2 min. The 5d
  pass fetched the same 1,698 symbols Tier 1 then fetched again for a year.
- **On the VM each 100-symbol Yahoo batch takes 70–80 s; on the laptop ~5 s.**
  The `e2-micro` (shared 0.25 vCPU sustained) is now the dominant cost, not
  the code. Memory is fine: 426 Mi of 2 GB swap in use.
- **The "3-day" FII/DII flow was one day.** `raw_fii_dii` is written only by
  `run_full_collection()`, which the modular pipeline never calls. On the VM
  the table was empty, so the sum fell back to today alone — the 09:15 log
  shows FII net 888 and FII_3d 888. Same class of bug as DN-01: a producer
  and consumer that nothing cross-checks.
- **NSE's FII/DII endpoint serves the previous session in the morning**; each
  record carries its own `date`. Labelling with `date.today()` would have
  shifted the window by a day.
- **Eight lake tables are created but never written**: `raw_options`,
  `raw_options_summary`, `raw_news`, `raw_macro`, `raw_fundamentals`,
  `feature_snapshots`, `backtest_runs`, `alert_history`. Harmless at runtime,
  misleading to read. Not acted on.
- Access notes: `gcloud` auth had expired (re-login needed); the project is
  `stock-radar-512711` (default config points at `mern-378315`); the SSH user
  isn't in the `docker` group, so VM docker commands need `sudo`.

### <a id="dn-24"></a>DN-24 — One Yahoo history download per run
Symbol resolution now fetches the **1y** history for the supplementary symbols
and derives each quote from the last two rows; Tier 1 reuses those frames and
only downloads the ~300 NSE-live symbols. ~37 bulk batches → ~21, ~45% less
Yahoo volume — which also matters because Yahoo throttling is cumulative.
Estimated run time ~39 → ~29 min, **unverified until a real VM run**.

Dropped with it: the `fast_info` enrichment (it only ran for symbols missing
from the bulk download, which Tier 1 can't screen anyway). Symbols with < 60
rows of history now get no quote instead of being dropped at Tier 1 — same
analysed set, smaller `known_symbols`. The 30 s-cooldown throttling retry moved
into `_bulk_download_histories` so it isn't lost.

Verified: 100 random symbols, old 5d path vs new — 0 mismatches across 7 quote
fields; the 13 the new path skips all have < 60 rows. Reduced end-to-end run
(500-symbol universe, 20 deep) on a scratch lake.

### <a id="dn-25"></a>DN-25 — Store FII/DII every run, keyed by trading date
`_resolve_fii_dii_3d` now fetches the latest flows once per run, upserts them,
then sums the last 3 stored days. Rows are keyed by the date NSE reports. The
`fii_net` comparison heuristic is gone; the date primary key makes reruns
idempotent. Tested on a scratch lake: rolling sums over 4 simulated days,
same-day rerun not double-counted, NSE outage falls back to stored days, live
fetch stored under 26 Oct.

**Scores will shift.** The institutional factor now sees three days, and the
FII-selling/DII-buying divergence flag becomes meaningful (true on today's
live data). The window fills over the first 3 trading days after deploy.

### Open
- **Check Tuesday 09:15**, the first run with both fixes: run time vs the
  ~29 min estimate, and the "FII/DII window has N of 3" log line.
- VM deploy gotcha: the compose dir is under `/home/vinnu_smath333`, which
  the gcloud SSH user can't enter — run compose via `sudo bash -c "cd … && …"`.
- **Before ~23 Jan 2027**: upgrade the billing account *and* move the VM to a
  US free region in the same step (keep the `stockradar` tailnet name so the
  URL survives). Doing it earlier gains nothing while credit pays.
- **Account verification by 22 Feb 2027** — the user's action, in the console.
- ~~The 8 never-written lake tables~~ — 7 removed from the schema 2026-11-06; `raw_options_summary` kept (manual CLI writes it).

---

## 2026-10-25

### Shipped
- `e7d2237` — closed the secrets thread; design doc marked Phases 1–5 complete.
- `backend/_verify_gmail.py` (committed `b6e8178` late on the 24th) used to
  confirm SMTP auth and that both worktree `.env` files match, without printing
  the secret.

### Found
- **The July "rotate the Gmail password" item rested on a wrong premise.**
  Auditing git instead of the notes showed the exposed credential was
  **hardcoded at `Analyzer.py:59`**, never in an env file — `.env.nas.example`
  only ever held placeholders. It is reachable in **13 commits on both
  `origin/master` and `origin/alt-approach`**.
- **The live password was never committed.** `git log -S` finds no trace on
  either spacing variant, so it had already been rotated at some earlier point.
  There was nothing to rotate.

### <a id="dn-13"></a>DN-13 — Revoke, don't rotate; decline the history rewrite
Revoked the leaked app password in Google and left the live one alone, since the
live one was never exposed. Verified afterwards that the revocation didn't
disturb it.

Declined rewriting history (`git filter-repo` + force-push both branches) to
scrub the dead string. A **revoked** credential in history is noise, not
exposure, and the rewrite is disruptive for no security gain. Revisit only if
the repo should be clean for its own sake.

### <a id="dn-14"></a>DN-14 — Keep daily notes in the repo
Started this file. It lives in the repo rather than in assistant memory so it
is version-controlled and travels with the project; `CLAUDE.md` tells future
sessions to read it at the start and append at the end. Motivated by two cases
*that same day* where stale notes actively misled the work: the regime
collector was recorded as a failing VIX fetch when it was key drift, and the
Gmail item rested on a wrong premise about where the credential leaked.

---

## 2026-10-25 (later) — deployment setup

Started deploying frontend + backend. Nothing is deployed yet; this is the
repo-side groundwork plus the architecture decisions.

### Shipped
- `539349c` — `docker-compose.cloud.yml`, `Caddyfile`, `docs/DEPLOYMENT.md`,
  cloud section in `.env.example`, and a `Dockerfile.backend` fix.

### Found
- **The container would have crashed on first boot.** `Dockerfile.backend` ran
  `uvicorn backend.api:app` from `/app`, but `api.py` imports its siblings bare
  (`from auth import ...`), which only resolves with `backend/` on `sys.path`.
  Reproduced it — `ModuleNotFoundError: No module named 'auth'` — and fixed it
  by launching from `backend/`, as the local run and `CLAUDE.md` already
  describe. **Broken since Phase 1**; never noticed because the NAS deployment
  was never run with the auth code. Would have surfaced on the instance as an
  instant crashloop, easily misattributed to Oracle networking.
- **Google will not accept the obvious deployment.** Redirect URIs must be
  HTTPS and must not be raw IPs — localhost is the only exemption. So a
  LAN-only NAS deployment cannot use Google OIDC at all, and a bare cloud IP
  is equally unusable. TLS on a real hostname is mandatory, which drove
  DN-16 and DN-18.
- **The published images are unusable for this.** CI builds **amd64 only** and
  triggers only on `master` — so the ghcr images are both the wrong
  architecture for Ampere ARM64 and contain none of the OIDC code.

### <a id="dn-15"></a>DN-15 — Oracle Always Free over AWS Free Tier
AWS's EC2 free tier is 12 months and its micro instances are ~1 GB RAM; a
2,000-symbol pandas/yfinance run would very likely exhaust that, and the clock
runs out regardless. Oracle's Always Free Ampere allowance (up to 4 OCPU /
24 GB) is indefinite and comfortably sized. Caveat recorded in the runbook: A1
capacity is frequently exhausted, and the AMD micro fallback is 1 GB and not a
substitute.

### <a id="dn-16"></a>DN-16 — One HTTPS origin behind Caddy; no split Vercel frontend
nginx already serves the SPA and proxies `/api` and `/auth`, so putting Caddy
in front for TLS keeps everything on a single origin: `SameSite=lax`, no CORS,
one redirect URI. A Vercel frontend would be a *different site* from the
backend, forcing `SameSite=none` + `Secure` plus a CORS allow-list — more
moving parts and a weaker cookie posture for no benefit. **This makes Vercel
redundant for this project.** Caddy over nginx+certbot purely for automatic
ACME including renewal.

### <a id="dn-17"></a>DN-17 — Build on the instance, don't pull from ghcr
Sidesteps both CI problems at once (amd64-only, master-only) with no workflow
changes and no QEMU. `python:3.11-slim` is multi-arch and numpy/pandas/duckdb
all ship aarch64 wheels, so nothing compiles. Publishing multi-arch images
from CI is a sensible follow-up but a slow one — emulated ARM builds of a
pandas image are expensive — so it should not block the first deploy.

### <a id="dn-18"></a>DN-18 — DuckDNS for the hostname; reserve the Oracle IP
No domain owned, and the deployment needs one. `yourname.duckdns.org` is free
and satisfies Google's public-suffix rule either way: if `duckdns.org` is a PSL
entry that is the suffix, otherwise the suffix is `.org`. Confirmed by
homelab setups running Google OAuth against DuckDNS in practice; the failures
reported there are `redirect_uri_mismatch`, an exact-string issue, not domain
rejection.

Paired requirement: **reserve the Oracle public IP** (free). The default is
ephemeral and changes on stop/start, which would silently break DNS *and* the
registered redirect URI.

### <a id="dn-19"></a>DN-19 — Oracle signup blocked; Tailscale Funnel as the near-term host
Oracle rejected the account creation (a common failure for Indian signups,
usually at card verification). Reviewed the alternatives with current terms
checked rather than from memory:

- **GCP always-free `e2-micro`** — confirmed still free indefinitely, but 1 GB
  RAM and free *only* in `us-west1`/`us-central1`/`us-east1`; the free disk
  allowance is `pd-standard`, while new VMs often default to the billable
  `pd-balanced`. It is **x86_64**, which means the existing amd64 CI images
  would work — dispatching the workflow against `alt-approach` would produce
  usable images and avoid an `npm`/Vite build on a 1 GB box.
- **Hetzner** — my earlier €3.79 figure was **stale**; prices rose through 2026
  and CX22 is being retired in favour of CX23 at roughly €4.29/mo ex-VAT.
- **Tailscale Funnel** — free, and the only option that needs **no payment
  method at all**, which matters because the thing that blocked Oracle would
  likely block GCP/AWS/Hetzner too.

Chose Funnel now, cloud later. It also *simplifies* the stack: Funnel
terminates TLS with a real `*.ts.net` certificate, so Caddy, ACME, open
firewall ports and the DNS record all drop out, and it works behind CGNAT —
the exact problem that made the home-IP idea unworkable.

**Accepted trade-off, flagged and confirmed:** no always-on hardware is
available, so this runs on the laptop. The site is down while the machine
sleeps, and APScheduler timers freeze with it — so scheduled 09:15/15:30 runs
stay best-effort until a cloud host exists. That is the same limitation
`ec4c043` exists to mitigate.

`docker-compose.funnel.yml` binds the frontend to **127.0.0.1 only**, so
nothing is reachable until `tailscale funnel` is explicitly started, and the
dashboard is never exposed to whatever local network the laptop joins next.
`TRUST_PROXY_HEADERS` defaults to **off** here because Funnel's
`X-Forwarded-For` behaviour is unverified for this project; the runbook says to
check `audit.log` after a login and flip it on only if a real client IP appears.

---

## 2026-10-25 (evening) — first live deployment

**StockRadar is deployed and publicly reachable** at
`https://laptop-svtk11i1.tail7679a0.ts.net`, behind Google login, over TLS.
First time the project has run anywhere but localhost.

### Verified end to end
Public `/api/health` → `{"status":"ok"}` from an external vantage point (not
just locally, which would have proved nothing — MagicDNS resolves the hostname
to the tailnet IP from this machine, so a local curl never tests the public
path). Valid Tailscale certificate. `/auth/me` → 401 publicly. Real Google
login through Funnel → dashboard. CSRF-protected `/api/trigger` → a full
400-stock run in 203 s, email sent, `BEARISH / 16.86 / −0.39` persisted.
Security headers including HSTS survived the Funnel → nginx → backend chain.

### Found
- **No `.dockerignore` existed.** `Dockerfile.backend` builds with the project
  root as context and does `COPY . .`, so the real `.env` — OIDC client
  secret, Gmail app password, `SESSION_SECRET` — plus the full `.git` history
  would have been baked into an image layer, where `docker history` exposes it
  and any push carries it. Caught before the first build. Context 257 → 108 MB.
  The published ghcr images are unaffected by the `.env` part (CI has no
  `.env`) but do contain `.git`.
- **Port 8080 was occupied by `TNSLSNR`** — the local Oracle Database listener,
  which serves an HTTP endpoint there by default. Moved to 8088. The first
  `up` silently created the frontend with *no* port mapping rather than
  failing, so an early health check was actually hitting Oracle's 404 page and
  looked like a working stack.
- **Rate-limit settings never reached the container.** `RATE_LIMIT_*` are
  documented as tunable in `.env.example`, but neither compose file passed them
  through — editing `.env` silently did nothing and the defaults always
  applied. Now wired in both.

### <a id="dn-20"></a>DN-20 — Trust `X-Forwarded-For` behind Funnel, on evidence
Shipped with `TRUST_PROXY_HEADERS=false` because the behaviour was unverified.
Tested it rather than leaving it to assumption:

| Condition | `ip=` recorded |
|---|---|
| trust off | `172.19.0.3` — the nginx container; every caller in one bucket |
| trust on | a real public client IPv6 — so Funnel *does* forward the header |
| trust on + forged `X-Forwarded-For: 203.0.113.99` | the **real** address, not the forged one |

The third row is the one that matters. nginx appends with
`$proxy_add_x_forwarded_for`, so a client-supplied header would normally end up
left-most and attacker-controlled — which is exactly why the limiter does not
trust it by default. But Tailscale **overwrites** the header rather than
appending, so the forged value never survives. Combined with the backend
publishing no port — the only path in is Funnel → nginx → backend — trusting
it is safe, and it buys genuine per-client rate limiting instead of one shared
anonymous bucket.

Caveat recorded honestly: the spoofing attempt was made over the tailnet route,
not from a genuinely external host. The same Tailscale proxy terminates both,
so it very likely holds publicly, but that specific case is untested.

### Open at the time
Uptime was laptop-bound; the GCP move (below) fixed it the same evening.

---

## 2026-10-25 (night) — moved to GCP, laptop decommissioned

**Now running always-on at `https://stockradar.tail7679a0.ts.net`** on a GCP
`e2-micro`. The laptop deployment is shut down; one scheduler, one host.

### <a id="dn-21"></a>DN-21 — GCP `e2-micro` + Funnel, not Caddy
Oracle signup stayed blocked, so GCP always-free became the host. Kept
**Tailscale Funnel on the VM** rather than switching to the Caddy/Let's Encrypt
path built earlier: no certificates to issue, no DNS record, no inbound
firewall ports, and `docker-compose.funnel.yml` works unchanged. Only
`APP_DOMAIN` differed, plus one more redirect URI. The Caddy path stays in the
repo as Part 3, now worth using only for a custom domain — the one thing
Funnel cannot do (it serves `*.ts.net` exclusively; the tailnet name can be
renamed but only to Tailscale-generated word pairs, not chosen text).

Free-tier settings that silently bill if wrong, all documented in the runbook:
region (free only in three US regions), `pd-standard` not the default
`pd-balanced`, snapshot backups off. Measured egress too — `/api/latest` is
568 KB raw but **70 KB gzipped**, so a dashboard poll is ~80 KB and the 1 GB
monthly free egress covers ~100 hours of open dashboard.

### <a id="dn-22"></a>DN-22 — Pull images; `TIER2_WORKERS=4` + 2 GB swap
`free -h` on the idle VM showed only **~467 Mi available** — Ubuntu, Docker and
the GCP agents take half the gigabyte before anything of ours runs. `npm ci`
plus a Vite build wants 500 MB–1 GB, and an OOM there surfaces as a bare
`killed` with nothing mentioning memory. So `docker-compose.pull.yml` pulls the
amd64 CI images instead (`e2-micro` is x86_64, so they fit) — published from
`alt-approach` via `workflow_dispatch`, since CI only builds on `master` where
no auth code lives.

Tuning validated against a real run rather than guessed:

| Metric | Laptop (16 workers) | GCP (4 workers) |
|---|---|---|
| Tier 2, 400 symbols | 203 s | **643 s** (1.61 s/symbol) |
| Deadline used | — | ~24% of the 45 min budget |
| Peak swap | — | **361 Mi** of 2 GB |

No OOM, no truncation, email sent. Swap absorbed the overshoot — without it
this would have been an OOM kill. Keeping 4 workers: the run is already fast
enough, so more workers would only add memory pressure.

### Also
- **The sleep-freeze problem is now moot.** `ec4c043` exists because a sleeping
  laptop froze APScheduler's timers. A VM does not sleep, and the container
  runs `TZ=Asia/Kolkata`, so 09:15/15:30 IST mean what they say. Tomorrow's
  09:15 is the first genuinely reliable scheduled run this project has had.
- Verified the handover from outside: the old laptop hostname now 404s and the
  GCP one serves. The laptop's `backend_data` volume was **retained**, not
  deleted.
- **DN-20 confirmed on GCP too** (not just assumed): `audit.log` records real
  client addresses — the laptop's tailnet IP for tailnet-routed logins and the
  home public IP for one that came through Funnel's public path. No
  Docker-internal `172.x.x.x`, so `TRUST_PROXY_HEADERS=true` is right here.
- **The audit trail paid for itself on day one.** Four
  `login.rejected reason=not_allowed` entries preceded the first successful
  login — Google authenticated fine but the email was not on the allow-list,
  because the first `.env` written on the VM had `ALLOWED_EMAILS` /
  `RECIPIENT_EMAIL` wrong. Diagnosed retroactively from a log written before
  anyone knew to look. Worth remembering that this same line, with an email
  that is *not* ours, is the signal that someone is probing.

### <a id="dn-23"></a>DN-23 — Phase 6: merged to `master`
Done the same night, once the always-on host existed. DN-12 had deferred this
for want of a production backend; that reason was gone.

The merge was clean despite the regime fix existing as **two** commits — the
original `f8dd8bc` on `alt-approach` and the cherry-pick `871686b` on `master`
(DN-10). Git's three-way merge resolved the duplicate without conflict, and
the merged tree hashes **identical** to `alt-approach` (`1b54661`), so both
branches now carry the same content via different history. Security suite
40/40 on `master` afterwards.

*(Lint "failed" on `master` only because that worktree has no `node_modules` —
`eslint` was not installed there. Identical tree to the branch where it passes,
so it was not worth installing 300 packages to re-prove.)*

**What this changes:** `master`'s ghcr images now contain the auth code. Until
now `:latest` was the *unauthenticated* build, which made
`docker-compose.pull.yml` depend on a manual `workflow_dispatch` against
`alt-approach`. It can now pull from `master` normally.

**What it does not fix:** the Vercel deployment. It rebuilds and will serve the
login-gated SPA, but its `VITE_API_URL` points at a placeholder backend, so it
shows the login or backend-unreachable screen. It was already non-functional
before — pointing at a backend that did not exist — so this is neither a
regression nor a fix. Making it work would mean pointing it at the GCP host,
which is cross-site and would need `SameSite=none` plus a CORS entry. Not
something to do incidentally; see DN-16 for why a split frontend is the worse
topology anyway.

### Open
- History on the VM starts at run 1 (fresh volume). The laptop's runs are in
  its retained Docker volume and the local `backend/data/stockradar.db`.
- CI still builds amd64-only and only from `master`. Fine for GCP; would need
  `platforms: linux/arm64` if a future host is ARM.
- DuckDNS record (`stockradar-vk.duckdns.org`) is unused on the Funnel path.
  Keep it for the cloud route; it currently points at a home Airtel IP.
- **Phase 6 becomes unblocked once this is proven.** DN-12 deferred the merge
  to `master` for want of a production backend; this deployment is that
  backend.
- Deploying moots the scheduler sleep-freeze problem — an always-on VM does not
  sleep, so the July nudge fix stops being load-bearing.
- Scheduler on the laptop is armed for **2026-10-26 09:15 IST** — still the one
  genuinely unverified thing in the project, and only meaningful if the laptop
  is awake then.

---

## 2026-10-24

A long session: fixed a months-old data bug, finished the OIDC workstream
through Phase 5, and swept ~3,240 lines of dead code.

### Shipped
| Commit | What |
|---|---|
| `f8dd8bc` | Regime collector fix |
| `eb3a056` | Phase 3 — frontend login, CSRF, CORS preflight fix |
| `9a758f1` | Phase 4 — security headers, rate limiting, `/docs` lockdown, audit trail |
| `f98a83c` | Dead-code sweep, −3,238 lines |
| `dce693e` | Phase 5 config — made the OIDC setup actually deployable |
| `22016a2` | Concluded the workstream for the current topology |
| `871686b` | Regime fix cherry-picked to `master` (deployed: Vercel + ghcr build #18, green) |

### Found
- **The regime collector was never a fetch failure.** The 2026-07-23 audit
  recorded it as a silently failing VIX/NIFTY fetch. The upstream Yahoo tickers
  were healthy the whole time: `_market_payload` read `india_vix`,
  `nifty_change_1d` and `regime_label`, **none of which
  `compute_regime_features()` emits**. Both lookups missed and fell back to
  defaults, hard-coding the payload to `NEUTRAL / None / 0.0` regardless of
  upstream health. Dead for months because nothing cross-checks producer and
  consumer.
- **A CORS preflight bug that only appeared once login worked.** The dashboard
  sends `Cache-Control: no-cache` on its polling GETs, making them non-simple
  requests; that header wasn't in `allow_headers`, so the preflight 400'd and
  the SPA showed an opaque "Network Error" *after* a successful login. Phase 2
  never caught it because every `/api/*` call was 401ing before CORS mattered —
  **auth bugs mask CORS bugs.**
- **nginx never proxied `/auth/`.** The OIDC endpoints live at the backend root,
  not under `/api`, so on the NAS they fell through to the SPA fallback and
  returned `index.html` with a **200**. Worse than failing: the dashboard would
  have read that as a successful `/auth/me` and treated an HTML page as an
  identity.
- **`docker-compose.nas.yml` passed no OIDC env at all** — the container would
  have booted with auth disabled, 503 on `/auth/*` and 401 everywhere, with no
  way in.
- **An "example" file was supplying production config.** `api.py` backfilled any
  key missing from `.env` out of `.env.nas.example` — gitignored, and holding
  real credentials.

### Decisions

#### <a id="dn-01"></a>DN-01 — Fix the regime payload at the consumer, and normalise the trend label
Pointed `_market_payload` at the keys `regime.py` actually emits, added the
missing `nifty_change_1d`, and mapped `BULL`/`BEAR` → `BULLISH`/`BEARISH` at the
payload boundary because the `runs` table, email template and dashboard badges
all speak the long form. Added warnings so a genuinely empty regime is no longer
silent. **If you add a key to the regime payload, add it on both sides.**

#### <a id="dn-02"></a>DN-02 — Market Pulse shows a 1-day change
The panel was labelled "NIFTY 50 · 5d" but fed a value intended to be 1-day.
Corrected the label rather than the value: a per-run snapshot wants a day change,
and the 5d/20d figures remain available in the nested `regime` dict.

#### <a id="dn-03"></a>DN-03 — CSRF compares the header against the session
Classic double-submit compares a cookie to a header. We compare the
`X-CSRF-Token` header against the **session** copy with
`secrets.compare_digest`. Strictly stronger: an attacker who can replay the
ambient cookie still cannot read the token from our origin, so they cannot
produce the header. The readable cookie is kept so the SPA can self-heal.

#### <a id="dn-04"></a>DN-04 — One code path for both topologies
Resolved the long-open D-4 question with no branch needed. Dev
(`:5173` → `:8000`) is cross-**origin** but same-**site** — SameSite ignores
port — so the default `SESSION_COOKIE_SAMESITE=lax` works as-is; CORS plus
`withCredentials` cover the origin difference. Only a genuinely cross-site
deployment needs `none` + `Secure`, and that is already env-driven.

#### <a id="dn-05"></a>DN-05 — Middleware order is load-bearing
Chain is `CORS → SecurityHeaders → NoCache → Session → RateLimit → routes`.
RateLimit must sit **inside** Session (it reads `request.session` to give a
logged-in user their own budget instead of one shared per NAT). CORS must be
**outermost** so a 401/403/429 from an inner middleware still carries CORS
headers — previously CORS was added first, making it innermost, so such errors
reached the browser as opaque network errors with the real status invisible.

#### <a id="dn-06"></a>DN-06 — `require_user` before `require_csrf`
FastAPI evaluates decorator-level `dependencies=[]` before parameter-level ones.
Moving `require_user` into the handler signature made anonymous callers get a
misleading 403 about a CSRF token instead of a 401 — which would also have
stopped the SPA redirecting an expired session to the login screen. Both stay in
`dependencies=[]`, in that order, and the verifier asserts it.

#### <a id="dn-07"></a>DN-07 — Hand-rolled rate limiter, not slowapi
The design doc allowed "slowapi **or equivalent**". PyPI was unreachable at the
time, but the call stands on its own: this is a single uvicorn process, exactly
the regime where slowapi's default in-memory backend works and no more. It would
have bought nothing while forcing a NAS image rebuild, and path-prefix rules
avoid decorating ten routes. Swap `_WINDOWS` for Redis behind the same
middleware boundary if this ever runs multiple workers.

#### <a id="dn-08"></a>DN-08 — Delete everything unreachable
Built an import graph from the real entry point and deleted all of it, including
`core/alerts/` and `backtest/engine.py` — fully built but never wired to
anything. Recoverable from git if ever wanted. **Kept** `check_status.py` and
`test_new_apis.py` (documented ad-hoc tools), every `__init__.py`, and all of
`index.css`: its classes are composed dynamically
(`badge ${trend.toLowerCase()}`), so static pruning would produce confident
false positives and break styling silently.

#### <a id="dn-09"></a>DN-09 — Keep `httpx` and the ML stack
`httpx` is a **runtime** dependency of Authlib's Starlette integration and is
never imported directly — a static scan flags it as unused, and removing it
would break login at runtime with lint and tests still green. Annotated it in
`requirements.txt` so the next sweep doesn't repeat the mistake. The
`redis`/`scikit-learn`/`xgboost`/`shap` block is kept deliberately: it is what
the queued factor re-weighting work needs.

#### <a id="dn-10"></a>DN-10 — Cherry-pick the regime fix to `master`
The fix is independent of the security work, so it shipped immediately rather
than waiting for the Phase 6 merge. Verified byte-identical by blob hash, not
just a clean apply.

#### <a id="dn-11"></a>DN-11 — `.env` is the single config source
Removed the `.env.nas.example` backfill. Everything it actually supplied
(`DEEP_ANALYSIS_COUNT`, `FUNDAMENTALS_CACHE_TTL_DAYS`) already had an identical
code default, so the change is behaviour-neutral. Added a committable,
placeholder-only `.env.example` with a tight `.gitignore` negation — verified
that `.env` and `.env.nas.example` are still refused by `git add`.

#### <a id="dn-12"></a>DN-12 — Defer Phase 6; `master` stays unauthenticated by choice
There is no production backend — everything runs on the laptop; NAS and Vercel
are aspirational. Merging would flip the deployed dashboard from "works,
unauthenticated" to "login screen that can never complete", trading a working
dashboard for no security gain. The design doc carries an ordered checklist to
resume once a reachable backend exists.

### Verification that day
Live Google login end to end in Chrome; `_verify_security.py` 40/40; all 31
remaining modules import; frontend lint clean and build 10.0s → 4.1s;
`build_email_body` reproduced a correct 137-line email from real run-47 data.

### Also
Runs 47 and 48 were the first to persist real regime data
(`BEARISH / 16.86 / −0.39`), confirming DN-01 end to end. Both were triggered
manually from the dashboard — the second was identified from the new audit log
within hours of it being built.

---

## Before 2026-10-24

Not reconstructed here — see `docs/security/OIDC-SECURITY-REQUIREMENTS.md`
section 10 for the Phase 1–2 record (2026-07-26/27), `CLAUDE.md` for the
data-source freshness audit (2026-07-23), and `git log` for the July pipeline
work.
