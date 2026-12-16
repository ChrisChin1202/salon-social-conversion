/* 共用：API 呼叫、圖表初始化、格式化 */
const PALETTE = ['#b2552f', '#2f6f8f', '#7a9a3a', '#c99a2e', '#7b5ea7', '#3a8f7d', '#a14f6e', '#6b7078'];
const OPTS = JSON.parse(document.getElementById('opts-data')?.textContent || '{}') || {};
const charts = {};

function getCookie(name) {
  const m = document.cookie.match(new RegExp('(^|;\\s*)' + name + '=([^;]*)'));
  return m ? decodeURIComponent(m[2]) : '';
}

async function apiGet(url, params) {
  const q = params ? '?' + new URLSearchParams(params).toString() : '';
  const r = await fetch(url + q);
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}

async function apiPost(url, body) {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
    body: JSON.stringify(body),
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}

function initChart(id) {
  const el = document.getElementById(id);
  if (!el) return null;
  if (!charts[id]) charts[id] = echarts.init(el, null, { renderer: 'canvas' });
  return charts[id];
}

function setChart(id, option) {
  const c = initChart(id);
  if (!c) return;
  c.setOption(Object.assign({
    color: PALETTE,
    textStyle: { fontFamily: 'system-ui, "Microsoft JhengHei", "PingFang TC", sans-serif' },
    grid: { left: 48, right: 24, top: 40, bottom: 40, containLabel: true },
  }, option), true);
}

function showError(id, msg) {
  const c = initChart(id);
  if (c) c.setOption({ title: { text: msg, left: 'center', top: 'middle', textStyle: { color: '#b23a3a', fontSize: 13 } } }, true);
}

let _resizeT;
window.addEventListener('resize', () => {
  clearTimeout(_resizeT);
  _resizeT = setTimeout(() => Object.values(charts).forEach(c => c.resize()), 120);
});

const fmt = {
  int: v => (v == null ? '—' : Math.round(v).toLocaleString('zh-TW')),
  num: (v, d = 2) => (v == null ? '—' : Number(v).toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d })),
  pct: (v, d = 1) => (v == null ? '—' : (v * 100).toFixed(d) + '%'),
  ntd: v => (v == null ? '—' : 'NT$' + Math.round(v).toLocaleString('zh-TW')),
};

function debounce(fn, ms = 300) {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

function setText(id, v) { const el = document.getElementById(id); if (el) el.textContent = v; }

/* ===== 輸出 HTML：把目前畫面存成單一、可離線開啟的 HTML 檔 ===== */
function _stamp(d = new Date()) {
  const p = n => String(n).padStart(2, '0');
  return {
    file: `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`,
    text: `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`,
  };
}

function _pageTopic() {
  const h1 = document.querySelector('main h1');
  const t = (h1 ? h1.textContent : document.title).trim();
  // 去掉檔名不允許的字元，空白改底線
  return t.replace(/[\\/:*?"<>|]/g, '').replace(/\s+/g, '_').slice(0, 60) || '畫面';
}

async function _inlineCss() {
  let css = '';
  for (const link of document.querySelectorAll('link[rel="stylesheet"]')) {
    try { css += await (await fetch(link.href)).text() + '\n'; } catch (e) { /* 取不到就略過 */ }
  }
  return css;
}

function _freezeForm(src, dst) {
  // 把目前表單的值寫進屬性，複製出去才看得到
  const a = src.querySelectorAll('input, select, textarea');
  const b = dst.querySelectorAll('input, select, textarea');
  a.forEach((el, i) => {
    const c = b[i];
    if (!c) return;
    if (el.tagName === 'SELECT') {
      [...c.options].forEach((o, j) => o.toggleAttribute('selected', el.options[j].selected));
    } else if (el.type === 'checkbox' || el.type === 'radio') {
      c.toggleAttribute('checked', el.checked);
    } else if (el.tagName === 'TEXTAREA') {
      c.textContent = el.value;
    } else {
      c.setAttribute('value', el.value);
    }
    c.setAttribute('disabled', '');
  });
}

async function exportHtml() {
  const btn = document.getElementById('export-html');
  btn.disabled = true;
  try {
    const main = document.querySelector('main');
    const clone = main.cloneNode(true);
    _freezeForm(main, clone);

    // 圖表：ECharts canvas 轉成 PNG 圖片
    main.querySelectorAll('.chart').forEach(el => {
      const c = charts[el.id];
      const target = clone.querySelector('#' + CSS.escape(el.id));
      if (!target) return;
      if (c) {
        const img = document.createElement('img');
        img.className = 'chart-img';
        img.alt = el.closest('.card')?.querySelector('h3')?.textContent || '圖表';
        img.src = c.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#ffffff' });
        target.replaceWith(img);
      } else {
        target.innerHTML = '';
      }
    });
    clone.querySelectorAll('script, [hidden]').forEach(n => n.remove());

    const topic = _pageTopic();
    const st = _stamp();
    const meta = `<p class="export-meta">輸出時間：${st.text}　來源：${esc(location.href)}</p>`;
    const css = await _inlineCss();
    const html = `<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(topic)} ${st.text}</title>
<style>${css}</style></head>
<body>
<header class="topbar"><div class="brand">髮廊社群轉換分析</div><nav><a class="on">${esc(topic)}</a></nav></header>
<main class="wrap">${meta}${clone.innerHTML}</main>
<footer class="foot">示範資料為合成資料，結果僅供方法展示 · Django + ECharts</footer>
</body></html>`;

    const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${topic}_${st.file}.html`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  } catch (e) {
    alert('輸出失敗：' + e.message);
  } finally {
    btn.disabled = false;
  }
}

document.getElementById('export-html')?.addEventListener('click', exportHtml);

function esc(s) {
  return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
