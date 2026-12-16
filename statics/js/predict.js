/* 單筆預測 */
(function () {
  const form = document.getElementById('pred-form');
  const errBox = document.getElementById('pred-error');
  form.month.value = String(new Date().getMonth() + 1);

  function collect() {
    const fd = new FormData(form);
    const b = {};
    for (const [k, v] of fd.entries()) b[k] = v;
    return b;
  }

  function render(r) {
    setChart('c-gauge', {
      series: [{
        type: 'gauge', min: 0, max: 100, progress: { show: true, width: 14 },
        axisLine: { lineStyle: { width: 14 } }, pointer: { show: false },
        axisTick: { show: false }, splitLine: { length: 8 }, axisLabel: { distance: 18, fontSize: 10 },
        detail: { valueAnimation: true, formatter: '{value}%', fontSize: 30, offsetCenter: [0, '10%'] },
        title: { offsetCenter: [0, '45%'] },
        data: [{ value: +(r.prob * 100).toFixed(1), name: '至少 1 人到店' }],
      }],
    });
    setText('p-visits', fmt.num(r.visits) + ' 人');
    setText('p-rev', fmt.ntd(r.revenue));
    setText('p-hist', fmt.num(r.hist_avg_visits));
    const c = r.models.clf, g = r.models.reg;
    document.getElementById('p-models').innerHTML =
      '<thead><tr><th class="l">用途</th><th class="l">模型</th><th class="l">Test 指標</th></tr></thead><tbody>' +
      `<tr><td class="l">到店機率</td><td class="l">${esc(c.label)}</td><td class="l">AUC ${c.test.auc.toFixed(3)} · Accuracy ${fmt.pct(c.test.accuracy)} · F1 ${c.test.f1.toFixed(3)}</td></tr>` +
      `<tr><td class="l">到店人數</td><td class="l">${esc(g.label)}</td><td class="l">MAE ${g.test.mae.toFixed(3)} · RMSE ${g.test.rmse.toFixed(3)} · R² ${g.test.r2.toFixed(3)}</td></tr></tbody>`;
  }

  async function run() {
    try {
      const r = await apiPost('/api/predict/', collect());
      errBox.hidden = true;
      render(r);
    } catch (e) {
      errBox.textContent = e.message;
      errBox.hidden = false;
    }
  }

  form.addEventListener('submit', e => { e.preventDefault(); run(); });
  form.addEventListener('change', debounce(run, 250));
  run();
})();
