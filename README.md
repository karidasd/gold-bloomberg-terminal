<p align="center">
  <img src="assets/banner.jpg" alt="GOLD // BLOOMBERG TERMINAL" width="100%" />
</p>

<h1 align="center">⚡ GOLD // BLOOMBERG TERMINAL (XAUUSD)</h1>

<p align="center">
  <strong>Open-Source Institutional Gold Trading Cockpit — Real-Time Microstructure, Macro Correlations, CFTC COT, Auto Risk Guardian &amp; Plug-and-Play Bot Fleet Control</strong>
</p>

<p align="center">
  <a href="https://github.com/karidasd/gold-bloomberg-terminal/stargazers">
    <img src="https://img.shields.io/github/stars/karidasd/gold-bloomberg-terminal?style=for-the-badge&color=ff9f1c&labelColor=0b0f15" alt="GitHub Stars" />
  </a>
  <a href="https://github.com/karidasd/gold-bloomberg-terminal/network/members">
    <img src="https://img.shields.io/github/forks/karidasd/gold-bloomberg-terminal?style=for-the-badge&color=00d4ff&labelColor=0b0f15" alt="GitHub Forks" />
  </a>
  <a href="https://github.com/karidasd/gold-bloomberg-terminal/actions/workflows/ci.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/karidasd/gold-bloomberg-terminal/ci.yml?style=for-the-badge&label=CI&labelColor=0b0f15" alt="CI Status" />
  </a>
  <img src="https://img.shields.io/badge/License-MIT-00e676?style=for-the-badge&labelColor=0b0f15" alt="MIT License" />
  <img src="https://img.shields.io/badge/Docker-Ready-00d4ff?style=for-the-badge&labelColor=0b0f15" alt="Docker Ready" />
  <img src="https://img.shields.io/badge/Asset-XAUUSD%20%2F%20Gold-ff9f1c?style=for-the-badge&labelColor=0b0f15" alt="XAUUSD" />
  <img src="https://img.shields.io/badge/Stack-FastAPI%20%2B%20WebSockets-00e676?style=for-the-badge&labelColor=0b0f15" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Feed-Standalone%20%2F%20Cloud%20%2F%20MT5-c084fc?style=for-the-badge&labelColor=0b0f15" alt="Standalone" />
</p>

<p align="center">
  <a href="https://gold-bloomberg-terminal.onrender.com/">
    <img src="https://img.shields.io/badge/%F0%9F%9A%80%20LAUNCH%20LIVE%20TERMINAL-OPEN%20NOW-ff9f1c?style=for-the-badge" alt="Launch Live Demo" />
  </a>
  &nbsp;
  <a href="https://render.com/deploy?repo=https://github.com/karidasd/gold-bloomberg-terminal">
    <img src="https://render.com/images/deploy-to-render-button.svg" alt="Deploy to Render" />
  </a>
</p>

---

## 🖥️ Live Terminal Preview

<p align="center">
  <img src="assets/terminal_preview.png" alt="GOLD // TERMINAL Live Workspace" width="100%" />
</p>

