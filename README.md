# GOLD // BLOOMBERG TERMINAL (XAUUSD)

Institutional-style real-time trading terminal for **XAUUSD (Gold)** built with **FastAPI + WebSockets + TradingView Lightweight Charts + MetaTrader 5**. Combines manual trading tools, macro intelligence, automated risk protection, and a **plug-and-play Bot Command Center** where any user can connect their own bots.

## Features

- **Bloomberg `<GO>` Command Bar & Market Strip:** Live XAUUSD, DXY, US10Y, XAGUSD, Gold/Silver Ratio, SPX, VIX + keyboard shortcuts (`/`, `M1`–`D1`, `EXPAND`, `MACRO`, `CAL`, `NEWS`, `LEVELS`, `JOURNAL`, `ALERTS`, `BOTS`, `POS`, `HELP`).
- **XAUUSD Multi-Timeframe Chart & Overlays:** Live candles + Volume, **Session VWAP**, **PDH/PDL & PWH/PWL**, **Asian Session Range**, **Session Volume Profile (POC / VAH / VAL)**, **FVG & Liquidity Sweep markers**, **Open Position & Pending Order lines**, **MTF Bias Scanner (`M5`–`D1`)**, **Live 60s Tick Pressure Tape**, and **Fullscreen mode**.
- **Macro Drivers, Correlations & CFTC COT:** Real-time DXY, US10Y, Silver, SPX, VIX, 20D correlations, Gold Macro Composite Score (`-100` to `+100`), Divergence Monitor, and weekly **CFTC COT Managed Money** positioning.
- **Manual Execution & Position Management:** `MARKET | LIMIT | STOP` order ticket with `Risk %` Auto-Lot Calculator, `SAFE LOCK / ARMED` switch, 1-click **Breakeven (`BE`)**, **Partial Close (`50%`)**, **Pending Orders Manager**, and **Flatten All**.
- **Plug-and-Play Bot Command Center & Auto Risk Guardian:**
  - Click **`+ ADD BOT`** in Pane 5 to connect **any custom `.py`, `.bat`, `.cmd`, or `.exe` trading bot** (saved locally in `bots_user.json`, excluded from Git).
  - Live RAM/Uptime/Log monitoring, `START / STOP / KILL ALL`, plus **Auto Risk Guardian** (Daily Max DD %, Daily Profit Target %, and Auto USD News-Lockout).
- **Market Intelligence:** Economic Calendar with live countdowns & News Lockout alerts, Gold/Macro RSS News Wire, Key Levels (with 1-click Limit fill & Price Alert), **14-Day Auto Trade Journal** (Equity Curve SVG, Prop-Firm DD/Target bars, Session & Magic PnL attribution), and Audio Price Alerts.

## Quick Start

1. Install Python 3.10+ and dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Launch **MetaTrader 5** (optional — if MT5 is closed, the terminal runs automatically in **SIM Mode**).
3. Double-click **`START_GOLD_TERMINAL.bat`** or run:
   ```bash
   uvicorn backend.app:app --host 127.0.0.1 --port 8095
   ```
4. Open **http://127.0.0.1:8095** and click **`+ ADD BOT`** in Pane 5 to plug in your own bots.
