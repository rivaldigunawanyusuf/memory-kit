'use strict';
const $ = s => document.querySelector(s), main = $('#main'), side = $('#side');
const look = JSON.parse(localStorage.getItem('look') || '{}');
let all, docs = new Map(), hues = {}, stamp = '', w = WORDS.en, lang = 'en', drawn = 0, firstLoad = true, watcher;

/* Small helpers */
function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === 'click') e.addEventListener('click', v);
    else if (k === 'group') { if (v !== undefined) e.style.setProperty('--group', `var(--g${v})`); }
    else if (v !== undefined && v !== false && v !== null) e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...kids.flat(Infinity).filter(k => k !== undefined && k !== null && k !== false && k !== ''));
  return e;
}
async function get(url, send) {
  let r;
  try { r = await fetch(url, { headers: { 'X-Key': KEY }, ...(send && { method: 'POST', body: JSON.stringify(send) }) }); }
  catch { throw new Error(w.stopped); }
  const d = await r.json();
  if (!r.ok) throw new Error(d.error === 'gone' ? w.gone : d.error === 'key' ? w.reload : w.failed + d.error);
  return d;
}
const num = n => n.toLocaleString(lang);
const date = t => t ? new Date(typeof t === 'number' ? t * 1000 : t + 'T00:00').toLocaleDateString(lang, { day: 'numeric', month: 'long', year: 'numeric' }) : '';
const capital = s => s && s[0].toUpperCase() + s.slice(1);
const button = (text, click, kind = '') => el('button', { class: 'button ' + kind, type: 'button', click }, text);
// Keeps a date such as 2026-12-25 on one line.
const dates = text => text.split(/(\d{4}-\d\d-\d\d)/).map((s, i) => i % 2 ? el('span', { class: 'keep' }, s) : s);
let hush;
function say(text) { $('#note').replaceChildren(...dates(text)); clearTimeout(hush); hush = setTimeout(() => $('#note').textContent = '', 7000); }
async function copy(text, done) { try { await navigator.clipboard.writeText(text); say(done); } catch (e) { say(w.failed + e.message); } }
async function busy(e, work) {
  e.target.disabled = true;
  try { await work(); } catch (g) { say(g.message); }
  e.target.disabled = false;
}
function ask(title, text, action) {
  const d = $('#ask');
  const no = button(w.cancel, () => d.close('')), yes = button(action, () => d.close('yes'), 'main');
  d.replaceChildren(el('h2', { id: 'ask-title' }, title), el('p', {}, text), el('div', { class: 'actions' }, no, yes));
  d.returnValue = '';
  d.showModal(); no.focus();
  return new Promise(ok => { d.onclose = () => ok(d.returnValue === 'yes'); });
}
const editorLink = file => all.editor === 'vscode' && el('a', { class: 'button', href: 'vscode://file' + encodeURI(file) }, w.editor);

/* Data */
async function load() {
  all = await get('/api/all');
  lang = look.lang || (all.lang || navigator.language || 'en').slice(0, 2);
  if (!WORDS[lang]) lang = 'en';
  w = WORDS[lang];
  document.documentElement.lang = lang;
  const groups = [...new Set(all.projects.map(p => p.group))].sort((a, b) => a.localeCompare(b));
  hues = Object.fromEntries(groups.map((g, i) => [g, i % 6]));
  docs = new Map();
  for (const p of all.projects) for (const d of p.docs) docs.set(d.id, { ...d, project: p });
  for (const place of ['notes', 'archive']) for (const d of all[place]) docs.set(d.id, { ...d, place });
  stamp = (await get('/api/stamp')).stamp;
  $('.skip').textContent = w.skip; $('#menu').textContent = w.menu; $('.bar [data-find]').textContent = w.find;
}
const byGroup = () => Object.keys(hues).map(g => [g, all.projects.filter(p => p.group === g)]);
const nameOf = d => d.kind === 'index' ? 'Memory' : /^(README|AGENTS|CLAUDE|CHANGELOG)\.md$/i.test(d.path) ? d.path.slice(0, -3) : d.title;
const later = p => { const seen = new Set(); return p.reading.flatMap(r => r.files).filter(f => !seen.has(f.id) && seen.add(f.id)); };

