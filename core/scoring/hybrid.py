"""
Multi-Factor Scoring Engine
============================
Implements the weighted scoring model:

  Fundamentals       30%
  Technical Momentum 25%
  Institutional      15%
  Sentiment          10%
  Sector Strength    10%
  Risk Metrics       10%

Each factor returns a normalised score 0–100.
Final score = weighted sum * regime multiplier.
"""

from __future__ import annotations
import math
import logging
import re
from typing import Optional

log = logging.getLogger("stockradar.scoring")

# ── Factor Weights ─────────────────────────────────────────────────────────────
WEIGHTS = {
    "fundamental":   0.30,
    "technical":     0.25,
    "institutional": 0.15,
    "sentiment":     0.10,
    "sector":        0.10,
    "risk":          0.10,
}

# Regime multipliers applied to final score
REGIME_MULTIPLIER = {0: 0.85, 1: 1.00, 2: 1.10}   # Bear / Neutral / Bull


# ── Helper ─────────────────────────────────────────────────────────────────────

def _clamp(v: float, lo: float = 0, hi: float = 100) -> float:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return 50.0
    return max(lo, min(hi, v))


def _safe(v, default=0):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return default
    return v


# ── 1. Fundamental Score (0–100) ───────────────────────────────────────────────

def fundamental_score(fund: dict) -> tuple[float, list[str]]:
    """
    Score based on: ROE, ROCE, EPS growth, Revenue growth,
    Debt/Equity, FCF yield, P/E vs sector, promoter holding.
    Returns (score 0-100, list of reason strings).
    """
    score = 50.0
    reasons = []

    roe           = _safe(fund.get("roe"))
    roce          = _safe(fund.get("roce"))
    eps_growth    = _safe(fund.get("eps_growth_1y"))
    rev_growth    = _safe(fund.get("revenue_growth_1y"))
    de_ratio      = _safe(fund.get("debt_to_equity"), 100)
    fcf_yield     = _safe(fund.get("fcf_yield"))
    pe_ratio      = _safe(fund.get("pe_ratio"), 30)
    promoter_hold = _safe(fund.get("promoter_holding"), 50)

    # ROE
    if roe > 25:     score += 15; reasons.append(f"+15: ROE={roe:.1f}% (excellent)")
    elif roe > 18:   score += 8;  reasons.append(f"+8: ROE={roe:.1f}% (good)")
    elif roe > 12:   score += 3
    elif roe < 8:    score -= 8;  reasons.append(f"-8: ROE={roe:.1f}% (weak)")

    # EPS growth
    if eps_growth > 25:   score += 12; reasons.append(f"+12: EPS growth={eps_growth:.1f}%")
    elif eps_growth > 15: score += 7
    elif eps_growth > 5:  score += 3
    elif eps_growth < -10: score -= 10; reasons.append(f"-10: EPS decline={eps_growth:.1f}%")
    elif eps_growth < 0:  score -= 5

    # Revenue growth
    if rev_growth > 20:   score += 8; reasons.append(f"+8: Revenue growth={rev_growth:.1f}%")
    elif rev_growth > 10: score += 4
    elif rev_growth < -5: score -= 6
    elif rev_growth < 0:  score -= 3

    # Debt/Equity (lower is better)
    if de_ratio < 20:     score += 8; reasons.append(f"+8: Low D/E={de_ratio:.1f}% (clean balance sheet)")
    elif de_ratio < 50:   score += 3
    elif de_ratio > 150:  score -= 10; reasons.append(f"-10: High D/E={de_ratio:.1f}% (debt risk)")
    elif de_ratio > 100:  score -= 5

    # FCF yield
    if fcf_yield and fcf_yield > 5:   score += 5; reasons.append(f"+5: FCF yield={fcf_yield:.1f}%")
    elif fcf_yield and fcf_yield > 2: score += 2
    elif fcf_yield and fcf_yield < 0: score -= 5

    # P/E (relative scoring — high P/E reduces score unless growth justifies it)
    if pe_ratio > 0:
        if pe_ratio < 15:    score += 5
        elif pe_ratio < 25:  score += 2
        elif pe_ratio > 60:  score -= 8; reasons.append(f"-8: P/E={pe_ratio:.0f} (expensive)")
        elif pe_ratio > 40:  score -= 4

    # Promoter holding
    if promoter_hold > 60:    score += 5; reasons.append(f"+5: Promoter holding={promoter_hold:.1f}%")
    elif promoter_hold > 50:  score += 2
    elif promoter_hold < 25:  score -= 5

    return _clamp(score), reasons