> **Try it right now with zero setup:** 👉 **[https://gold-bloomberg-terminal.onrender.com/](https://gold-bloomberg-terminal.onrender.com/)** *(free-tier cold start takes ~25s on first visit)*.

---

## 🔥 Why GOLD // TERMINAL?

Trading Gold (**XAUUSD**) with only a naked price chart is flying blind. Gold is driven by **DXY, US 10Y Yields, Silver ratio, CFTC Managed Money positioning, London/NY Killzones, Session Liquidity sweeps, and USD high-impact news**.

**GOLD // TERMINAL** replaces 6 cluttered tabs with a single, keyboard-driven, dark-obsidian **Bloomberg-inspired cockpit** that runs **100% standalone** out of the box — no API keys, no paid subscriptions, no mandatory broker setup.

| Capability | Typical Retail Setup | **GOLD // TERMINAL** |
| :--- | :---: | :---: |
| Live XAUUSD Chart + VWAP + Volume Profile (`POC/VAH/VAL`) | Paid add-ons | ✅ Built-in |
| Auto FVG, Asian/PDH-PDL Liquidity Sweeps & Killzones | Manual drawing | ✅ Real-time |
| Live MTF Scanner (`M5`–`D1`) + 60s Tick Pressure Tape | Separate tools | ✅ Built-in |
| DXY / US10Y / Silver Correlations + Divergence Alerts | Multiple tabs | ✅ Single pane |
| Weekly CFTC COT Gold Managed Money Positioning | Manual lookup | ✅ Auto-synced |
| Auto Risk Guardian (Daily DD / Target / USD News Lockout) | Manual panic | ✅ Automated |
| Plug-in Your Own Trading Bots (`.py` / `.bat` / `.exe`) | Terminal scripts | ✅ 1-Click UI |

---

## 🧩 6-Pane Institutional Workspace

| Pane | Module | Highlights |
| :---: | :--- | :--- |
| **1** | **XAUUSD Chart & Microstructure** | TradingView Lightweight Charts (`M1`–`D1`), **Session VWAP**, **PDH/PDL**, **PWH/PWL**, **Asian Range**, **Volume Profile (`POC`/`VAH`/`VAL`)**, **FVG & Sweep markers**, **MTF Bias Scanner**, **60s Tick Pressure Tape**, **ATR/RSI/ADR%**, **Spread Spike warning**, and **Fullscreen (`⛶`)** |
| **2** | **Macro Drivers & CFTC COT** | Real-time **DXY, US10Y, XAGUSD, SPX, VIX**, 20-day correlations to Gold, **Gold Macro Composite Score (`-100` to `+100`)**, **Divergence Monitor**, and weekly **CFTC COT Gold** net positioning |
| **3** | **Execution & Risk Ticket** | **`MARKET \| LIMIT \| STOP`** orders, **`Risk %` Auto-Lot Calculator**, live `$ Risk / $ Reward / R:R` preview, and **`SAFE LOCK / ARMED`** safety switch |
| **4** | **Portfolio & Pending Orders** | Live Balance, Equity, Floating/Daily PnL, Net Gold Exposure (Long vs Short lots), 1-click **Breakeven (`BE`)**, **Partial Close (`50%`)**, **`OPEN \| PENDING`** sub-tabs, and **Flatten All** |
| **5** | **Plug-and-Play Bots & Guardian** | Click **`+ ADD BOT`** to connect any custom `.py / .bat / .exe` bot with live RAM, Uptime, Log tail, `START / STOP / KILL ALL`, plus **Auto Risk Guardian** (Daily DD %, Profit Target %, USD News Lockout) |
| **6** | **Market Intelligence** | **Economic Calendar** with live countdowns & News Lockout, **Gold RSS News Wire** with sentiment tags, **Key Levels** (1-click Limit fill & Price Alert), **14-Day Auto Trade Journal** (Equity Curve SVG + Prop-Firm DD/Target bars), and **Audio Price Alerts** |

---

## ⌨️ Bloomberg `<GO>` Command Bar Shortcuts

Press **`/`** or **`Ctrl + K`** anywhere to focus the `<GO>` command bar:

```text
M1 | M5 | M15 | M30 | H1 | H4 | D1   → Switch XAUUSD chart timeframe
EXPAND                                → Toggle fullscreen XAUUSD chart (ESC to exit)
MACRO | BOTS | POS                    → Highlight & focus pane
CAL | NEWS | LEVELS | JOURNAL | ALERTS→ Switch Market Intelligence tab
REFRESH | HELP                        → Force full sync / open command reference
```

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    subgraph Feeds["Public Live Feeds (Zero API Keys)"]
        YF["Yahoo Finance\n(GC=F, DXY, US10Y, XAG, SPX, VIX)"]
        COT["CFTC Public API\n(Weekly Gold COT)"]
        NEWS["ForexFactory + RSS\n(USD Calendar & Gold Wire)"]
    end

    subgraph Core["FastAPI + WebSocket Engine (Python)"]
        MT5["Market & Execution Engine\n(Standalone PUBLIC / Optional MT5)"]
        MAC["Macro & Correlation Engine"]
        GRD["Auto Risk Guardian & Alerts"]
        BOT["Plug-and-Play Bot Manager"]
    end

    subgraph UI["Bloomberg Dark Web Terminal"]
        CH["TradingView Lightweight Charts\n(VWAP, POC, FVG, Sweeps, Tape)"]
        PAN["6-Pane Real-Time HUD\n(1s WebSocket Stream)"]
    end

    YF --> MT5
    YF --> MAC
    COT --> GRD
    NEWS --> GRD
    MT5 <--> PAN
    MAC --> PAN
    GRD --> PAN
    BOT <--> PAN
    MT5 --> CH
```

---

## 🚀 Quick Start (Run Locally in 30 Seconds)

```bash
git clone https://github.com/karidasd/gold-bloomberg-terminal.git
cd gold-bloomberg-terminal
pip install -r requirements.txt
uvicorn backend.app:app --host 127.0.0.1 --port 8095
```

Open **[http://127.0.0.1:8095](http://127.0.0.1:8095)** *(on Windows, you can simply double-click `START_GOLD_TERMINAL.bat`)*.

### 🤖 Plug In Your Own Trading Bots
1. Open the terminal locally and go to **Pane 5 (`BOTS & RISK GUARDIAN`)**.
2. Click **`+ ADD BOT`**.
3. Enter your bot's **Name**, **Strategy**, and path to any **`.py`**, **`.bat`**, **`.cmd`**, or **`.exe`** file.
4. Your personal bot list is saved locally in `bots_user.json` (gitignored).

### 🐳 Optional: Run with Docker (1 Command)
```bash
docker compose up --build
```

### 📲 Optional: Telegram Push Alerts
Enable instant mobile alerts for Price Alerts & Risk Guardian triggers via `config.json` (or env vars `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`):
```json
"telegram": {
  "enabled": true,
  "bot_token": "YOUR_BOT_TOKEN",
  "chat_id": "YOUR_CHAT_ID"
}
```

### 🔌 Optional: Connect Local MetaTrader 5 (Windows)
By default, `config.json` uses `"data_source": "PUBLIC"` (100% standalone live Gold feed + `$100,000` paper account). To connect your own Windows MetaTrader 5 broker account instead, edit `config.json`:

```json
"mt5": {
  "data_source": "MT5"
}
```

---

## ☁️ 1-Click Free Cloud Deployment

Click the **Deploy to Render** button at the top of this page. The included `render.yaml` automatically deploys the terminal in **`CLOUD_DEMO=1`** mode (public live feeds + paper trading, with local OS process spawning safely disabled).

---

## ⚠️ Disclaimer

This software is provided for **educational, analytical, and research purposes only**. Trading Gold (XAUUSD) and leveraged instruments carries significant risk of loss. Always test thoroughly in paper/demo mode before trading live capital.

---

<p align="center">
  <strong>Built for Gold traders who want institutional clarity without a $24,000/year terminal.</strong><br/>
  If this project helps your workflow, drop a ⭐ on GitHub!
</p>
