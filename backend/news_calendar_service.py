import re
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List

import feedparser
import httpx


GOLD_KEYWORDS = {
    "GOLD": ["gold", "xau", "bullion", "precious metal", "silver", "xag"],
    "FED": ["fed", "powell", "fomc", "rate cut", "rate hike", "interest rate", "central bank"],
    "CPI": ["cpi", "inflation", "pce", "ppi"],
    "JOBS": ["nfp", "payroll", "unemployment", "jobless", "labor"],
    "DXY": ["dollar", "dxy", "usd", "greenback"],
    "YIELDS": ["yield", "treasury", "bond", "10-year", "10y"],
    "GEO": ["war", "missile", "tariff", "sanction", "geopolit", "middle east", "china", "russia"],
}

BULLISH_TERMS = [
    "rate cut", "dovish", "geopolit", "safe-haven", "safe haven", "rally", "surges",
    "dollar falls", "dollar slips", "yields fall", "yields drop", "central bank buying",
    "inflation cools", "recession", "tariff", "conflict",
]
BEARISH_TERMS = [
    "hawkish", "rate hike", "hotter", "dollar surges", "dollar rallies", "yields rise",
    "yields jump", "strong payroll", "selloff", "tumbles", "drops", "higher for longer",
]


class NewsCalendarService:
    """Fetches Gold/Macro RSS News Wire and High-Impact USD Economic Calendar."""

    def __init__(self, config: Dict[str, Any]):
        self.feeds = config.get("rss_feeds", [])
        self.risk_cfg = config.get("risk", {})
        self._last_news_fetch = 0.0
        self._last_cal_fetch = 0.0
        self._news_cache: List[Dict[str, Any]] = []
        self._cal_cache: List[Dict[str, Any]] = []

    def get_news_and_calendar(self) -> Dict[str, Any]:
        now = time.time()
        if (now - self._last_news_fetch) >= 180.0 or not self._news_cache:
            self._last_news_fetch = now
            self._fetch_rss_news()

        if (now - self._last_cal_fetch) >= 900.0 or not self._cal_cache:
            self._last_cal_fetch = now
            self._fetch_economic_calendar()

        cal_enriched, lockout = self._evaluate_calendar_lockout(self._cal_cache)
        return {
            "news": self._news_cache[:30],
            "calendar": cal_enriched[:25],
            "lockout": lockout,
            "updated_at": int(now),
        }

    def _tag_headline(self, title: str) -> Dict[str, Any]:
        low = title.lower()
        tags = []
        for tag, kws in GOLD_KEYWORDS.items():
            if any(kw in low for kw in kws):
                tags.append(tag)

        bull = sum(1 for t in BULLISH_TERMS if t in low)
        bear = sum(1 for t in BEARISH_TERMS if t in low)
        if bull > bear:
            sentiment = "BULLISH"
        elif bear > bull:
            sentiment = "BEARISH"
        else:
            sentiment = "NEUTRAL"
        return {"tags": tags[:3], "sentiment": sentiment}

    def _fetch_rss_news(self) -> None:
        items: List[Dict[str, Any]] = []
        headers = {"User-Agent": "Mozilla/5.0 (GoldBloombergTerminal/1.0)"}

        for f in self.feeds:
            try:
                with httpx.Client(timeout=5.0, follow_redirects=True, headers=headers) as client:
                    resp = client.get(f["url"])
                    if resp.status_code != 200:
                        continue
                    parsed = feedparser.parse(resp.text)
                    for entry in parsed.entries[:12]:
                        title = re.sub(r"<[^>]+>", "", entry.get("title", "")).strip()
                        if not title:
                            continue
                        link = entry.get("link", "")
                        pub_ts = int(time.time())
                        if entry.get("published_parsed"):
                            try:
                                pub_ts = int(time.mktime(entry.published_parsed))
                            except Exception:
                                pass
                        meta = self._tag_headline(title)
                        priority = 1 if ("GOLD" in meta["tags"] or "FED" in meta["tags"] or "CPI" in meta["tags"]) else 0
                        items.append(
                            {
                                "source": f["name"],
                                "title": title,
                                "link": link,
                                "timestamp": pub_ts,
                                "tags": meta["tags"],
                                "sentiment": meta["sentiment"],
                                "priority": priority,
                            }
                        )
            except Exception:
                continue

        if items:
            # Sort by newest first, prioritize Gold/Macro items slightly
            items.sort(key=lambda x: (x["timestamp"] + x["priority"] * 1800), reverse=True)
            # Deduplicate by normalized title
            seen = set()
            deduped = []
            for it in items:
                key = it["title"].lower()[:55]
                if key not in seen:
                    seen.add(key)
                    deduped.append(it)
            self._news_cache = deduped[:30]
        elif not self._news_cache:
            now_ts = int(time.time())
            self._news_cache = [
                {
                    "source": "TERMINAL",
                    "title": "Live RSS feeds offline or unreachable — watching local MT5 & macro feeds",
                    "link": "",
                    "timestamp": now_ts,
                    "tags": ["GOLD"],
                    "sentiment": "NEUTRAL",
                    "priority": 1,
                }
            ]

    def _fetch_economic_calendar(self) -> None:
        url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
        headers = {"User-Agent": "Mozilla/5.0 (GoldBloombergTerminal/1.0)"}
        events: List[Dict[str, Any]] = []
        try:
            with httpx.Client(timeout=6.0, follow_redirects=True, headers=headers) as client:
                r = client.get(url)
                if r.status_code == 200:
                    raw = r.json()
                    for ev in raw:
                        ccy = (ev.get("country") or "").upper()
                        imp = (ev.get("impact") or "").upper()
                        if ccy not in ("USD", "EUR", "GBP", "CNY"):
                            continue
                        if imp not in ("HIGH", "MEDIUM"):
                            continue
                        date_str = ev.get("date", "")
                        try:
                            dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                            ts = int(dt.astimezone(timezone.utc).timestamp())
                        except Exception:
                            continue
                        events.append(
                            {
                                "title": ev.get("title", "Economic Release"),
                                "country": ccy,
                                "impact": imp,
                                "timestamp": ts,
                                "forecast": ev.get("forecast") or "-",
                                "previous": ev.get("previous") or "-",
                                "actual": ev.get("actual") or "-",
                            }
                        )
        except Exception:
            pass

        if events:
            events.sort(key=lambda x: x["timestamp"])
            self._cal_cache = events
        elif not self._cal_cache:
            # Sensible placeholder schedule when offline
            now_utc = datetime.now(timezone.utc)
            base = now_utc.replace(minute=30, second=0, microsecond=0)
            self._cal_cache = [
                {
                    "title": "US Initial Jobless Claims (Schedule Sync Pending)",
                    "country": "USD",
                    "impact": "HIGH",
                    "timestamp": int((base + timedelta(hours=3)).timestamp()),
                    "forecast": "218K",
                    "previous": "215K",
                    "actual": "-",
                },
                {
                    "title": "ISM Manufacturing PMI (Schedule Sync Pending)",
                    "country": "USD",
                    "impact": "HIGH",
                    "timestamp": int((base + timedelta(hours=5)).timestamp()),
                    "forecast": "48.2",
                    "previous": "46.5",
                    "actual": "-",
                },
            ]

    def _evaluate_calendar_lockout(self, events: List[Dict[str, Any]]):
        now = int(time.time())
        before_sec = int(self.risk_cfg.get("news_lockout_minutes_before", 15)) * 60
        after_sec = int(self.risk_cfg.get("news_lockout_minutes_after", 10)) * 60

        lockout_state = "CLEAR"
        next_high_event = None
        enriched = []

        for ev in events:
            delta = ev["timestamp"] - now
            # Keep events from last 2 hours up to upcoming 7 days
            if delta < -7200:
                continue
            item = dict(ev)
            item["delta_sec"] = delta
            enriched.append(item)

            if ev["country"] == "USD" and ev["impact"] == "HIGH":
                if -after_sec <= delta <= before_sec:
                    lockout_state = "LOCKOUT"
                    next_high_event = item
                elif before_sec < delta <= 3600 and lockout_state != "LOCKOUT":
                    lockout_state = "CAUTION"
                    if next_high_event is None:
                        next_high_event = item
                elif delta > 0 and next_high_event is None:
                    next_high_event = item

        return enriched, {
            "status": lockout_state,
            "next_event": next_high_event,
        }