# ── 2. Technical Score (0–100) ─────────────────────────────────────────────────

def technical_score(tech: dict) -> tuple[float, list[str]]:
    """
    Score based on: RSI, MACD, ADX, BB%, Stoch, ROC, SMA ratio,
    volume ratio, RS vs NIFTY, 52W breakout, HH/HL count.
    """
    score = 50.0
    reasons = []

    rsi           = _safe(tech.get("rsi"), 50)
    macd_hist     = _safe(tech.get("macd_hist"))
    adx           = _safe(tech.get("adx"), 20)
    bb_pct        = _safe(tech.get("bb_pct"), 0.5)
    stoch_k       = _safe(tech.get("stoch_k"), 50)
    roc_5d        = _safe(tech.get("roc_5d"))
    sma_ratio     = _safe(tech.get("sma_ratio_50_200"), 1.0)
    vol_ratio     = _safe(tech.get("volume_ratio"), 1.0)
    rs_nifty      = _safe(tech.get("rs_vs_nifty"), 100)
    is_breakout   = tech.get("is_52w_breakout", False)
    hh_hl         = _safe(tech.get("hh_hl_count"), 0)
    atr_pct       = _safe(tech.get("atr_pct"), 2)

    # RSI, Bollinger %B and Stochastic (mean-reversion) no longer score
    # (DN-43, user's call): three readings of one fact ("near a recent low",
    # up to +32), no measurable edge over 250 days (IC +0.002..+0.012), and
    # without them the DN-43 technical score tested slightly better at 10/20
    # sessions. They lifted falling stocks into BUY. Still shown as context.

    # MACD, 5-day ROC and weekly HH/HL no longer score (DN-43): over 250 days
    # of the liquid universe their points were wrong-signed vs next 5–20
    # session excess returns (MACD IC −0.015/−0.014/−0.022, t −2.0/−0.9/−3.0;
    # ROC −0.017..−0.012; HH/HL −0.011..−0.015). MACD's ±0.5 thresholds were
    # also in rupees, so they scaled with share price.

    # ADX (trend strength)
    if adx > 30 and sma_ratio > 1:   score += 10; reasons.append(f"+10: Strong uptrend (ADX={adx:.0f})")
    elif adx > 30 and sma_ratio < 1: score -= 10; reasons.append(f"-10: Strong downtrend (ADX={adx:.0f})")
    elif adx > 20 and sma_ratio > 1: score += 5
    elif adx > 20 and sma_ratio < 1: score -= 5

    # Golden/Death cross (SMA 50 vs 200)
    if sma_ratio > 1.02:   score += 8; reasons.append(f"+8: Golden cross (50>200 SMA)")
    elif sma_ratio > 1.0:  score += 3
    elif sma_ratio < 0.98: score -= 8
    elif sma_ratio < 1.0:  score -= 3

    # Volume
    if vol_ratio > 3:     score += 10; reasons.append(f"+10: Volume surge {vol_ratio:.1f}x avg")
    elif vol_ratio > 2:   score += 6
    elif vol_ratio > 1.5: score += 3
    elif vol_ratio < 0.5: score -= 5

    # Relative strength vs NIFTY
    if rs_nifty > 130:    score += 10; reasons.append(f"+10: RS={rs_nifty:.0f} (outperforming NIFTY 30%+)")
    elif rs_nifty > 110:  score += 5
    elif rs_nifty < 80:   score -= 8
    elif rs_nifty < 90:   score -= 4

    # 52-week breakout
    if is_breakout:
        score += 15; reasons.append("+15: Near 52W high + volume surge (breakout signal)")

    # High volatility penalty
    if atr_pct > 5:   score -= 5
    elif atr_pct > 3: score -= 2

    return _clamp(score), reasons