/* Sidebar */
function tree(p, here) {
  const list = docs => el('ul', {}, docs.map(d => el('li', {}, link(d, here))));
  const link = (d, here) => el('a', { href: '#/doc/' + d.id, 'aria-current': d.id === here && 'page', title: d.path }, d.kind === 'index' ? w.index : nameOf(d));
  const folders = Map.groupBy(p.docs, d => d.kind === 'topic' || d.kind === 'index' ? 'Memory' : d.kind === 'old' ? w.oldFolder : d.folder);
  return el('ul', { class: 'tree' }, [...folders].sort(([a], [b]) => (b === 'Memory') - (a === 'Memory') || (a === w.oldFolder) - (b === w.oldFolder)).map(([f, ds]) => f === '' ? [...list(ds).children]
      : el('li', {}, el('details', { open: ds.some(d => d.id === here) || (f === 'Memory' || f === 'docs') && ds.length < 12 }, el('summary', {}, f), list(ds)))));
}
function drawSide(page, project, doc) {
  const kept = side.querySelector('.scroll')?.scrollTop || 0;
  const item = (href, name, on, hue, extra) => el('li', {}, el('a', { href, 'aria-current': on && 'page', group: hue }, hue !== undefined && el('i', { class: 'dot' }), name, extra));
  side.setAttribute('aria-label', w.home);
  side.replaceChildren(
    el('a', { class: 'brand', href: '#/' }, el('img', { src: '/logo.svg', alt: '' }), 'Memory Kit'),
    el('button', { class: 'search', type: 'button', click: openFind }, w.find, el('kbd', {}, /Mac/.test(navigator.platform) ? '⌘K' : 'Ctrl K')),
    el('div', { class: 'scroll' },
      el('ul', {}, item('#/', w.home, page === 'home')),
      byGroup().map(([g, ps]) => [el('h2', {}, g || w.other), el('ul', {}, ps.map(p => {
        const li = item('#/project/' + p.id, p.name, page === 'project' && p === project, hues[g], p.has && p.fix.length > 0 && el('span', { class: 'alert', title: w.needsFix }, '!'));
        if (p === project) li.append(tree(p, doc));
        return li;
      }))]),
      el('h2', {}, w.rest), el('ul', {}, all.notes.length > 0 && item('#/notes', w.notes, page === 'notes'), item('#/archive', w.archive, page === 'archive'))),
    el('div', { class: 'foot' }, el('button', { class: 'quiet', type: 'button', popovertarget: 'look' }, w.look)));
  side.querySelector('.scroll').scrollTop = kept;
  side.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' });
  drawLook();
}
function drawLook() {
  const choice = (key, title, options, now) => el('fieldset', {}, el('legend', {}, title), el('div', { class: 'pick' }, options.map(([value, text]) => {
    const input = el('input', { type: 'radio', name: key, value, checked: value === now });
    input.addEventListener('change', async () => {
      look[key] = value;
      localStorage.setItem('look', JSON.stringify(look));
      if (key === 'lang') { await load(); route(); } else document.documentElement.dataset[key] = value;
      if (key === 'theme' && main.querySelector('.diagram')) route(true);
    });
    return el('label', {}, input, text);
  })));
  if ($('#look').matches(':popover-open') && $('#look').dataset.lang === lang) return;
  $('#look').dataset.lang = lang;
  $('#look').replaceChildren(
    choice('theme', w.theme, [['system', w.system], ['light', w.light], ['dark', w.dark]], look.theme || 'system'),
    choice('size', w.size, [['normal', w.normal], ['large', w.large], ['larger', w.larger]], look.size || 'normal'),
    choice('lang', w.lang, [['en', 'English'], ['id', 'Indonesia']], lang));
}

