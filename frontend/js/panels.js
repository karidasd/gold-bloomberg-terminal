const TerminalPanels = {
  fmtNum(v, dec = 2) {
    if (v === null || v === undefined || isNaN(v)) return '--';
    return Number(v).toLocaleString('en-US', {
      minimumFractionDigits: dec,
      maximumFractionDigits: dec,
    });
  },

  fmtSigned(v, dec = 2, suffix = '') {
    if (v === null || v === undefined || isNaN(v)) return '--';
    const n = Number(v);
    const sign = n > 0 ? '+' : '';
    return `${sign}${n.toFixed(dec)}${suffix}`;
  },

  fmtDuration(sec) {
    if (!sec || sec < 0) return '0m';
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    return h > 0 ? `${h}h ${m}m` : `${m}m`;
  },

  fmtCountdown(deltaSec) {
    if (deltaSec === undefined || deltaSec === null) return '--';
    const abs = Math.abs(deltaSec);
    const d = Math.floor(abs / 86400);
    const h = Math.floor((abs % 86400) / 3600);
    const m = Math.floor((abs % 3600) / 60);
    const prefix = deltaSec < 0 ? 'AGO ' : 'T-';
    if (d > 0) return `${prefix}${d}d ${h}h`;
    if (h > 0) return `${prefix}${h}h ${m}m`;
    return `${prefix}${m}m`;
  },

  renderGoldTick(gold) {
    if (!gold) return;
    const priceEl = document.getElementById('tkXauPrice');
    const chgEl = document.getElementById('tkXauChg');
    const sprEl = document.getElementById('tkXauSpread');
    const symTitle = document.getElementById('chartSymbolTitle');

    if (symTitle) symTitle.textContent = gold.symbol || 'XAUUSD';
    if (priceEl) priceEl.textContent = this.fmtNum(gold.bid, 2);
    if (chgEl) {
      chgEl.textContent = `${this.fmtSigned(gold.change, 2)} (${this.fmtSigned(gold.change_pct, 2, '%')})`;
      chgEl.className = `tk-chg ${gold.change_pct >= 0 ? 'green' : 'red'}`;
    }
    if (sprEl) sprEl.textContent = `SPR ${gold.spread_pts}pt`;

    const bidAsk = document.getElementById('msBidAsk');
    if (bidAsk) bidAsk.textContent = `${this.fmtNum(gold.bid, 2)} / ${this.fmtNum(gold.ask, 2)}`;

    const sellPx = document.getElementById('btnSellPx');
    const buyPx = document.getElementById('btnBuyPx');
    if (sellPx) sellPx.textContent = this.fmtNum(gold.bid, 2);
    if (buyPx) buyPx.textContent = this.fmtNum(gold.ask, 2);

    const mt5Pill = document.getElementById('mt5Pill');
    if (mt5Pill) {
      if (gold.mode === 'LIVE') {
        mt5Pill.textContent = 'MT5: LIVE';
        mt5Pill.className = 'pill pill-green';
      } else if (gold.mode === 'PUBLIC') {
        mt5Pill.textContent = 'FEED: LIVE';
        mt5Pill.className = 'pill pill-green';
      } else {
        mt5Pill.textContent = 'FEED: SIM';
        mt5Pill.className = 'pill pill-amber';
      }
    }

    const spikeBadge = document.getElementById('spreadSpikeBadge');
    if (spikeBadge) {
      spikeBadge.classList.toggle('hidden', !gold.spread_spike);
    }

    if (gold.tape) {
      const buyPct = Number(gold.tape.buy_pct || 50);
      const sellPct = Number(gold.tape.sell_pct || 50);
      const buyEl = document.getElementById('tapeBuyPct');
      const sellEl = document.getElementById('tapeSellPct');
      const fillEl = document.getElementById('tapeBuyFill');
      const velEl = document.getElementById('tapeVel');
      if (buyEl) buyEl.textContent = `${buyPct.toFixed(0)}%`;
      if (sellEl) sellEl.textContent = `${sellPct.toFixed(0)}%`;
      if (fillEl) fillEl.style.width = `${buyPct}%`;
      if (velEl) velEl.textContent = `${Number(gold.tape.velocity || 0).toFixed(1)}/s`;
    }
  },

  renderMTF(mtf) {
    if (!mtf || !mtf.items) return;
    const wrap = document.getElementById('mtfPills');
    const cons = document.getElementById('mtfConsensus');
    if (wrap) {
      wrap.innerHTML = mtf.items
        .map((it) => {
          const cls = it.bias === 'BULL' ? 'bull' : it.bias === 'BEAR' ? 'bear' : 'flat';
          const arrow = it.bias === 'BULL' ? '▲' : it.bias === 'BEAR' ? '▼' : '•';
          return `<span class="mtf-pill ${cls}" title="RSI(14): ${it.rsi}">${it.tf} ${arrow} ${it.rsi}</span>`;
        })
        .join('');
    }
    if (cons) {
      cons.textContent = mtf.consensus || '--';
      cons.className = `badge mtf-cons ${mtf.bull >= 4 ? 'badge-bull' : mtf.bear >= 4 ? 'badge-bear' : 'badge-neutral'}`;
    }
  },

  renderCOT(cot) {
    if (!cot) return;
    const set = (id, text, cls) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.textContent = text;
      if (cls !== undefined) el.className = cls;
    };
    set('cotDate', cot.report_date || '--');
    const net = Number(cot.mm_net || 0);
    const chg = Number(cot.mm_net_chg || 0);
    set('cotNet', cot.source === 'CFTC' ? `${net >= 0 ? '+' : ''}${net.toLocaleString()}` : '--', net >= 0 ? 'green' : 'red');
    set('cotChg', cot.source === 'CFTC' ? `${chg >= 0 ? '+' : ''}${chg.toLocaleString()}` : '--', chg >= 0 ? 'green' : 'red');
    const bCls = (cot.bias || '').includes('LONG') ? 'badge-bull' : (cot.bias || '').includes('SHORT') ? 'badge-bear' : 'badge-neutral';
    set('cotBias', cot.bias || 'NEUTRAL', `badge ${bCls}`);
  },

  renderMicroMetrics(metrics) {
    if (!metrics) return;
    const set = (id, text, cls) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.textContent = text;
      if (cls !== undefined) el.className = cls;
    };
    set('msVwap', this.fmtNum(metrics.vwap, 2), 'cyan');
    set('msAtr', `$${this.fmtNum(metrics.atr14, 2)}`);

    const rsi = Number(metrics.rsi14 || 50);
    const rsiCls = rsi >= 70 ? 'red' : rsi <= 30 ? 'green' : '';
    set('msRsi', rsi.toFixed(1), rsiCls);

    const trend = metrics.trend || 'NEUTRAL';
    const tCls = trend.includes('BULL') ? 'green' : trend.includes('BEAR') ? 'red' : 'amber';
    set('msTrend', trend, tCls);

    const vol = metrics.vol_regime || 'NORMAL';
    const vCls = vol === 'EXTREME' ? 'red' : vol === 'HIGH' ? 'amber' : 'cyan';
    set('msVol', vol, vCls);

    const adrPct = Math.min(150, Number(metrics.adr_used_pct || 0));
    set('msAdr', `${adrPct.toFixed(0)}% ($${this.fmtNum(metrics.today_range, 1)}/$${this.fmtNum(metrics.adr14, 1)})`);
    const fill = document.getElementById('adrBarFill');
    if (fill) {
      fill.style.width = `${Math.min(100, adrPct)}%`;
      fill.style.background = adrPct >= 100 ? '#ff3b5c' : adrPct >= 75 ? '#ff9f1c' : '#00d4ff';
    }
  },

  renderLevels(levels) {
    const tbody = document.getElementById('levelsBody');
    if (!tbody || !levels || !levels.list) return;
    tbody.innerHTML = levels.list
      .map((lv) => {
        const cls = lv.dist_usd >= 0 ? 'green' : 'red';
        const cond = lv.dist_usd >= 0 ? 'ABOVE' : 'BELOW';
        return `
          <tr>
            <td><span style="color:${lv.color};font-weight:700;">${lv.code}</span> <span class="muted">${lv.name.slice(0, 16)}</span></td>
            <td class="num">${this.fmtNum(lv.price, 2)}</td>
            <td class="num ${cls}">${this.fmtSigned(lv.dist_usd, 2)}</td>
            <td>
              <button class="btn-xs" title="Fill Limit/Stop Price" onclick="window.fillLimitPrice(${lv.price})">LIM</button>
              <button class="btn-xs btn-warn" title="Set Price Alert" onclick="window.quickAlert(${lv.price}, '${cond}', '${lv.code}')">🔔</button>
            </td>
          </tr>
        `;
      })
      .join('');
  },

  renderMacro(macro) {
    if (!macro || !macro.drivers) return;

    // Update top ticker items
    for (const d of macro.drivers) {
      const el = document.getElementById(`tk-${d.symbol}`);
      if (!el) continue;
      const pEl = el.querySelector('.tk-price');
      const cEl = el.querySelector('.tk-chg');
      if (pEl) pEl.textContent = this.fmtNum(d.price, 2);
      if (cEl) {
        cEl.textContent = this.fmtSigned(d.change_pct, 2, '%');
        cEl.className = `tk-chg ${d.change_pct >= 0 ? 'green' : 'red'}`;
      }
    }
    const ratioEl = document.getElementById('tkRatioPrice');
    if (ratioEl && macro.gold_silver_ratio) {
      ratioEl.textContent = this.fmtNum(macro.gold_silver_ratio, 2);
    }

    // Score bar
    const score = Number(macro.macro_score || 0);
    const scoreVal = document.getElementById('macroScoreVal');
    const scoreFill = document.getElementById('macroScoreFill');
    const badge = document.getElementById('macroBiasBadge');

    if (scoreVal) {
      scoreVal.textContent = `${score > 0 ? '+' : ''}${score}`;
      scoreVal.className = `score-num ${score >= 10 ? 'green' : score <= -10 ? 'red' : 'amber'}`;
    }
    if (scoreFill) {
      const w = Math.min(50, Math.abs(score) / 2);
      scoreFill.style.width = `${w}%`;
      scoreFill.style.left = score >= 0 ? '50%' : `${50 - w}%`;
      scoreFill.style.background = score >= 0 ? '#00e676' : '#ff3b5c';
    }
    if (badge) {
      badge.textContent = macro.macro_bias || 'NEUTRAL';
      badge.className = `badge ${score >= 10 ? 'badge-bull' : score <= -10 ? 'badge-bear' : 'badge-neutral'}`;
    }

    // Drivers table
    const tbody = document.getElementById('macroTableBody');
    if (tbody) {
      tbody.innerHTML = macro.drivers
        .map((d) => {
          const chgCls = d.change_pct >= 0 ? 'green' : 'red';
          const impCls =
            d.gold_impact === 'TAILWIND'
              ? 'badge-bull'
              : d.gold_impact === 'HEADWIND'
              ? 'badge-bear'
              : 'badge-stop';
          const impArrow =
            d.gold_impact === 'TAILWIND' ? '▲ BULL' : d.gold_impact === 'HEADWIND' ? '▼ BEAR' : '• FLAT';
          return `
            <tr>
              <td><strong>${d.symbol}</strong> <span class="muted">${d.source}</span></td>
              <td class="num">${this.fmtNum(d.price, 2)}</td>
              <td class="num ${chgCls}">${this.fmtSigned(d.change_pct, 2, '%')}</td>
              <td class="num muted">${Number(d.corr_20d || 0).toFixed(2)}</td>
              <td><span class="badge ${impCls}">${impArrow}</span></td>
            </tr>
          `;
        })
        .join('');
    }

    // Divergences
    const divList = document.getElementById('divergenceList');
    if (divList) {
      if (macro.divergences && macro.divergences.length > 0) {
        divList.innerHTML = macro.divergences
          .map((txt) => `<div class="div-alert">⚠ ${txt}</div>`)
          .join('');
      } else {
        divList.innerHTML = '<span class="muted">No active macro divergences detected.</span>';
      }
    }
  },

  renderPortfolio(portfolio) {
    if (!portfolio || !portfolio.account) return;
    const acc = portfolio.account;
    const set = (id, text, cls) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.textContent = text;
      if (cls !== undefined) el.className = cls;
    };

    set('accBalance', `$${this.fmtNum(acc.balance, 2)}`);
    set('accEquity', `$${this.fmtNum(acc.equity, 2)}`);
    set('accFloat', `$${this.fmtSigned(acc.profit, 2)}`, acc.profit >= 0 ? 'green' : 'red');
    set(
      'accDaily',
      `$${this.fmtSigned(acc.daily_pnl, 2)} (${this.fmtSigned(acc.daily_dd_pct, 2, '%')})`,
      acc.daily_pnl >= 0 ? 'green' : 'red'
    );
    set('accMargin', `${this.fmtNum(acc.margin_level, 1)}%`);
    set(
      'accNetLots',
      `${this.fmtSigned(acc.net_gold_lots, 2)} (L:${acc.long_gold_lots} / S:${acc.short_gold_lots})`,
      acc.net_gold_lots > 0 ? 'green' : acc.net_gold_lots < 0 ? 'red' : 'amber'
    );

    const tbody = document.getElementById('positionsBody');
    const positions = portfolio.positions || [];
    const pending = portfolio.pending_orders || [];

    const oc = document.getElementById('openCount');
    const pc = document.getElementById('pendCount');
    if (oc) oc.textContent = positions.length;
    if (pc) pc.textContent = pending.length;

    // Update Prop-Firm Daily DD & Target bars
    const dailyDdPct = Number(acc.daily_dd_pct || 0);
    const ddUsed = dailyDdPct < 0 ? Math.min(100, (Math.abs(dailyDdPct) / 5.0) * 100) : 0;
    const targetProg = dailyDdPct > 0 ? Math.min(100, (dailyDdPct / 8.0) * 100) : 0;
    const pDailyFill = document.getElementById('propDailyFill');
    const pDailyTxt = document.getElementById('propDailyTxt');
    const pTargetFill = document.getElementById('propTargetFill');
    const pTargetTxt = document.getElementById('propTargetTxt');
    if (pDailyFill) pDailyFill.style.width = `${ddUsed}%`;
    if (pDailyTxt) pDailyTxt.textContent = `${dailyDdPct < 0 ? Math.abs(dailyDdPct).toFixed(2) : '0.00'}%`;
    if (pTargetFill) pTargetFill.style.width = `${targetProg}%`;
    if (pTargetTxt) pTargetTxt.textContent = `${dailyDdPct > 0 ? dailyDdPct.toFixed(2) : '0.00'}%`;

    if (tbody) {
      if (positions.length === 0) {
        tbody.innerHTML = '<tr><td colspan="9" class="muted center">No open positions</td></tr>';
      } else {
        tbody.innerHTML = positions
          .map((p) => {
            const sideCls = p.type === 'BUY' ? 'green' : 'red';
            const pnlCls = p.profit >= 0 ? 'green' : 'red';
            return `
              <tr>
                <td class="muted">#${p.ticket}</td>
                <td><strong>${p.symbol}</strong></td>
                <td class="${sideCls}"><strong>${p.type}</strong></td>
                <td class="num">${Number(p.volume).toFixed(2)}</td>
                <td class="num">${this.fmtNum(p.open_price, 2)}</td>
                <td class="num">${this.fmtNum(p.current_price, 2)}</td>
                <td class="num muted">${p.sl ? this.fmtNum(p.sl, 2) : '-'} / ${p.tp ? this.fmtNum(p.tp, 2) : '-'}</td>
                <td class="num ${pnlCls}"><strong>${this.fmtSigned(p.profit, 2)}</strong></td>
                <td>
                  <button class="btn-xs" title="Move SL to Breakeven" onclick="window.moveBE(${p.ticket})">BE</button>
                  <button class="btn-xs btn-warn" title="Close 50%" onclick="window.partialClose(${p.ticket})">50%</button>
                  <button class="btn-xs btn-danger" title="Close Full" onclick="window.closePosition(${p.ticket})">X</button>
                </td>
              </tr>
            `;
          })
          .join('');
      }
    }

    const pendBody = document.getElementById('pendingBody');
    if (pendBody) {
      if (pending.length === 0) {
        pendBody.innerHTML = '<tr><td colspan="8" class="muted center">No pending Limit/Stop orders</td></tr>';
      } else {
        pendBody.innerHTML = pending
          .map((o) => {
            const sideCls = o.type.includes('BUY') ? 'green' : 'red';
            const src = o.comment || (o.magic ? `M:${o.magic}` : 'MANUAL');
            return `
              <tr>
                <td class="muted">#${o.ticket}</td>
                <td><strong>${o.symbol}</strong></td>
                <td class="${sideCls}"><strong>${o.type}</strong></td>
                <td class="num">${Number(o.volume).toFixed(2)}</td>
                <td class="num amber">${this.fmtNum(o.price, 2)}</td>
                <td class="num muted">${o.sl ? this.fmtNum(o.sl, 2) : '-'} / ${o.tp ? this.fmtNum(o.tp, 2) : '-'}</td>
                <td class="muted">${src.slice(0, 12)}</td>
                <td><button class="btn-xs btn-danger" onclick="window.cancelPending(${o.ticket})">CANCEL</button></td>
              </tr>
            `;
          })
          .join('');
      }
    }
  },

  renderJournal(j) {
    if (!j) return;
    const set = (id, text, cls) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.textContent = text;
      if (cls !== undefined) el.className = cls;
    };
    set('jNetPnl', `$${this.fmtSigned(j.net_pnl, 2)}`, j.net_pnl >= 0 ? 'green' : 'red');
    set('jWinRate', `${Number(j.win_rate || 0).toFixed(1)}%`, j.win_rate >= 50 ? 'green' : 'amber');
    set('jPf', Number(j.profit_factor || 0).toFixed(2), j.profit_factor >= 1.2 ? 'green' : 'amber');
    set('jMaxDd', `$${this.fmtNum(j.max_dd_usd || 0, 2)}`, 'red');

    // Render 14D Equity Curve SVG
    const svg = document.getElementById('eqCurveSvg');
    if (svg) {
      const pts = j.equity_curve || [];
      if (pts.length < 2) {
        svg.innerHTML = '<line x1="0" y1="23" x2="300" y2="23" stroke="#1d2736" stroke-dasharray="4 3" /><text x="150" y="20" fill="#64748b" font-size="9" text-anchor="middle">EQUITY CURVE (AWAITING CLOSED TRADES)</text>';
      } else {
        const vals = [0, ...pts.map((p) => Number(p.pnl))];
        const minV = Math.min(...vals);
        const maxV = Math.max(...vals);
        const span = maxV - minV || 1;
        const mapY = (v) => 42 - ((v - minV) / span) * 38;
        const stepX = 300 / (vals.length - 1);
        const poly = vals.map((v, i) => `${(i * stepX).toFixed(1)},${mapY(v).toFixed(1)}`).join(' ');
        const zeroY = mapY(0).toFixed(1);
        const stroke = vals[vals.length - 1] >= 0 ? '#00e676' : '#ff3b5c';
        svg.innerHTML = `
          <line x1="0" y1="${zeroY}" x2="300" y2="${zeroY}" stroke="#2c3b52" stroke-dasharray="3 3" stroke-width="1" />
          <polyline fill="none" stroke="${stroke}" stroke-width="1.8" points="${poly}" />
        `;
      }
    }

    const s = j.sessions || {};
    set('jAsia', `$${this.fmtSigned(s.ASIA || 0, 2)}`, (s.ASIA || 0) >= 0 ? 'green' : 'red');
    set('jLondon', `$${this.fmtSigned(s.LONDON || 0, 2)}`, (s.LONDON || 0) >= 0 ? 'green' : 'red');
    set('jNy', `$${this.fmtSigned(s.NEW_YORK || 0, 2)}`, (s.NEW_YORK || 0) >= 0 ? 'green' : 'red');

    const tbody = document.getElementById('journalMagicBody');
    if (!tbody) return;
    const rows = j.by_magic || [];
    if (rows.length === 0) {
      tbody.innerHTML = '<tr><td colspan="4" class="muted center">No closed trades in last 14 days</td></tr>';
      return;
    }
    tbody.innerHTML = rows
      .map((m) => {
        const cls = m.pnl >= 0 ? 'green' : 'red';
        return `
          <tr>
            <td><strong>${m.label}</strong></td>
            <td class="num">${m.trades}</td>
            <td class="num">${m.win_rate}%</td>
            <td class="num ${cls}"><strong>$${this.fmtSigned(m.pnl, 2)}</strong></td>
          </tr>
        `;
      })
      .join('');
  },

  renderAlerts(alerts) {
    const tbody = document.getElementById('alertsBody');
    if (!tbody) return;
    const list = alerts || [];
    if (list.length === 0) {
      tbody.innerHTML = '<tr><td colspan="5" class="muted center">No active price alerts</td></tr>';
      return;
    }
    tbody.innerHTML = list
      .map((a) => `
        <tr>
          <td class="${a.condition === 'ABOVE' ? 'green' : 'red'}"><strong>${a.condition}</strong></td>
          <td class="num">${this.fmtNum(a.price, 2)}</td>
          <td class="muted">${a.note}</td>
          <td><span class="badge ${a.active ? 'badge-run' : 'badge-stop'}">${a.active ? 'ARMED' : 'HIT'}</span></td>
          <td><button class="btn-xs btn-danger" onclick="window.deleteAlert(${a.id})">X</button></td>
        </tr>
      `)
      .join('');
  },

  renderGuardian(g) {
    if (!g) return;
    const armedEl = document.getElementById('guardArmed');
    const lblEl = document.getElementById('guardArmedLbl');
    const newsEl = document.getElementById('guardNewsLock');
    const msgEl = document.getElementById('guardStatusMsg');
    if (armedEl && document.activeElement !== armedEl) armedEl.checked = !!g.armed;
    if (newsEl && document.activeElement !== newsEl) newsEl.checked = !!g.auto_news_lockout;
    if (lblEl) {
      lblEl.textContent = g.armed ? 'ARMED' : 'OFF';
      lblEl.className = g.armed ? 'green' : 'muted';
    }
    if (msgEl && g.triggered_reason) {
      msgEl.textContent = `⚠ ${g.triggered_reason}`;
      msgEl.className = 'red';
    }
  },

  renderBots(botsData) {
    if (!botsData || !botsData.bots) return;
    const badge = document.getElementById('botCountBadge');
    if (badge) {
      badge.textContent = `${botsData.running_count}/${botsData.total_count} LIVE`;
      badge.className = `badge ${botsData.running_count > 0 ? 'badge-run' : 'badge-stop'}`;
    }

    const tbody = document.getElementById('botsBody');
    if (!tbody) return;

    if (botsData.bots.length === 0) {
      tbody.innerHTML =
        '<tr><td colspan="5" class="muted center" style="padding:14px;">No bots connected. Click <strong class="green">+ ADD BOT</strong> to plug in your .py / .bat / .exe bot.</td></tr>';
      return;
    }

    let latestLog = '';
    tbody.innerHTML = botsData.bots
      .map((b) => {
        const running = b.status === 'RUNNING';
        if (b.last_log && !latestLog) latestLog = `[${b.name}] ${b.last_log}`;
        const ctrlBtn = running
          ? `<button class="btn-xs btn-danger" onclick="window.controlBot('${b.id}','stop')">STOP</button>`
          : b.can_start
          ? `<button class="btn-xs btn-ok" onclick="window.controlBot('${b.id}','start')">START</button>`
          : `<span class="muted" title="File path not found">PATH?</span>`;

        return `
          <tr>
            <td title="${b.start_path || ''}"><strong>${b.name}</strong><div class="muted" style="font-size:10px;">${b.strategy}</div></td>
            <td><span class="badge ${running ? 'badge-run' : 'badge-stop'}">${b.status}</span></td>
            <td class="num muted">${running ? `${b.ram_mb} MB` : '--'}</td>
            <td class="muted">${running ? this.fmtDuration(b.uptime_sec) : '--'}</td>
            <td>
              ${ctrlBtn}
              <button class="btn-xs" title="Remove bot from list" onclick="window.removeBot('${b.id}')">×</button>
            </td>
          </tr>
        `;
      })
      .join('');

    const logEl = document.getElementById('botLogTail');
    if (logEl && latestLog) logEl.textContent = latestLog;
  },

  renderIntel(intel) {
    if (!intel) return;

    // Lockout pill
    const lockout = intel.lockout || { status: 'CLEAR', next_event: null };
    const pill = document.getElementById('lockoutPill');
    if (pill) {
      if (lockout.status === 'LOCKOUT') {
        pill.textContent = 'NEWS: LOCKOUT!';
        pill.className = 'pill pill-red';
      } else if (lockout.status === 'CAUTION') {
        pill.textContent = 'NEWS: CAUTION';
        pill.className = 'pill pill-amber';
      } else {
        pill.textContent = 'NEWS: CLEAR';
        pill.className = 'pill pill-green';
      }
    }

    const banner = document.getElementById('nextEventBanner');
    if (banner) {
      if (lockout.next_event) {
        const ev = lockout.next_event;
        banner.textContent = `NEXT USD HIGH: ${ev.title} (${this.fmtCountdown(ev.delta_sec)})`;
      } else {
        banner.textContent = 'No imminent USD High-Impact events in queue.';
      }
    }

    // Calendar table
    const calBody = document.getElementById('calendarBody');
    if (calBody && intel.calendar) {
      if (intel.calendar.length === 0) {
        calBody.innerHTML = '<tr><td colspan="5" class="muted center">No upcoming events</td></tr>';
      } else {
        calBody.innerHTML = intel.calendar
          .map((ev) => {
            const impCls = ev.impact === 'HIGH' ? 'badge-high' : 'badge-med';
            const timeCls = ev.delta_sec <= 1800 && ev.delta_sec >= -900 ? 'red' : 'amber';
            return `
              <tr>
                <td class="${timeCls}"><strong>${this.fmtCountdown(ev.delta_sec)}</strong></td>
                <td><strong>${ev.country}</strong></td>
                <td><span class="badge ${impCls}">${ev.impact}</span></td>
                <td title="${ev.title}">${ev.title.slice(0, 32)}</td>
                <td class="num muted">${ev.forecast} / ${ev.previous}</td>
              </tr>
            `;
          })
          .join('');
      }
    }

    // News Wire
    const newsList = document.getElementById('newsList');
    if (newsList && intel.news) {
      newsList.innerHTML = intel.news
        .map((n) => {
          const cls = n.sentiment === 'BULLISH' ? 'bull' : n.sentiment === 'BEARISH' ? 'bear' : '';
          const tags = (n.tags || []).map((t) => `<span class="badge badge-neutral">${t}</span>`).join(' ');
          const dt = new Date(n.timestamp * 1000);
          const hhmm = dt.toTimeString().slice(0, 5);
          const linkOpen = n.link ? `<a class="news-title" href="${n.link}" target="_blank" rel="noopener">` : '<span class="news-title">';
          const linkClose = n.link ? '</a>' : '</span>';
          return `
            <div class="news-item ${cls}">
              <div class="news-meta">
                <span>${hhmm}</span>
                <span class="amber">${n.source}</span>
                ${tags}
              </div>
              ${linkOpen}${n.title}${linkClose}
            </div>
          `;
        })
        .join('');
    }
  },

  renderSession(session) {
    if (!session) return;
    const pill = document.getElementById('sessionPill');
    const clk = document.getElementById('utcClock');
    const kz = document.getElementById('killzoneBadge');
    if (pill) pill.textContent = `SESS: ${session.active}`;
    if (clk) clk.textContent = session.utc_str;
    if (kz) {
      if (session.killzone) {
        kz.textContent = session.killzone;
        kz.classList.remove('hidden');
      } else {
        kz.classList.add('hidden');
      }
    }
  },
};

window.TerminalPanels = TerminalPanels;