# ── 3. Institutional Score (0–100) ─────────────────────────────────────────────

def institutional_score(inst: dict) -> tuple[float, list[str]]:
    """
    Score based on stock-level inputs only: delivery %, OI buildup, PCR.

    Market-wide FII/DII flows were removed (DN-42): the same number for every
    stock cannot rank stocks — it only lifted or lowered the whole list
    together (+19 institutional for all on 2026-11-29), which is market
    timing. They remain in the market payload / email as context.
    """
    score = 50.0
    reasons = []

    delivery_pct  = _safe(inst.get("delivery_pct_5d"), 40)
    delivery_spike= inst.get("delivery_spike", False)
    pcr           = _safe(inst.get("pcr"), 1.0)
    oi_buildup    = inst.get("oi_buildup", False)
    max_pain_dist = _safe(inst.get("max_pain_dist"))   # % distance from max pain

    # Stock-level delivery % (quality of price move). Missing delivery arrives
    # as None and takes the neutral 40 above (DN-42) — it used to arrive as
    # 0.0 and draw "-8: Low delivery (speculative move)".
    if delivery_pct > 70:    score += 12; reasons.append(f"+12: Delivery %={delivery_pct:.0f}% (institutional accumulation)")
    elif delivery_pct > 55:  score += 6
    elif delivery_pct > 40:  score += 2
    elif delivery_pct < 25:  score -= 8; reasons.append(f"-8: Low delivery {delivery_pct:.0f}% (speculative move)")
    elif delivery_pct < 35:  score -= 4

    # Delivery spike (unusually high today vs avg)
    if delivery_spike:
        score += 8; reasons.append("+8: Delivery spike today (unusual institutional interest)")

    # PCR (Put/Call Ratio) — >1.2 bullish, <0.7 bearish
    if pcr > 1.4:    score += 10; reasons.append(f"+10: PCR={pcr:.2f} (very bullish options positioning)")
    elif pcr > 1.2:  score += 5
    elif pcr < 0.6:  score -= 10; reasons.append(f"-10: PCR={pcr:.2f} (bearish options positioning)")
    elif pcr < 0.8:  score -= 5

    # OI buildup (rising OI + rising price = bullish new longs)
    if oi_buildup:
        score += 8; reasons.append("+8: OI buildup with price rise (new long positions)")

    # Max pain proximity (price tends to gravitate toward max pain near expiry)
    if max_pain_dist and abs(max_pain_dist) < 3:
        score += 3   # near max pain — likely to stay in range

    return _clamp(score), reasons


# ── 4. Sentiment Score (0–100) ─────────────────────────────────────────────────

def sentiment_score(sent: dict) -> tuple[float, list[str]]:
    """Score based on FinBERT/VADER news score, event type, GDELT tone."""
    score = 50.0
    reasons = []

    news_avg    = _safe(sent.get("avg_score"))         # -1 to +1
    event_type  = sent.get("event_type")
    article_cnt = _safe(sent.get("article_count"))
    gdelt_tone  = _safe(sent.get("gdelt_tone"))

    # News sentiment
    if news_avg > 0.5:    score += 20; reasons.append(f"+20: Very positive news (score={news_avg:.2f})")
    elif news_avg > 0.25: score += 12; reasons.append(f"+12: Positive news coverage")
    elif news_avg > 0.1:  score += 6
    elif news_avg < -0.5: score -= 20; reasons.append(f"-20: Very negative news (score={news_avg:.2f})")
    elif news_avg < -0.25:score -= 12; reasons.append(f"-12: Negative news coverage")
    elif news_avg < -0.1: score -= 6

    # Event type boosts / penalties
    if event_type == "earnings":
        if news_avg > 0.2: score += 8; reasons.append("+8: Positive earnings event")
        elif news_avg < -0.2: score -= 10; reasons.append("-10: Negative earnings event")
    elif event_type == "ma":
        score += 8; reasons.append("+8: M&A activity detected")
    elif event_type == "regulatory":
        score -= 12; reasons.append("-12: Regulatory/legal risk detected")
    elif event_type == "fraud":
        score -= 20; reasons.append("-20: FRAUD / GOVERNANCE RISK detected")
    elif event_type == "policy":
        if news_avg > 0: score += 5
        else:            score -= 5

    # Coverage buzz (many articles = high attention)
    if article_cnt > 20:    score += 5
    elif article_cnt > 10:  score += 2
    elif article_cnt == 0:  score -= 3   # no news = uncertain

    # GDELT global tone
    if gdelt_tone:
        if gdelt_tone > 5:   score += 5
        elif gdelt_tone < -5: score -= 5

    return _clamp(score), reasons


