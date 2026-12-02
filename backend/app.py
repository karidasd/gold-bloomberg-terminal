import asyncio
import json
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Set

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.bot_manager import BotManager
from backend.guardian_alerts_service import GuardianAlertsService
from backend.macro_service import MacroService
from backend.mt5_service import MT5Service
from backend.news_calendar_service import NewsCalendarService

TERMINAL_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = TERMINAL_DIR.parent
FRONTEND_DIR = TERMINAL_DIR / "frontend"
CONFIG_PATH = TERMINAL_DIR / "config.json"

with CONFIG_PATH.open("r", encoding="utf-8") as f:
    CONFIG: Dict[str, Any] = json.load(f)

mt5_service = MT5Service(CONFIG)
macro_service = MacroService(CONFIG, mt5_service)
news_cal_service = NewsCalendarService(CONFIG)
bot_manager = BotManager(CONFIG, WORKSPACE_ROOT, TERMINAL_DIR / "bots_user.json")
guardian_service = GuardianAlertsService(CONFIG)


class OrderRequest(BaseModel):
    side: str
    volume: float
    sl_points: int = 0
    tp_points: int = 0
    comment: str = "GOLD_TERMINAL"


class PendingOrderRequest(BaseModel):
    side: str
    order_kind: str = "LIMIT"
    entry_price: float
    volume: float
    sl_points: int = 0
    tp_points: int = 0
    comment: str = "GOLD_TERM_PEND"


class PartialCloseRequest(BaseModel):
    fraction: float = 0.5


class CloseAllRequest(BaseModel):
    gold_only: bool = False


class AlertRequest(BaseModel):
    price: float
    condition: str = "ABOVE"
    note: str = ""


class GuardianPatchRequest(BaseModel):
    armed: Optional[bool] = None
    max_daily_dd_pct: Optional[float] = None
    daily_profit_target_pct: Optional[float] = None
    auto_news_lockout: Optional[bool] = None


class RegisterBotRequest(BaseModel):
    name: str
    start_path: str
    strategy: str = ""
    match_keyword: str = ""


def get_session_status() -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    hour = now.hour + now.minute / 60.0
    asia = 0.0 <= hour < 8.0
    london = 7.0 <= hour < 16.0
    ny = 12.0 <= hour < 21.0
    overlap = 12.0 <= hour < 16.0
    if overlap:
        active = "LDN / NY OVERLAP"
    elif london:
        active = "LONDON"
    elif ny:
        active = "NEW YORK"
    elif asia:
        active = "ASIA / TOKYO"
    else:
        active = "ROLLOVER / QUIET"

    killzone = ""
    if 7.0 <= hour < 10.0:
        killzone = "LDN OPEN KZ"
    elif 12.0 <= hour < 15.0:
        killzone = "NY OPEN KZ"
    elif 14.8 <= hour <= 15.3:
        killzone = "LDN PM FIX"

    return {
        "utc_iso": now.isoformat(),
        "utc_str": now.strftime("%H:%M:%S"),
        "active": active,
        "killzone": killzone,
        "sessions": {
            "ASIA": asia,
            "LONDON": london,
            "NEW_YORK": ny,
            "OVERLAP": overlap,
        },
    }


class LiveHub:
    def __init__(self) -> None:
        self.clients: Set[WebSocket] = set()
        self.latest_macro: Dict[str, Any] = {}
        self.latest_intel: Dict[str, Any] = {}
        self.latest_bots: Dict[str, Any] = {}
        self.latest_mtf: Dict[str, Any] = {}
        self.latest_cot: Dict[str, Any] = {}
        self.latest_journal: Dict[str, Any] = {}

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)

    async def broadcast(self, payload: Dict[str, Any]) -> None:
        if not self.clients:
            return
        msg = json.dumps(payload)
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


hub = LiveHub()


async def slow_feeds_loop() -> None:
    """Updates macro correlations, RSS news, calendar, MTF scanner, COT, journal, and bots."""
    cycle = 0
    while True:
        try:
            tick = await asyncio.to_thread(mt5_service.get_gold_tick)
            hub.latest_macro = await asyncio.to_thread(
                macro_service.refresh, tick["bid"], tick["change_pct"]
            )
            hub.latest_intel = await asyncio.to_thread(news_cal_service.get_news_and_calendar)
            hub.latest_bots = await asyncio.to_thread(bot_manager.get_bots_status)
            hub.latest_mtf = await asyncio.to_thread(mt5_service.get_mtf_bias)
            if cycle % 6 == 0:
                hub.latest_cot = await asyncio.to_thread(guardian_service.get_cot_gold)
                hub.latest_journal = await asyncio.to_thread(mt5_service.get_trade_journal, 14)
            cycle += 1
        except Exception:
            pass
        await asyncio.sleep(5.0)


