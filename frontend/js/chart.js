class GoldChartController {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.chart = null;
    this.candleSeries = null;
    this.volumeSeries = null;
    this.vwapSeries = null;
    this.levelLines = [];
    this.positionLines = [];
    this.lastCandle = null;
    this.currentTf = 'M15';

    this.overlays = {
      vwap: true,
      pdh: true,
      asia: true,
      poc: true,
      fvg: true,
      pos: true,
    };

    this.latestLevels = null;
    this.latestVolProfile = null;
    this.latestMarkers = [];
    this.latestPositions = [];
    this.latestPending = [];
    this.init();
  }

  init() {
    if (!this.container) return;
    if (typeof LightweightCharts === 'undefined') {
      this.container.innerHTML =
        '<div style="padding:18px;color:#ff9f1c;">Chart library offline (CDN unreachable). Live prices & panels remain active.</div>';
      return;
    }

    this.chart = LightweightCharts.createChart(this.container, {
      layout: {
        background: { type: 'solid', color: '#070a0f' },
        textColor: '#94a3b8',
        fontFamily: "'JetBrains Mono', Consolas, monospace",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: '#111823' },
        horzLines: { color: '#111823' },
      },
      crosshair: {
        mode: LightweightCharts.CrosshairMode.Normal,
        vertLine: { color: '#ff9f1c', width: 1, style: 2, labelBackgroundColor: '#ff9f1c' },
        horzLine: { color: '#ff9f1c', width: 1, style: 2, labelBackgroundColor: '#ff9f1c' },
      },
      rightPriceScale: {
        borderColor: '#1d2736',
        scaleMargins: { top: 0.08, bottom: 0.2 },
      },
      timeScale: {
        borderColor: '#1d2736',
        timeVisible: true,
        secondsVisible: false,
      },
    });

    this.candleSeries = this.chart.addCandlestickSeries({
      upColor: '#00e676',
      downColor: '#ff3b5c',
      borderUpColor: '#00e676',
      borderDownColor: '#ff3b5c',
      wickUpColor: '#00e676',
      wickDownColor: '#ff3b5c',
    });

    this.volumeSeries = this.chart.addHistogramSeries({
      priceFormat: { type: 'volume' },
      priceScaleId: '',
    });
    this.volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.84, bottom: 0 },
    });

    this.vwapSeries = this.chart.addLineSeries({
      color: '#00d4ff',
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: true,
      title: 'VWAP',
    });

    const ro = new ResizeObserver(() => {
      if (!this.chart || !this.container) return;
      this.chart.applyOptions({
        width: this.container.clientWidth,
        height: this.container.clientHeight,
      });
    });
    ro.observe(this.container);
  }

  setData(chartPayload) {
    if (!this.candleSeries || !chartPayload || !chartPayload.candles) return;
    this.currentTf = chartPayload.timeframe || this.currentTf;

    const candles = chartPayload.candles;
    this.candleSeries.setData(candles);

    const volData = candles.map((c) => ({
      time: c.time,
      value: c.volume,
      color: c.close >= c.open ? 'rgba(0, 230, 118, 0.22)' : 'rgba(255, 59, 92, 0.22)',
    }));
    this.volumeSeries.setData(volData);

    if (chartPayload.vwap) {
      this.vwapSeries.setData(chartPayload.vwap);
      this.vwapSeries.applyOptions({ visible: this.overlays.vwap });
    }

    if (candles.length > 0) {
      this.lastCandle = { ...candles[candles.length - 1] };
    }

    this.latestLevels = chartPayload.levels || null;
    this.latestVolProfile = chartPayload.volume_profile || null;
    this.latestMarkers = chartPayload.markers || [];
    this.redrawLevelLines();
    this.redrawMarkers();
    this.redrawPositionLines();
  }

  updateLivePrice(price) {
    if (!this.candleSeries || !this.lastCandle || !price) return;
    const c = this.lastCandle;
    c.close = price;
    c.high = Math.max(c.high, price);
    c.low = Math.min(c.low, price);
    this.candleSeries.update(c);
  }

  setOverlay(key, enabled) {
    this.overlays[key] = enabled;
    if (key === 'vwap' && this.vwapSeries) {
      this.vwapSeries.applyOptions({ visible: enabled });
    } else if (key === 'pdh' || key === 'asia' || key === 'poc') {
      this.redrawLevelLines();
    } else if (key === 'fvg') {
      this.redrawMarkers();
    } else if (key === 'pos') {
      this.redrawPositionLines();
    }
  }

  updatePositions(positions, pendingOrders) {
    this.latestPositions = positions || [];
    if (pendingOrders !== undefined) this.latestPending = pendingOrders || [];
    this.redrawPositionLines();
  }

  redrawMarkers() {
    if (!this.candleSeries) return;
    this.candleSeries.setMarkers(this.overlays.fvg ? this.latestMarkers : []);
  }

  redrawLevelLines() {
    if (!this.candleSeries) return;
    for (const line of this.levelLines) {
      try { this.candleSeries.removePriceLine(line); } catch (_) {}
    }
    this.levelLines = [];
    if (!this.latestLevels) return;

    const add = (price, title, color, style = 2) => {
      if (!price) return;
      const l = this.candleSeries.createPriceLine({
        price,
        color,
        lineWidth: 1,
        lineStyle: style,
        axisLabelVisible: true,
        title,
      });
      this.levelLines.push(l);
    };

    if (this.overlays.pdh) {
      add(this.latestLevels.pdh, 'PDH', '#ff9f1c', 2);
      add(this.latestLevels.pdl, 'PDL', '#ff9f1c', 2);
      add(this.latestLevels.pwh, 'PWH', '#f472b6', 3);
      add(this.latestLevels.pwl, 'PWL', '#f472b6', 3);
    }
    if (this.overlays.asia) {
      add(this.latestLevels.asia_high, 'ASIA H', '#00d4ff', 3);
      add(this.latestLevels.asia_low, 'ASIA L', '#00d4ff', 3);
    }
    if (this.overlays.poc && this.latestVolProfile) {
      add(this.latestVolProfile.poc, 'POC', '#facc15', 0);
      add(this.latestVolProfile.vah, 'VAH', '#64748b', 3);
      add(this.latestVolProfile.val, 'VAL', '#64748b', 3);
    }
  }

  redrawPositionLines() {
    if (!this.candleSeries) return;
    for (const line of this.positionLines) {
      try { this.candleSeries.removePriceLine(line); } catch (_) {}
    }
    this.positionLines = [];
    if (!this.overlays.pos) return;

    for (const p of this.latestPositions) {
      const sym = (p.symbol || '').toUpperCase();
      if (!sym.includes('XAU') && !sym.includes('GOLD')) continue;

      const isBuy = p.type === 'BUY';
      const entryLine = this.candleSeries.createPriceLine({
        price: p.open_price,
        color: isBuy ? '#00e676' : '#ff3b5c',
        lineWidth: 2,
        lineStyle: 0,
        axisLabelVisible: true,
        title: `${p.type} ${p.volume} (#${p.ticket})`,
      });
      this.positionLines.push(entryLine);

      if (p.sl > 0) {
        this.positionLines.push(
          this.candleSeries.createPriceLine({
            price: p.sl,
            color: '#ff3b5c',
            lineWidth: 1,
            lineStyle: 1,
            axisLabelVisible: false,
            title: `SL #${p.ticket}`,
          })
        );
      }
      if (p.tp > 0) {
        this.positionLines.push(
          this.candleSeries.createPriceLine({
            price: p.tp,
            color: '#00e676',
            lineWidth: 1,
            lineStyle: 1,
            axisLabelVisible: false,
            title: `TP #${p.ticket}`,
          })
        );
      }
    }

    for (const o of this.latestPending) {
      const sym = (o.symbol || '').toUpperCase();
      if (!sym.includes('XAU') && !sym.includes('GOLD')) continue;
      this.positionLines.push(
        this.candleSeries.createPriceLine({
          price: o.price,
          color: '#c084fc',
          lineWidth: 1,
          lineStyle: 2,
          axisLabelVisible: true,
          title: `${o.type} ${o.volume}`,
        })
      );
    }
  }
}

window.GoldChartController = GoldChartController;