/* Markdown */
function markdown(text, from, inline) {
  const known = text.replace(/\[\[([\w-]+)\]\]/g, (whole, n) => { const c = all.notes.find(x => x.path === n + '.md'); return c ? `[${c.title}](${c.path})` : n; });
  const part = DOMPurify.sanitize(inline ? marked.parseInline(known) : marked.parse(known),
    { RETURN_DOM_FRAGMENT: true, FORBID_TAGS: ['style', 'form', 'input', 'button', 'iframe'], FORBID_ATTR: ['style', 'id'] });
  for (const a of part.querySelectorAll('a[href]')) {
    const h = a.getAttribute('href');
    if (/^(https?:|mailto:)/.test(h)) { a.target = '_blank'; a.rel = 'noopener noreferrer'; continue; }
    if (h[0] === '#') { a.href = `#/doc/${from.id}/${h.slice(1)}`; continue; }
    const [path, spot] = h.split('#'), to = findDoc(from, path);
    if (to) a.href = `#/doc/${to.id}` + (spot ? '/' + spot : '');
    else a.replaceWith(el('span', { class: 'dead', title: w.notDoc(path) }, ...a.childNodes));
  }
  const walk = document.createTreeWalker(part, NodeFilter.SHOW_TEXT), dated = [];
  while (walk.nextNode()) if (/\d{4}-\d\d-\d\d/.test(walk.currentNode.data) && !walk.currentNode.parentElement?.closest('code')) dated.push(walk.currentNode);
  for (const t of dated) t.replaceWith(...dates(t.data));
  for (const g of part.querySelectorAll('img')) {
    const s = g.getAttribute('src') || '';
    if (/^(https?:)?\/\//.test(s)) g.replaceWith(el('span', { class: 'dead', title: s }, g.alt || w.webImage));
    else if (!s.startsWith('data:')) { g.src = `/image?id=${from.id}&src=${encodeURIComponent(decodeURIComponent(s))}`; g.loading = 'lazy'; }
  }
  return part;
}
function findDoc(from, target) {
  const parts = from.path.split('/').slice(0, -1);
  for (const b of decodeURIComponent(target).split('/')) b === '..' ? parts.pop() : b !== '.' && b && parts.push(b);
  const path = parts.join('/'), pool = from.project ? from.project.docs : all[from.place];
  return pool.find(d => d.path === path || d.path === path + '/README.md');
}
let mermaidReady;
function needMermaid() {
  return mermaidReady ??= new Promise((ok, no) => { const s = el('script', { src: '/lib/mermaid.min.js' }); s.onload = ok; s.onerror = no; document.head.append(s); });
}
async function drawDiagram(pre) {
  const text = pre.textContent, box = el('figure');
  pre.replaceWith(box);
  await needMermaid();
  const css = getComputedStyle(document.documentElement), probe = el('i');
  document.body.append(probe);
  const c = n => { probe.style.color = `var(--${n})`; return getComputedStyle(probe).color; };
  mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'base', fontFamily: css.fontFamily, themeVariables: {
    background: c('paper'), primaryColor: c('tint'), primaryTextColor: c('ink'), primaryBorderColor: c('soft'), lineColor: c('soft'),
    secondaryColor: c('desk'), tertiaryColor: c('desk'), textColor: c('ink'), noteBkgColor: c('mark'), noteTextColor: c('ink') } });
  probe.remove();
  try {
    const { svg } = await mermaid.render('diagram' + ++drawn, text);
    const open = el('button', { class: 'diagram', type: 'button', 'aria-label': w.enlarge, title: w.enlarge, click: () => {
      const d = $('#zoom'), big = el('div');
      big.innerHTML = svg;
      d.replaceChildren(big, button(w.close, () => d.close()));
      d.showModal();
    } });
    open.innerHTML = svg;
    box.append(open);
  } catch (g) { box.append(el('p', { class: 'bad' }, w.badDiagram, ' ', String(g.message).split('\n')[0]), el('div', { class: 'code' }, el('pre', {}, text))); }
}