async def fast_tick_loop() -> None:
    """Streams live gold tick, account, positions, guardian & price alerts every 1s."""
    tick_counter = 0
    while True:
        try:
            tick = await asyncio.to_thread(mt5_service.get_gold_tick)
            portfolio = await asyncio.to_thread(mt5_service.get_account_and_positions)
            lockout = (hub.latest_intel or {}).get("lockout") or {"status": "CLEAR"}

            guardian_state = await asyncio.to_thread(
                guardian_service.evaluate_guardian, portfolio, lockout, mt5_service, bot_manager
            )
            fired_alerts = guardian_service.evaluate_alerts(tick["bid"])

            if hub.clients:
                payload: Dict[str, Any] = {
                    "type": "tick",
                    "gold": tick,
                    "portfolio": portfolio,
                    "session": get_session_status(),
                    "guardian": guardian_state,
                    "alerts": guardian_service.list_alerts(),
                    "fired_alerts": fired_alerts,
                    "timestamp": int(time.time()),
                }
                if tick_counter % 3 == 0:
                    payload["macro"] = hub.latest_macro
                    payload["bots"] = hub.latest_bots
                    payload["intel"] = hub.latest_intel
                    payload["mtf"] = hub.latest_mtf
                    payload["cot"] = hub.latest_cot
                if tick_counter % 15 == 0 and hub.latest_journal:
                    payload["journal"] = hub.latest_journal
                await hub.broadcast(payload)
                tick_counter += 1
        except Exception:
            pass
        await asyncio.sleep(1.0)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    mt5_service.connect(force=True)
    hub.latest_macro = macro_service._cache
    hub.latest_bots = bot_manager.get_bots_status()
    hub.latest_mtf = mt5_service.get_mtf_bias()
    hub.latest_cot = guardian_service._cot_cache
    hub.latest_journal = mt5_service.get_trade_journal(14)
    hub.latest_intel = {"news": [], "calendar": [], "lockout": {"status": "CLEAR", "next_event": None}}
    t1 = asyncio.create_task(slow_feeds_loop())
    t2 = asyncio.create_task(fast_tick_loop())
    try:
        yield
    finally:
        t1.cancel()
        t2.cancel()