# ── 5. Sector Score (0–100) ────────────────────────────────────────────────────

# Keyword rules over NSE's classification ("Information Technology / IT -
# Software / ..."). Whole words only: as substrings, "IT" matched "CapITal
# Markets" and "UtilITies", and "OIL" matched "BOILers". Harmless while
# industry was always empty (NSE dropped `meta`), wrong once it was filled.
_SECTOR_IT_PHARMA   = re.compile(r"\b(IT|Information Technology|Software|Pharma\w*|Consult\w*)\b", re.I)
_SECTOR_CRUDE_USERS = re.compile(r"\b(Auto\w*|FMCG|Fast Moving Consumer Goods|Aviation|Airlines?|Logistics)\b", re.I)
_SECTOR_CHEAP_CRUDE = re.compile(r"\b(Auto\w*|FMCG|Fast Moving Consumer Goods|Logistics)\b", re.I)
_SECTOR_EXPORTERS   = re.compile(r"\b(IT|Information Technology|Software|Pharma\w*|Export\w*)\b", re.I)
_SECTOR_IMPORTERS   = re.compile(r"\b(Oil|Import\w*|Refin\w*)\b", re.I)


def sector_score(market: dict, symbol_sector: str = "") -> tuple[float, list[str]]:
    """
    Score based on: sector momentum, market breadth, crude/USD impact.

    `sector_momentum` is the stock's sector index 1-month return minus NIFTY
    50's, in percentage points (None = no sector index → neutral).
    `crude_regime` / `usdinr_trend` are the strings `regime.py` emits —
    'RISING'/'STABLE'/'FALLING' and 'STRENGTHENING'/'WEAKENING'/'STABLE'.
    """
    score = 50.0
    reasons = []

    sector_momentum = _safe(market.get("sector_momentum"))  # pp vs NIFTY, 1 month
    breadth_pct     = _safe(market.get("breadth_pct"), 50)   # % NIFTY stocks above 200 SMA
    crude_regime    = str(market.get("crude_regime") or "STABLE").upper()
    usdinr_trend    = str(market.get("usdinr_trend") or "STABLE").upper()

    # Which index the momentum came from; "mapped" = derived from NSE's
    # sector/industry because NSE gave the stock no sectoral index (DN-37).
    index_name = market.get("sector_index")
    via = f", {index_name}{' mapped' if market.get('sector_index_derived') else ''}" if index_name else ""

    # Sector momentum (how sector is doing vs market)
    if sector_momentum > 3:    score += 15; reasons.append(f"+15: Sector beat NIFTY by {sector_momentum:.1f}pp (1m{via})")
    elif sector_momentum > 1:  score += 7;  reasons.append(f"+7: Sector beat NIFTY by {sector_momentum:.1f}pp (1m{via})")
    elif sector_momentum > 0:  score += 3
    elif sector_momentum < -3: score -= 15; reasons.append(f"-15: Sector lagged NIFTY by {-sector_momentum:.1f}pp (1m{via})")
    elif sector_momentum < -1: score -= 7;  reasons.append(f"-7: Sector lagged NIFTY by {-sector_momentum:.1f}pp (1m{via})")
    elif sector_momentum < 0:  score -= 3

    # Market breadth
    if breadth_pct > 70:    score += 8; reasons.append(f"+8: Strong breadth — {breadth_pct:.0f}% above 200SMA")
    elif breadth_pct > 55:  score += 3
    elif breadth_pct < 30:  score -= 10; reasons.append(f"-10: Weak breadth — only {breadth_pct:.0f}% above 200SMA")
    elif breadth_pct < 45:  score -= 5

    # Crude oil impact. The rules were written for price levels (>90 / <70);
    # the regime gives the 1-month direction (±5%), so the trend stands in:
    # RISING takes the high-crude branch, FALLING the low-crude one (DN-36).
    if crude_regime == "RISING":
        if _SECTOR_IT_PHARMA.search(symbol_sector):
            score += 5; reasons.append("+5: IT/Pharma less affected by rising crude")
        elif _SECTOR_CRUDE_USERS.search(symbol_sector):
            score -= 8; reasons.append("-8: Sector hurt by rising crude oil")
    elif crude_regime == "FALLING":
        if _SECTOR_CHEAP_CRUDE.search(symbol_sector):
            score += 5; reasons.append("+5: Sector helped by falling crude oil")

    # USD/INR impact — a weakening rupee (USD/INR up >0.5% in a month)
    # helps exporters and hurts importers
    if usdinr_trend == "WEAKENING":
        if _SECTOR_EXPORTERS.search(symbol_sector):
            score += 5; reasons.append("+5: Weakening rupee boosts IT/Pharma exports")
        elif _SECTOR_IMPORTERS.search(symbol_sector):
            score -= 5; reasons.append("-5: Weakening rupee raises import costs")

    return _clamp(score), reasons


