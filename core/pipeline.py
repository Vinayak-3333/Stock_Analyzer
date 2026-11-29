"""
Modular StockRadar analysis pipeline.

This is the API-facing orchestration layer for the newer architecture:

    collectors -> features -> scoring -> risk -> lake/API

It returns the same result shape that the React dashboard already consumes.
"""

from __future__ import annotations

import concurrent.futures
import logging
import math
import os
import random
import re
import time
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yfinance as yf

# ── Load .env from project root regardless of launch CWD ──────────────────────
# `.env` is the single config source (DN-11): no backfill from any example file.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
try:
    from dotenv import load_dotenv
    _env_file = _PROJECT_ROOT / ".env"
    if _env_file.exists():
        load_dotenv(dotenv_path=str(_env_file), override=False)
except Exception:
    pass

from core.collectors.nse import (
    _UA,
    _make_session,
    backfill_bhavcopy,
    collect_all_quotes,
    fetch_cached_symbols_from_lake,
    fetch_equity_symbols_from_bhavcopy,
    fetch_live_indices,
    fetch_traded_quotes,
    get_symbol_meta,
    save_known_symbols_to_lake,
)
from core.features.live_bar import parse_nse_time, quote_from_index_row, with_live_bar
from core.features.regime import compute_regime_features
from core.features.store import compute_all_features
from core.fetch import get_engine
from core.lake.manager import close_lake, get_lake
from core.lake.schema import init_schema
from core.risk.engine import apply_risk_to_results
from core.scoring.hybrid import assign_rank_signals
from core.events.store import save_score_history
from core.scoring.hybrid import calculate_final_score
from core.events import EventSeverity, EventType, PipelineStage, StockEvent, publish_event
from core.events.engine import publish_risk_stage_events, publish_symbol_stage_events

log = logging.getLogger("stockradar.pipeline")

# Histories of the last deep run's shortlist, by bare symbol. In memory only:
# after a restart the live refresh reads raw_ohlcv from the lake instead.
DEEP_RUN_HISTORIES: dict[str, pd.DataFrame] = {}

# yfinance still calls sort_index(inplace=True), which pandas 3.1 deprecates —
# one warning per downloaded frame, ~2,000 per run, none from our code.
# Scoped to yfinance's own call sites so the same deprecation in our code
# still shows.
warnings.filterwarnings(
    "ignore",
    message=r"The inplace keyword in DataFrame\.sort_index is deprecated",
    module=r"yfinance",
)

# yfinance creates its tz-cache folder lazily with a non-idempotent makedirs.
# Parallel download threads race on the first run, the loser gets "File
# exists", and yfinance then disables the tz cache for the process lifetime.
# Creating the folder before any thread touches it removes the race.
_YF_CACHE_DIR = Path.home() / ".cache" / "py-yfinance"
try:
    _YF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    yf.set_tz_cache_location(str(_YF_CACHE_DIR))
except OSError as e:
    log.warning("yfinance tz cache unavailable at %s: %s", _YF_CACHE_DIR, e)

# Tier-2 worker pool: sized well above the old 8 because per-host limits now
# live in the fetch engine (core/fetch) — extra workers wait on host gates
# instead of hammering upstreams.
MAX_WORKERS = int(os.getenv("TIER2_WORKERS", "32"))
# Hard wall-clock budget for the Tier-2 deep-analysis stage.  When it runs
# out the run continues with whatever finished — a stuck symbol can no
# longer hang the whole pipeline (and the scheduler behind it).
TIER2_DEADLINE_MINUTES = float(os.getenv("TIER2_DEADLINE_MINUTES", "20"))
MIN_HISTORY_ROWS = 60
MAX_SYMBOL_COUNT = 2000   # Tier-1 universe: screened with technicals only
DEEP_ANALYSIS_COUNT = int(os.getenv("DEEP_ANALYSIS_COUNT", "400"))  # Tier-2: full deep analysis
TIER1_CHUNK_SIZE = 100    # symbols per bulk yf.download call in the Tier-1 screen
# Bulk yf.download chunks fetched in parallel (gated by the yahoo_bulk host
# policy; keep small — Yahoo throttles on cumulative volume).
BULK_PARALLEL_CHUNKS = int(os.getenv("BULK_PARALLEL_CHUNKS", "2"))


def _clean_number(value: Any, default: float | None = None) -> float | None:
    try:
        if value is None:
            return default
        number = float(value)
        if math.isnan(number) or math.isinf(number):
            return default
        return number
    except (TypeError, ValueError):
        return default


def _download_history(symbol: str) -> pd.DataFrame | None:
    try:
        df = yf.download(symbol, period="1y", interval="1d", progress=False, auto_adjust=True)
        if df is None or df.empty or len(df) < MIN_HISTORY_ROWS:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [col[0] if isinstance(col, tuple) else col for col in df.columns]
        return df
    except Exception as exc:
        log.warning("History download failed for %s: %s", symbol, exc)
        return None