app = FastAPI(title="GOLD // BLOOMBERG TERMINAL", version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- REST API ----------

@app.get("/api/state")
async def api_state(tf: str = "M15") -> Dict[str, Any]:
    tick = await asyncio.to_thread(mt5_service.get_gold_tick)
    candles = await asyncio.to_thread(mt5_service.get_candles, tf, 240)
    portfolio = await asyncio.to_thread(mt5_service.get_account_and_positions)
    if not hub.latest_mtf:
        hub.latest_mtf = await asyncio.to_thread(mt5_service.get_mtf_bias)
    if not hub.latest_journal:
        hub.latest_journal = await asyncio.to_thread(mt5_service.get_trade_journal, 14)
    return {
        "gold": tick,
        "chart": candles,
        "mtf": hub.latest_mtf,
        "portfolio": portfolio,
        "macro": hub.latest_macro or macro_service._cache,
        "cot": hub.latest_cot or guardian_service._cot_cache,
        "intel": hub.latest_intel,
        "journal": hub.latest_journal,
        "bots": hub.latest_bots or bot_manager.get_bots_status(),
        "guardian": guardian_service.guardian,
        "alerts": guardian_service.list_alerts(),
        "session": get_session_status(),
        "risk_limits": CONFIG.get("risk", {}),
    }


@app.get("/api/candles")
async def api_candles(tf: str = "M15", count: int = 240) -> Dict[str, Any]:
    return await asyncio.to_thread(mt5_service.get_candles, tf, min(max(count, 50), 500))


@app.get("/api/journal")
async def api_journal(days: int = 14) -> Dict[str, Any]:
    data = await asyncio.to_thread(mt5_service.get_trade_journal, min(max(days, 1), 90))
    hub.latest_journal = data
    return data


@app.post("/api/order")
async def api_order(req: OrderRequest) -> Dict[str, Any]:
    return await asyncio.to_thread(
        mt5_service.place_gold_order,
        req.side,
        req.volume,
        req.sl_points,
        req.tp_points,
        req.comment,
    )


@app.post("/api/order/pending")
async def api_order_pending(req: PendingOrderRequest) -> Dict[str, Any]:
    return await asyncio.to_thread(
        mt5_service.place_pending_gold_order,
        req.side,
        req.order_kind,
        req.entry_price,
        req.volume,
        req.sl_points,
        req.tp_points,
        req.comment,
    )


@app.delete("/api/orders/{ticket}")
async def api_cancel_pending(ticket: int) -> Dict[str, Any]:
    return await asyncio.to_thread(mt5_service.cancel_pending_order, ticket)


@app.post("/api/positions/{ticket}/breakeven")
async def api_breakeven(ticket: int) -> Dict[str, Any]:
    return await asyncio.to_thread(mt5_service.move_to_breakeven, ticket)


@app.post("/api/positions/{ticket}/partial-close")
async def api_partial_close(ticket: int, req: PartialCloseRequest) -> Dict[str, Any]:
    return await asyncio.to_thread(mt5_service.partial_close_position, ticket, req.fraction)


@app.post("/api/positions/{ticket}/close")
async def api_close_position(ticket: int) -> Dict[str, Any]:
    return await asyncio.to_thread(mt5_service.close_position, ticket)


@app.post("/api/positions/close-all")
async def api_close_all(req: CloseAllRequest) -> Dict[str, Any]:
    return await asyncio.to_thread(mt5_service.close_all_positions, req.gold_only)


@app.post("/api/guardian")
async def api_guardian(req: GuardianPatchRequest) -> Dict[str, Any]:
    patch = {k: v for k, v in req.model_dump().items() if v is not None}
    return guardian_service.update_guardian(patch)


@app.get("/api/alerts")
async def api_list_alerts() -> Dict[str, Any]:
    return {"alerts": guardian_service.list_alerts()}


@app.post("/api/alerts")
async def api_add_alert(req: AlertRequest) -> Dict[str, Any]:
    item = guardian_service.add_alert(req.price, req.condition, req.note)
    return {"ok": True, "alert": item, "alerts": guardian_service.list_alerts()}


@app.delete("/api/alerts/{alert_id}")
async def api_delete_alert(alert_id: int) -> Dict[str, Any]:
    ok = guardian_service.delete_alert(alert_id)
    return {"ok": ok, "alerts": guardian_service.list_alerts()}


@app.post("/api/bots/register")
async def api_bot_register(req: RegisterBotRequest) -> Dict[str, Any]:
    res = await asyncio.to_thread(
        bot_manager.register_bot, req.name, req.start_path, req.strategy, req.match_keyword
    )
    hub.latest_bots = await asyncio.to_thread(bot_manager.get_bots_status)
    return {**res, "bots": hub.latest_bots}


@app.delete("/api/bots/{bot_id}")
async def api_bot_delete(bot_id: str) -> Dict[str, Any]:
    res = await asyncio.to_thread(bot_manager.delete_bot, bot_id)
    hub.latest_bots = await asyncio.to_thread(bot_manager.get_bots_status)
    return {**res, "bots": hub.latest_bots}


@app.post("/api/bots/{bot_id}/start")
async def api_bot_start(bot_id: str) -> Dict[str, Any]:
    res = await asyncio.to_thread(bot_manager.start_bot, bot_id)
    hub.latest_bots = await asyncio.to_thread(bot_manager.get_bots_status)
    return res


@app.post("/api/bots/{bot_id}/stop")
async def api_bot_stop(bot_id: str) -> Dict[str, Any]:
    res = await asyncio.to_thread(bot_manager.stop_bot, bot_id)
    hub.latest_bots = await asyncio.to_thread(bot_manager.get_bots_status)
    return res


@app.post("/api/bots/kill-all")
async def api_bots_kill_all() -> Dict[str, Any]:
    res = await asyncio.to_thread(bot_manager.kill_all_bots)
    hub.latest_bots = await asyncio.to_thread(bot_manager.get_bots_status)
    return res


@app.websocket("/ws/live")
async def ws_live(websocket: WebSocket) -> None:
    await hub.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(websocket)
    except Exception:
        hub.disconnect(websocket)


# ---------- FRONTEND STATIC ----------

app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))