/* Home */
function strip(p, asLinks) {
  const index = p.docs.find(d => d.kind === 'index'), files = later(p);
  const seg = (id, tokens, title) => {
    const s = el(asLinks ? 'a' : 'span', asLinks ? { href: '#/doc/' + id, title: `${title}, ${w.tokens(num(tokens))}`, 'aria-label': title, 'data-id': id } : {});
    s.style.flexGrow = Math.max(tokens, 1);
    return s;
  };
  return el('div', { class: 'strip', 'aria-hidden': !asLinks && 'true' }, seg(index.id, p.tokens, 'Memory'), files.map(f => seg(f.id, f.tokens, f.label)));
}
function points(list, p, max) {
  const from = docs.get(p.docs.find(d => d.kind === 'index')?.id);
  const items = list.slice(0, max).map(t => el('li', {}, max ? el('span', { class: 'clip' }, markdown(t, from, true)) : markdown(t, from, true)));
  if (max && list.length > max) items.push(el('li', { class: 'soft' }, w.more(list.length - max)));
  return items;
}
function newMemory(p) {
  return button(w.make, e => busy(e, async () => { const r = await get('/api/new', { id: p.id, lang }); await load(); location.hash = '#/doc/' + r.id; say(w.made); }));
}
function home() {
  drawSide('home');
  document.title = 'Memory Kit';
  if (!all.projects.length) return main.replaceChildren(el('div', { class: 'page' }, el('div', { class: 'top' }, el('div', {}, el('h1', {}, w.emptyTitle), el('p', {}, w.empty(all.where))))));
  const bad = all.projects.filter(p => p.has && p.fix.length).length, without = all.projects.filter(p => !p.has).length;
  const recent = [...docs.values()].filter(d => d.project && d.kind !== 'old').sort((a, b) => b.changed - a.changed).slice(0, 8);
  main.replaceChildren(el('div', { class: 'page' + (firstLoad ? ' first' : '') },
    el('div', { class: 'top' },
      el('div', {}, el('h1', {}, w.projects(all.projects.length)),
        el('p', { class: 'soft' }, [bad ? w.someBad(bad) : !without && w.allGood, without > 0 && w.noMemory(without), all.archived ? w.archivedOn(date(all.archived)) : w.neverArchived].filter(Boolean).join(' '))),
      button(w.archiveAll, async e => {
        if (await ask(w.archiveAllAsk, w.archiveAllText, w.archiveAll)) busy(e, async () => { const r = await get('/api/archive-all', {}); await load(); home(); say(w.copied(num(r.count), r.to)); });
      })),
    byGroup().map(([g, ps]) => el('section', { class: 'group', group: hues[g] },
      el('h2', {}, el('i', { class: 'dot' }), g || w.other),
      el('ul', { class: 'sheet' }, ps.map(p => {
        const total = p.tokens + later(p).reduce((s, f) => s + f.tokens, 0);
        const [strong, rest] = total > p.tokens ? w.share(num(p.tokens), num(total)) : w.onlyIndex(num(p.tokens));
        return el('li', { class: 'row' },
          el('div', {}, el('h3', {}, el('a', { href: '#/project/' + p.id }, p.name)), p.has && el('p', { class: 'soft clip', title: p.summary }, p.summary)),
          p.has ? el('ul', { class: 'now' }, p.now.length ? points(p.now, p, 2) : el('li', { class: 'soft' }, w.nothingOpen)) : el('p', { class: 'soft' }, w.none),
          el('div', { class: 'cost' }, p.has ? [strip(p), el('b', {}, strong), rest] : newMemory(p)));
      })))),
    recent.length > 0 && el('section', { class: 'group' }, el('h2', {}, w.recent), el('ul', { class: 'recent' }, recent.map(d =>
      el('li', {}, el('a', { href: '#/doc/' + d.id }, nameOf(d)), el('small', {}, `${d.project.name}, ${date(d.changed)}`)))))));
  firstLoad = false;
}