def _bulk_download_histories(symbols: list[str]) -> dict[str, pd.DataFrame]:
    """
    Download 1y daily OHLCV for many symbols via chunked bulk yf.download
    calls (one request batch per TIER1_CHUNK_SIZE symbols) instead of one
    call per symbol.  Returns {raw_symbol: DataFrame} for symbols with at
    least MIN_HISTORY_ROWS rows.
    """
    engine = get_engine()

    def _download_chunk(chunk: list[str]) -> pd.DataFrame | None:
        yf_syms = [s if s.endswith(".NS") else f"{s}.NS" for s in chunk]
        return engine.call(
            "yahoo_bulk",
            lambda: yf.download(
                yf_syms, period="1y", interval="1d",
                progress=False, auto_adjust=True,
                group_by="ticker", threads=True,
            ),
        )

    histories: dict[str, pd.DataFrame] = {}
    returned: set[str] = set()  # symbols Yahoo sent any rows for

    # Second pass retries symbols dropped by a transient 429 window.  Short
    # histories (recent listings) count as returned, so they never retry.
    for attempt in range(2):
        targets = [s for s in symbols if s not in returned]
        if not targets:
            break
        if attempt:
            if len(targets) <= max(20, len(symbols) // 20):
                break  # small residue is delisted/missing tickers, not throttling
            log.warning(
                "Yahoo dropped %d/%d symbols — retrying once after cooldown",
                len(targets), len(symbols),
            )
            time.sleep(30)

        chunks = [
            targets[start:start + TIER1_CHUNK_SIZE]
            for start in range(0, len(targets), TIER1_CHUNK_SIZE)
        ]
        with concurrent.futures.ThreadPoolExecutor(max_workers=BULK_PARALLEL_CHUNKS) as pool:
            futures = {pool.submit(_download_chunk, chunk): chunk for chunk in chunks}
            for future in concurrent.futures.as_completed(futures):
                chunk = futures[future]
                try:
                    df = future.result()
                except Exception as exc:
                    log.warning("Bulk history chunk (%s…) failed: %s", chunk[0], exc)
                    continue
                if df is None or df.empty:
                    continue
                multi = isinstance(df.columns, pd.MultiIndex)
                for raw_sym in chunk:
                    yf_sym = raw_sym if raw_sym.endswith(".NS") else f"{raw_sym}.NS"
                    try:
                        sub = df[yf_sym] if multi else df
                        sub = sub.dropna(how="all")
                        if sub.empty:
                            continue
                        returned.add(raw_sym)
                        if len(sub) >= MIN_HISTORY_ROWS:
                            histories[raw_sym] = sub
                    except Exception:
                        continue
    log.info(
        "Yahoo bulk history: %d/%d symbols with >=%d rows",
        len(histories), len(symbols), MIN_HISTORY_ROWS,
    )
    return histories


def _screen_universe(
    symbols: list[str],
    nifty_df: pd.DataFrame | None,
    prefetched: dict[str, pd.DataFrame] | None = None,
    quotes: dict[str, dict] | None = None,
) -> list[tuple[str, float, pd.DataFrame]]:
    """
    Tier 1: technical-only screen over the whole universe — no per-symbol
    HTTP beyond the chunked bulk history download.  Histories already
    fetched during symbol resolution are reused; only the rest (the NSE
    live symbols) are downloaded here.  Returns (symbol, technical_score,
    history_df) tuples sorted best-first; the history is reused by Tier 2
    so it is downloaded only once.
    """
    from core.features.technical import compute_technical_features, compute_technical_score

    prefetched = prefetched or {}
    histories = {s: prefetched[s] for s in symbols if s in prefetched}
    missing = [s for s in symbols if s not in prefetched]
    if missing:
        histories.update(_bulk_download_histories(missing))
    log.info(
        "Tier-1 histories: %d/%d symbols (%d reused from symbol resolution)",
        len(histories), len(symbols), len(symbols) - len(missing),
    )
    # Today's live NSE bar replaces Yahoo's missing or ~15-min-delayed one,
    # here once, so Tier 1 and the Tier-2 features both end at "now".
    quotes = quotes or {}
    live_count = 0
    for sym, df in list(histories.items()):
        spliced = with_live_bar(df, quotes.get(sym))
        if spliced is not df:
            histories[sym] = spliced
            live_count += 1
    log.info("Live bar spliced into %d/%d histories", live_count, len(histories))
    screened: list[tuple[str, float, pd.DataFrame]] = []
    for sym, df in histories.items():
        try:
            tech = compute_technical_features(df, nifty_df)
            screened.append((sym, compute_technical_score(tech), df))
        except Exception as exc:
            log.debug("Tier-1 screen failed for %s: %s", sym, exc)
    screened.sort(key=lambda item: item[1], reverse=True)
    return screened


def _quote_from_history(raw_sym: str, df: pd.DataFrame) -> dict | None:
    """Build a quote payload from the last two rows of a daily OHLCV frame."""
    if df is None or df.empty or "Close" not in df:
        return None
    # Multi-ticker downloads can end in a row with Volume but no Close (seen
    # 2026-10-27 for the previous session); quote from the last priced row.
    df = df.dropna(subset=["Close"])
    if df.empty:
        return None
    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else last
    last_price = _clean_number(last.get("Close"))
    prev_close = _clean_number(prev.get("Close"), last_price)
    if last_price is None:
        return None

    p_change = 0.0
    if prev_close and prev_close > 0:
        p_change = ((last_price - prev_close) / prev_close) * 100

    return {
        "symbol":             raw_sym,
        "lastPrice":          last_price,
        "open":               _clean_number(last.get("Open"), last_price),
        "dayHigh":            _clean_number(last.get("High"), last_price),
        "dayLow":             _clean_number(last.get("Low"), last_price),
        "previousClose":      prev_close,
        "pChange":            round(p_change, 2),
        "totalTradedVolume":  _clean_number(last.get("Volume")),
        "yearHigh":           None,  # filled from t_high_52w at result time
        "yearLow":            None,
        "companyName":        "",
        "industry":           "",
        "index":              "YFINANCE",
        "fetched_at":         datetime.now().isoformat(),
    }


def _yahoo_quotes_and_histories(
    symbols: list[str],
) -> tuple[dict[str, dict], dict[str, pd.DataFrame]]:
    """
    Quotes for symbols NSE live didn't cover, taken from the same 1y bulk
    download Tier 1 screens on — so each symbol is fetched from Yahoo once
    per run instead of twice (a 5d quote pass, then 1y again for Tier 1).
    Symbols without MIN_HISTORY_ROWS of history get no quote: Tier 1 could
    not screen them anyway.
    """
    histories = _bulk_download_histories(symbols)
    quotes: dict[str, dict] = {}
    for raw_sym, df in histories.items():
        try:
            quote = _quote_from_history(raw_sym, df)
        except Exception as exc:
            log.debug("Yahoo quote parse failed for %s: %s", raw_sym, exc)
            continue
        if quote:
            quotes[raw_sym] = quote
    log.info("Yahoo quotes from history: %d/%d symbols", len(quotes), len(symbols))
    return quotes, {s: histories[s] for s in quotes}


def _store_ohlcv(symbol: str, df: pd.DataFrame) -> None:
    # A live bar is an unfinished session; raw_ohlcv feeds the forward-return
    # labels (core/backtest/labels.py), so only completed days are stored.
    if df.attrs.get("live_bar"):
        df = df.iloc[:-1]
    try:
        lake = get_lake()
        out = df.reset_index().copy()
        date_col = "Date" if "Date" in out.columns else out.columns[0]
        out = out.rename(
            columns={
                date_col: "date",
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
            }
        )
        out["symbol"] = symbol.replace(".NS", "")
        out["source"] = "yfinance"
        out = out[["symbol", "date", "open", "high", "low", "close", "volume", "source"]]
        lake.register("ohlcv_batch", out)
        lake.execute(
            """
            INSERT OR REPLACE INTO raw_ohlcv
            (symbol, date, open, high, low, close, volume, source)
            SELECT symbol, date, open, high, low, close, volume, source
            FROM ohlcv_batch
            """
        )
        lake.unregister("ohlcv_batch")
    except Exception as exc:
        log.debug("OHLCV lake write failed for %s: %s", symbol, exc)


# compute_regime_features() labels the regime BULL / NEUTRAL / BEAR; the runs
# table, the email template and the dashboard badges all speak
# BULLISH / NEUTRAL / BEARISH.
_TREND_LABELS = {"BULL": "BULLISH", "BEAR": "BEARISH", "NEUTRAL": "NEUTRAL"}


def _market_payload(regime: dict | None) -> dict:
    if not regime:
        # Regime features are the only source for the dashboard's market pulse;
        # losing them silently is what kept the panel blank for months.
        log.warning("Regime features unavailable — market payload will be empty")
        regime = {}

    label = str(regime.get("market_regime") or "NEUTRAL").upper()
    vix = _clean_number(regime.get("vix_value"))
    nifty_1d = _clean_number(regime.get("nifty_change_1d"), 0)
    if vix is None:
        log.warning("Regime features carry no India VIX — regime panel will show '—'")

    return {
        "market_trend": _TREND_LABELS.get(label, label),
        # yfinance hands back float32-widened values (16.860000610351562)
        "vix_value": round(vix, 2) if vix is not None else None,
        "nifty_50_change": nifty_1d,
        "sector_changes": regime.get("sector_breadth") or {},
        # index_change_1m is ~100 indices, only needed for scoring
        "regime": {k: v for k, v in regime.items() if k != "index_change_1m"},
    }


def _regime_code(regime: dict | None) -> int:
    label = str((regime or {}).get("market_regime") or "").upper()
    if "BULL" in label:
        return 2
    if "BEAR" in label:
        return 0
    return 1


def _technical_inputs(features: dict) -> dict:
    """The technical_score() inputs, from t_-prefixed features. Shared with
    the live refresh, which recomputes only this factor intraday."""
    return {
        "rsi": features.get("t_rsi_14"),
        "macd_hist": features.get("t_macd_histogram"),
        "adx": features.get("t_adx"),
        "bb_pct": features.get("t_bb_pct"),
        "stoch_k": features.get("t_stoch_k"),
        "roc_5d": features.get("t_roc_5d"),
        "sma_ratio_50_200": features.get("t_sma_ratio"),
        "volume_ratio": features.get("t_volume_ratio"),
        # The feature is a ratio (~1.0); technical_score's bands are on a
        # 100-scale (130 / 110 / 90 / 80). Unscaled, every stock got the
        # "< 80" -8 silently (DN-43).
        "rs_vs_nifty": (features["t_rs_vs_nifty"] * 100
                        if isinstance(features.get("t_rs_vs_nifty"), (int, float)) else None),
        "is_52w_breakout": features.get("t_breakout_52w"),
        "hh_hl_count": features.get("t_hh_hl_count"),
        "atr_pct": features.get("t_atr_pct"),
    }


# Broad / size indices are not sectors. NSE gives ~20% of the shortlist
# `NIFTY 500` as its "sector index"; against NIFTY 50 that measures mid and
# small caps vs large caps, the same number for all of them (run 10: 82
# stocks at -15). Those stocks get neutral, like the ones with no index.
_BROAD_INDEX = re.compile(
    r"^NIFTY (50|100|200|500|NEXT 50|TOTAL MARKET|LARGE ?MID.*|MID.*|SMALL.*|SML.*|MICRO.*)$"
)


# NSE leaves ~74% of stocks without a sectoral index (`pdSectorInd` blank or
# a broad index). For those, the index is derived from NSE's own `sector` /
# `industry` classification. Mapping reviewed 2026-11-28 against the lab's
# 1,427 classified stocks (DN-37); every target is a live `allIndices` name.
# Deliberately unmapped (neutral): Capital Goods outside defence — the closest
# index, NIFTY INDIA MANUFACTURING, mixes autos, pharma and metals — and
# Textiles, commercial services, Forest Materials, Telecom, Diversified,
# Utilities and non-cement building materials, which have no sector index.
_SECTOR_TO_INDEX = {
    "Automobile and Auto Components": "NIFTY AUTO",
    "Chemicals": "NIFTY CHEMICALS",
    "Construction": "NIFTY INFRASTRUCTURE",
    "Consumer Durables": "NIFTY CONSUMER DURABLES",
    "Fast Moving Consumer Goods": "NIFTY FMCG",
    "Information Technology": "NIFTY IT",
    "Media Entertainment & Publication": "NIFTY MEDIA",
    "Metals & Mining": "NIFTY METAL",
    "Oil Gas & Consumable Fuels": "NIFTY OIL & GAS",
    "Power": "NIFTY ENERGY",
    "Realty": "NIFTY REALTY",
}
# (sector, industry) splits; checked before the sector-wide fallback below.
_INDUSTRY_TO_INDEX = {
    ("Capital Goods", "Aerospace & Defense"): "NIFTY INDIA DEFENCE",
    ("Construction Materials", "Cement & Cement Products"): "NIFTY CEMENT",
    ("Consumer Services", "Leisure Services"): "NIFTY INDIA TOURISM",
    ("Financial Services", "Banks"): "NIFTY BANK",
    ("Financial Services", "Capital Markets"): "NIFTY CAPITAL MARKETS",
    ("Healthcare", "Pharmaceuticals & Biotechnology"): "NIFTY PHARMA",
    ("Services", "Transport Services"): "NIFTY TRANSPORTATION & LOGISTICS",
    ("Services", "Transport Infrastructure"): "NIFTY TRANSPORTATION & LOGISTICS",
}
# Rest of a sector once its industry splits are checked.
_SECTOR_REST_TO_INDEX = {
    "Consumer Services": "NIFTY INDIA CONSUMPTION",
    "Financial Services": "NIFTY FINANCIAL SERVICES EX-BANK",
    "Healthcare": "NIFTY HEALTHCARE INDEX",
}


def _resolve_sector_index(quote: dict) -> tuple[str | None, bool]:
    """
    (index, derived) for a stock. NSE's own sectoral index wins whenever it
    is a real sector (kept even when it looks odd, e.g. Capital Goods →
    NIFTY METAL: that is NSE's data, and this only fills gaps). Otherwise
    the index comes from the classification maps above; derived=True.
    """
    own = (quote.get("sector_index") or "").strip()
    if own and not _BROAD_INDEX.match(own):
        return own, False
    sector = (quote.get("sector") or "").strip()
    industry = (quote.get("industry") or "").strip()
    derived = (
        _INDUSTRY_TO_INDEX.get((sector, industry))
        or _SECTOR_TO_INDEX.get(sector)
        or _SECTOR_REST_TO_INDEX.get(sector)
    )
    return derived, bool(derived)


def _sector_momentum(quote: dict, regime: dict | None) -> tuple[float | None, str | None, bool]:
    """
    (momentum, index, derived): the stock's sector index 1-month return minus
    NIFTY 50's, in percentage points — momentum None (neutral) when the stock
    has no sector index or NSE's live indices were unavailable. Each stock
    gets its own sector's number; the old input was the all-sector average,
    identical for every stock.
    """
    changes = (regime or {}).get("index_change_1m") or {}
    index, derived = _resolve_sector_index(quote)
    if not index or index not in changes or "NIFTY 50" not in changes:
        return None, None, False
    return round(changes[index] - changes["NIFTY 50"], 2), index, derived


def _score_inputs(
    features: dict, quote: dict, market: dict,
    sector: tuple[float | None, str | None, bool] = (None, None, False),
) -> tuple[dict, dict, dict, dict, dict, dict]:
    sector_momentum, sector_index, sector_index_derived = sector
    technical = _technical_inputs(features)
    fundamental = {
        "roe": features.get("f_roe"),
        "roce": features.get("f_roce"),
        "eps_growth_1y": features.get("f_eps_growth_1y"),
        "revenue_growth_1y": features.get("f_revenue_growth_1y"),
        "debt_to_equity": features.get("f_debt_to_equity"),
        "fcf_yield": features.get("f_fcf_yield"),
        "pe_ratio": features.get("f_pe_ratio"),
        "promoter_holding": features.get("f_promoter_holding"),
        "pledged_pct": features.get("f_pledged_pct"),
        "market_cap_cr": features.get("f_market_cap_cr"),
    }
    institutional = {
        "fii_3d_net": features.get("i_fii_net_3d"),
        "dii_3d_net": features.get("i_dii_net_3d"),
        "delivery_pct_5d": features.get("i_delivery_5d_avg") or features.get("i_delivery_pct"),
        "delivery_spike": features.get("i_delivery_spike"),
        "pcr": features.get("i_pcr"),
        "oi_buildup": features.get("i_oi_buildup_bullish"),
        "max_pain_dist": features.get("i_max_pain_distance_pct"),
    }
    sentiment = {
        "avg_score": features.get("s_vader_score") or features.get("s_sentiment_score"),
        "article_count": features.get("s_headline_count"),
        "event_type": features.get("s_event_type"),
        "gdelt_tone": features.get("s_gdelt_tone"),
    }
    stock_meta = {
        "symbol": features.get("symbol"),
        "industry": quote.get("industry") or features.get("f_industry") or "",
        # Every level of NSE's classification, for the sector factor's
        # keyword rules ("Diversified FMCG" alone says less than its sector).
        "classification": " / ".join(
            v for v in (quote.get("sector"), quote.get("industry"), quote.get("basic_industry")) if v
        ),
        "market_cap_cr": features.get("f_market_cap_cr"),
        # Liquidity = average daily traded value, ₹ Cr, last 20 COMPLETED
        # sessions (DN-41). Was today's share volume so far, which flagged
        # most stocks ILLIQUID at 09:15. None -> neutral in risk_score.
        "avg_traded_value_cr": features.get("t_avg_traded_value_20_cr"),
        "pledged_pct": features.get("f_pledged_pct"),
        "atr_pct": features.get("t_atr_pct"),
        "event_type": features.get("s_event_type"),
    }
    market_for_score = {
        **market,
        "sector_changes": market.get("sector_changes") or {},
        # Not features["sector_score"]: that is a 0–100 score, which the
        # rule read as a % momentum (always > 3, so +15 for every stock).
        "sector_momentum": sector_momentum,
        "sector_index": sector_index,
        "sector_index_derived": sector_index_derived,
        "breadth_pct": features.get("r_breadth_pct"),
        "crude_regime": features.get("r_crude_regime"),
        "usdinr_trend": features.get("r_usdinr_trend"),
    }
    return fundamental, technical, institutional, sentiment, market_for_score, stock_meta


def _signal(score: float) -> str:
    if score >= 75:
        return "BUY"
    if score >= 60:
        return "WATCH"
    if score >= 40:
        return "HOLD"
    return "SELL"


def _iso_or_none(value: datetime | None) -> str | None:
    return value.isoformat(timespec="seconds") if value else None


def _price_and_technical_fields(features: dict, quote: dict) -> dict:
    """
    The result fields that move intraday: price, change, volume, 52w
    position and every technical indicator. Shared with the live refresh so
    a refreshed row is built exactly like a deep-run row.
    """
    price = _clean_number(quote.get("lastPrice"), features.get("t_price") or 0.0)
    high_52w = _clean_number(quote.get("yearHigh"), features.get("t_high_52w") or price)
    low_52w = _clean_number(quote.get("yearLow"), features.get("t_low_52w") or price)
    fields = {
        "price": round(price or 0, 2),
        "rsi": round(_clean_number(features.get("t_rsi_14"), 50) or 50, 1),
        "adx": round(_clean_number(features.get("t_adx"), 20) or 20, 1),
        "macd_bullish": bool(features.get("t_macd_bullish")),
        "golden_cross": bool(features.get("t_golden_cross")),
        "vol_surge": bool(features.get("t_volume_surge")),
        "volume_ratio": _clean_number(features.get("t_volume_ratio"), 1) or 1,
        "stoch_k": round(_clean_number(features.get("t_stoch_k"), 50) or 50, 1),
        "bb_pct": round(_clean_number(features.get("t_bb_pct"), 0.5) or 0.5, 2),
        "atr_pct": _clean_number(features.get("t_atr_pct"), 0) or 0,
        "roc_5d": _clean_number(features.get("t_roc_5d"), 0) or 0,
        "roc_10d": _clean_number(features.get("t_roc_10d"), 0) or 0,
        "high_52w": round(high_52w or price or 0, 2),
        "low_52w": round(low_52w or price or 0, 2),
        "pct_from_52w_high": _clean_number(features.get("t_pct_from_52w_high"), 0) or 0,
        "pct_from_52w_low": _clean_number(features.get("t_pct_from_52w_low"), 0) or 0,
        "sma_200": round(_clean_number(features.get("t_sma_200"), 0) or 0, 2),
        "sma_50": round(_clean_number(features.get("t_sma_50"), 0) or 0, 2),
        "intraday_change": _clean_number(quote.get("pChange"), 0) or 0,
        "live_volume": quote.get("totalTradedVolume"),
        # Liquidity used by risk_score and the risk engine (DN-41): ₹ Cr/day,
        # mean of the last 20 completed sessions.
        "avg_traded_value_cr": _clean_number(features.get("t_avg_traded_value_20_cr")),
        # NSE's clock for this price (ISO); None means it came from Yahoo history.
        "price_as_of": _iso_or_none(parse_nse_time(quote.get("as_of"))),
    }
    if fields["high_52w"] and fields["price"]:
        fields["pct_from_52w_high"] = round(((fields["high_52w"] - fields["price"]) / fields["high_52w"]) * 100, 2)
    if fields["low_52w"] and fields["price"]:
        fields["pct_from_52w_low"] = round(((fields["price"] - fields["low_52w"]) / fields["low_52w"]) * 100, 2)
    return fields


def _result_from_features(symbol: str, features: dict, quote: dict, score_result: dict) -> dict:
    score = _clean_number(score_result.get("final_score"))
    if score is None:
        score = _clean_number(features.get("composite_score"), 50.0)
        if score_result.get("is_disqualified"):
            # Mirror calculate_final_score(): disqualified stocks cap at SELL.
            score = min(score, 30.0)
        log.warning(
            "final_score missing for %s - falling back to composite_score %.1f", symbol, score
        )
    news_label = features.get("s_sentiment_label") or features.get("s_label") or "NEUTRAL"
    news_score = _clean_number(
        features.get("sentiment_score"),
        _clean_number(features.get("s_vader_score"), 0),
    ) or 0

    return {
        "symbol": symbol.replace(".NS", ""),
        "score": round(score, 1),
        # Fallback only (final_score missing): the regime moves the thresholds,
        # not the score (DN-39), so apply the multiplier for the label alone.
        "signal": score_result.get("signal") or _signal(
            score * (_clean_number(score_result.get("regime_multiplier")
                                   or features.get("regime_multiplier"), 1.0) or 1.0)),
        **_price_and_technical_fields(features, quote),
        "promoter_action": "NEUTRAL",
        "promoter_detail": "Handled by modular fundamental/institutional features",
        "open_gap": 0,
        "news_sentiment": str(news_label).upper(),
        "news_score": news_score,
        "top_news": features.get("s_top_news") or features.get("s_headlines") or [],
        "pe_ratio": features.get("f_pe_ratio"),
        "revenue_growth": features.get("f_revenue_growth_1y"),
        "eps_growth": features.get("f_eps_growth_1y"),
        "analyst_rating": features.get("f_analyst_rating"),
        "company_name": quote.get("companyName") or features.get("f_company_name") or symbol.replace(".NS", ""),
        "industry": quote.get("industry") or features.get("f_industry") or "Unknown",
        "delivery_pct": features.get("i_delivery_pct"),
        "delivery_pct_5d": features.get("i_delivery_5d_avg"),
        "pledged_pct": features.get("f_pledged_pct"),
        "market_cap_cr": features.get("f_market_cap_cr"),
        "factor_scores": score_result.get("factor_scores"),
        "is_disqualified": bool(score_result.get("is_disqualified")),
        "disqualify_reasons": score_result.get("disqualify_reasons") or [],
        "top_reasons": score_result.get("top_reasons", []),
        "regime_multiplier": score_result.get("regime_multiplier") or features.get("regime_multiplier"),
        "pipeline": "core_modular",
    }


def analyse_symbol(symbol: str, quote: dict, nifty_df: pd.DataFrame | None, regime: dict | None, market: dict, session: object, history: pd.DataFrame | None = None) -> dict | None:
    # NOTE: the thread-local DuckDB connection is intentionally NOT closed
    # here — workers analyse many symbols each, and closing/reopening the
    # lake per symbol cost hundreds of reconnects per run.
    yf_symbol = symbol if symbol.endswith(".NS") else f"{symbol}.NS"
    df = history if history is not None else _download_history(yf_symbol)
    if df is None:
        return None

    _store_ohlcv(symbol, df)
    ticker = yf.Ticker(yf_symbol)
    features = compute_all_features(
        yf_symbol,
        df,
        nifty_df=nifty_df,
        regime=regime,
        ticker=ticker,
        nse_session=session,
        company_name=quote.get("companyName") or symbol,
    )
    fundamental, technical, institutional, sentiment, score_market, stock_meta = _score_inputs(
        features, quote, market, _sector_momentum(quote, regime)
    )
    score_result = calculate_final_score(
        fundamental=fundamental,
        technical=technical,
        institutional=institutional,
        sentiment=sentiment,
        market=score_market,
        stock_meta=stock_meta,
        regime=_regime_code(regime),
    )
    result = _result_from_features(yf_symbol, features, quote, score_result)
    publish_symbol_stage_events(yf_symbol, quote, features, result)
    return result


def _fetch_broad_nse_symbols() -> list[str]:
    """
    Download the full NSE equity listing CSV (~2,200 symbols).
    This is a lightweight CSV hosted by NSE — not rate-limited.
    """
    try:
        import io
        r = get_engine().get(
            "nse_archives",
            "https://archives.nseindia.com/content/equities/EQUITY_L.csv",
            headers={"User-Agent": _UA},
        )
        if len(r.content) > 1000:
            eq_df = pd.read_csv(io.StringIO(r.text))
            eq_df.columns = eq_df.columns.str.strip()
            if "SERIES" in eq_df.columns:
                eq_df = eq_df[eq_df["SERIES"].str.strip() == "EQ"]
            if "SYMBOL" in eq_df.columns:
                symbols = sorted(eq_df["SYMBOL"].str.strip().unique().tolist())
                log.info("NSE equity listing CSV: %d symbols", len(symbols))
                return symbols
    except Exception as exc:
        log.debug("NSE equity listing CSV download failed: %s", exc)
    return []


def _resolve_symbols_and_quotes(
    session,
) -> tuple[dict[str, dict], str, dict[str, pd.DataFrame]]:
    """
    Build the broadest possible stock universe (~2000 stocks).

    Strategy (supplementary, not fallback):
        1. Start with NSE live index quotes (~760 stocks with best data)
        2. Supplement with bhavcopy / NSE equity listing symbols
           → fetch 1y Yahoo history for the additional symbols, quote them
             from NSE's live traded-stocks feed, and from the history only
             where NSE has no row
        3. If everything external fails, use DuckDB lake cache

    Returns (quotes_dict, source_label, histories) — the histories are the
    Yahoo downloads, handed on to Tier 1 so they aren't fetched again.
    """
    quotes: dict[str, dict] = {}
    histories: dict[str, pd.DataFrame] = {}
    sources_used: list[str] = []

    # ── Step 1: NSE live index quotes (primary — best data quality) ───────────
    nse_quotes = collect_all_quotes(session)
    if nse_quotes:
        quotes.update(nse_quotes)
        sources_used.append(f"nse_live({len(nse_quotes)})")
        log.info("Step 1: NSE live quotes — %d stocks", len(nse_quotes))

    # ── Step 2: Supplement with bhavcopy / equity listing symbols ─────────────
    # Even if NSE live worked, we want MORE symbols to reach ~2000
    additional_symbols: list[str] = []

    # Equity master list (EQUITY_L.csv) — real companies only. The bhavcopy
    # EQ series also contains ETFs/liquid funds, which score deceptively well
    # on technicals, so bhavcopy symbols are filtered against this set.
    csv_symbols = _fetch_broad_nse_symbols()
    equity_master = set(csv_symbols)

    # 2a: Try bhavcopy (~1,800 genuine equities after the master filter)
    bhav_symbols = fetch_equity_symbols_from_bhavcopy()
    if bhav_symbols and equity_master:
        raw_count = len(bhav_symbols)
        bhav_symbols = [s for s in bhav_symbols if s in equity_master]
        log.info("Step 2a: Bhavcopy — %d EQ symbols, %d after ETF/fund filter",
                 raw_count, len(bhav_symbols))
    elif bhav_symbols:
        log.warning("Equity master unavailable — bhavcopy unfiltered (may include ETFs)")
    if bhav_symbols:
        # Only keep symbols not already in NSE live quotes
        new_from_bhav = [s for s in bhav_symbols if s not in quotes]
        additional_symbols.extend(new_from_bhav)
        log.info("Step 2a: Bhavcopy — %d new symbols (already have %d)",
                 len(new_from_bhav), len(quotes))

    # 2b: Anything in the equity master that bhavcopy missed
    if len(quotes) + len(additional_symbols) < MAX_SYMBOL_COUNT and csv_symbols:
        existing = set(quotes.keys()) | set(additional_symbols)
        new_from_csv = [s for s in csv_symbols if s not in existing]
        additional_symbols.extend(new_from_csv)
        log.info("Step 2b: NSE equity CSV — %d new symbols",
                 len(new_from_csv))

    # Cap the additional symbols so total doesn't exceed MAX_SYMBOL_COUNT.
    # Shuffle before capping so coverage rotates across runs instead of
    # permanently excluding late-alphabet symbols.
    remaining_capacity = MAX_SYMBOL_COUNT - len(quotes)
    if remaining_capacity > 0 and additional_symbols:
        if len(additional_symbols) > remaining_capacity:
            random.shuffle(additional_symbols)
        additional_symbols = additional_symbols[:remaining_capacity]
        log.info(
            "Fetching Yahoo quotes for %d supplementary symbols (target: %d total)",
            len(additional_symbols), len(quotes) + len(additional_symbols),
        )
        yahoo_quotes, histories = _yahoo_quotes_and_histories(additional_symbols)

        # 2c: Live prices for the supplementary symbols. Their Yahoo quote is
        # the last row of a daily history — up to a session old when that
        # row is blank (DN-24). NSE's traded-stocks feed has today's price
        # for nearly all of them in one call; Yahoo's history is still what
        # Tier 1 screens on, and its quote stays as the fallback.
        traded = fetch_traded_quotes(session) if yahoo_quotes else {}
        live = [s for s in yahoo_quotes if s in traded]
        for sym in live:
            yahoo_quotes[sym].update(traded[sym])
        if live:
            sources_used.append(f"nse_traded({len(live)})")
        if len(yahoo_quotes) > len(live):
            sources_used.append(f"yahoo_supplement({len(yahoo_quotes) - len(live)})")
        quotes.update(yahoo_quotes)

    # ── Step 3: If we still have nothing, try lake cache ──────────────────────
    if not quotes:
        log.warning("NSE + bhavcopy + equity CSV all failed — trying lake cache")
        cached_symbols = fetch_cached_symbols_from_lake(max_age_days=7)
        if cached_symbols:
            cached_symbols = cached_symbols[:MAX_SYMBOL_COUNT]
            log.info("Lake cached symbols: %d — fetching via Yahoo", len(cached_symbols))
            quotes, histories = _yahoo_quotes_and_histories(cached_symbols)
            if quotes:
                sources_used.append(f"lake_cache({len(quotes)})")

    # ── Persist symbols for future runs ───────────────────────────────────────
    if quotes:
        source_tag = "+".join(sources_used) if sources_used else "unknown"
        save_known_symbols_to_lake(list(quotes.keys()), source=source_tag[:50])
        log.info(
            "Symbol resolution complete: %d stocks [%s]",
            len(quotes), source_tag,
        )
        return quotes, source_tag, histories

    log.error("All symbol resolution sources failed — no stocks to analyse")
    return {}, "none", {}


def run_modular_analysis(limit: int | None = None) -> list[dict]:
    """
    Run the full modular analysis pipeline and return API-ready stock results.
    """
    try:
        log.info("Modular analysis started at %s", datetime.now().isoformat())
        init_schema()
        publish_event(
            StockEvent(
                stage=PipelineStage.DEPLOYMENT,
                event_type=EventType.PIPELINE_STARTED,
                payload={"limit": limit, "mode": "modular_event_driven"},
            )
        )

        session = _make_session()

        # ── Dynamic symbol resolution (no hardcoded fallback) ─────────────────
        quotes, source_label, histories = _resolve_symbols_and_quotes(session)
        if not quotes:
            log.error("No quotes obtained from any source — aborting pipeline")
            return []
        log.info(
            "Stock universe: %d symbols (source: %s, cap: %s)",
            len(quotes), source_label, limit or MAX_SYMBOL_COUNT,
        )

        symbols = sorted(quotes.keys())
        if limit:
            symbols = symbols[:limit]
        elif len(symbols) > MAX_SYMBOL_COUNT:
            symbols = symbols[:MAX_SYMBOL_COUNT]
            log.info("Capped symbol list to %d (MAX_SYMBOL_COUNT)", MAX_SYMBOL_COUNT)

        regime = compute_regime_features()
        market = _market_payload(regime)
        # Relative strength compares each stock with NIFTY, so both end today.
        nifty_df = with_live_bar(
            _download_history("^NSEI"),
            quote_from_index_row(fetch_live_indices(session).get("NIFTY 50")),
        )

        # ── Tier 1: cheap technical screen over the full universe ──────────────
        screened = _screen_universe(symbols, nifty_df, prefetched=histories, quotes=quotes)
        del histories  # screened now holds the ones still needed
        screened_count = len(screened)
        deep_count = limit if limit else DEEP_ANALYSIS_COUNT
        shortlist = screened[:deep_count]
        del screened  # free the histories of symbols that didn't make the cut
        log.info(
            "Tier 1: screened %d/%d symbols — deep-analysing top %d",
            screened_count, len(symbols), len(shortlist),
        )

        # ── Tier 2: full deep analysis (fundamentals/news/delivery) on top N ──
        # No `with` block: shutdown(wait=True) would block forever on a hung
        # worker.  The as_completed deadline caps the stage; unfinished
        # symbols are dropped and the run completes with partial results.
        results: list[dict] = []
        tier2_start = time.monotonic()
        # Real company names (also the news-search query) and NSE industries.
        for sym, meta in get_symbol_meta([s for s, _t, _d in shortlist], session).items():
            quotes[sym] = {
                **quotes.get(sym, {}),
                "companyName":    meta.get("company_name") or quotes.get(sym, {}).get("companyName", ""),
                "industry":       meta.get("industry") or quotes.get(sym, {}).get("industry", ""),
                "sector":         meta.get("sector") or "",
                "basic_industry": meta.get("basic_industry") or "",
                "sector_index":   meta.get("sector_index") or "",
            }
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS)
        futures = {
            executor.submit(analyse_symbol, sym, quotes.get(sym, {}), nifty_df, regime, market, session, df): sym
            for sym, _tech_score, df in shortlist
        }
        done_count = 0
        try:
            for future in concurrent.futures.as_completed(
                futures, timeout=TIER2_DEADLINE_MINUTES * 60
            ):
                sym = futures[future]
                done_count += 1
                try:
                    result = future.result()
                    if result:
                        results.append(result)
                except Exception as exc:
                    log.exception("Modular analysis failed for %s: %s", sym, exc)
                if done_count % 50 == 0:
                    log.info(
                        "Tier 2 progress: %d/%d symbols (%.0fs elapsed)",
                        done_count, len(futures), time.monotonic() - tier2_start,
                    )
        except concurrent.futures.TimeoutError:
            unfinished = [s for f, s in futures.items() if not f.done()]
            log.error(
                "Tier-2 deadline (%.0f min) hit — %d/%d symbols unfinished, "
                "continuing with partial results: %s",
                TIER2_DEADLINE_MINUTES, len(unfinished), len(futures),
                ", ".join(unfinished[:15]),
            )
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        log.info(
            "Tier 2 finished: %d results from %d symbols in %.0fs",
            len(results), len(futures), time.monotonic() - tier2_start,
        )
        get_engine().log_summary("Fetch engine (run totals)")

        # The intraday live refresh (core/live_refresh.py) re-scores these
        # every few minutes; keeping their histories saves re-downloading.
        global DEEP_RUN_HISTORIES
        DEEP_RUN_HISTORIES = {sym.replace(".NS", ""): df for sym, _score, df in shortlist}

        # Signals by rank within the run (DN-43), before the risk engine reads
        # them; score_history is written here, after ranking, not per symbol.
        assign_rank_signals(results)
        for r in results:
            save_score_history(r)
        results = apply_risk_to_results(results)
        publish_risk_stage_events(results)
        results.sort(key=lambda item: item.get("score", 0), reverse=True)
        publish_event(
            StockEvent(
                stage=PipelineStage.DEPLOYMENT,
                event_type=EventType.API_READY,
                severity=EventSeverity.INFO,
                payload={"result_count": len(results), "market": market},
            )
        )
        publish_event(
            StockEvent(
                stage=PipelineStage.DEPLOYMENT,
                event_type=EventType.PIPELINE_COMPLETED,
                payload={
                    "processed": len(results),
                    "screened": screened_count,
                    "requested": len(symbols),
                },
            )
        )
        log.info(
            "Modular analysis complete: %d/%d stocks processed (source: %s)",
            len(results), len(symbols), source_label,
        )

        # Close the feedback loop: fill forward-return labels for past runs
        # now that today's bhavcopy closes are in the lake — after filling
        # any sessions no run saved, so labels count NSE's real sessions.
        try:
            backfill_bhavcopy()
        except Exception as exc:
            log.warning("Bhavcopy backfill failed: %s", exc)
        try:
            from core.backtest.labels import backfill_labels
            backfill_labels()
        except Exception as exc:
            log.warning("Label backfill failed: %s", exc)

        return results
    finally:
        close_lake()


def get_modular_market_conditions() -> dict:
    """Return market conditions using the modular regime feature layer."""
    try:
        init_schema()
        return _market_payload(compute_regime_features())
    finally:
        close_lake()
