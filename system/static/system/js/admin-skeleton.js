(() => {
  const PREFIX = 'admin-skeleton:';
  const SKIP = /^(script|style|template|noscript|svg)$/;
  const CONTROL = /^(input|select|textarea|img|canvas|iframe|video)$/;
  const LABEL = /^(label|legend|summary|th|h[1-6])$/;
  const TAGS = {a: 'span', button: 'span', form: 'div'};
  const range = document.createRange();
  let current = null;
  let shown = null;
  let timer = 0;

  const round = x => Math.round(x * 1000) / 1000;

  const key = path => {
    const m = /^(\/admin\/[^/]+\/[^/]+\/)(add\/|[^/]+\/change\/)?$/.exec(path);
    return m && m[1] + (m[2] === 'add/' ? m[2] : m[2] ? '*/change/' : '');
  };

  const rect = n => {
    range.selectNodeContents(n);
    return range.getBoundingClientRect();
  };

  const width = n => rect(n).width;

  const median = xs => xs.sort((a, b) => a - b)[xs.length >> 1];

  const fill = cells => {
    const control = cells[0].querySelector('input:not([type=hidden]), select, textarea');
    if (control) return {c: control.className};
    const style = getComputedStyle(cells[0]);
    const box = cells[0].clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    const rects = cells.map(rect);
    const w = box > 0 ? round(Math.min(1, median(rects.map(r => r.width)) / box)) : 0;
    const lines = Math.round(median(rects.map(r => r.height)) / parseFloat(style.lineHeight));
    return lines > 1 ? {r: w, l: lines} : w;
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

  const read = k => {
    try {
      return JSON.parse(sessionStorage.getItem(PREFIX + k));
    } catch {
      return null;
    }
  };

  const node = (tag, cls, kids) => {
    const e = document.createElement(/^(script|style)$/i.test(tag) ? 'div' : TAGS[tag] || tag);
    if (cls) e.className = cls;
    e.append(...kids);
    return e;
  };

  const bar = (w, cls = 'skeleton-inline') => {
    const e = node('span', cls, []);
    e.style.width = w;
    e.setAttribute('aria-hidden', 'true');
    return e;
  };

  const block = s => {
    const e = bar(s.w + 'px', 'skeleton');
    e.style.height = s.h + 'px';
    e.style.maxWidth = '100%';
    return e;
  };

  const stack = f => {
    const e = node('span', '', Array.from({length: f.l}, (_, i) => i ? [node('br', '', []), bar('100%')] : [bar('100%')]).flat());
    e.style.display = 'inline-block';
    e.style.verticalAlign = 'top';
    e.style.width = f.r * 100 + '%';
    return e;
  };

  const makeTable = (s, q) => {
    const head = make(s.h, q);
    s.x.forEach((w, j) => {
      if (w && head.cells[j]) head.cells[j].style.width = w * 100 + '%';
    });
    const rows = Array.from({length: s.n}, (_, i) => node('tbody', s.b[i % s.b.length], [
      node('tr', s.r, s.c.map(([tag, cls, label, f]) => {
        const cell = node(tag, cls, [typeof f === 'number' ? bar(f * 100 + '%') : f.l ? stack(f) : make(f, q)]);
        cell.dataset.label = label;
        return cell;
      })),
    ]));
    return node('div', s.w, [node('table', s.t, [node('thead', '', [head]), ...rows])]);
  };

  const make = (s, q) =>
    typeof s === 'string' ? s
      : typeof s === 'number' ? bar(s + 'px')
      : Array.isArray(s) ? node(s[0], s[1], s[2].map(c => make(c, q)))
      : s.t !== undefined ? makeTable(s, q)
      : s.c !== undefined ? node('span', s.c, [q.get(s.n) || '\u00a0'])
      : block(s);

  const hide = () => {
    clearTimeout(timer);
    if (!shown) return;
    const {content, busy, hidden, nodes, foot, focus} = shown;
    shown = null;
    nodes.forEach(n => n.remove());
    hidden.forEach(n => n.classList.remove('loaded-only'));
    if (foot) foot.hidden = false;
    if (busy === null) content.removeAttribute('aria-busy');
    else content.setAttribute('aria-busy', busy);
    if (document.activeElement === document.body && focus?.isConnected) focus.focus({preventScroll: true});
  };

  const show = (rec, url) => {
    const content = document.getElementById('content');
    if (!content) return;
    const nodes = [node('div', '', rec.body.map(s => make(s, url.searchParams)))];
    if (rec.foot) nodes.push(make(rec.foot, url.searchParams));
    for (const n of nodes) {
      n.inert = true;
      n.setAttribute('aria-hidden', 'true');
      n.setAttribute('aria-busy', 'true');
    }
    const foot = content.parentElement.nextElementSibling;
    shown = {
      content,
      busy: content.getAttribute('aria-busy'),
      hidden: [...content.children].filter(c => !c.classList.contains('loaded-only')),
      nodes,
      foot: foot && !foot.hidden ? foot : null,
      focus: document.activeElement,
    };
    content.setAttribute('aria-busy', 'true');
    shown.hidden.forEach(c => c.classList.add('loaded-only'));
    if (shown.foot) shown.foot.hidden = true;
    content.append(nodes[0]);
    if (nodes[1]) content.parentElement.after(nodes[1]);
  };

  const start = (url, event) => {
    hide();
    const k = key(url.pathname);
    const rec = k && ((k === key(location.pathname) && current) || read(k));
    if (rec) timer = setTimeout(() => event.defaultPrevented || show(rec, url), 150);
  };

  document.addEventListener('click', event => {
    const link = event.target.closest?.('a[href]');
    if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || link.hasAttribute('target') || link.hasAttribute('download')) return;
    const url = new URL(link.href, location.href);
    if (url.origin === location.origin && url.pathname + url.search !== location.pathname + location.search) start(url, event);
  }, true);

  document.addEventListener('submit', event => {
    const form = event.target;
    if (form.method !== 'get' || form.hasAttribute('target') || !form.closest('#content')) return;
    const url = new URL(form.action, location.href);
    url.search = new URLSearchParams(new FormData(form, event.submitter));
    start(url, event);
  }, true);

  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') hide();
  }, true);

  window.addEventListener('pageshow', event => {
    if (event.persisted) hide();
  });

  window.addEventListener('load', () => document.fonts.ready.then(() => {
    if (!shown) current = record();
  }));
})();
