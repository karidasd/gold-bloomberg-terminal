import os
import threading
import time
from typing import Any, Dict, List

import httpx


class GuardianAlertsService:
    """Auto Risk Guardian (DD / Profit Target / News Lockout), Price Alerts, Telegram Push, and CFTC COT Gold Positioning."""

    def __init__(self, config: Dict[str, Any]):
        risk_cfg = config.get("risk", {})
        tg_cfg = config.get("telegram", {})
        self.tg_enabled = bool(tg_cfg.get("enabled", False)) or bool(os.environ.get("TELEGRAM_BOT_TOKEN"))
        self.tg_token = os.environ.get("TELEGRAM_BOT_TOKEN") or tg_cfg.get("bot_token", "")
        self.tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID") or tg_cfg.get("chat_id", "")
        self.guardian: Dict[str, Any] = {
            "armed": False,
            "max_daily_dd_pct": float(risk_cfg.get("daily_max_drawdown_pct", 3.0)),
            "daily_profit_target_pct": 5.0,
            "auto_news_lockout": False,
            "triggered_reason": "",
            "last_action_ts": 0,
        }
        self._alerts: List[Dict[str, Any]] = []
        self._next_alert_id = 1
        self._triggered_queue: List[Dict[str, Any]] = []

        self._cot_last_fetch = 0.0
        self._cot_cache: Dict[str, Any] = {
            "report_date": "SYNCING...",
            "mm_long": 0,
            "mm_short": 0,
            "mm_net": 0,
            "mm_net_chg": 0,
            "open_interest": 0,
            "bias": "NEUTRAL",
            "source": "PENDING",
        }

    # ---------- GUARDIAN ----------

    def update_guardian(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        for k in ("armed", "max_daily_dd_pct", "daily_profit_target_pct", "auto_news_lockout"):
            if k in patch:
                self.guardian[k] = patch[k]
        if not self.guardian["armed"]:
            self.guardian["triggered_reason"] = ""
        return dict(self.guardian)

    def evaluate_guardian(
        self,
        portfolio: Dict[str, Any],
        lockout: Dict[str, Any],
        mt5_service: Any,
        bot_manager: Any,
    ) -> Dict[str, Any]:
        if not self.guardian["armed"]:
            return dict(self.guardian)

        now = int(time.time())
        # Prevent repeated triggers within 60s
        if (now - self.guardian["last_action_ts"]) < 60:
            return dict(self.guardian)

        acc = (portfolio or {}).get("account") or {}
        dd_pct = float(acc.get("daily_dd_pct", 0.0))

        # 1. Max Daily Drawdown Breach
        max_dd = abs(float(self.guardian["max_daily_dd_pct"]))
        if max_dd > 0 and dd_pct <= -max_dd:
            mt5_service.close_all_positions(gold_only=False)
            bot_manager.kill_all_bots()
            self.guardian["triggered_reason"] = f"DAILY DD LIMIT HIT ({dd_pct:.2f}% <= -{max_dd:.2f}%)"
            self.guardian["last_action_ts"] = now
            self.guardian["armed"] = False
            self._triggered_queue.append(
                {"type": "GUARDIAN", "message": self.guardian["triggered_reason"], "ts": now}
            )
            return dict(self.guardian)

        # 2. Daily Profit Target Lock
        target_pct = abs(float(self.guardian["daily_profit_target_pct"]))
        if target_pct > 0 and dd_pct >= target_pct:
            mt5_service.close_all_positions(gold_only=False)
            bot_manager.kill_all_bots()
            self.guardian["triggered_reason"] = f"DAILY PROFIT TARGET HIT (+{dd_pct:.2f}% >= +{target_pct:.2f}%)"
            self.guardian["last_action_ts"] = now
            self.guardian["armed"] = False
            self._triggered_queue.append(
                {"type": "GUARDIAN", "message": self.guardian["triggered_reason"], "ts": now}
            )
            return dict(self.guardian)

        # 3. Auto News Lockout
        if self.guardian["auto_news_lockout"] and (lockout or {}).get("status") == "LOCKOUT":
            res = bot_manager.kill_all_bots()
            if res.get("killed", 0) > 0:
                ev_title = ((lockout.get("next_event") or {}).get("title")) or "USD High-Impact News"
                self.guardian["triggered_reason"] = f"NEWS LOCKOUT PAUSED {res['killed']} BOTS ({ev_title})"
                self.guardian["last_action_ts"] = now
                self._triggered_queue.append(
                    {"type": "NEWS_GUARD", "message": self.guardian["triggered_reason"], "ts": now}
                )

        return dict(self.guardian)

    # ---------- PRICE ALERTS ----------

    def add_alert(self, price: float, condition: str, note: str = "") -> Dict[str, Any]:
        cond = condition.upper()
        if cond not in ("ABOVE", "BELOW"):
            cond = "ABOVE"
        item = {
            "id": self._next_alert_id,
            "price": round(float(price), 2),
            "condition": cond,
            "note": (note or f"XAU {cond} {price:.2f}")[:40],
            "active": True,
            "created_at": int(time.time()),
        }
        self._next_alert_id += 1
        self._alerts.append(item)
        return item

    def delete_alert(self, alert_id: int) -> bool:
        before = len(self._alerts)
        self._alerts = [a for a in self._alerts if a["id"] != alert_id]
        return len(self._alerts) < before

    def list_alerts(self) -> List[Dict[str, Any]]:
        return list(self._alerts)

    def evaluate_alerts(self, current_price: float) -> List[Dict[str, Any]]:
        fired: List[Dict[str, Any]] = []
        now = int(time.time())
        for a in self._alerts:
            if not a["active"]:
                continue
            hit = (a["condition"] == "ABOVE" and current_price >= a["price"]) or (
                a["condition"] == "BELOW" and current_price <= a["price"]
            )
            if hit:
                a["active"] = False
                a["triggered_at"] = now
                fired.append(
                    {
                        "type": "PRICE_ALERT",
                        "message": f"ALERT HIT: XAUUSD {a['condition']} {a['price']:.2f} ({a['note']})",
                        "price": current_price,
                        "ts": now,
                    }
                )
        if self._triggered_queue:
            fired.extend(self._triggered_queue)
            self._triggered_queue.clear()
        if fired and self.tg_enabled and self.tg_token and self.tg_chat_id:
            for item in fired:
                self._send_telegram_async(f"⚡ GOLD // TERMINAL\n{item['message']}")
        return fired

    def _send_telegram_async(self, text: str) -> None:
        def _post() -> None:
            try:
                url = f"https://api.telegram.org/bot{self.tg_token}/sendMessage"
                with httpx.Client(timeout=4.0) as client:
                    client.post(url, json={"chat_id": self.tg_chat_id, "text": text})
            except Exception:
                pass
        threading.Thread(target=_post, daemon=True).start()

    # ---------- CFTC COT GOLD ----------

    def get_cot_gold(self) -> Dict[str, Any]:
        now = time.time()
        if (now - self._cot_last_fetch) < 3600.0 and self._cot_cache.get("source") == "CFTC":
            return self._cot_cache

        self._cot_last_fetch = now
        url = (
            "https://publicreporting.cftc.gov/resource/72hh-3qpy.json"
            "?$where=market_and_exchange_names%20like%20%27%25GOLD%20-%20COMMODITY%20EXCHANGE%25%27"
            "&$order=report_date_as_yyyy_mm_dd%20DESC&$limit=2"
        )
        try:
            with httpx.Client(timeout=5.0, follow_redirects=True) as client:
                r = client.get(url)
                if r.status_code == 200:
                    rows = r.json()
                    if rows:
                        cur = rows[0]
                        prev = rows[1] if len(rows) > 1 else None
                        mm_long = int(float(cur.get("m_money_positions_long_all", 0)))
                        mm_short = int(float(cur.get("m_money_positions_short_all", 0)))
                        mm_net = mm_long - mm_short
                        oi = int(float(cur.get("open_interest_all", 0)))
                        prev_net = (
                            int(float(prev.get("m_money_positions_long_all", 0)))
                            - int(float(prev.get("m_money_positions_short_all", 0)))
                            if prev
                            else mm_net
                        )
                        chg = mm_net - prev_net
                        bias = "EXTREME LONG" if mm_net > 200000 else "NET LONG" if mm_net > 50000 else "NET SHORT" if mm_net < 0 else "NEUTRAL"
                        self._cot_cache = {
                            "report_date": str(cur.get("report_date_as_yyyy_mm_dd", ""))[:10],
                            "mm_long": mm_long,
                            "mm_short": mm_short,
                            "mm_net": mm_net,
                            "mm_net_chg": chg,
                            "open_interest": oi,
                            "bias": bias,
                            "source": "CFTC",
                        }
        except Exception:
            pass
        return self._cot_cache
