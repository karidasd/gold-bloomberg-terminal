import math
import random
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    mt5 = None
    MT5_AVAILABLE = False

try:
    import yfinance as yf
    YF_AVAILABLE = True
except ImportError:
    yf = None
    YF_AVAILABLE = False


TF_MAP = {
    "M1": getattr(mt5, "TIMEFRAME_M1", 1) if mt5 else 1,
    "M5": getattr(mt5, "TIMEFRAME_M5", 5) if mt5 else 5,
    "M15": getattr(mt5, "TIMEFRAME_M15", 15) if mt5 else 15,
    "M30": getattr(mt5, "TIMEFRAME_M30", 30) if mt5 else 30,
    "H1": getattr(mt5, "TIMEFRAME_H1", 60) if mt5 else 60,
    "H4": getattr(mt5, "TIMEFRAME_H4", 240) if mt5 else 240,
    "D1": getattr(mt5, "TIMEFRAME_D1", 1440) if mt5 else 1440,
}

TF_SECONDS = {
    "M1": 60,
    "M5": 300,
    "M15": 900,
    "M30": 1800,
    "H1": 3600,
    "H4": 14400,
    "D1": 86400,
}


class MT5Service:
    """Real-time MetaTrader 5 bridge with automatic simulation fallback."""

    def __init__(self, config: Dict[str, Any]):
        self.cfg = config.get("mt5", {})
        self.risk_cfg = config.get("risk", {})
        self.data_source = str(self.cfg.get("data_source", "PUBLIC")).upper()
        self.public_ticker = self.cfg.get("public_gold_ticker", "GC=F")
        self.connected = False
        self.gold_symbol: str = "XAUUSD"
        self.last_connect_attempt = 0.0
        self.point = 0.01
        self.digits = 2
        self.contract_size = 100.0
        self.mode = "PUBLIC" if self.data_source == "PUBLIC" else "SIM"

        # Paper / Public feed state (100% independent of personal MT5)
        self._sim_balance = 100000.00
        self._sim_price = 2665.40
        self._sim_open = 2652.10
        self._sim_high = 2674.80
        self._sim_low = 2646.20
        self._sim_positions: List[Dict[str, Any]] = []
        self._sim_pending: List[Dict[str, Any]] = []
        self._sim_next_ticket = 910001
        self._sim_candles_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._pub_candles_cache: Dict[str, Dict[str, Any]] = {}
        self._pub_tick_last_fetch = 0.0
        self._pub_levels_cache: Optional[Dict[str, Any]] = None
        self._pub_levels_ts = 0.0
        self._spread_history: List[int] = []
        self._tick_tape: List[Dict[str, Any]] = []
        self._last_bid_seen: Optional[float] = None

    def connect(self, force: bool = False) -> bool:
        # Never connect to personal MT5 when running in PUBLIC data mode
        if self.data_source != "MT5":
            self.connected = False
            self.mode = "PUBLIC"
            return False

        if not MT5_AVAILABLE:
            self.connected = False
            self.mode = "PUBLIC"
            return False

        now = time.time()
        if self.connected and not force:
            info = mt5.terminal_info()
            if info is not None:
                return True
            self.connected = False

        if not force and (now - self.last_connect_attempt) < 8.0:
            return self.connected

        self.last_connect_attempt = now
        try:
            if not mt5.initialize():
                self.connected = False
                self.mode = "SIM"
                return False

            candidates = self.cfg.get(
                "gold_symbol_candidates",
                ["XAUUSD", "XAUUSDm", "XAUUSD.a", "GOLD"],
            )
            chosen = None
            for sym in candidates:
                info = mt5.symbol_info(sym)
                if info is not None:
                    mt5.symbol_select(sym, True)
                    chosen = sym
                    self.point = info.point or 0.01
                    self.digits = info.digits or 2
                    self.contract_size = info.trade_contract_size or 100.0
                    break

            if chosen is None:
                all_syms = mt5.symbols_get() or []
                for s in all_syms:
                    if "XAU" in s.name.upper() or "GOLD" in s.name.upper():
                        mt5.symbol_select(s.name, True)
                        chosen = s.name
                        self.point = s.point or 0.01
                        self.digits = s.digits or 2
                        self.contract_size = s.trade_contract_size or 100.0
                        break

            self.gold_symbol = chosen or "XAUUSD"
            self.connected = True
            self.mode = "LIVE"
            return True
        except Exception:
            self.connected = False
            self.mode = "SIM"
            return False

    def _refresh_public_gold_quote(self) -> bool:
        """Fetches real live Gold (GC=F) price from Yahoo Finance every 20s."""
        if not YF_AVAILABLE:
            return False
        now = time.time()
        if (now - self._pub_tick_last_fetch) < 20.0:
            return self.mode == "PUBLIC_LIVE"
        self._pub_tick_last_fetch = now
        try:
            df = yf.download(
                self.public_ticker,
                period="5d",
                interval="5m",
                progress=False,
                auto_adjust=False,
                threads=False,
                timeout=5,
            )
            if df is None or df.empty:
                return False
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = df.dropna(subset=["Close"])
            if len(df) < 2:
                return False
            self._sim_price = round(float(df["Close"].iloc[-1]), 2)
            today_date = df.index[-1].date()
            today_df = df[df.index.date == today_date]
            prev_df = df[df.index.date < today_date]
            if not today_df.empty:
                self._sim_open = round(float(today_df["Open"].iloc[0]), 2)
                self._sim_high = round(float(today_df["High"].max()), 2)
                self._sim_low = round(float(today_df["Low"].min()), 2)
            if not prev_df.empty:
                self._sim_open = round(float(prev_df["Close"].iloc[-1]), 2)
            self.mode = "PUBLIC_LIVE"
            return True
        except Exception:
            return False

    def _fetch_public_candles(self, tf: str, count: int) -> Optional[List[Dict[str, Any]]]:
        """Fetches real Gold OHLCV candles from Yahoo Finance (GC=F) with 45s cache."""
        if not YF_AVAILABLE:
            return None
        now = time.time()
        cached = self._pub_candles_cache.get(tf)
        if cached and (now - cached["ts"]) < 45.0:
            return cached["bars"][-count:]

        yf_map = {
            "M1": ("1d", "1m"),
            "M5": ("5d", "5m"),
            "M15": ("1mo", "15m"),
            "M30": ("1mo", "30m"),
            "H1": ("2mo", "60m"),
            "H4": ("6mo", "60m"),
            "D1": ("1y", "1d"),
        }
        period, interval = yf_map.get(tf, ("1mo", "15m"))
        try:
            df = yf.download(
                self.public_ticker,
                period=period,
                interval=interval,
                progress=False,
                auto_adjust=False,
                threads=False,
                timeout=6,
            )
            if df is None or df.empty:
                return None
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = df.dropna(subset=["Open", "High", "Low", "Close"])
            if tf == "H4":
                df = df.resample("4h").agg({
                    "Open": "first",
                    "High": "max",
                    "Low": "min",
                    "Close": "last",
                    "Volume": "sum",
                }).dropna()
            bars = []
            for idx, r in df.tail(count).iterrows():
                ts = int(idx.timestamp())
                bars.append(
                    {
                        "time": ts,
                        "open": round(float(r["Open"]), 2),
                        "high": round(float(r["High"]), 2),
                        "low": round(float(r["Low"]), 2),
                        "close": round(float(r["Close"]), 2),
                        "volume": int(r["Volume"]) if not pd.isna(r.get("Volume", 0)) else 100,
                    }
                )
            if bars:
                self._sim_price = bars[-1]["close"]
                self.mode = "PUBLIC_LIVE"
                self._pub_candles_cache[tf] = {"ts": now, "bars": bars}
                return bars
        except Exception:
            return None
        return None

    def _step_simulation(self) -> Dict[str, Any]:
        is_pub = self._refresh_public_gold_quote()
        if not is_pub:
            drift = random.gauss(0.0, 0.35)
            self._sim_price = round(max(1800.0, self._sim_price + drift), 2)
        self._sim_high = max(self._sim_high, self._sim_price)
        self._sim_low = min(self._sim_low, self._sim_price)
        spread_usd = round(random.uniform(0.14, 0.26), 2)
        bid = self._sim_price
        ask = round(bid + spread_usd, 2)
        chg = bid - self._sim_open
        chg_pct = (chg / self._sim_open) * 100.0 if self._sim_open else 0.0

        # Update paper positions PnL
        for p in self._sim_positions:
            curr = bid if p["type"] == "BUY" else ask
            p["current_price"] = curr
            diff = (curr - p["open_price"]) if p["type"] == "BUY" else (p["open_price"] - curr)
            p["profit"] = round(diff * p["volume"] * 100.0, 2)

        return {
            "symbol": "XAUUSD" if is_pub else self.gold_symbol,
            "mode": "PUBLIC" if is_pub else "SIM",
            "bid": bid,
            "ask": ask,
            "last": bid,
            "spread_pts": int(round(spread_usd / 0.01)),
            "spread_usd": spread_usd,
            "change": round(chg, 2),
            "change_pct": round(chg_pct, 2),
            "day_open": self._sim_open,
            "day_high": round(self._sim_high, 2),
            "day_low": round(self._sim_low, 2),
            "tape": self._record_and_compute_tape(bid),
            "timestamp": int(time.time()),
        }

    def get_gold_tick(self) -> Dict[str, Any]:
        if not self.connect():
            return self._step_simulation()

        tick = mt5.symbol_info_tick(self.gold_symbol)
        if tick is None:
            return self._step_simulation()

        bid = float(tick.bid)
        ask = float(tick.ask)
        spread_usd = round(ask - bid, self.digits)
        spread_pts = int(round(spread_usd / self.point)) if self.point else 0
        self._spread_history.append(spread_pts)
        if len(self._spread_history) > 120:
            self._spread_history.pop(0)
        avg_spread = sum(self._spread_history) / len(self._spread_history) if self._spread_history else spread_pts
        spread_spike = bool(len(self._spread_history) >= 15 and spread_pts >= max(avg_spread * 1.8, avg_spread + 15))

        d1 = mt5.copy_rates_from_pos(self.gold_symbol, TF_MAP["D1"], 0, 2)
        day_open = float(d1[-1]["open"]) if d1 is not None and len(d1) >= 1 else bid
        day_high = float(d1[-1]["high"]) if d1 is not None and len(d1) >= 1 else bid
        day_low = float(d1[-1]["low"]) if d1 is not None and len(d1) >= 1 else bid
        prev_close = float(d1[-2]["close"]) if d1 is not None and len(d1) >= 2 else day_open

        chg = bid - prev_close
        chg_pct = (chg / prev_close) * 100.0 if prev_close else 0.0

        return {
            "symbol": self.gold_symbol,
            "mode": "LIVE",
            "bid": round(bid, self.digits),
            "ask": round(ask, self.digits),
            "last": round(bid, self.digits),
            "spread_pts": spread_pts,
            "avg_spread_pts": round(avg_spread, 1),
            "spread_spike": spread_spike,
            "spread_usd": spread_usd,
            "change": round(chg, 2),
            "change_pct": round(chg_pct, 2),
            "day_open": round(day_open, self.digits),
            "day_high": round(day_high, self.digits),
            "day_low": round(day_low, self.digits),
            "tape": self._record_and_compute_tape(bid),
            "timestamp": int(tick.time),
        }

    def _record_and_compute_tape(self, bid: float) -> Dict[str, Any]:
        now = time.time()
        # In LIVE mode, sample real MT5 ticks from last 60s for institutional accuracy
        if self.connected and mt5 is not None:
            try:
                t_from = datetime.fromtimestamp(now - 60, tz=timezone.utc)
                ticks = mt5.copy_ticks_from(self.gold_symbol, t_from, 600, mt5.COPY_TICKS_INFO)
                if ticks is not None and len(ticks) >= 2:
                    bids = ticks["bid"]
                    diffs = np.diff(bids)
                    buys = int(np.sum(diffs > 0))
                    sells = int(np.sum(diffs < 0))
                    total = buys + sells
                    buy_pct = round((buys / total) * 100.0, 1) if total > 0 else 50.0
                    vel = round(len(ticks) / 60.0, 1)
                    bias = "AGGR BUY" if buy_pct >= 60 else "AGGR SELL" if buy_pct <= 40 else "BALANCED"
                    return {
                        "buy_pct": buy_pct,
                        "sell_pct": round(100.0 - buy_pct, 1),
                        "velocity": vel,
                        "ticks_60s": int(len(ticks)),
                        "bias": bias,
                    }
            except Exception:
                pass

        # Fallback rolling tape
        if self._last_bid_seen is not None and bid != self._last_bid_seen:
            self._tick_tape.append({"ts": now, "dir": 1 if bid > self._last_bid_seen else -1})
        self._last_bid_seen = bid
        self._tick_tape = [t for t in self._tick_tape if (now - t["ts"]) <= 60.0]
        buys = sum(1 for t in self._tick_tape if t["dir"] > 0)
        sells = sum(1 for t in self._tick_tape if t["dir"] < 0)
        total = buys + sells
        buy_pct = round((buys / total) * 100.0, 1) if total > 0 else 50.0
        vel = round(total / 60.0, 2)
        bias = "AGGR BUY" if buy_pct >= 60 else "AGGR SELL" if buy_pct <= 40 else "BALANCED"
        return {
            "buy_pct": buy_pct,
            "sell_pct": round(100.0 - buy_pct, 1),
            "velocity": vel,
            "ticks_60s": total,
            "bias": bias,
        }

    def get_candles(self, timeframe: str = "M15", count: int = 240) -> Dict[str, Any]:
        tf = timeframe.upper()
        if tf not in TF_MAP:
            tf = "M15"

        if not self.connect():
            pub_bars = self._fetch_public_candles(tf, count)
            candles = pub_bars if pub_bars else self._get_sim_candles(tf, count)
            return self._enrich_candles_payload(tf, candles)

        rates = mt5.copy_rates_from_pos(self.gold_symbol, TF_MAP[tf], 0, count)
        if rates is None or len(rates) == 0:
            candles = self._get_sim_candles(tf, count)
            return self._enrich_candles_payload(tf, candles)

        candles = []
        for r in rates:
            candles.append(
                {
                    "time": int(r["time"]),
                    "open": round(float(r["open"]), self.digits),
                    "high": round(float(r["high"]), self.digits),
                    "low": round(float(r["low"]), self.digits),
                    "close": round(float(r["close"]), self.digits),
                    "volume": int(r["tick_volume"]),
                }
            )
        return self._enrich_candles_payload(tf, candles)

    def _get_sim_candles(self, tf: str, count: int) -> List[Dict[str, Any]]:
        step = TF_SECONDS.get(tf, 900)
        now = int(time.time())
        aligned_now = now - (now % step)

        if tf in self._sim_candles_cache and len(self._sim_candles_cache[tf]) >= count:
            bars = self._sim_candles_cache[tf]
            last = bars[-1]
            if last["time"] == aligned_now:
                last["close"] = self._sim_price
                last["high"] = max(last["high"], self._sim_price)
                last["low"] = min(last["low"], self._sim_price)
                last["volume"] += random.randint(1, 9)
                return bars[-count:]

        # Generate realistic gold price series ending at _sim_price
        rng = random.Random(42 + step)
        scale = math.sqrt(step / 900.0) * 2.4
        prices = [self._sim_price]
        for _ in range(count - 1):
            prices.append(prices[-1] - rng.gauss(0.0, scale))
        prices.reverse()

        bars = []
        for i, close_p in enumerate(prices):
            t = aligned_now - (count - 1 - i) * step
            open_p = prices[i - 1] if i > 0 else close_p - rng.gauss(0.0, scale * 0.5)
            wick_up = abs(rng.gauss(0.0, scale * 0.6))
            wick_dn = abs(rng.gauss(0.0, scale * 0.6))
            high_p = max(open_p, close_p) + wick_up
            low_p = min(open_p, close_p) - wick_dn
            bars.append(
                {
                    "time": t,
                    "open": round(open_p, 2),
                    "high": round(high_p, 2),
                    "low": round(low_p, 2),
                    "close": round(close_p, 2),
                    "volume": rng.randint(180, 2400),
                }
            )
        self._sim_candles_cache[tf] = bars
        return bars

    def _enrich_candles_payload(self, tf: str, candles: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not candles:
            return {"timeframe": tf, "candles": [], "vwap": [], "metrics": {}}

        df = pd.DataFrame(candles)
        # Session VWAP (resets daily UTC)
        dates = pd.to_datetime(df["time"], unit="s", utc=True).dt.date
        tp = (df["high"] + df["low"] + df["close"]) / 3.0
        vol = df["volume"].replace(0, 1)
        df["tpv"] = tp * vol
        df["cum_tpv"] = df.groupby(dates)["tpv"].cumsum()
        df["cum_vol"] = df.groupby(dates)["volume"].transform(lambda s: s.replace(0, 1).cumsum())
        df["vwap"] = (df["cum_tpv"] / df["cum_vol"]).round(2)

        vwap_series = [
            {"time": int(row.time), "value": float(row.vwap)}
            for row in df[["time", "vwap"]].itertuples(index=False)
        ]

        # ATR(14)
        prev_close = df["close"].shift(1)
        tr = pd.concat(
            [
                df["high"] - df["low"],
                (df["high"] - prev_close).abs(),
                (df["low"] - prev_close).abs(),
            ],
            axis=1,
        ).max(axis=1)
        atr14 = float(tr.rolling(14).mean().iloc[-1]) if len(df) >= 14 else float(tr.mean())

        # RSI(14)
        delta = df["close"].diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi_series = 100 - (100 / (1 + rs))
        rsi14 = float(rsi_series.iloc[-1]) if not pd.isna(rsi_series.iloc[-1]) else 50.0

        # EMA 20 / 50 Trend Bias
        ema20 = float(df["close"].ewm(span=20, adjust=False).mean().iloc[-1])
        ema50 = float(df["close"].ewm(span=50, adjust=False).mean().iloc[-1])
        last_close = float(df["close"].iloc[-1])
        last_vwap = float(df["vwap"].iloc[-1])

        if last_close > ema20 > ema50 and last_close > last_vwap:
            trend = "STRONG BULL"
        elif last_close > ema50:
            trend = "BULLISH"
        elif last_close < ema20 < ema50 and last_close < last_vwap:
            trend = "STRONG BEAR"
        elif last_close < ema50:
            trend = "BEARISH"
        else:
            trend = "NEUTRAL"

        # Volatility regime
        atr_avg = float(tr.rolling(50).mean().iloc[-1]) if len(df) >= 50 else atr14
        atr_ratio = atr14 / atr_avg if atr_avg > 0 else 1.0
        if atr_ratio >= 1.45:
            vol_regime = "EXTREME"
        elif atr_ratio >= 1.15:
            vol_regime = "HIGH"
        elif atr_ratio <= 0.75:
            vol_regime = "LOW"
        else:
            vol_regime = "NORMAL"

        levels = self.get_key_levels(last_close)
        vol_profile = self._compute_volume_profile(df)
        fvg_data = self._detect_fvg_and_sweeps(candles, levels)

        return {
            "timeframe": tf,
            "mode": self.mode,
            "symbol": self.gold_symbol,
            "candles": candles,
            "vwap": vwap_series,
            "levels": levels,
            "volume_profile": vol_profile,
            "fvg": fvg_data["fvgs"],
            "markers": fvg_data["markers"],
            "metrics": {
                "atr14": round(atr14, 2),
                "rsi14": round(rsi14, 1),
                "ema20": round(ema20, 2),
                "ema50": round(ema50, 2),
                "vwap": round(last_vwap, 2),
                "poc": vol_profile.get("poc"),
                "trend": trend,
                "vol_regime": vol_regime,
                "adr14": levels["adr14"],
                "today_range": levels["today_range"],
                "adr_used_pct": levels["adr_used_pct"],
            },
        }

    def _compute_volume_profile(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Computes Session Volume Profile (POC, VAH, VAL) on recent bars."""
        if df.empty:
            return {"poc": None, "vah": None, "val": None}
        recent = df.tail(120)
        lo = float(recent["low"].min())
        hi = float(recent["high"].max())
        if hi <= lo:
            return {"poc": round(lo, 2), "vah": round(hi, 2), "val": round(lo, 2)}

        bins = 36
        edges = np.linspace(lo, hi, bins + 1)
        mids = (edges[:-1] + edges[1:]) / 2.0
        vol_hist = np.zeros(bins, dtype=float)
        tp = ((recent["high"] + recent["low"] + recent["close"]) / 3.0).to_numpy()
        vols = recent["volume"].replace(0, 1).to_numpy(dtype=float)

        idx = np.clip(np.digitize(tp, edges) - 1, 0, bins - 1)
        for i, v in zip(idx, vols):
            vol_hist[i] += v

        poc_idx = int(np.argmax(vol_hist))
        total_vol = float(vol_hist.sum())
        target_vol = total_vol * 0.70
        acc_vol = float(vol_hist[poc_idx])
        left = poc_idx
        right = poc_idx
        while acc_vol < target_vol and (left > 0 or right < bins - 1):
            next_l = vol_hist[left - 1] if left > 0 else -1.0
            next_r = vol_hist[right + 1] if right < bins - 1 else -1.0
            if next_r >= next_l and right < bins - 1:
                right += 1
                acc_vol += float(vol_hist[right])
            elif left > 0:
                left -= 1
                acc_vol += float(vol_hist[left])
            else:
                break

        return {
            "poc": round(float(mids[poc_idx]), 2),
            "vah": round(float(mids[right]), 2),
            "val": round(float(mids[left]), 2),
        }

    def _detect_fvg_and_sweeps(self, candles: List[Dict[str, Any]], levels: Dict[str, Any]) -> Dict[str, Any]:
        """Detects active unmitigated Fair Value Gaps (FVG) and Asian/PDH-PDL liquidity sweeps."""
        fvgs: List[Dict[str, Any]] = []
        markers: List[Dict[str, Any]] = []
        n = len(candles)
        if n < 5:
            return {"fvgs": fvgs, "markers": markers}

        # Scan last 80 bars for FVGs
        start_i = max(2, n - 80)
        for i in range(start_i, n):
            c0 = candles[i - 2]
            c2 = candles[i]
            # Bullish FVG: c0.high < c2.low
            if c0["high"] < c2["low"] and (c2["low"] - c0["high"]) >= 0.80:
                gap_low = c0["high"]
                gap_high = c2["low"]
                mitigated = any(candles[j]["low"] <= gap_low for j in range(i + 1, n))
                if not mitigated:
                    fvgs.append({"type": "BULL_FVG", "low": gap_low, "high": gap_high, "mid": round((gap_low + gap_high) / 2.0, 2), "time": candles[i - 1]["time"]})
                    markers.append({"time": candles[i - 1]["time"], "position": "belowBar", "color": "#00e676", "shape": "arrowUp", "text": "FVG"})
            # Bearish FVG: c0.low > c2.high
            elif c0["low"] > c2["high"] and (c0["low"] - c2["high"]) >= 0.80:
                gap_high = c0["low"]
                gap_low = c2["high"]
                mitigated = any(candles[j]["high"] >= gap_high for j in range(i + 1, n))
                if not mitigated:
                    fvgs.append({"type": "BEAR_FVG", "low": gap_low, "high": gap_high, "mid": round((gap_low + gap_high) / 2.0, 2), "time": candles[i - 1]["time"]})
                    markers.append({"time": candles[i - 1]["time"], "position": "aboveBar", "color": "#ff3b5c", "shape": "arrowDown", "text": "FVG"})

        # Liquidity Sweeps of Asian High/Low or PDH/PDL on last 30 bars
        key_hi = [levels.get("asia_high"), levels.get("pdh")]
        key_lo = [levels.get("asia_low"), levels.get("pdl")]
        for i in range(max(1, n - 30), n):
            c = candles[i]
            for lv in key_hi:
                if lv and c["high"] > lv and c["close"] < lv:
                    markers.append({"time": c["time"], "position": "aboveBar", "color": "#ff9f1c", "shape": "circle", "text": "SWEEP"})
                    break
            for lv in key_lo:
                if lv and c["low"] < lv and c["close"] > lv:
                    markers.append({"time": c["time"], "position": "belowBar", "color": "#00d4ff", "shape": "circle", "text": "SWEEP"})
                    break

        markers.sort(key=lambda m: m["time"])
        return {"fvgs": fvgs[-4:], "markers": markers[-16:]}

    def get_key_levels(self, current_price: float) -> Dict[str, Any]:
        pdh = round(current_price + 14.20, 2)
        pdl = round(current_price - 18.60, 2)
        pdc = round(current_price - 6.40, 2)
        weekly_open = round(current_price - 11.50, 2)
        pwh = round(current_price + 28.40, 2)
        pwl = round(current_price - 31.20, 2)
        asia_high = round(current_price + 6.80, 2)
        asia_low = round(current_price - 8.40, 2)
        adr14 = 34.50
        today_range = 22.10

        if self.connect():
            try:
                d1 = mt5.copy_rates_from_pos(self.gold_symbol, TF_MAP["D1"], 0, 16)
                if d1 is not None and len(d1) >= 2:
                    today = d1[-1]
                    prev = d1[-2]
                    pdh = round(float(prev["high"]), 2)
                    pdl = round(float(prev["low"]), 2)
                    pdc = round(float(prev["close"]), 2)
                    today_range = round(float(today["high"]) - float(today["low"]), 2)
                    hist_ranges = [float(r["high"]) - float(r["low"]) for r in d1[:-1][-14:]]
                    if hist_ranges:
                        adr14 = round(sum(hist_ranges) / len(hist_ranges), 2)

                # Weekly open & Previous Week High/Low (W1)
                w1 = mt5.copy_rates_from_pos(self.gold_symbol, mt5.TIMEFRAME_W1, 0, 2)
                if w1 is not None and len(w1) >= 1:
                    weekly_open = round(float(w1[-1]["open"]), 2)
                if w1 is not None and len(w1) >= 2:
                    pwh = round(float(w1[-2]["high"]), 2)
                    pwl = round(float(w1[-2]["low"]), 2)

                # Asian session (00:00 - 08:00 UTC today)
                h1 = mt5.copy_rates_from_pos(self.gold_symbol, TF_MAP["H1"], 0, 30)
                if h1 is not None and len(h1) > 0:
                    today_utc = datetime.now(timezone.utc).date()
                    asia_bars = [
                        r for r in h1
                        if datetime.fromtimestamp(int(r["time"]), tz=timezone.utc).date() == today_utc
                        and 0 <= datetime.fromtimestamp(int(r["time"]), tz=timezone.utc).hour < 8
                    ]
                    if asia_bars:
                        asia_high = round(max(float(r["high"]) for r in asia_bars), 2)
                        asia_low = round(min(float(r["low"]) for r in asia_bars), 2)
            except Exception:
                pass
        else:
            today_range = round(self._sim_high - self._sim_low, 2)

        adr_used_pct = round((today_range / adr14) * 100.0, 1) if adr14 > 0 else 0.0

        # Psychological round numbers ($50 steps)
        round_above = math.ceil(current_price / 50.0) * 50.0
        round_below = math.floor(current_price / 50.0) * 50.0
        if round_above == current_price:
            round_above += 50.0
        if round_below == current_price:
            round_below -= 50.0

        items = [
            {"name": "PDH (Prev Day High)", "code": "PDH", "price": pdh, "color": "#ff9f1c"},
            {"name": "PDL (Prev Day Low)", "code": "PDL", "price": pdl, "color": "#ff9f1c"},
            {"name": "PDC (Prev Day Close)", "code": "PDC", "price": pdc, "color": "#8b949e"},
            {"name": "Asian Session High", "code": "ASIA_H", "price": asia_high, "color": "#00d4ff"},
            {"name": "Asian Session Low", "code": "ASIA_L", "price": asia_low, "color": "#00d4ff"},
            {"name": "Weekly Open", "code": "W_OPEN", "price": weekly_open, "color": "#c084fc"},
            {"name": "Prev Week High", "code": "PWH", "price": pwh, "color": "#f472b6"},
            {"name": "Prev Week Low", "code": "PWL", "price": pwl, "color": "#f472b6"},
            {"name": f"Psych ${int(round_above)}", "code": "PSYCH_H", "price": round(round_above, 2), "color": "#64748b"},
            {"name": f"Psych ${int(round_below)}", "code": "PSYCH_L", "price": round(round_below, 2), "color": "#64748b"},
        ]
        for it in items:
            diff = round(it["price"] - current_price, 2)
            it["dist_usd"] = diff
            it["dist_pts"] = int(round(diff / 0.01))

        return {
            "pdh": pdh,
            "pdl": pdl,
            "pdc": pdc,
            "asia_high": asia_high,
            "asia_low": asia_low,
            "weekly_open": weekly_open,
            "pwh": pwh,
            "pwl": pwl,
            "adr14": adr14,
            "today_range": today_range,
            "adr_used_pct": adr_used_pct,
            "list": items,
        }

    def get_account_and_positions(self) -> Dict[str, Any]:
        if not self.connect():
            floating = round(sum(p["profit"] for p in self._sim_positions), 2)
            balance = self._sim_balance
            equity = round(balance + floating, 2)
            long_lots = round(sum(p["volume"] for p in self._sim_positions if p["type"] == "BUY"), 2)
            short_lots = round(sum(p["volume"] for p in self._sim_positions if p["type"] == "SELL"), 2)
            return {
                "mode": "PUBLIC" if self.data_source == "PUBLIC" else "SIM",
                "account": {
                    "login": "PAPER-DEMO",
                    "server": "PUBLIC-FEED",
                    "currency": "USD",
                    "balance": balance,
                    "equity": equity,
                    "profit": floating,
                    "margin": round((long_lots + short_lots) * 1300.0, 2),
                    "free_margin": round(equity - (long_lots + short_lots) * 1300.0, 2),
                    "margin_level": 999.9 if (long_lots + short_lots) == 0 else round((equity / ((long_lots + short_lots) * 1300.0)) * 100.0, 1),
                    "daily_pnl": floating,
                    "daily_dd_pct": round((floating / balance) * 100.0, 2),
                    "net_gold_lots": round(long_lots - short_lots, 2),
                    "long_gold_lots": long_lots,
                    "short_gold_lots": short_lots,
                },
                "positions": list(self._sim_positions),
                "pending_orders": list(self._sim_pending),
            }

        acc = mt5.account_info()
        raw_pos = mt5.positions_get() or []

        positions = []
        long_gold = 0.0
        short_gold = 0.0
        for p in raw_pos:
            ptype = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
            sym_up = p.symbol.upper()
            if "XAU" in sym_up or "GOLD" in sym_up:
                if ptype == "BUY":
                    long_gold += float(p.volume)
                else:
                    short_gold += float(p.volume)
            positions.append(
                {
                    "ticket": int(p.ticket),
                    "symbol": p.symbol,
                    "type": ptype,
                    "volume": round(float(p.volume), 2),
                    "open_price": round(float(p.price_open), 2),
                    "current_price": round(float(p.price_current), 2),
                    "sl": round(float(p.sl), 2),
                    "tp": round(float(p.tp), 2),
                    "swap": round(float(p.swap), 2),
                    "profit": round(float(p.profit), 2),
                    "magic": int(p.magic),
                    "comment": p.comment or "",
                    "time": int(p.time),
                }
            )

        # Calculate realized today PnL from history deals
        daily_realized = 0.0
        try:
            now_utc = datetime.now(timezone.utc)
            start_day = datetime(now_utc.year, now_utc.month, now_utc.day, tzinfo=timezone.utc)
            deals = mt5.history_deals_get(start_day, now_utc + timedelta(minutes=5)) or []
            for d in deals:
                if d.entry in (mt5.DEAL_ENTRY_OUT, mt5.DEAL_ENTRY_INOUT):
                    daily_realized += float(d.profit) + float(d.commission) + float(d.swap)
        except Exception:
            pass

        balance = round(float(acc.balance), 2) if acc else 0.0
        equity = round(float(acc.equity), 2) if acc else 0.0
        floating = round(float(acc.profit), 2) if acc else 0.0
        daily_pnl = round(daily_realized + floating, 2)
        daily_dd_pct = round((daily_pnl / balance) * 100.0, 2) if balance > 0 else 0.0

        return {
            "mode": "LIVE",
            "account": {
                "login": acc.login if acc else "",
                "server": acc.server if acc else "",
                "currency": acc.currency if acc else "USD",
                "balance": balance,
                "equity": equity,
                "profit": floating,
                "margin": round(float(acc.margin), 2) if acc else 0.0,
                "free_margin": round(float(acc.margin_free), 2) if acc else 0.0,
                "margin_level": round(float(acc.margin_level), 1) if acc else 0.0,
                "daily_pnl": daily_pnl,
                "daily_dd_pct": daily_dd_pct,
                "net_gold_lots": round(long_gold - short_gold, 2),
                "long_gold_lots": round(long_gold, 2),
                "short_gold_lots": round(short_gold, 2),
            },
            "positions": positions,
            "pending_orders": self.get_pending_orders(),
        }

    def place_gold_order(
        self,
        side: str,
        volume: float,
        sl_points: int = 0,
        tp_points: int = 0,
        comment: str = "GOLD_TERMINAL",
    ) -> Dict[str, Any]:
        side_up = side.upper()
        if side_up not in ("BUY", "SELL"):
            return {"ok": False, "error": "Invalid side. Use BUY or SELL."}
        volume = round(max(0.01, min(float(volume), 20.0)), 2)

        if not self.connect():
            # Paper simulation order
            tick = self._step_simulation()
            entry = tick["ask"] if side_up == "BUY" else tick["bid"]
            sl = 0.0
            tp = 0.0
            if sl_points > 0:
                sl = round(entry - sl_points * 0.01 if side_up == "BUY" else entry + sl_points * 0.01, 2)
            if tp_points > 0:
                tp = round(entry + tp_points * 0.01 if side_up == "BUY" else entry - tp_points * 0.01, 2)
            ticket = self._sim_next_ticket
            self._sim_next_ticket += 1
            self._sim_positions.append(
                {
                    "ticket": ticket,
                    "symbol": self.gold_symbol,
                    "type": side_up,
                    "volume": volume,
                    "open_price": entry,
                    "current_price": entry,
                    "sl": sl,
                    "tp": tp,
                    "swap": 0.0,
                    "profit": 0.0,
                    "magic": int(self.cfg.get("default_magic", 888999)),
                    "comment": f"SIM:{comment}",
                    "time": int(time.time()),
                }
            )
            return {"ok": True, "mode": "SIM", "ticket": ticket, "price": entry, "sl": sl, "tp": tp}

        tick = mt5.symbol_info_tick(self.gold_symbol)
        if tick is None:
            return {"ok": False, "error": f"No tick available for {self.gold_symbol}"}

        order_type = mt5.ORDER_TYPE_BUY if side_up == "BUY" else mt5.ORDER_TYPE_SELL
        price = float(tick.ask) if side_up == "BUY" else float(tick.bid)
        sl = 0.0
        tp = 0.0
        if sl_points > 0:
            sl = round(price - sl_points * self.point if side_up == "BUY" else price + sl_points * self.point, self.digits)
        if tp_points > 0:
            tp = round(price + tp_points * self.point if side_up == "BUY" else price - tp_points * self.point, self.digits)

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.gold_symbol,
            "volume": volume,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": int(self.cfg.get("default_deviation", 30)),
            "magic": int(self.cfg.get("default_magic", 888999)),
            "comment": comment[:28],
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        res = mt5.order_send(request)
        if res is None:
            return {"ok": False, "error": str(mt5.last_error())}
        if res.retcode != mt5.TRADE_RETCODE_DONE:
            # Retry with FOK filling mode if IOC rejected
            request["type_filling"] = mt5.ORDER_FILLING_FOK
            res = mt5.order_send(request)
        if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
            return {"ok": False, "error": f"MT5 retcode {res.retcode if res else 'None'}: {res.comment if res else ''}"}
        return {"ok": True, "mode": "LIVE", "ticket": int(res.order), "price": float(res.price), "sl": sl, "tp": tp}

    def close_position(self, ticket: int) -> Dict[str, Any]:
        if not self.connect():
            before = len(self._sim_positions)
            self._sim_positions = [p for p in self._sim_positions if p["ticket"] != ticket]
            return {"ok": len(self._sim_positions) < before, "mode": "SIM", "ticket": ticket}

        pos_list = mt5.positions_get(ticket=ticket)
        if not pos_list:
            return {"ok": False, "error": f"Position {ticket} not found"}
        p = pos_list[0]
        tick = mt5.symbol_info_tick(p.symbol)
        if tick is None:
            return {"ok": False, "error": f"No tick for {p.symbol}"}

        close_type = mt5.ORDER_TYPE_SELL if p.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
        price = float(tick.bid) if close_type == mt5.ORDER_TYPE_SELL else float(tick.ask)

        req = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": p.symbol,
            "volume": float(p.volume),
            "type": close_type,
            "position": int(p.ticket),
            "price": price,
            "deviation": int(self.cfg.get("default_deviation", 30)),
            "magic": int(p.magic),
            "comment": "GOLD_TERM_CLOSE",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        res = mt5.order_send(req)
        if res is not None and res.retcode != mt5.TRADE_RETCODE_DONE:
            req["type_filling"] = mt5.ORDER_FILLING_FOK
            res = mt5.order_send(req)
        if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
            return {"ok": False, "error": f"Close failed: {res.comment if res else mt5.last_error()}"}
        return {"ok": True, "mode": "LIVE", "ticket": ticket}

    def close_all_positions(self, gold_only: bool = False) -> Dict[str, Any]:
        if not self.connect():
            if gold_only:
                closed = len([p for p in self._sim_positions if "XAU" in p["symbol"].upper() or "GOLD" in p["symbol"].upper()])
                self._sim_positions = [p for p in self._sim_positions if "XAU" not in p["symbol"].upper() and "GOLD" not in p["symbol"].upper()]
            else:
                closed = len(self._sim_positions)
                self._sim_positions = []
            return {"ok": True, "mode": "SIM", "closed": closed, "errors": []}

        raw_pos = mt5.positions_get() or []
        closed = 0
        errors = []
        for p in raw_pos:
            if gold_only and ("XAU" not in p.symbol.upper() and "GOLD" not in p.symbol.upper()):
                continue
            r = self.close_position(int(p.ticket))
            if r.get("ok"):
                closed += 1
            else:
                errors.append(f"{p.ticket}: {r.get('error')}")
        return {"ok": len(errors) == 0, "mode": "LIVE", "closed": closed, "errors": errors}

    def get_mt5_symbol_quote(self, candidates: List[str]) -> Optional[Dict[str, Any]]:
        if not self.connect():
            return None
        for sym in candidates:
            info = mt5.symbol_info(sym)
            if info is None:
                continue
            mt5.symbol_select(sym, True)
            tick = mt5.symbol_info_tick(sym)
            if tick is None or tick.bid <= 0:
                continue
            d1 = mt5.copy_rates_from_pos(sym, TF_MAP["D1"], 0, 2)
            prev_c = float(d1[-2]["close"]) if d1 is not None and len(d1) >= 2 else float(tick.bid)
            chg = float(tick.bid) - prev_c
            chg_pct = (chg / prev_c) * 100.0 if prev_c else 0.0
            return {
                "price": round(float(tick.bid), info.digits or 2),
                "change": round(chg, info.digits or 2),
                "change_pct": round(chg_pct, 2),
                "source": "MT5",
            }
        return None

    def get_mtf_bias(self) -> Dict[str, Any]:
        """Computes Multi-Timeframe Trend & RSI alignment across M5, M15, H1, H4, D1."""
        tfs = ["M5", "M15", "H1", "H4", "D1"]
        items = []
        bull_cnt = 0
        bear_cnt = 0

        for tf in tfs:
            if self.connect():
                rates = mt5.copy_rates_from_pos(self.gold_symbol, TF_MAP[tf], 0, 60)
                if rates is not None and len(rates) >= 20:
                    closes = pd.Series([float(r["close"]) for r in rates])
                else:
                    closes = pd.Series([c["close"] for c in self._get_sim_candles(tf, 60)])
            else:
                closes = pd.Series([c["close"] for c in self._get_sim_candles(tf, 60)])

            ema20 = float(closes.ewm(span=20, adjust=False).mean().iloc[-1])
            ema50 = float(closes.ewm(span=50, adjust=False).mean().iloc[-1])
            last_c = float(closes.iloc[-1])

            delta = closes.diff()
            gain = delta.clip(lower=0).rolling(14).mean()
            loss = (-delta.clip(upper=0)).rolling(14).mean()
            rs = gain / loss.replace(0, np.nan)
            rsi_val = float((100 - (100 / (1 + rs))).iloc[-1])
            if pd.isna(rsi_val):
                rsi_val = 50.0

            if last_c > ema20 and ema20 >= ema50:
                bias = "BULL"
                bull_cnt += 1
            elif last_c < ema20 and ema20 <= ema50:
                bias = "BEAR"
                bear_cnt += 1
            else:
                bias = "FLAT"

            items.append({"tf": tf, "bias": bias, "rsi": round(rsi_val, 1)})

        if bull_cnt >= 4:
            consensus = f"{bull_cnt}/5 BULL"
        elif bear_cnt >= 4:
            consensus = f"{bear_cnt}/5 BEAR"
        else:
            consensus = f"MIXED ({bull_cnt}B/{bear_cnt}S)"

        return {"items": items, "consensus": consensus, "bull": bull_cnt, "bear": bear_cnt}

    def place_pending_gold_order(
        self,
        side: str,
        order_kind: str,
        entry_price: float,
        volume: float,
        sl_points: int = 0,
        tp_points: int = 0,
        comment: str = "GOLD_TERM_PEND",
    ) -> Dict[str, Any]:
        side_up = side.upper()
        kind_up = order_kind.upper()
        if side_up not in ("BUY", "SELL") or kind_up not in ("LIMIT", "STOP"):
            return {"ok": False, "error": "Invalid pending order parameters."}
        volume = round(max(0.01, min(float(volume), 20.0)), 2)
        entry_price = round(float(entry_price), self.digits)

        sl = 0.0
        tp = 0.0
        if sl_points > 0:
            sl = round(entry_price - sl_points * self.point if side_up == "BUY" else entry_price + sl_points * self.point, self.digits)
        if tp_points > 0:
            tp = round(entry_price + tp_points * self.point if side_up == "BUY" else entry_price - tp_points * self.point, self.digits)

        if not self.connect():
            ticket = self._sim_next_ticket
            self._sim_next_ticket += 1
            self._sim_pending.append(
                {
                    "ticket": ticket,
                    "symbol": self.gold_symbol,
                    "type": f"{side_up} {kind_up}",
                    "volume": volume,
                    "price": entry_price,
                    "sl": sl,
                    "tp": tp,
                    "magic": int(self.cfg.get("default_magic", 888999)),
                    "comment": f"SIM:{comment}",
                }
            )
            return {"ok": True, "mode": "SIM", "ticket": ticket, "price": entry_price, "sl": sl, "tp": tp}

        type_map = {
            ("BUY", "LIMIT"): mt5.ORDER_TYPE_BUY_LIMIT,
            ("SELL", "LIMIT"): mt5.ORDER_TYPE_SELL_LIMIT,
            ("BUY", "STOP"): mt5.ORDER_TYPE_BUY_STOP,
            ("SELL", "STOP"): mt5.ORDER_TYPE_SELL_STOP,
        }
        req = {
            "action": mt5.TRADE_ACTION_PENDING,
            "symbol": self.gold_symbol,
            "volume": volume,
            "type": type_map[(side_up, kind_up)],
            "price": entry_price,
            "sl": sl,
            "tp": tp,
            "deviation": int(self.cfg.get("default_deviation", 30)),
            "magic": int(self.cfg.get("default_magic", 888999)),
            "comment": comment[:28],
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_RETURN,
        }
        res = mt5.order_send(req)
        if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
            return {"ok": False, "error": f"Pending rejected: {res.comment if res else mt5.last_error()}"}
        return {"ok": True, "mode": "LIVE", "ticket": int(res.order), "price": entry_price, "sl": sl, "tp": tp}

    def move_to_breakeven(self, ticket: int) -> Dict[str, Any]:
        if not self.connect():
            for p in self._sim_positions:
                if p["ticket"] == ticket:
                    p["sl"] = p["open_price"]
                    return {"ok": True, "mode": "SIM", "ticket": ticket, "sl": p["sl"]}
            return {"ok": False, "error": "Position not found"}

        pos_list = mt5.positions_get(ticket=ticket)
        if not pos_list:
            return {"ok": False, "error": f"Position {ticket} not found"}
        p = pos_list[0]
        req = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": p.symbol,
            "position": int(p.ticket),
            "sl": float(p.price_open),
            "tp": float(p.tp),
        }
        res = mt5.order_send(req)
        if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
            return {"ok": False, "error": f"BE failed: {res.comment if res else mt5.last_error()}"}
        return {"ok": True, "mode": "LIVE", "ticket": ticket, "sl": float(p.price_open)}

    def partial_close_position(self, ticket: int, fraction: float = 0.5) -> Dict[str, Any]:
        fraction = max(0.1, min(0.9, float(fraction)))
        if not self.connect():
            for p in self._sim_positions:
                if p["ticket"] == ticket:
                    close_vol = round(max(0.01, p["volume"] * fraction), 2)
                    if close_vol >= p["volume"]:
                        return self.close_position(ticket)
                    p["volume"] = round(p["volume"] - close_vol, 2)
                    return {"ok": True, "mode": "SIM", "ticket": ticket, "closed_vol": close_vol}
            return {"ok": False, "error": "Position not found"}

        pos_list = mt5.positions_get(ticket=ticket)
        if not pos_list:
            return {"ok": False, "error": f"Position {ticket} not found"}
        p = pos_list[0]
        close_vol = round(max(0.01, float(p.volume) * fraction), 2)
        if close_vol >= float(p.volume):
            return self.close_position(ticket)

        tick = mt5.symbol_info_tick(p.symbol)
        if tick is None:
            return {"ok": False, "error": f"No tick for {p.symbol}"}
        close_type = mt5.ORDER_TYPE_SELL if p.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
        price = float(tick.bid) if close_type == mt5.ORDER_TYPE_SELL else float(tick.ask)

        req = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": p.symbol,
            "volume": close_vol,
            "type": close_type,
            "position": int(p.ticket),
            "price": price,
            "deviation": int(self.cfg.get("default_deviation", 30)),
            "magic": int(p.magic),
            "comment": "GOLD_TERM_PARTIAL",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        res = mt5.order_send(req)
        if res is not None and res.retcode != mt5.TRADE_RETCODE_DONE:
            req["type_filling"] = mt5.ORDER_FILLING_FOK
            res = mt5.order_send(req)
        if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
            return {"ok": False, "error": f"Partial close failed: {res.comment if res else mt5.last_error()}"}
        return {"ok": True, "mode": "LIVE", "ticket": ticket, "closed_vol": close_vol}

    def get_trade_journal(self, days: int = 14) -> Dict[str, Any]:
        """Analyzes MT5 closed deal history: Win Rate, Profit Factor, Session PnL, Magic attribution."""
        if not self.connect():
            return {
                "days": days,
                "total_trades": 0,
                "win_rate": 0.0,
                "profit_factor": 0.0,
                "net_pnl": 0.0,
                "best_trade": 0.0,
                "worst_trade": 0.0,
                "sessions": {"ASIA": 0.0, "LONDON": 0.0, "NEW_YORK": 0.0},
                "by_magic": [],
                "recent": [],
            }

        now_utc = datetime.now(timezone.utc)
        start_dt = now_utc - timedelta(days=days)
        deals = mt5.history_deals_get(start_dt, now_utc + timedelta(minutes=5)) or []

        closed = []
        sessions = {"ASIA": 0.0, "LONDON": 0.0, "NEW_YORK": 0.0}
        by_magic: Dict[int, Dict[str, Any]] = {}

        for d in deals:
            if d.entry not in (mt5.DEAL_ENTRY_OUT, mt5.DEAL_ENTRY_INOUT):
                continue
            pnl = float(d.profit) + float(d.commission) + float(d.swap)
            dt = datetime.fromtimestamp(int(d.time), tz=timezone.utc)
            hr = dt.hour
            if 0 <= hr < 8:
                sess = "ASIA"
            elif 8 <= hr < 13:
                sess = "LONDON"
            else:
                sess = "NEW_YORK"
            sessions[sess] = round(sessions[sess] + pnl, 2)

            magic = int(d.magic)
            if magic not in by_magic:
                by_magic[magic] = {"magic": magic, "label": "MANUAL" if magic == 0 else f"BOT #{magic}", "trades": 0, "wins": 0, "pnl": 0.0}
            by_magic[magic]["trades"] += 1
            if pnl > 0:
                by_magic[magic]["wins"] += 1
            by_magic[magic]["pnl"] = round(by_magic[magic]["pnl"] + pnl, 2)

            closed.append(
                {
                    "time": int(d.time),
                    "symbol": d.symbol,
                    "volume": round(float(d.volume), 2),
                    "pnl": round(pnl, 2),
                    "magic": magic,
                    "session": sess,
                    "comment": d.comment or "",
                }
            )

        total = len(closed)
        wins = [c["pnl"] for c in closed if c["pnl"] > 0]
        losses = [c["pnl"] for c in closed if c["pnl"] < 0]
        gross_win = sum(wins)
        gross_loss = abs(sum(losses))
        pf = round(gross_win / gross_loss, 2) if gross_loss > 0 else (99.0 if gross_win > 0 else 0.0)
        wr = round((len(wins) / total) * 100.0, 1) if total > 0 else 0.0
        net = round(sum(c["pnl"] for c in closed), 2)

        magic_list = sorted(by_magic.values(), key=lambda x: x["pnl"], reverse=True)
        for m in magic_list:
            m["win_rate"] = round((m["wins"] / m["trades"]) * 100.0, 1) if m["trades"] else 0.0

        closed.sort(key=lambda x: x["time"])
        equity_curve = []
        cum = 0.0
        peak = 0.0
        max_dd = 0.0
        for c in closed:
            cum = round(cum + c["pnl"], 2)
            peak = max(peak, cum)
            max_dd = min(max_dd, cum - peak)
            equity_curve.append({"time": c["time"], "pnl": cum})

        closed.reverse()
        return {
            "days": days,
            "total_trades": total,
            "win_rate": wr,
            "profit_factor": pf,
            "net_pnl": net,
            "max_dd_usd": round(max_dd, 2),
            "best_trade": round(max((c["pnl"] for c in closed), default=0.0), 2),
            "worst_trade": round(min((c["pnl"] for c in closed), default=0.0), 2),
            "sessions": sessions,
            "by_magic": magic_list[:8],
            "equity_curve": equity_curve[-60:],
            "recent": closed[:15],
        }

    def get_pending_orders(self) -> List[Dict[str, Any]]:
        if not self.connect():
            return list(self._sim_pending)
        raw = mt5.orders_get() or []
        type_names = {
            mt5.ORDER_TYPE_BUY_LIMIT: "BUY LIMIT",
            mt5.ORDER_TYPE_SELL_LIMIT: "SELL LIMIT",
            mt5.ORDER_TYPE_BUY_STOP: "BUY STOP",
            mt5.ORDER_TYPE_SELL_STOP: "SELL STOP",
            mt5.ORDER_TYPE_BUY_STOP_LIMIT: "BUY STP LIM",
            mt5.ORDER_TYPE_SELL_STOP_LIMIT: "SELL STP LIM",
        }
        out = []
        for o in raw:
            out.append(
                {
                    "ticket": int(o.ticket),
                    "symbol": o.symbol,
                    "type": type_names.get(o.type, str(o.type)),
                    "volume": round(float(o.volume_current), 2),
                    "price": round(float(o.price_open), 2),
                    "sl": round(float(o.sl), 2),
                    "tp": round(float(o.tp), 2),
                    "magic": int(o.magic),
                    "comment": o.comment or "",
                }
            )
        return out

    def cancel_pending_order(self, ticket: int) -> Dict[str, Any]:
        if not self.connect():
            before = len(self._sim_pending)
            self._sim_pending = [o for o in self._sim_pending if o["ticket"] != ticket]
            return {"ok": len(self._sim_pending) < before, "mode": "SIM", "ticket": ticket}
        req = {
            "action": mt5.TRADE_ACTION_REMOVE,
            "order": int(ticket),
        }
        res = mt5.order_send(req)
        if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
            return {"ok": False, "error": f"Cancel failed: {res.comment if res else mt5.last_error()}"}
        return {"ok": True, "mode": "LIVE", "ticket": ticket}
