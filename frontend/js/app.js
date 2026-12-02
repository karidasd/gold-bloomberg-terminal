(() => {
  const state = {
    tf: 'M15',
    orderMode: 'MARKET',
    equity: 10000,
    ws: null,
    chart: null,
  };

  function playChime() {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(880, ctx.currentTime);
      osc.frequency.setValueAtTime(1174.66, ctx.currentTime + 0.12);
      gain.gain.setValueAtTime(0.12, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.36);
    } catch (_) {}
  }

  function showToast(msg, isDanger = false) {
    const stack = document.getElementById('toastStack');
    if (!stack) return;
    const el = document.createElement('div');
    el.className = `toast ${isDanger ? 'danger' : ''}`;
    el.textContent = msg;
    stack.appendChild(el);
    playChime();
    setTimeout(() => el.remove(), 6500);
  }

  function setFeedback(msg, cls = 'muted') {
    const el = document.getElementById('orderFeedback');
    if (!el) return;
    el.textContent = msg;
    el.className = `order-feedback ${cls}`;
  }

  function flashPanel(panelId) {
    const el = document.getElementById(panelId);
    if (!el) return;
    el.classList.remove('flash-focus');
    void el.offsetWidth;
    el.classList.add('flash-focus');
    setTimeout(() => el.classList.remove('flash-focus'), 1200);
  }

  function switchIntelTab(tabName) {
    document.querySelectorAll('#intelTabs button').forEach((b) => {
      b.classList.toggle('active', b.dataset.tab === tabName);
    });
    document.querySelectorAll('.panel-intel .tab-content').forEach((c) => {
      c.classList.toggle('active', c.id === `tab-${tabName}`);
    });
  }

  function setOrderMode(mode) {
    state.orderMode = mode;
    document.querySelectorAll('#orderModeTabs button').forEach((b) => {
      b.classList.toggle('active', b.dataset.mode === mode);
    });
    const pendingRow = document.getElementById('pendingPriceRow');
    if (pendingRow) pendingRow.classList.toggle('hidden', mode === 'MARKET');
    document.getElementById('btnSellLabel').textContent = `SELL ${mode}`;
    document.getElementById('btnBuyLabel').textContent = `BUY ${mode}`;
  }

  function toggleChartExpand(forceOff = false) {
    const panel = document.getElementById('panelChart');
    const btn = document.getElementById('btnExpandChart');
    if (!panel) return;
    const expanded = forceOff ? false : !panel.classList.contains('expanded');
    panel.classList.toggle('expanded', expanded);
    if (btn) btn.classList.toggle('active', expanded);
    setTimeout(() => window.dispatchEvent(new Event('resize')), 60);
  }

  function updateRiskPreview() {
    const lots = parseFloat(document.getElementById('ordLots').value) || 0;
    const slPts = parseInt(document.getElementById('ordSlPts').value, 10) || 0;
    const tpPts = parseInt(document.getElementById('ordTpPts').value, 10) || 0;

    const riskUsd = lots * slPts * 1.0;
    const rewardUsd = lots * tpPts * 1.0;
    const rr = riskUsd > 0 ? rewardUsd / riskUsd : 0;

    document.getElementById('estRiskUsd').textContent = `$${riskUsd.toFixed(2)}`;
    document.getElementById('estRewardUsd').textContent = `$${rewardUsd.toFixed(2)}`;
    document.getElementById('estRR').textContent = rr > 0 ? `1:${rr.toFixed(2)}` : '--';
  }

  async function loadInitialState() {
    try {
      const res = await fetch(`/api/state?tf=${state.tf}`);
      const data = await res.json();
      if (data.gold) TerminalPanels.renderGoldTick(data.gold);
      if (data.chart) {
        state.chart.setData(data.chart);
        TerminalPanels.renderMicroMetrics(data.chart.metrics);
        TerminalPanels.renderLevels(data.chart.levels);
      }
      if (data.mtf) TerminalPanels.renderMTF(data.mtf);
      if (data.portfolio) {
        state.equity = data.portfolio.account?.equity || state.equity;
        TerminalPanels.renderPortfolio(data.portfolio);
        state.chart.updatePositions(data.portfolio.positions, data.portfolio.pending_orders);
      }
      if (data.macro) TerminalPanels.renderMacro(data.macro);
      if (data.cot) TerminalPanels.renderCOT(data.cot);
      if (data.intel) TerminalPanels.renderIntel(data.intel);
      if (data.journal) TerminalPanels.renderJournal(data.journal);
      if (data.bots) TerminalPanels.renderBots(data.bots);
      if (data.guardian) {
        document.getElementById('guardMaxDd').value = data.guardian.max_daily_dd_pct;
        document.getElementById('guardTarget').value = data.guardian.daily_profit_target_pct;
        TerminalPanels.renderGuardian(data.guardian);
      }
      if (data.alerts) TerminalPanels.renderAlerts(data.alerts);
      if (data.session) TerminalPanels.renderSession(data.session);
      updateRiskPreview();
    } catch (err) {
      setFeedback(`Initial sync error: ${err.message}`, 'red');
    }
  }

  async function switchTimeframe(tf) {
    state.tf = tf;
    document.querySelectorAll('#tfGroup button').forEach((b) => {
      b.classList.toggle('active', b.dataset.tf === tf);
    });
    try {
      const res = await fetch(`/api/candles?tf=${tf}&count=240`);
      const chartData = await res.json();
      state.chart.setData(chartData);
      TerminalPanels.renderMicroMetrics(chartData.metrics);
      TerminalPanels.renderLevels(chartData.levels);
    } catch (err) {
      setFeedback(`Timeframe load failed: ${err.message}`, 'red');
    }
  }

  function connectWebSocket() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${location.host}/ws/live`);
    const wsPill = document.getElementById('wsPill');

    ws.onopen = () => {
      if (wsPill) {
        wsPill.textContent = 'WS: LIVE';
        wsPill.className = 'pill pill-green';
      }
    };

    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.gold) {
          TerminalPanels.renderGoldTick(msg.gold);
          state.chart.updateLivePrice(msg.gold.bid);
        }
        if (msg.portfolio) {
          state.equity = msg.portfolio.account?.equity || state.equity;
          TerminalPanels.renderPortfolio(msg.portfolio);
          state.chart.updatePositions(msg.portfolio.positions, msg.portfolio.pending_orders);
        }
        if (msg.session) TerminalPanels.renderSession(msg.session);
        if (msg.macro) TerminalPanels.renderMacro(msg.macro);
        if (msg.cot) TerminalPanels.renderCOT(msg.cot);
        if (msg.mtf) TerminalPanels.renderMTF(msg.mtf);
        if (msg.bots) TerminalPanels.renderBots(msg.bots);
        if (msg.intel) TerminalPanels.renderIntel(msg.intel);
        if (msg.journal) TerminalPanels.renderJournal(msg.journal);
        if (msg.guardian) TerminalPanels.renderGuardian(msg.guardian);
        if (msg.alerts) TerminalPanels.renderAlerts(msg.alerts);
        if (msg.fired_alerts && msg.fired_alerts.length > 0) {
          for (const fa of msg.fired_alerts) {
            showToast(fa.message, fa.type === 'GUARDIAN' || fa.type === 'NEWS_GUARD');
          }
        }
      } catch (_) {}
    };

    ws.onclose = () => {
      if (wsPill) {
        wsPill.textContent = 'WS: RECONNECT';
        wsPill.className = 'pill pill-red';
      }
      setTimeout(connectWebSocket, 2500);
    };

    ws.onerror = () => ws.close();
    state.ws = ws;
  }

  async function submitOrder(side) {
    const armed = document.getElementById('armTradeToggle').checked;
    if (!armed) {
      setFeedback('Execution locked. Enable ARMED switch first.', 'amber');
      return;
    }
    const volume = parseFloat(document.getElementById('ordLots').value) || 0.01;
    const sl_points = parseInt(document.getElementById('ordSlPts').value, 10) || 0;
    const tp_points = parseInt(document.getElementById('ordTpPts').value, 10) || 0;

    try {
      let res;
      if (state.orderMode === 'MARKET') {
        setFeedback(`Sending ${side} MARKET ${volume} XAUUSD...`, 'amber');
        res = await fetch('/api/order', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ side, volume, sl_points, tp_points }),
        });
      } else {
        const entry_price = parseFloat(document.getElementById('ordEntryPrice').value);
        if (!entry_price || entry_price <= 0) {
          setFeedback('Enter a valid Entry Price for Limit/Stop order.', 'red');
          return;
        }
        setFeedback(`Placing ${side} ${state.orderMode} @ ${entry_price}...`, 'amber');
        res = await fetch('/api/order/pending', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            side,
            order_kind: state.orderMode,
            entry_price,
            volume,
            sl_points,
            tp_points,
          }),
        });
      }
      const data = await res.json();
      if (data.ok) {
        setFeedback(`OK ${side} ${state.orderMode} ${volume} @ ${data.price} (#${data.ticket})`, 'green');
        loadInitialState();
      } else {
        setFeedback(`REJECTED: ${data.error}`, 'red');
      }
    } catch (err) {
      setFeedback(`Order error: ${err.message}`, 'red');
    }
  }

  window.closePosition = async (ticket) => {
    const r = await fetch(`/api/positions/${ticket}/close`, { method: 'POST' });
    const d = await r.json();
    setFeedback(d.ok ? `Closed #${ticket}` : `Close failed: ${d.error}`, d.ok ? 'green' : 'red');
    loadInitialState();
  };

  window.cancelPending = async (ticket) => {
    const r = await fetch(`/api/orders/${ticket}`, { method: 'DELETE' });
    const d = await r.json();
    setFeedback(d.ok ? `Cancelled pending order #${ticket}` : `Cancel failed: ${d.error}`, d.ok ? 'amber' : 'red');
    loadInitialState();
  };

  window.moveBE = async (ticket) => {
    const r = await fetch(`/api/positions/${ticket}/breakeven`, { method: 'POST' });
    const d = await r.json();
    setFeedback(d.ok ? `Moved #${ticket} SL to Breakeven (${d.sl})` : `BE failed: ${d.error}`, d.ok ? 'cyan' : 'red');
    loadInitialState();
  };

  window.partialClose = async (ticket) => {
    const r = await fetch(`/api/positions/${ticket}/partial-close`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fraction: 0.5 }),
    });
    const d = await r.json();
    setFeedback(d.ok ? `Closed 50% of #${ticket} (${d.closed_vol} lots)` : `Partial failed: ${d.error}`, d.ok ? 'amber' : 'red');
    loadInitialState();
  };

  window.fillLimitPrice = (price) => {
    setOrderMode('LIMIT');
    const inp = document.getElementById('ordEntryPrice');
    if (inp) inp.value = Number(price).toFixed(2);
    flashPanel('panelTicket');
    setFeedback(`Loaded ${Number(price).toFixed(2)} into LIMIT ticket.`, 'cyan');
  };

  window.quickAlert = async (price, condition, code) => {
    const r = await fetch('/api/alerts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ price, condition, note: code }),
    });
    const d = await r.json();
    if (d.alerts) TerminalPanels.renderAlerts(d.alerts);
    showToast(`Alert armed: XAU ${condition} ${Number(price).toFixed(2)} (${code})`);
  };

  window.deleteAlert = async (id) => {
    const r = await fetch(`/api/alerts/${id}`, { method: 'DELETE' });
    const d = await r.json();
    if (d.alerts) TerminalPanels.renderAlerts(d.alerts);
  };

  window.controlBot = async (botId, action) => {
    if (action === 'stop' && !confirm(`Stop bot "${botId}"?`)) return;
    const r = await fetch(`/api/bots/${botId}/${action}`, { method: 'POST' });
    const d = await r.json();
    setFeedback(d.ok ? d.message : `Bot error: ${d.error}`, d.ok ? 'cyan' : 'red');
    loadInitialState();
  };

  window.removeBot = async (botId) => {
    if (!confirm(`Remove bot "${botId}" from terminal list? (Does not delete any files)`)) return;
    const r = await fetch(`/api/bots/${botId}`, { method: 'DELETE' });
    const d = await r.json();
    if (d.bots) TerminalPanels.renderBots(d.bots);
    setFeedback(d.ok ? d.message : `Remove failed: ${d.error}`, d.ok ? 'amber' : 'red');
  };

  function runCommand(raw) {
    const cmd = (raw || '').trim().toUpperCase();
    if (!cmd) return;
    if (['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1'].includes(cmd)) {
      switchTimeframe(cmd);
      flashPanel('panelChart');
    } else if (cmd === 'EXPAND') {
      toggleChartExpand();
    } else if (cmd === 'MACRO') {
      flashPanel('panelMacro');
    } else if (['CAL', 'NEWS', 'LEVELS', 'JOURNAL', 'ALERTS'].includes(cmd)) {
      switchIntelTab(cmd.toLowerCase());
      flashPanel('panelIntel');
    } else if (cmd === 'BOTS') {
      flashPanel('panelBots');
    } else if (cmd === 'POS') {
      flashPanel('panelPositions');
    } else if (cmd === 'REFRESH') {
      loadInitialState();
      setFeedback('Full terminal sync triggered.', 'cyan');
    } else if (cmd === 'HELP') {
      document.getElementById('helpModal').classList.remove('hidden');
    } else {
      setFeedback(`Unknown command: "${cmd}". Type HELP <GO>.`, 'amber');
    }
  }

  function bindEvents() {
    document.querySelectorAll('#tfGroup button').forEach((btn) => {
      btn.addEventListener('click', () => switchTimeframe(btn.dataset.tf));
    });

    const bindTog = (id, key) => {
      const btn = document.getElementById(id);
      if (!btn) return;
      btn.addEventListener('click', () => {
        const active = btn.classList.toggle('active');
        state.chart.setOverlay(key, active);
      });
    };
    bindTog('togVwap', 'vwap');
    bindTog('togPdh', 'pdh');
    bindTog('togAsia', 'asia');
    bindTog('togPoc', 'poc');
    bindTog('togFvg', 'fvg');
    bindTog('togPos', 'pos');

    document.querySelectorAll('#posTabs button').forEach((btn) => {
      btn.addEventListener('click', () => {
        const target = btn.dataset.ptab;
        document.querySelectorAll('#posTabs button').forEach((b) => b.classList.toggle('active', b === btn));
        document.getElementById('ptab-open').classList.toggle('hidden', target !== 'open');
        document.getElementById('ptab-pending').classList.toggle('hidden', target !== 'pending');
      });
    });

    document.getElementById('btnExpandChart').addEventListener('click', () => toggleChartExpand());

    document.querySelectorAll('#intelTabs button').forEach((btn) => {
      btn.addEventListener('click', () => switchIntelTab(btn.dataset.tab));
    });

    document.querySelectorAll('#orderModeTabs button').forEach((btn) => {
      btn.addEventListener('click', () => setOrderMode(btn.dataset.mode));
    });

    const armToggle = document.getElementById('armTradeToggle');
    const armLabel = document.getElementById('armLabel');
    const btnSell = document.getElementById('btnSellGold');
    const btnBuy = document.getElementById('btnBuyGold');
    armToggle.addEventListener('change', () => {
      const armed = armToggle.checked;
      btnSell.disabled = !armed;
      btnBuy.disabled = !armed;
      armLabel.textContent = armed ? 'ARMED LIVE' : 'SAFE LOCK';
      armLabel.className = `arm-label ${armed ? 'armed' : ''}`;
      setFeedback(armed ? 'Execution ARMED. 1-click orders active.' : 'Execution locked (SAFE LOCK).', armed ? 'red' : 'muted');
    });

    btnSell.addEventListener('click', () => submitOrder('SELL'));
    btnBuy.addEventListener('click', () => submitOrder('BUY'));

    ['ordLots', 'ordSlPts', 'ordTpPts'].forEach((id) => {
      document.getElementById(id).addEventListener('input', updateRiskPreview);
    });
    document.getElementById('btnCalcLots').addEventListener('click', () => {
      const riskPct = parseFloat(document.getElementById('ordRiskPct').value) || 0.5;
      const slPts = parseInt(document.getElementById('ordSlPts').value, 10) || 350;
      if (slPts <= 0) return;
      const riskUsd = state.equity * (riskPct / 100.0);
      const calcLots = Math.max(0.01, Math.floor((riskUsd / slPts) * 100) / 100);
      document.getElementById('ordLots').value = calcLots.toFixed(2);
      updateRiskPreview();
      setFeedback(`Auto-sized ${calcLots.toFixed(2)} lots for ${riskPct}% risk ($${riskUsd.toFixed(0)})`, 'cyan');
    });

    // Guardian save
    const saveGuardian = async () => {
      const body = {
        armed: document.getElementById('guardArmed').checked,
        auto_news_lockout: document.getElementById('guardNewsLock').checked,
        max_daily_dd_pct: parseFloat(document.getElementById('guardMaxDd').value) || 3.0,
        daily_profit_target_pct: parseFloat(document.getElementById('guardTarget').value) || 5.0,
      };
      const r = await fetch('/api/guardian', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const g = await r.json();
      TerminalPanels.renderGuardian(g);
      showToast(`Risk Guardian ${g.armed ? 'ARMED' : 'DISARMED'} (DD -${g.max_daily_dd_pct}% / Target +${g.daily_profit_target_pct}%)`);
    };
    document.getElementById('btnSaveGuard').addEventListener('click', saveGuardian);
    document.getElementById('guardArmed').addEventListener('change', saveGuardian);
    document.getElementById('guardNewsLock').addEventListener('change', saveGuardian);

    // Add Price Alert
    document.getElementById('btnAddAlert').addEventListener('click', async () => {
      const price = parseFloat(document.getElementById('alertPrice').value);
      const condition = document.getElementById('alertCond').value;
      const note = document.getElementById('alertNote').value.trim();
      if (!price || price <= 0) return;
      const r = await fetch('/api/alerts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ price, condition, note }),
      });
      const d = await r.json();
      if (d.alerts) TerminalPanels.renderAlerts(d.alerts);
      document.getElementById('alertPrice').value = '';
      document.getElementById('alertNote').value = '';
      showToast(`Alert armed: XAU ${condition} ${price.toFixed(2)}`);
    });

    // Close Gold / Flatten All / Kill All Bots
    document.getElementById('btnCloseGold').addEventListener('click', async () => {
      if (!confirm('Close ALL open XAUUSD positions?')) return;
      const r = await fetch('/api/positions/close-all', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ gold_only: true }),
      });
      const d = await r.json();
      setFeedback(`Closed ${d.closed} XAUUSD position(s).`, 'amber');
      loadInitialState();
    });

    document.getElementById('btnFlattenAll').addEventListener('click', async () => {
      if (!confirm('EMERGENCY FLATTEN: Close ALL open positions across all symbols?')) return;
      const r = await fetch('/api/positions/close-all', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ gold_only: false }),
      });
      const d = await r.json();
      setFeedback(`Flattened ${d.closed} position(s).`, 'red');
      loadInitialState();
    });

    // Add Custom Bot Modal
    const addBotModal = document.getElementById('addBotModal');
    const closeAddBot = () => addBotModal.classList.add('hidden');
    document.getElementById('btnOpenAddBot').addEventListener('click', () => {
      addBotModal.classList.remove('hidden');
      document.getElementById('newBotName').focus();
    });
    document.getElementById('closeAddBotBtn').addEventListener('click', closeAddBot);
    document.getElementById('btnCancelAddBot').addEventListener('click', closeAddBot);
    document.getElementById('btnSaveAddBot').addEventListener('click', async () => {
      const name = document.getElementById('newBotName').value.trim();
      const strategy = document.getElementById('newBotStrategy').value.trim();
      const start_path = document.getElementById('newBotPath').value.trim();
      const match_keyword = document.getElementById('newBotKeyword').value.trim();
      if (!name || !start_path) {
        showToast('Enter both Bot Name and File Path (.py / .bat / .exe)', true);
        return;
      }
      const r = await fetch('/api/bots/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, strategy, start_path, match_keyword }),
      });
      const d = await r.json();
      if (d.ok) {
        if (d.bots) TerminalPanels.renderBots(d.bots);
        document.getElementById('newBotName').value = '';
        document.getElementById('newBotStrategy').value = '';
        document.getElementById('newBotPath').value = '';
        document.getElementById('newBotKeyword').value = '';
        closeAddBot();
        showToast(`Connected bot: ${d.bot.name}`);
      } else {
        showToast(d.error || 'Failed to add bot', true);
      }
    });

    document.getElementById('btnKillAllBots').addEventListener('click', async () => {
      if (!confirm('EMERGENCY KILL: Terminate ALL running trading bots?')) return;
      const r = await fetch('/api/bots/kill-all', { method: 'POST' });
      const d = await r.json();
      setFeedback(d.message || 'Kill All executed.', 'red');
      loadInitialState();
    });

    // Command Bar
    const cmdInput = document.getElementById('cmdInput');
    document.getElementById('cmdGoBtn').addEventListener('click', () => {
      runCommand(cmdInput.value);
      cmdInput.value = '';
    });
    cmdInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        runCommand(cmdInput.value);
        cmdInput.value = '';
        cmdInput.blur();
      }
    });

    document.addEventListener('keydown', (e) => {
      if ((e.key === '/' && document.activeElement.tagName !== 'INPUT') || (e.ctrlKey && e.key.toLowerCase() === 'k')) {
        e.preventDefault();
        cmdInput.focus();
        cmdInput.select();
      } else if (e.key === 'Escape') {
        document.getElementById('helpModal').classList.add('hidden');
        document.getElementById('addBotModal').classList.add('hidden');
        toggleChartExpand(true);
        cmdInput.blur();
      }
    });

    document.getElementById('closeHelpBtn').addEventListener('click', () => {
      document.getElementById('helpModal').classList.add('hidden');
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    state.chart = new GoldChartController('chartContainer');
    bindEvents();
    loadInitialState();
    connectWebSocket();
    setInterval(() => switchTimeframe(state.tf), 30000);
  });
})();