# ── 6. Risk Score (0–100, higher = less risk) ──────────────────────────────────

def risk_score(stock: dict, fund: dict) -> tuple[float, list[str]]:
    """
    Score based on: liquidity, pledged shares, market cap, governance flags.
    High risk score = safer stock (counter-intuitive naming fixed below).
    """
    score = 70.0   # Start generous — risk penalty-only
    reasons = []
    disqualified = False
    dq_reasons: list[str] = []   # short, for the email's SELL rows

    adv_cr        = stock.get("avg_traded_value_cr")   # ₹ Cr/day, 20 sessions
    pledged_pct   = _safe(fund.get("pledged_pct"), 0)
    market_cap_cr = _safe(fund.get("market_cap_cr"), 1000)
    atr_pct       = _safe(stock.get("atr_pct"), 2)

    # Liquidity: average daily traded value (DN-41, cut-offs chosen by the
    # user from the 2026-11-29 calibration: < ₹1 Cr flags 63/400, no large
    # caps). Unknown -> neutral: a missed flag is safer than a false SELL.
    if adv_cr is not None and adv_cr == adv_cr:
        if adv_cr < 1:
            score -= 30; disqualified = True
            dq_reasons.append(f"illiquid ₹{adv_cr:.2f} Cr/day")
            reasons.append(f"-30: ILLIQUID (avg traded ₹{adv_cr:.2f} Cr/day — impact & operator risk)")
        elif adv_cr < 5:
            score -= 15; reasons.append(f"-15: Low liquidity (avg traded ₹{adv_cr:.1f} Cr/day)")
        elif adv_cr > 50:
            score += 10; reasons.append(f"+10: High liquidity (avg traded ₹{adv_cr:.0f} Cr/day)")

    # Pledged shares (promoter pledging = hidden risk)
    if pledged_pct > 50:
        score -= 25; disqualified = True
        dq_reasons.append(f"pledge {pledged_pct:.0f}%")
        reasons.append(f"-25: HIGH PLEDGING {pledged_pct:.0f}% (governance red flag)")
    elif pledged_pct > 30:
        score -= 15; reasons.append(f"-15: Significant pledging {pledged_pct:.0f}%")
    elif pledged_pct > 15:
        score -= 5
    elif pledged_pct == 0:
        score += 5; reasons.append("+5: No pledged shares")

    # Market cap (small caps = operator risk)
    if market_cap_cr < 500:
        score -= 20; disqualified = True
        dq_reasons.append(f"mcap ₹{market_cap_cr:.0f} Cr")
        reasons.append(f"-20: Micro/small cap ₹{market_cap_cr:.0f} Cr (operator risk)")
    elif market_cap_cr < 2000:
        score -= 8
    elif market_cap_cr > 20000:
        score += 8; reasons.append(f"+8: Large cap ₹{market_cap_cr:,.0f} Cr")
    elif market_cap_cr > 5000:
        score += 4

    # News events no longer touch the risk score or disqualify (DN-41): one
    # keyword in a headline forced EICHERMOT, PNB and MCX to SELL. Hard
    # disqualification stays on checkable data (liquidity, pledge, market
    # cap); news counts once, in sentiment_score.

    # Volatility
    if atr_pct > 6:
        score -= 10; reasons.append(f"-10: Very high volatility ATR={atr_pct:.1f}%")
    elif atr_pct > 4:
        score -= 5
    elif atr_pct < 1.5:
        score += 5; reasons.append(f"+5: Low volatility")

    result_score = _clamp(score)
    return result_score, reasons, disqualified, dq_reasons


