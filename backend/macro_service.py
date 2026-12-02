import time
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

try:
    import yfinance as yf
    YF_AVAILABLE = True
except ImportError:
    yf = None
    YF_AVAILABLE = False


YF_TICKERS = {
    "GOLD_FUT": "GC=F",
    "DXY": "DX-Y.NYB",
    "US10Y": "^TNX",
    "XAGUSD": "SI=F",
    "SPX": "^GSPC",
    "VIX": "^VIX",
}

MACRO_META = {
    "DXY": {"label": "US Dollar Index", "expected_corr": -1, "unit": ""},
    "US10Y": {"label": "US 10Y Yield", "expected_corr": -1, "unit": "%"},
    "XAGUSD": {"label": "Silver Spot/Fut", "expected_corr": 1, "unit": "$"},
    "SPX": {"label": "S&P 500 Index", "expected_corr": 0, "unit": ""},
    "VIX": {"label": "CBOE Volatility", "expected_corr": 1, "unit": ""},
}


class MacroService:
    """Fetches cross-asset macro drivers for Gold and computes correlations & divergence alerts."""

    def __init__(self, config: Dict[str, Any], mt5_service: Any):
        self.cfg = config.get("mt5", {})
        self.mt5_service = mt5_service
        self._last_yf_fetch = 0.0
        self._cache: Dict[str, Any] = self._build_fallback_snapshot(2665.40, 0.50)

    def _build_fallback_snapshot(self, gold_price: float, gold_chg_pct: float) -> Dict[str, Any]:
        drivers = [
            {"symbol": "DXY", "label": "US Dollar Index", "price": 106.15, "change": -0.24, "change_pct": -0.23, "corr_20d": -0.78, "gold_impact": "TAILWIND", "source": "CACHE"},
            {"symbol": "US10Y", "label": "US 10Y Yield", "price": 4.24, "change": -0.05, "change_pct": -1.16, "corr_20d": -0.71, "gold_impact": "TAILWIND", "source": "CACHE"},
            {"symbol": "XAGUSD", "label": "Silver Spot/Fut", "price": 30.85, "change": 0.32, "change_pct": 1.05, "corr_20d": 0.88, "gold_impact": "TAILWIND", "source": "CACHE"},
            {"symbol": "SPX", "label": "S&P 500 Index", "price": 6032.40, "change": 18.20, "change_pct": 0.30, "corr_20d": 0.14, "gold_impact": "NEUTRAL", "source": "CACHE"},
            {"symbol": "VIX", "label": "CBOE Volatility", "price": 13.85, "change": -0.42, "change_pct": -2.94, "corr_20d": 0.22, "gold_impact": "NEUTRAL", "source": "CACHE"},
        ]
        ratio = round(gold_price / 30.85, 2) if gold_price else 86.40
        return {
            "drivers": drivers,
            "gold_silver_ratio": ratio,
            "macro_score": 42,
            "macro_bias": "BULLISH TAILWIND",
            "divergences": [],
            "updated_at": int(time.time()),
        }

    def refresh(self, gold_price: float, gold_chg_pct: float) -> Dict[str, Any]:
        now = time.time()
        # Refresh yfinance at most once every 90 seconds
        if YF_AVAILABLE and (now - self._last_yf_fetch) >= 90.0:
            self._last_yf_fetch = now
            try:
                self._fetch_yfinance_and_merge(gold_price, gold_chg_pct)
            except Exception:
                pass

        # Overlay any live MT5 quotes (DXY, XAGUSD, SPX, VIX) if broker offers them
        sym_map = self.cfg.get("macro_symbol_map", {})
        for d in self._cache["drivers"]:
            cands = sym_map.get(d["symbol"])
            if cands:
                q = self.mt5_service.get_mt5_symbol_quote(cands)
                if q:
                    d["price"] = q["price"]
                    d["change"] = q["change"]
                    d["change_pct"] = q["change_pct"]
                    d["source"] = "MT5"

        self._recalculate_analytics(gold_price, gold_chg_pct)
        return self._cache

    def _fetch_yfinance_and_merge(self, gold_price: float, gold_chg_pct: float) -> None:
        tickers = list(YF_TICKERS.values())
        data = yf.download(
            tickers=tickers,
            period="1mo",
            interval="1d",
            progress=False,
            auto_adjust=False,
            threads=False,
            timeout=5,
        )
        if data is None or data.empty:
            return

        closes = data["Close"] if "Close" in data else data
        if isinstance(closes, pd.Series):
            return

        returns = closes.pct_change().dropna(how="all")
        gold_ret = returns["GC=F"] if "GC=F" in returns else None

        new_drivers: List[Dict[str, Any]] = []
        for sym, yf_sym in YF_TICKERS.items():
            if sym == "GOLD_FUT":
                continue
            if yf_sym not in closes:
                continue
            s = closes[yf_sym].dropna()
            if len(s) < 2:
                continue
            last_p = float(s.iloc[-1])
            prev_p = float(s.iloc[-2])
            chg = last_p - prev_p
            chg_pct = (chg / prev_p) * 100.0 if prev_p else 0.0

            corr_val = 0.0
            if gold_ret is not None and yf_sym in returns:
                aligned = pd.concat([gold_ret, returns[yf_sym]], axis=1).dropna().tail(20)
                if len(aligned) >= 5:
                    c = aligned.iloc[:, 0].corr(aligned.iloc[:, 1])
                    if not pd.isna(c):
                        corr_val = round(float(c), 2)

            new_drivers.append(
                {
                    "symbol": sym,
                    "label": MACRO_META[sym]["label"],
                    "price": round(last_p, 2),
                    "change": round(chg, 2),
                    "change_pct": round(chg_pct, 2),
                    "corr_20d": corr_val,
                    "gold_impact": "NEUTRAL",
                    "source": "YF",
                }
            )

        if new_drivers:
            self._cache["drivers"] = new_drivers
            self._cache["updated_at"] = int(time.time())

    def _recalculate_analytics(self, gold_price: float, gold_chg_pct: float) -> None:
        drivers = self._cache["drivers"]
        score = 0.0
        divergences: List[str] = []
        silver_price = None

        for d in drivers:
            sym = d["symbol"]
            chg_pct = float(d["change_pct"])
            expected = MACRO_META[sym]["expected_corr"]

            if sym == "XAGUSD" and d["price"] > 0:
                silver_price = float(d["price"])

            # Impact on Gold
            if expected == -1:
                if chg_pct <= -0.15:
                    d["gold_impact"] = "TAILWIND"
                    score += min(35.0, abs(chg_pct) * (45.0 if sym == "DXY" else 20.0))
                elif chg_pct >= 0.15:
                    d["gold_impact"] = "HEADWIND"
                    score -= min(35.0, abs(chg_pct) * (45.0 if sym == "DXY" else 20.0))
                else:
                    d["gold_impact"] = "NEUTRAL"
            elif expected == 1:
                if chg_pct >= 0.25:
                    d["gold_impact"] = "TAILWIND"
                    score += min(25.0, abs(chg_pct) * (18.0 if sym == "XAGUSD" else 6.0))
                elif chg_pct <= -0.25:
                    d["gold_impact"] = "HEADWIND"
                    score -= min(25.0, abs(chg_pct) * (18.0 if sym == "XAGUSD" else 6.0))
                else:
                    d["gold_impact"] = "NEUTRAL"
            else:
                d["gold_impact"] = "NEUTRAL"

            # Divergence checks
            if sym == "DXY":
                if chg_pct <= -0.25 and gold_chg_pct <= -0.20:
                    divergences.append("DXY falling but XAUUSD weak (bearish divergence)")
                elif chg_pct >= 0.25 and gold_chg_pct >= 0.25:
                    divergences.append("DXY rising yet XAUUSD strong (hidden gold bid)")
            elif sym == "US10Y":
                if chg_pct >= 1.2 and gold_chg_pct >= 0.30:
                    divergences.append("Yields surging yet Gold rallying (safe-haven / CB bid)")
            elif sym == "XAGUSD":
                if chg_pct >= 1.0 and gold_chg_pct <= 0.10:
                    divergences.append("Silver outperforming Gold sharply (watch XAU catch-up)")

        score_int = int(max(-100, min(100, round(score))))
        if score_int >= 30:
            bias = "STRONG BULLISH MACRO"
        elif score_int >= 10:
            bias = "BULLISH TAILWIND"
        elif score_int <= -30:
            bias = "STRONG BEARISH MACRO"
        elif score_int <= -10:
            bias = "BEARISH HEADWIND"
        else:
            bias = "NEUTRAL / MIXED"

        self._cache["macro_score"] = score_int
        self._cache["macro_bias"] = bias
        self._cache["divergences"] = divergences
        if silver_price and silver_price > 0 and gold_price > 0:
            self._cache["gold_silver_ratio"] = round(gold_price / silver_price, 2)
