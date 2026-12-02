<p align="center">
  <img src="assets/banner.jpg" alt="GOLD // BLOOMBERG TERMINAL" width="100%" />
</p>

<h1 align="center">GOLD // BLOOMBERG TERMINAL (XAUUSD)</h1>

<p align="center">
  <strong>Open-Source Institutional-Grade Gold Trading Cockpit • Real-Time Macro, Microstructure, COT, Risk Guardian & Plug-and-Play Bot Fleet Control</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Asset-XAUUSD%20%2F%20Gold-ff9f1c?style=for-the-badge" alt="XAUUSD" />
  <img src="https://img.shields.io/badge/Backend-FastAPI%20%2B%20WebSockets-00e676?style=for-the-badge" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Charts-TradingView%20Lightweight-00d4ff?style=for-the-badge" alt="Lightweight Charts" />
  <img src="https://img.shields.io/badge/Mode-Standalone%20%2F%20Cloud%20%2F%20MT5-c084fc?style=for-the-badge" alt="Standalone" />
</p>

<p align="center">
  <a href="https://gold-bloomberg-terminal.onrender.com/">
    <img src="https://img.shields.io/badge/%F0%9F%9A%80%20LAUNCH%20LIVE%20TERMINAL-gold--bloomberg--terminal.onrender.com-ff9f1c?style=for-the-badge" alt="Launch Live Demo" />
  </a>
  &nbsp;
  <a href="https://render.com/deploy?repo=https://github.com/karidasd/gold-bloomberg-terminal">
    <img src="https://render.com/images/deploy-to-render-button.svg" alt="Deploy to Render" />
  </a>
</p>

---

## Why GOLD // TERMINAL?

Most retail Gold traders juggle 6 different browser tabs (charts, DXY, 10Y yields, economic calendar, news wire, position calculator, and bots). **GOLD // TERMINAL** fuses everything into a single zero-latency, dark-obsidian **Bloomberg-style command center** that runs **100% standalone** on public live market feeds — or optionally bridges to your local MetaTrader 5.

## Core Modules

1. **Bloomberg `<GO>` Command Bar & Cross-Asset Strip**
   - Live **XAUUSD (Gold)**, **DXY**, **US10Y**, **XAGUSD**, **Gold/Silver Ratio**, **SPX**, and **VIX**.
   - Keyboard-first navigation (`/` or `Ctrl+K`, `M1`–`D1`, `EXPAND`, `MACRO`, `CAL`, `NEWS`, `LEVELS`, `JOURNAL`, `ALERTS`, `BOTS`, `POS`, `HELP`).
2. **XAUUSD Institutional Chart & Microstructure**
   - Multi-timeframe TradingView Lightweight Charts with **Session VWAP**, **PDH/PDL & PWH/PWL**, **Asian Session High/Low**, **Session Volume Profile (`POC` / `VAH` / `VAL`)**, **Fair Value Gaps (`FVG`) & Liquidity Sweep markers**, and **Fullscreen mode**.
   - Live **MTF Bias Scanner (`M5`–`D1`)**, **60s Real-Time Tick Pressure & Velocity Tape**, **ATR(14)**, **RSI(14)**, **ADR % Used**, and **Killzone** alerts.
3. **Macro Drivers, Correlations & CFTC COT**
   - Rolling 20-day correlations to Gold, **Gold Macro Composite Score (`-100` to `+100`)**, automatic **Macro Divergence Alerts**, and weekly **CFTC COT Managed Money** positioning.
4. **Execution Ticket, Pending Orders & Risk Tools**
   - `MARKET | LIMIT | STOP` execution with `Risk %` Auto-Lot Calculator, `SAFE LOCK / ARMED` switch, 1-click **Breakeven (`BE`)**, **Partial Close (`50%`)**, **Pending Orders Manager**, and **Flatten All**.
5. **Plug-and-Play Bot Command Center & Auto Risk Guardian**
   - Click **`+ ADD BOT`** to connect **any custom `.py`, `.bat`, `.cmd`, or `.exe` trading bot** right from the UI (stored locally in `bots_user.json`).
   - Built-in **Auto Risk Guardian**: Daily Max Drawdown %, Daily Profit Target %, and **Auto USD News-Lockout** protection.
6. **Market Intelligence, Trade Journal & Audio Alerts**
   - Live USD High-Impact Economic Calendar with countdowns & News Lockout status, Gold/Macro RSS News Wire, Key Levels (1-click Limit fill & Price Alert), **14-Day Trade Journal** (Equity Curve SVG + Prop-Firm DD/Target tracker), and Web Audio Price Alerts.

---

## Quick Start (Local)

```bash
git clone https://github.com/karidasd/gold-bloomberg-terminal.git
cd gold-bloomberg-terminal
pip install -r requirements.txt
uvicorn backend.app:app --host 127.0.0.1 --port 8095
```

Then open **http://127.0.0.1:8095** *(or double-click `START_GOLD_TERMINAL.bat` on Windows)*.

> **Data Source:** Runs **100% standalone** on public live market feeds (`"data_source": "PUBLIC"` in `config.json`) with a built-in `$100,000` paper account. To optionally connect to your local Windows MetaTrader 5, change `"data_source"` to `"MT5"`.

## 1-Click Live Cloud Deploy (Free)

Click the **Deploy to Render** button at the top of this README (uses `render.yaml` with `CLOUD_DEMO=1` safety protection automatically).

---

<p align="center">
  If you find <strong>GOLD // TERMINAL</strong> useful, consider giving it a ⭐ on GitHub!
</p>
