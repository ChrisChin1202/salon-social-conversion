/* 決策模擬 */
(function () {
  const form = document.getElementById('sim-form');
  const errBox = document.getElementById('sim-error');
  form.month.value = String(new Date().getMonth() + 1);

  function collect() {
    const fd = new FormData(form);
    const body = {};
    for (const k of ['platforms', 'content_types', 'topics', 'cta_types', 'weekdays', 'hours']) body[k] = fd.getAll(k);
    body.hours = body.hours.map(Number);
    for (const k of ['salon_id']) body[k] = fd.get(k);
    for (const k of ['n_posts', 'budget', 'paid_cost', 'discount_pct', 'month']) body[k] = Number(fd.get(k));
    return body;
  }

  function syncLabels() {
    setText('v-n', form.n_posts.value + ' 則');
    setText('v-b', fmt.ntd(form.budget.value));
  }

  function render(r) {
    const s = r.summary;
    setText('s-visits', fmt.num(s.visits, 1) + ' 人');
    setText('s-rev', fmt.ntd(s.gross_revenue - s.discount_cost));
    setText('s-spend', fmt.ntd(s.spend) + `（${s.paid_posts} 則）`);
    setText('s-net', fmt.ntd(s.net));
    setText('s-roi', s.roi == null ? '未付費' : fmt.num(s.roi, 2) + ' 倍');
    const lift = document.getElementById('s-lift');
    lift.textContent = s.lift_vs_hist == null ? '—' : (s.lift_vs_hist >= 0 ? '+' : '') + fmt.pct(s.lift_vs_hist);
    lift.className = 'kpi-value ' + (s.lift_vs_hist >= 0 ? 'good' : 'bad');
    setText('s-meta', `${r.salon.salon_name}｜平均客單價 ${fmt.ntd(r.salon.avg_revenue)}｜歷史平均 ${fmt.num(r.salon.hist_avg_visits)} 人/則｜` +
      `評估 ${fmt.int(r.n_combos)} 種組合${r.sampled ? '（組合過多，已隨機抽樣）' : ''}｜模型：迴歸 ${r.models.reg}、分類 ${r.models.clf}`);

    document.getElementById('rec-table').innerHTML =
      '<thead><tr><th>#</th><th class="l">平台</th><th class="l">形式</th><th class="l">主題</th><th class="l">CTA</th>' +
      '<th class="l">時間</th><th>付費</th><th>到店機率</th><th>預估到店</th><th>付費增益</th><th>預估營收</th></tr></thead><tbody>' +
      r.recommendations.map(x => `<tr><td>${x.rank}</td><td class="l">${esc(x.platform)}</td><td class="l">${esc(x.content_type)}` +
        `${x.video_length_sec ? ' ' + x.video_length_sec + 's' : ''}</td><td class="l">${esc(x.topic)}</td><td class="l">${esc(x.cta_type)}</td>` +
        `<td class="l">${esc(x.weekday)} ${x.posting_hour}:00</td><td>${x.paid ? '<span class="tag">付費</span>' : '—'}</td>` +
        `<td>${fmt.pct(x.prob)}</td><td>${fmt.num(x.visits)}</td><td>+${fmt.num(x.gain_visits)}</td><td>${fmt.ntd(x.revenue)}</td></tr>`).join('') +
      '</tbody>';

    const c = r.budget_curve;
    const cur = c.find(x => x.paid_posts === s.paid_posts);
    setChart('c-curve', {
      tooltip: { trigger: 'axis', formatter: ps => { const x = c[ps[0].dataIndex]; return `付費 ${x.paid_posts} 則（${fmt.ntd(x.spend)}）<br>預估到店 ${fmt.num(x.visits)}<br>淨收益 ${fmt.ntd(x.net)}`; } },
      legend: { top: 0 },
      grid: { left: 48, right: 64, top: 40, bottom: 30, containLabel: true },
      xAxis: { type: 'category', name: '付費則數', data: c.map(x => x.paid_posts) },
      yAxis: [{ type: 'value', name: '到店人數' }, { type: 'value', name: '淨收益', splitLine: { show: false } }],
      series: [
        { name: '預估到店', type: 'line', data: c.map(x => x.visits), smooth: true },
        { name: '淨收益', type: 'line', yAxisIndex: 1, data: c.map(x => x.net), smooth: true,
          markPoint: cur ? { symbolSize: 40, data: [{ coord: [String(cur.paid_posts), cur.net], value: '目前', itemStyle: { color: '#b23a3a' } }] } : undefined },
      ],
    });
    setChart('c-cmp', {
      tooltip: {},
      xAxis: { type: 'category', data: ['歷史平均', '推薦組合（不付費）', '推薦組合 + 付費分配'] },
      yAxis: { type: 'value', name: '到店人數' },
      series: [{ type: 'bar', barMaxWidth: 50, data: [s.hist_visits, s.unpaid_visits, s.visits].map(v => +v.toFixed(2)),
        label: { show: true, position: 'top', formatter: o => o.value.toFixed(1) } }],
    });
    const plat = r.by_platform;
    setChart('c-plat', {
      tooltip: { trigger: 'axis', valueFormatter: v => v.toFixed(3) },
      legend: { top: 0 },
      xAxis: { type: 'category', data: plat.map(p => p.platform) },
      yAxis: { type: 'value' },
      series: [{ name: '不付費', type: 'bar', data: plat.map(p => p.v0), barMaxWidth: 26 },
               { name: '付費', type: 'bar', data: plat.map(p => p.v1), barMaxWidth: 26 }],
    });
    const tp = r.by_topic;
    setChart('c-topic', {
      tooltip: { trigger: 'axis', valueFormatter: v => v.toFixed(3) },
      legend: { top: 0 },
      xAxis: { type: 'category', data: tp.map(p => p.topic) },
      yAxis: { type: 'value' },
      series: [{ name: '不付費', type: 'bar', data: tp.map(p => p.v0), barMaxWidth: 26 },
               { name: '付費', type: 'bar', data: tp.map(p => p.v1), barMaxWidth: 26 }],
    });
  }

  let seq = 0;
  async function run() {
    syncLabels();
    const my = ++seq;
    try {
      const r = await apiPost('/api/simulate/', collect());
      if (my !== seq) return;
      errBox.hidden = true;
      render(r);
    } catch (e) {
      if (my !== seq) return;
      errBox.textContent = e.message;
      errBox.hidden = false;
    }
  }

  const deb = debounce(run, 350);
  form.addEventListener('input', () => { syncLabels(); deb(); });
  form.addEventListener('submit', e => { e.preventDefault(); run(); });
  run();
})();