# ── Final Blended Score ────────────────────────────────────────────────────────

def signal_for(adjusted: float) -> str:
    """Signal label for a regime-adjusted score (score × multiplier)."""
    if adjusted >= 75:   return "BUY"
    if adjusted >= 60:   return "WATCH"
    if adjusted >= 40:   return "HOLD"
    return "SELL"


def _finish(weighted: float, multiplier: float, disqualified: bool,
            ml_prob: Optional[float]) -> float:
    """Multiplier → optional ML blend → disqualified cap → clamp → round."""
    v = weighted * multiplier
    if ml_prob is not None:
        v = v * 0.65 + ml_prob * 100 * 0.35
    if disqualified:
        v = min(v, 30.0)
    return round(_clamp(v), 1)


def combine_factor_scores(
    factor_scores: dict,
    regime: int = 1,
    disqualified: bool = False,
    ml_prob: Optional[float] = None,
) -> tuple[float, str, float]:
    """
    Weighted factor blend → (final_score, signal, regime_multiplier).

    Shared by calculate_final_score() and the intraday live refresh, which
    recomputes only the technical factor and the regime and must combine
    them exactly the same way. Missing factors count as neutral (50).

    The regime moves the **signal thresholds, not the score** (DN-39):
    ``final_score`` is the regime-neutral blend, and the signal is taken from
    the regime-adjusted value, so BUY effectively means final ≥ 75 / m
    (68.2 in a bull regime, 88.2 in a bear one). Signals are exactly what
    they were when the multiplier scaled the score; only the stored score
    changes, so it stops shifting every stock together when the regime flips
    and the factor IC measures stock selection, not market timing.
    """
    weighted = sum(
        _safe(factor_scores.get(name), 50.0) * weight for name, weight in WEIGHTS.items()
    )
    multiplier = REGIME_MULTIPLIER.get(regime, 1.0)

    final = _finish(weighted, 1.0, disqualified, ml_prob)
    signal = signal_for(_finish(weighted, multiplier, disqualified, ml_prob))
    return final, signal, multiplier


# ── Rank-based signals (DN-43) ────────────────────────────────────────────────
# Fixed cut-offs let constants that move every stock together (regime ×1.10,
# market-wide FII/DII, a mis-scaled RS rule) decide how many BUYs a run has.
# Signals now come from each stock's rank within the run; the regime can only
# change HOW MANY BUYs via SIGNAL_BUY_PCT_<REGIME>. Defaults are placeholders
# until the user picks them from the DN-43 dry run.
import os as _os

def _pct(name: str, default: float) -> float:
    try:
        return max(0.0, min(1.0, float(_os.environ.get(name, default))))
    except (TypeError, ValueError):
        return default

_REGIME_BY_MULT = {1.10: "BULL", 1.00: "NEUTRAL", 0.85: "BEAR"}