/* Project */
function project(id) {
  const p = all.projects.find(x => x.id === id);
  if (!p) throw new Error(w.gone);
  drawSide('project', p);
  document.title = p.name;
  const index = p.docs.find(d => d.kind === 'index'), files = later(p), lines = l => l.map(([code, detail]) => { const t = w.codes[code]; return typeof t === 'function' ? t(detail) : t; });
  const light = (id, on) => main.querySelectorAll('.strip a').forEach(a => a.classList.toggle('on', on && a.dataset.id === id));
  const folders = Map.groupBy(p.docs.filter(d => d.kind === 'doc'), d => d.folder);
  const rowFor = (r, f, i) => {
    const tr = el('tr', {}, i === 0 ? el('th', { scope: 'row', rowspan: r.files.length }, markdown(r.when, docs.get(index.id), true)) : false,
      el('td', {}, docs.has(f.id) ? el('a', { href: '#/doc/' + f.id }, f.label) : f.label), el('td', {}, w.tokens(num(f.tokens))));
    tr.onmouseenter = () => light(f.id, true); tr.onmouseleave = () => light(f.id, false);
    return tr;
  };
  main.replaceChildren(el('div', { class: 'page', group: hues[p.group] },
    el('div', { class: 'top' },
      el('div', {}, el('h1', {}, p.name), p.summary && el('p', { class: 'lead' }, p.summary),
        el('p', { class: 'soft' }, [capital(p.status), p.updated && w.updated(date(p.updated))].filter(Boolean).join('. '))),
      el('div', { class: 'actions' }, index ? el('a', { class: 'button main', href: '#/doc/' + index.id }, w.openMemory) : newMemory(p),
        p.map && el('a', { class: 'button', href: '/map/' + p.id, target: '_blank', rel: 'noopener' }, w.map))),
    p.has && [[w.needsFix, p.fix, 'fix'], [w.needsLook, p.review, '']].map(([title, list, kind]) => list.length > 0 && el('section', { class: 'panel ' + kind }, el('h2', {}, title),
      el('ul', { class: 'points' }, lines(list).map(t => el('li', {}, capital(t)))),
      el('p', {}, button(w.askAgent, () => copy(w.request(p.where, lines(list).map(t => '- ' + t).join('\n')), w.askedAgent))))),
    p.has && el('section', { class: 'panel' }, el('h2', {}, w.reads), strip(p, true),
      el('p', { class: 'keys soft' }, el('span', {}, w.always(num(p.tokens), num(all.limit))), el('span', {}, files.length ? w.ifNeeded(files.length, num(files.reduce((s, f) => s + f.tokens, 0))) : w.neverMore)),
      files.length > 0 && el('table', { class: 'reading' }, el('tbody', {}, p.reading.flatMap(r => r.files.map((f, i) => rowFor(r, f, i)))))),
    p.has && el('div', { class: 'pair' },
      el('section', { class: 'panel' }, el('h2', {}, w.now), p.now.length ? el('ul', { class: 'points' }, points(p.now, p)) : el('p', { class: 'soft' }, w.nothingOpen)),
      el('section', { class: 'panel' }, el('h2', {}, w.rules), p.rules.length ? el('ul', { class: 'points' }, points(p.rules, p)) : el('p', { class: 'soft' }, w.noRules))),
    folders.size > 0 && el('section', { class: 'panel' }, el('h2', {}, w.docs(num([...folders.values()].flat().length))),
      el('div', { class: 'files' }, [...folders].map(([f, ds]) => el('section', {}, el('h3', {}, f || w.topFolder), el('ul', {}, ds.map(d => el('li', {}, el('a', { href: '#/doc/' + d.id, title: d.path }, nameOf(d)))))))))));
}

