/* 總覽 Dashboard */
(function () {
  const form = document.getElementById('filters');
  let currentDim = 'platform';

  function params() {
    const fd = new FormData(form);
    const p = {};
    for (const [k, v] of fd.entries()) if (v) p[k] = v;
    return p;
  }

  async function loadKpis(p) {
    const k = await apiGet('/api/kpis/', p);
    setText('k-posts', fmt.int(k.posts));
    setText('k-reach', fmt.int(k.reach));
    setText('k-clicks', fmt.int(k.clicks));
    setText('k-visits', fmt.int(k.visits));
    setText('k-conv', fmt.pct(k.conversion));
    setText('k-rev', fmt.ntd(k.revenue));
    setText('k-vrate', fmt.pct(k.visit_post_rate));
  }

  async function loadTrend(p) {
    const t = await apiGet('/api/trend/', p);
    setChart('c-trend', {
      tooltip: { trigger: 'axis' },
      legend: { top: 0 },
      xAxis: { type: 'category', data: t.periods },
      yAxis: [{ type: 'value', name: '到店人數' }, { type: 'value', name: '營收 NT$', splitLine: { show: false } }],
      dataZoom: [{ type: 'inside' }, { type: 'slider', height: 16, bottom: 4 }],
      grid: { left: 48, right: 56, top: 40, bottom: 48, containLabel: true },
      series: [
        { name: '到店人數', type: 'bar', data: t.visits, barMaxWidth: 18 },
        { name: '營收', type: 'line', yAxisIndex: 1, data: t.revenue, smooth: true, symbol: 'none' },
      ],
    });
  }

  async function loadFunnel(p) {
    const f = await apiGet('/api/funnel/', p);
    // 數值差距大，以對數尺度決定寬度，標籤與提示顯示實際值
    const label = d => `${d.name} ${fmt.int(d.value)}${d.ratio == null ? '' : '（' + fmt.pct(d.ratio) + '）'}`;
    const series = (stages, name, box, colors) => ({
      // min: 0 讓寬度與 log 值成正比，最底層也夠寬放標籤
      name, type: 'funnel', sort: 'none', gap: 2, min: 0, minSize: '0%', ...box,
      data: stages.map((d, i) => ({ name: d.name, value: Math.log10(d.value + 1), raw: d,
        itemStyle: colors ? { color: colors[i % colors.length] } : undefined })),
      label: { position: 'inside', formatter: o => label(o.data.raw), color: '#fff', fontSize: 12 },
      tooltip: { formatter: o => `${name}<br>${label(o.data.raw)}` },
    });
    setChart('c-funnel', {
      tooltip: {},
      title: [
        { text: '主線：觸及 → 到店', left: '30%', top: 0, textAlign: 'center', textStyle: { fontSize: 13 } },
        { text: '旁支：預約點擊後', left: '82%', top: 0, textAlign: 'center', textStyle: { fontSize: 13 } },
        { text: `每萬次觸及帶來到店 ${fmt.num(f.overall_per_10k_reach)} 人`, left: '30%', bottom: 0,
          textAlign: 'center', textStyle: { fontSize: 12, fontWeight: 'normal', color: '#6b7078' } },
      ],
      series: [
        series(f.main, '主線', { left: '2%', width: '56%', top: 30, bottom: 28 }),
        series(f.branch, '旁支', { left: '66%', width: '32%', top: 30, bottom: '40%' },
          ['#7a9a3a', '#c99a2e', '#7b5ea7']),
      ],
    });
  }

  async function loadDim(p) {
    const d = await apiGet(`/api/breakdown/${currentDim}/`, p);
    setChart('c-dim', {
      tooltip: {
        trigger: 'axis',
        formatter: ps => {
          const i = ps[0].dataIndex;
          return `${d.categories[i]}<br>貼文 ${d.posts[i]}<br>平均到店 ${fmt.num(d.avg_visits[i])}<br>` +
            `到店貼文比例 ${fmt.pct(d.visit_rate[i])}<br>點擊轉化率 ${fmt.pct(d.conversion[i])}`;
        },
      },
      xAxis: { type: 'category', data: d.categories, axisLabel: { interval: 0, rotate: d.categories.length > 5 ? 30 : 0 } },
      yAxis: { type: 'value', name: '平均到店' },
      series: [{ type: 'bar', data: d.avg_visits, barMaxWidth: 36, label: { show: true, position: 'top', formatter: o => fmt.num(o.value) } }],
    });
  }

  async function loadHeat(p) {
    const h = await apiGet('/api/heatmap/', p);
    setChart('c-heat', {
      tooltip: { formatter: o => `${h.weekdays[o.value[1]]} ${h.hours[o.value[0]]}:00<br>平均到店 ${o.value[2] == null ? '無資料' : fmt.num(o.value[2])}` },
      grid: { left: 48, right: 24, top: 10, bottom: 60, containLabel: true },
      xAxis: { type: 'category', data: h.hours.map(x => x + ':00'), splitArea: { show: true } },
      yAxis: { type: 'category', data: h.weekdays, splitArea: { show: true } },
      visualMap: { min: 0, max: h.max, calculable: true, orient: 'horizontal', left: 'center', bottom: 0,
        inRange: { color: ['#f7efe9', '#e3a585', '#b2552f', '#6e2a12'] } },
      series: [{ type: 'heatmap', data: h.data.filter(d => d[2] != null), label: { show: true, formatter: o => o.value[2].toFixed(2), fontSize: 10 } }],
    });
  }

  async function loadHour(p) {
    const d = await apiGet('/api/breakdown/posting_hour/', p);
    setChart('c-hour', {
      tooltip: { trigger: 'axis' },
      legend: { top: 0 },
      xAxis: { type: 'category', data: d.categories.map(x => x + ':00') },
      yAxis: [{ type: 'value', name: '平均到店' }, { type: 'value', name: '轉化率', axisLabel: { formatter: v => (v * 100).toFixed(0) + '%' }, splitLine: { show: false } }],
      grid: { left: 48, right: 56, top: 40, bottom: 30, containLabel: true },
      series: [
        { name: '平均到店', type: 'bar', data: d.avg_visits, barMaxWidth: 28 },
        { name: '點擊→到店轉化率', type: 'line', yAxisIndex: 1, data: d.conversion, smooth: true },
      ],
    });
  }

  async function refresh() {
    const p = params();
    const jobs = [
      [loadKpis, null], [loadTrend, 'c-trend'], [loadFunnel, 'c-funnel'],
      [loadDim, 'c-dim'], [loadHeat, 'c-heat'], [loadHour, 'c-hour'],
    ];
    await Promise.all(jobs.map(([fn, id]) => fn(p).catch(e => id && showError(id, e.message))));
  }

  document.getElementById('dim-tabs').addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    document.querySelectorAll('#dim-tabs button').forEach(x => x.classList.toggle('on', x === b));
    currentDim = b.dataset.dim;
    loadDim(params()).catch(err => showError('c-dim', err.message));
  });
  form.addEventListener('change', debounce(refresh, 200));
  form.addEventListener('reset', () => setTimeout(refresh, 0));
  refresh();
})();