def assign_rank_signals(results: list) -> None:
    """Set each result's ``signal`` from its score rank within *results*.

    Disqualified stocks are always SELL and are not ranked. Of the rest
    (n): the top BUY_PCT are BUY, the next WATCH_PCT WATCH, the bottom
    SELL_PCT SELL, the remainder HOLD. Also sets ``score_rank_pct``
    (100 = best of the run). Mutates in place.
    """
    if not results:
        return
    mult = next((r.get("regime_multiplier") for r in results
                 if isinstance(r.get("regime_multiplier"), (int, float))), 1.0)
    regime = _REGIME_BY_MULT.get(round(float(mult), 2), "NEUTRAL")
    buy_pct = _pct(f"SIGNAL_BUY_PCT_{regime}", _pct("SIGNAL_BUY_PCT", 0.10))
    watch_pct = _pct("SIGNAL_WATCH_PCT", 0.25)
    sell_pct = _pct("SIGNAL_SELL_PCT", 0.15)

    ranked = [r for r in results if not r.get("is_disqualified")]
    ranked.sort(key=lambda r: (-(_safe(r.get("score"), 0.0)), str(r.get("symbol", ""))))
    n = len(ranked)
    nb = int(round(n * buy_pct))
    nw = int(round(n * watch_pct))
    ns = int(round(n * sell_pct))
    for i, r in enumerate(ranked):
        r["score_rank_pct"] = round(100.0 * (n - i) / n, 1) if n else None
        if i < nb:
            r["signal"] = "BUY"
        elif i < nb + nw:
            r["signal"] = "WATCH"
        elif i >= n - ns:
            r["signal"] = "SELL"
        else:
            r["signal"] = "HOLD"
    for r in results:
        if r.get("is_disqualified"):
            r["signal"] = "SELL"
            r["score_rank_pct"] = None


def calculate_final_score(
    fundamental: dict,
    technical:   dict,
    institutional: dict,
    sentiment:   dict,
    market:      dict,
    stock_meta:  dict,
    regime:      int = 1,         # 0=Bear, 1=Neutral, 2=Bull
    ml_prob:     Optional[float] = None,  # XGBoost probability (if available)
) -> dict:
    """
    Calculate the full blended multi-factor score.
    Returns dict with: final_score, signal, factor_scores, all_reasons, is_disqualified.
    """
    fund_data = {**fundamental, **stock_meta}

    f_score, f_reasons = fundamental_score(fundamental)
    t_score, t_reasons = technical_score(technical)
    i_score, i_reasons = institutional_score(institutional)
    s_score, s_reasons = sentiment_score(sentiment)
    sec_score, sec_reasons = sector_score(
        market, stock_meta.get("classification") or stock_meta.get("industry", "")
    )
    r_score, r_reasons, disqualified, dq_reasons = risk_score(stock_meta, fundamental)

    final, signal, multiplier = combine_factor_scores(
        {
            "fundamental": f_score, "technical": t_score, "institutional": i_score,
            "sentiment": s_score, "sector": sec_score, "risk": r_score,
        },
        regime=regime, disqualified=disqualified, ml_prob=ml_prob,
    )

    all_reasons = f_reasons + t_reasons + i_reasons + s_reasons + sec_reasons + r_reasons
    # Keep top 5 reasons by absolute impact
    all_reasons = sorted(all_reasons,
                         key=lambda x: abs(float(re.search(r"[+-]?\d+", x).group())),
                         reverse=True)[:5] if all_reasons else []

    return {
        "final_score":  final,
        "signal":       signal,
        "is_disqualified": disqualified,
        "disqualify_reasons": dq_reasons,
        "factor_scores": {
            "fundamental":   round(f_score, 1),
            "technical":     round(t_score, 1),
            "institutional": round(i_score, 1),
            "sentiment":     round(s_score, 1),
            "sector":        round(sec_score, 1),
            "risk":          round(r_score, 1),
        },
        "top_reasons": all_reasons,
        "regime":       regime,
        "regime_multiplier": multiplier,
        "ml_probability": ml_prob,
    }