/* Document */
const slug = t => t.trim().toLowerCase().replace(/[^\p{L}\p{N}\s-]/gu, '').replace(/\s/g, '-');
async function openDoc(id, spot, keep) {
  const d = docs.get(id);
  if (!d) throw new Error(w.gone);
  const got = await get('/api/doc?id=' + id), p = d.project;
  const text = el('div', { class: 'text' });
  text.append(markdown(got.body, d));
  if (!text.querySelector('h1')) text.prepend(el('h1', {}, d.title));
  const used = {};
  for (const h of text.querySelectorAll('h1,h2,h3,h4')) { const s = slug(h.textContent); h.id = used[s] ? `${s}-${used[s]}` : s; used[s] = (used[s] || 0) + 1; }
  for (const t of text.querySelectorAll('table')) { const box = el('div', { class: 'wide' }); t.replaceWith(box); box.append(t); }
  const diagrams = [...text.querySelectorAll('code.language-mermaid')].map(c => c.parentElement);
  for (const pre of text.querySelectorAll('pre')) if (!diagrams.includes(pre)) {
    const box = el('div', { class: 'code' }), code = pre.textContent;
    pre.replaceWith(box);
    box.append(pre, el('button', { class: 'quiet', type: 'button', click: () => copy(code, w.copyDone) }, w.copy));
  }
  const heads = [...text.querySelectorAll('h2,h3')], order = p ? p.docs.filter(x => x.kind !== 'old') : all[d.place], at = order.findIndex(x => x.id === id);
  const moves = d.kind === 'topic' || d.kind === 'note';
  const archive = (moves || d.kind === 'index') && button(moves ? w.moveOut : w.saveCopy, async e => {
    if (moves && !await ask(w.moveAsk, w.moveText(d.title), w.moveOut)) return;
    busy(e, async () => {
      const r = await get('/api/archive', { id });
      await load();
      if (moves) location.hash = p ? '#/project/' + p.id : '#/notes'; else drawSide('doc', p && all.projects.find(x => x.id === p.id), id);
      say(moves ? w.moved(r.to) + (d.kind === 'topic' ? '. ' + w.rowLeft : '') : w.saved(r.to));
    });
  });
  const step = (x, label) => x && el('a', { href: '#/doc/' + x.id }, el('small', {}, label), nameOf(x));
  drawSide(p ? 'doc' : d.place, p, id);
  const contents = heads.length > 2 && el('aside', { class: 'contents', 'aria-label': w.onPage }, el('h2', {}, w.onPage),
    el('ul', {}, heads.map(h => el('li', { class: h.tagName === 'H3' && 'deep' }, el('a', { href: `#/doc/${id}/${h.id}` }, h.textContent)))));
  const y = scrollY;
  main.replaceChildren(el('div', { class: 'reader', group: p && hues[p.group] },
    el('div', {},
      el('nav', { 'aria-label': got.where }, el('ul', { class: 'crumbs' }, [p && p.group && p.group !== p.name && p.group, p ? el('a', { href: '#/project/' + p.id }, p.name) : el('a', { href: '#/' + d.place }, w[d.place]),
        ...d.path.split('/').slice(0, -1)].filter(Boolean).map(x => el('li', {}, x)))),
      el('div', { class: 'info' }, el('span', { class: 'soft' }, w.changed(date(got.changed)) + (d.kind !== 'doc' && d.kind !== 'old' ? `, ${w.tokens(num(d.tokens))}` : '')),
        el('div', { class: 'actions' }, archive, button(w.copyPath, () => copy(got.file, w.pathCopied)), editorLink(got.file))),
      el('article', { class: 'paper' }, text),
      el('nav', { class: 'turn', 'aria-label': `${w.before}, ${w.after}` }, step(order[at - 1], w.before), step(order[at + 1], w.after))),
    contents));
  document.title = nameOf(d) + (p ? `, ${p.name}` : '');
  const seen = [id, ...JSON.parse(localStorage.getItem('seen') || '[]').filter(x => x !== id)].slice(0, 8);
  localStorage.setItem('seen', JSON.stringify(seen));
  for (const pre of diagrams) await drawDiagram(pre);
  if (keep) scrollTo(0, y);
  else jump(spot);
  follow(heads, contents);
}
function jump(spot) {
  const to = spot && document.getElementById(decodeURIComponent(spot));
  to ? to.scrollIntoView() : scrollTo(0, 0);
}
function follow(heads, contents) {
  watcher?.disconnect();
  if (!contents) return;
  const links = [...contents.querySelectorAll('a')];
  const mark = () => {
    let i = heads.findLastIndex(h => h.getBoundingClientRect().top < 120);
    if (innerHeight + scrollY >= document.documentElement.scrollHeight - 4) i = heads.length - 1;
    links.forEach((a, n) => a.classList.toggle('on', n === Math.max(i, 0)));
  };
  watcher = { disconnect: () => removeEventListener('scroll', mark) };
  addEventListener('scroll', mark, { passive: true });
  mark();
}

/* Notes and archive */
function shelf(place, text, none) {
  drawSide(place);
  document.title = w[place];
  main.replaceChildren(el('div', { class: 'page' }, el('div', { class: 'top' }, el('div', {}, el('h1', {}, w[place]), el('p', { class: 'soft' }, text))),
    all[place].length ? el('ul', { class: 'sheet' }, all[place].map(d => el('li', { class: 'row', style: 'display:block' }, el('h3', {}, el('a', { href: '#/doc/' + d.id }, d.title)),
      el('p', { class: 'soft' }, d.about || `${d.folder}, ${date(d.changed)}`)))) : el('p', {}, none)));
}

