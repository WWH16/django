(() => {
  const PREFIX = 'admin-skeleton:';
  const SKIP = /^(script|style|template|noscript|svg)$/;
  const CONTROL = /^(input|select|textarea|img|canvas|iframe|video)$/;
  const LABEL = /^(label|legend|summary|th|h[1-6])$/;
  const range = document.createRange();

  const round = x => Math.round(x * 1000) / 1000;

  const key = path => {
    const m = /^(\/admin\/[^/]+\/[^/]+\/)(add\/|[^/]+\/change\/)?$/.exec(path);
    return m && m[1] + (m[2] === 'add/' ? m[2] : m[2] ? '*/change/' : '');
  };

  const width = n => {
    range.selectNodeContents(n);
    return range.getBoundingClientRect().width;
  };

  const fill = cells => {
    const control = cells[0].querySelector('input:not([type=hidden]), select, textarea');
    if (control) return {c: control.className};
    const style = getComputedStyle(cells[0]);
    const box = cells[0].clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    const widths = cells.map(width).sort((a, b) => a - b);
    return box > 0 ? round(Math.min(1, widths[widths.length >> 1] / box)) : 0;
  };

  const snapTable = () => {
    const table = document.getElementById('result_list');
    const head = table.tHead.rows[0];
    const rows = [...table.tBodies].map(b => [...b.rows].find(r => !r.querySelector('[colspan]'))).filter(Boolean);
    return {
      w: (table.closest('[data-simplebar]')?.className ?? '').replace(/\bsimplebar\S*/g, ''),
      t: table.className,
      h: snap(head, true),
      x: [...head.cells].map(c => round(c.offsetWidth / table.offsetWidth)),
      b: [...table.tBodies].slice(0, 2).map(b => b.className),
      r: rows[0].className,
      c: [...rows[0].cells].map((c, j) => [c.localName, c.className, c.dataset.label || '', fill(rows.map(r => r.cells[j]).filter(Boolean))]),
      n: rows.length,
    };
  };

  const snap = (n, keep) => {
    if (n.nodeType === 3) return keep || !n.data.trim() ? n.data.replace(/\s+/g, ' ') : Math.round(width(n));
    if (n.nodeType !== 1) return '';
    if (n.id === 'changelist-form') return snapTable();
    if (n.id === 'changelist-filter') {
      return ['div', 'hidden 2xl:block! 2xl:pb-24', [['div', 'flex flex-col gap-4 w-80 2xl:sticky 2xl:top-4', [...n.querySelectorAll('h3')].map(h => snap(h.parentNode, true))]]];
    }
    if (SKIP.test(n.localName) || n.hidden || n.style.display === 'none' || n.type === 'hidden') return '';
    if (CONTROL.test(n.localName)) return keep && n.name ? {c: n.className, n: n.name} : {w: n.offsetWidth, h: n.offsetHeight};
    const k = LABEL.test(n.localName) || (keep && !n.classList.contains('toplinks') && !(n.localName === 'form' && n.method === 'post'));
    return [n.localName, n.getAttribute('class') || '', [...n.childNodes].map(c => snap(c, k))];
  };

  const record = () => {
    const k = key(location.pathname);
    const content = document.getElementById('content');
    const list = document.getElementById('result_list');
    if (!k || !content || !(list || content.querySelector('fieldset.module'))) return null;
    const foot = content.parentElement.nextElementSibling;
    const rec = {body: [...content.children].map(c => snap(c, true)), foot: foot && snap(foot, !list)};
    try {
      sessionStorage.setItem(PREFIX + k, JSON.stringify(rec));
    } catch {}
    return rec;
  };

  window.addEventListener('load', () => document.fonts.ready.then(record));
})();
