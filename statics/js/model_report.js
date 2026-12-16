/* 模型報表 */
(function () {
  const METRICS = {
    clf: [['accuracy', 'Accuracy'], ['precision', 'Precision'], ['recall', 'Recall'], ['f1', 'F1'], ['auc', 'ROC-AUC']],
    reg: [['mae', 'MAE'], ['rmse', 'RMSE'], ['r2', 'R²'], ['poisson_dev', 'Poisson Dev.']],
  };
  const LOWER_BETTER = new Set(['mae', 'rmse', 'poisson_dev']);
  let task = 'clf', scenario = 'pre', rows = [];

  function setTitle(id, t) {
    const el = document.getElementById(id);
    if (el) el.closest('.card').querySelector('h3').textContent = t;
  }

  function renderTable(data) {
    const ms = METRICS[task];
    const head = '<thead><tr><th class="l">模型</th>' +
      ms.map(([, l]) => `<th>CV ${l}</th>`).join('') + ms.map(([, l]) => `<th>Test ${l}</th>`).join('') + '</tr></thead>';
    const body = data.rows.map(r => `<tr class="${r.is_best ? 'best' : ''}"><td class="l">${esc(r.label)}` +
      (r.is_best ? '<span class="tag">最佳</span>' : '') + (r.algo === 'baseline' ? '<span class="tag muted">基準</span>' : '') + '</td>' +
      ms.map(([k]) => `<td>${r.cv[k][0].toFixed(3)} ± ${r.cv[k][1].toFixed(3)}</td>`).join('') +
      ms.map(([k]) => `<td>${r.test[k].toFixed(3)}</td>`).join('') + '</tr>').join('');
    document.getElementById('metric-table').innerHTML = head + '<tbody>' + body + '</tbody>';
  }

  function renderBars(data) {
    const ms = METRICS[task];
    setChart('c-bars', {
      tooltip: { trigger: 'axis', valueFormatter: v => v.toFixed(3) },
      legend: { top: 0 },
      xAxis: { type: 'category', data: ms.map(([k, l]) => l + (LOWER_BETTER.has(k) ? '（越低越好）' : '')) },
      yAxis: { type: 'value' },
      series: data.rows.map(r => ({
        name: r.label, type: 'bar', barMaxWidth: 22, data: ms.map(([k]) => +r.test[k].toFixed(4)),
        label: { show: true, position: 'top', fontSize: 10, formatter: o => o.value.toFixed(2) },
        itemStyle: r.algo === 'baseline' ? { color: '#c3c6ca' } : undefined,
      })),
    });
  }

  function renderCompare(data) {
    const ms = METRICS[task];
    const c = data.compare;
    setChart('c-compare', {
      tooltip: { trigger: 'axis', valueFormatter: v => v.toFixed(3) },
      legend: { top: 0 },
      xAxis: { type: 'category', data: ms.map(([, l]) => l) },
      yAxis: { type: 'value' },
      series: [
        { name: `發布前（${c.pre.label}）`, type: 'bar', barMaxWidth: 30, data: ms.map(([k]) => +c.pre.test[k].toFixed(4)) },
        { name: `發布後（${c.post.label}）`, type: 'bar', barMaxWidth: 30, data: ms.map(([k]) => +c.post.test[k].toFixed(4)) },
      ],
    });
  }

  async function renderCurves(runId) {
    const d = await apiGet(`/api/models/curves/${runId}/`);
    const cv = d.curves;
    if (d.task === 'clf') {
      setTitle('c-a', `ROC 曲線（AUC = ${d.test.auc.toFixed(3)}）`);
      setChart('c-a', {
        tooltip: { trigger: 'axis', formatter: ps => `FPR ${ps[0].value[0]}<br>TPR ${ps[0].value[1]}` },
        xAxis: { type: 'value', name: '偽陽性率', min: 0, max: 1 },
        yAxis: { type: 'value', name: '真陽性率', min: 0, max: 1 },
        series: [
          { type: 'line', data: cv.roc, symbol: 'none', areaStyle: { opacity: .12 }, name: d.label },
          { type: 'line', data: [[0, 0], [1, 1]], symbol: 'none', lineStyle: { type: 'dashed', color: '#aaa' }, name: '隨機' },
        ],
      });
      const m = cv.confusion, tot = m.flat().reduce((a, b) => a + b, 0);
      setTitle('c-b', '混淆矩陣（門檻 0.5）');
      setChart('c-b', {
        tooltip: { formatter: o => `實際 ${['無到店', '有到店'][o.value[1]]} / 預測 ${['無到店', '有到店'][o.value[0]]}<br>${o.value[2]} 筆` },
        grid: { left: 70, right: 24, top: 20, bottom: 50, containLabel: true },
        xAxis: { type: 'category', name: '預測', nameLocation: 'middle', nameGap: 28, data: ['無到店', '有到店'] },
        yAxis: { type: 'category', name: '實際', data: ['無到店', '有到店'], inverse: true },
        visualMap: { show: false, min: 0, max: Math.max(...m.flat()), inRange: { color: ['#f7efe9', '#b2552f'] } },
        series: [{
          type: 'heatmap', data: [[0, 0, m[0][0]], [1, 0, m[0][1]], [0, 1, m[1][0]], [1, 1, m[1][1]]],
          label: { show: true, fontSize: 14, formatter: o => `${o.value[2]}\n${(o.value[2] / tot * 100).toFixed(1)}%` },
        }],
      });
      setTitle('c-c', '校準曲線（預測機率 vs 實際比例）');
      setChart('c-c', {
        tooltip: { trigger: 'axis' },
        xAxis: { type: 'value', name: '平均預測機率', min: 0, max: 1 },
        yAxis: { type: 'value', name: '實際到店比例', min: 0, max: 1 },
        series: [
          { type: 'line', data: cv.calibration, name: d.label },
          { type: 'line', data: [[0, 0], [1, 1]], symbol: 'none', lineStyle: { type: 'dashed', color: '#aaa' }, name: '完美校準' },
        ],
      });
    } else {
      setTitle('c-a', `實際 vs 預測到店人數（R² = ${d.test.r2.toFixed(3)}）`);
      const mx = Math.max(...cv.scatter.map(p => Math.max(p[0], p[1])), 1);
      setChart('c-a', {
        tooltip: { formatter: o => `實際 ${o.value[0]} / 預測 ${o.value[1]}` },
        xAxis: { type: 'value', name: '實際', max: Math.ceil(mx) },
        yAxis: { type: 'value', name: '預測', max: Math.ceil(mx) },
        series: [
          { type: 'scatter', data: cv.scatter, symbolSize: 6, itemStyle: { opacity: .45 } },
          { type: 'line', data: [[0, 0], [Math.ceil(mx), Math.ceil(mx)]], symbol: 'none', lineStyle: { type: 'dashed', color: '#aaa' } },
        ],
      });
      setTitle('c-b', '十分位 Lift：預測最高的 10% 貼文實際表現');
      setChart('c-b', {
        tooltip: { trigger: 'axis' },
        legend: { top: 0 },
        xAxis: { type: 'category', name: '分組', data: cv.lift.map(l => `第${l.decile}組`) },
        yAxis: { type: 'value', name: '平均到店' },
        series: [
          { name: '實際平均', type: 'bar', data: cv.lift.map(l => l.actual), barMaxWidth: 24 },
          { name: '預測平均', type: 'line', data: cv.lift.map(l => l.predicted) },
        ],
      });
      const top = cv.lift[0], all = cv.lift.reduce((a, l) => a + l.actual, 0) / cv.lift.length;
      setTitle('c-c', '前 10% 貼文 vs 整體平均');
      setChart('c-c', {
        tooltip: {},
        xAxis: { type: 'category', data: ['模型挑出的前 10%', '整體平均'] },
        yAxis: { type: 'value', name: '平均到店' },
        series: [{ type: 'bar', barMaxWidth: 60, data: [top.actual, +all.toFixed(3)],
          label: { show: true, position: 'top', formatter: o => o.value.toFixed(2) } }],
        title: { text: all ? `Lift ×${(top.actual / all).toFixed(2)}` : '', right: 10, top: 0, textStyle: { fontSize: 13, color: '#b2552f' } },
      });
    }
    const imp = (d.importance || []).slice().reverse();
    if (!imp.length) {
      showError('c-imp', '基準模型無特徵重要度');
    } else {
      setChart('c-imp', {
        tooltip: { trigger: 'axis', valueFormatter: v => v.toFixed(4) },
        grid: { left: 90, right: 30, top: 10, bottom: 30, containLabel: true },
        xAxis: { type: 'value' },
        yAxis: { type: 'category', data: imp.map(i => i.label) },
        series: [{ type: 'bar', data: imp.map(i => i.importance), barMaxWidth: 16 }],
      });
    }
  }

  async function load() {
    try {
      const data = await apiGet('/api/models/metrics/', { task, scenario });
      rows = data.rows;
      const m = data.meta;
      setText('meta-line', `訓練期 ${m.train_range}（${m.n_train} 筆，到店比例 ${fmt.pct(m.train_pos_rate)}）· ` +
        `測試期 ${m.test_range}（${m.n_test} 筆，到店比例 ${fmt.pct(m.test_pos_rate)}）· 訓練於 ${m.generated_at}`);
      renderTable(data);
      renderBars(data);
      renderCompare(data);
      const sel = document.getElementById('run-select');
      sel.innerHTML = rows.map(r => `<option value="${r.id}" ${r.is_best ? 'selected' : ''}>${esc(r.label)}${r.is_best ? '（最佳）' : ''}</option>`).join('');
      await renderCurves(sel.value);
    } catch (e) {
      document.getElementById('metric-table').innerHTML = `<tr><td class="err">${esc(e.message)}</td></tr>`;
    }
  }

  function bindTabs(id, cb) {
    document.getElementById(id).addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b) return;
      document.querySelectorAll(`#${id} button`).forEach(x => x.classList.toggle('on', x === b));
      cb(b.dataset.v);
    });
  }
  bindTabs('task-tabs', v => { task = v; load(); });
  bindTabs('sc-tabs', v => { scenario = v; load(); });
  document.getElementById('run-select').addEventListener('change', e => renderCurves(e.target.value));
  load();
})();