/* Search */
function openFind() {
  const d = $('#find');
  if (d.open) return;
  closeMenu();
  const input = el('input', { type: 'text', role: 'combobox', 'aria-expanded': 'true', 'aria-controls': 'hits', 'aria-label': w.findHint, placeholder: w.findHint, autocomplete: 'off', spellcheck: 'false' });
  const list = el('ul', { id: 'hits', role: 'listbox', 'aria-label': w.find }), none = el('p', { class: 'none', role: 'status', hidden: true });
  let at = 0, wait, round = 0;
  const pick = n => {
    const items = [...list.children];
    if (!items.length) return;
    at = (n + items.length) % items.length;
    items.forEach((li, i) => li.setAttribute('aria-selected', i === at));
    items[at].scrollIntoView({ block: 'nearest' });
    input.setAttribute('aria-activedescendant', items[at].id);
  };
  const go = href => { d.close(); location.hash = href; };
  const marked = (text, words) => {
    const parts = text.split(new RegExp(`(${words.map(x => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'gi'));
    return parts.map((t, i) => i % 2 ? el('mark', {}, t) : t);
  };
  const show = (hits, q) => {
    const words = q.split(/\s+/).filter(Boolean);
    list.replaceChildren(...hits.map((h, i) => {
      const li = el('li', { role: 'option', id: 'hit' + i, group: h.hue, click: () => go(h.href) }, el('i', { class: 'dot' }), el('span', {}, words.length ? marked(h.name, words) : h.name), el('small', {}, h.where),
        h.part && el('p', {}, words.length ? marked(h.part, words) : h.part));
      li.onmousemove = () => at !== i && pick(i);
      return li;
    }));
    none.hidden = hits.length > 0 || !q;
    none.textContent = q ? w.noHit(q) : '';
    pick(0);
  };
  const forDoc = (x, part) => ({ name: nameOf(x), href: '#/doc/' + x.id, where: x.project ? x.project.name : w[x.place], hue: x.project && hues[x.project.group], part });
  const run = async () => {
    const q = input.value.trim(), mine = ++round, low = q.toLowerCase().split(/\s+/);
    const found = all.projects.filter(p => low.every(x => p.name.toLowerCase().includes(x))).map(p => ({ name: p.name, href: '#/project/' + p.id, where: w.project, hue: hues[p.group] }));
    if (!q) return show([...JSON.parse(localStorage.getItem('seen') || '[]').filter(i => docs.has(i)).map(i => forDoc(docs.get(i))), ...found], '');
    try {
      const hits = await get('/api/search?q=' + encodeURIComponent(q));
      if (mine === round) show([...found, ...hits.filter(h => docs.has(h.id)).map(h => forDoc(docs.get(h.id), h.part))], q);
    } catch (g) { none.hidden = false; none.textContent = g.message; }
  };
  input.addEventListener('input', () => { clearTimeout(wait); wait = setTimeout(run, 120); });
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); pick(at + (e.key === 'ArrowDown' ? 1 : -1)); }
    else if (e.key === 'Enter') { e.preventDefault(); list.children[at]?.click(); }
  });
  d.replaceChildren(input, list, none);
  d.showModal(); input.focus(); run();
}

/* Moving around */
function closeMenu() { side.classList.remove('open'); $('#menu').setAttribute('aria-expanded', 'false'); }
let where = '';
async function route(keep) {
  const [, page, id, spot] = location.hash.split('/');
  closeMenu();
  if (page === 'doc' && keep !== true && where === id && main.querySelector('.text')) return jump(spot);
  where = page === 'doc' ? id : '';
  if (page !== 'doc') watcher?.disconnect();
  const y = scrollY;
  try {
    if (page === 'doc') await openDoc(id, spot, keep === true);
    else {
      if (page === 'project') project(id);
      else if (page === 'notes') shelf('notes', w.notesText, w.noNotes);
      else if (page === 'archive') shelf('archive', w.archiveText, w.noArchive);
      else home();
      scrollTo(0, keep === true ? y : 0);
    }
  } catch (g) {
    drawSide('');
    main.replaceChildren(el('div', { class: 'page' }, el('p', { class: 'bad' }, g.message), el('p', {}, el('a', { href: '#/' }, w.back))));
  }
}
addEventListener('hashchange', () => { route().then(() => { if (!document.querySelector('dialog[open]')) main.focus({ preventScroll: true }); }); });
addEventListener('keydown', e => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k' || e.key === '/' && !e.target.matches('input') && !document.querySelector('dialog[open]')) { e.preventDefault(); openFind(); }
  if (e.key === 'Escape') closeMenu();
});
for (const d of document.querySelectorAll('dialog')) d.addEventListener('click', e => { if (e.target === d) d.close(); });
$('.bar [data-find]').addEventListener('click', openFind);
$('#menu').addEventListener('click', () => $('#menu').setAttribute('aria-expanded', side.classList.toggle('open')));
$('.skip').addEventListener('click', e => { e.preventDefault(); main.focus(); });
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => main.querySelector('.diagram') && route(true));

// Shows changes on disk by itself. Never while a dialog is open.
let down = false;
setInterval(async () => {
  if (document.hidden || document.querySelector('dialog[open]')) return;
  try {
    const now = (await get('/api/stamp')).stamp;
    if (down) return location.reload();
    if (now !== stamp) { await load(); await route(true); }
  } catch (g) { if (g.message === w.reload) location.reload(); if (!down) { down = true; clearTimeout(hush); $('#note').textContent = g.message; } }
}, 5000);
load().then(() => route(), g => { main.textContent = g.message; });
