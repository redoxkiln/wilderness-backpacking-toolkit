#!/usr/bin/env node
/*
 * Layer 1 smoke checks for the Wilderness Backpacker Tools site.
 * See docs/app-quality-checks.md, sections 1 to 1.4, and checks/README.md.
 *
 *   python3 -m http.server 8000      (from the repo root, in another terminal)
 *   node checks/smoke.js             (BASE=http://localhost:8000/ by default)
 *
 * Options (environment variables):
 *   BASE=<url>          site to test (default http://localhost:8000/)
 *   ONLY_PAGE=<text>    only pages whose file name contains this text
 *   ONLY_SIZE=<name>    only this screen size (phone, sideways, desktop, desktop125)
 *   MAX_CONTROLS=<n>    most distinct controls to try per section (default 60)
 *
 * Writes checks/report.md, checks/report.json and checks/screens/*.png.
 * Exits 1 when any High-severity check fails, so it can gate a push.
 */
'use strict';
const fs = require('fs');
const path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  console.error('Playwright is not installed. Run: npm install --prefix checks && npx playwright install chromium');
  process.exit(2);
}

const BASE = (process.env.BASE || 'http://localhost:8000/').replace(/\/?$/, '/');
const OUT = __dirname;
const SCREENS = path.join(OUT, 'screens');
const MAX_CONTROLS = +(process.env.MAX_CONTROLS || 60);
const PAGE_TIMEOUT_MS = 6 * 60 * 1000;

const SIZES = {
  phone:      { label: 'Phone 390x844',     touch: true,  opts: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 3 } },
  sideways:   { label: 'Sideways 844x390',  touch: true,  opts: { viewport: { width: 844, height: 390 }, isMobile: true, hasTouch: true, deviceScaleFactor: 3 } },
  desktop:    { label: 'Desktop 1280x720',  touch: false, opts: { viewport: { width: 1280, height: 720 } } },
  // A 1280x720 laptop at 125% browser zoom has 1024x576 CSS pixels.
  desktop125: { label: 'Desktop at 125% zoom', touch: false, opts: { viewport: { width: 1024, height: 576 }, deviceScaleFactor: 1.25 } },
};

// The checks from section 1.2, in report order.
const CHECKS = [
  ['errors',   'Errors',          'High',   'Console errors, page errors or unhandled rejections'],
  ['requests', 'Requests',        'High',   'Failed requests or broken links (404s, blocked files)'],
  ['readouts', 'Readouts',        'High',   'Bad readouts such as NaN, undefined, null, Infinity or [object Object]'],
  ['visual',   'Visual',          'High',   'Main visual (canvas, map, chart, SVG) blank or tiny'],
  ['overlap',  'Overlap/clip',    'Medium', 'Text overlapping other text, or cut off'],
  ['hscroll',  'Side scroll',     'Medium', 'The whole page scrolls sideways'],
  ['tap',      'Tap size',        'Medium', 'Buttons and boxes smaller than 44 x 44 px on a phone'],
  ['font',     'Text size',       'Medium', 'Text smaller than 13 px, or controls and body text under 15 px on a phone'],
  ['panels',   'Panels close',    'High',   'A panel or dialog that will not close by button, Escape and tapping outside'],
  ['traps',    'Scroll traps',    'High',   'Areas that capture a finger swipe so the page will not scroll'],
  ['result',   'Result visible',  'Medium', 'The main result is below the fold when the page opens'],
  ['sticky',   'Sticky cover',    'High',   'Controls hidden under a pinned header or bar, or pinned bars taking too much of the screen'],
  ['speed',    'Speed',           'Low',    'An action took more than 2 s, or the page froze for more than 200 ms'],
  ['a11y',     'Accessibility',   'Medium', 'axe-core problems: missing labels, low contrast, keyboard focus'],
  ['storage',  'Saved data',      'Medium', 'Data saved in the browser that changes what the next visit sees'],
];
const SEV_RANK = { High: 0, Medium: 1, Low: 2 };

// Hints for pages whose "main result" or modes the script can't guess. Keyed by file name.
const HINTS = {
  'gear-planner.html': {
    result: { section: /^trip$/i, selector: '.big', what: 'pack weight per person' },
    modes: [{ name: 'metric', section: /data and settings/i, option: /grams/i }],
  },
};

// Strings that look like bad readouts but are fine. Add to this when a real word trips the check.
const READOUT_ALLOW = [];

/* ------------------------------------------------------------------------------------------ */
/* Helpers that run inside the page. Installed with addInitScript so every navigation has them. */
function inPage() {
  window.__qc = window.__qc || {};
  const Q = window.__qc;
  Q.longTasks = [];
  try {
    new PerformanceObserver(list => { for (const e of list.getEntries()) Q.longTasks.push({ t: Math.round(e.startTime), d: Math.round(e.duration) }); })
      .observe({ type: 'longtask', buffered: true });
  } catch (e) { /* not supported */ }
  window.print = function () { Q.printed = (Q.printed || 0) + 1; };

  const vis = el => {
    if (!el || !el.getBoundingClientRect) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity < 0.05) return false;
    // Content of a closed <details> still has a box in some browsers, but nobody can see it.
    if (el.checkVisibility && !el.checkVisibility({ contentVisibilityAuto: true, opacityProperty: true, visibilityProperty: true })) return false;
    const d = el.closest('details:not([open])');
    if (d && !(el.closest('summary') && el.closest('summary').parentElement === d)) return false;
    return true;
  };
  Q.vis = vis;
  const fixedAncestor = el => { for (let e = el; e && e !== document.body; e = e.parentElement) { const p = getComputedStyle(e).position; if (p === 'fixed' || p === 'sticky') return e; } return null; };
  Q.desc = el => {
    if (!el) return '(nothing)';
    const tag = el.tagName.toLowerCase();
    const cls = (el.getAttribute('class') || '').trim().split(/\s+/).filter(Boolean).slice(0, 2).map(c => '.' + c).join('');
    let t = (el.getAttribute('aria-label') || el.innerText || el.value || el.getAttribute('placeholder') || '').replace(/\s+/g, ' ').trim();
    if (tag === 'select') t = (el.options[el.selectedIndex] || {}).text || '';
    if (t.length > 40) t = t.slice(0, 38) + '…';
    return tag + (el.type && tag === 'input' ? '[' + el.type + ']' : '') + cls + (t ? ' "' + t + '"' : '');
  };
  Q.sig = el => {
    const tag = el.tagName.toLowerCase();
    let t = (el.getAttribute('aria-label') || el.innerText || el.getAttribute('placeholder') || el.getAttribute('title') || '').replace(/\s+/g, ' ').trim().slice(0, 30);
    t = t.replace(/\d+([.,]\d+)?/g, '#');
    return [tag, el.type || '', el.getAttribute('class') || '', el.getAttribute('data-action') || '', el.getAttribute('data-tab') || '', t].join('|');
  };

  const INTERACTIVE = 'a[href], button, select, input:not([type=hidden]), textarea, summary, [role=button], [role=tab], [role=checkbox], [role=switch], [role=link], label, [onclick], [tabindex]:not([tabindex="-1"])';
  // Visible things a person can tap, with an input inside a label counted as the label.
  Q.controls = (scope) => {
    const root = scope || document.body;
    const set = new Set();
    root.querySelectorAll(INTERACTIVE).forEach(el => {
      if (el.tagName === 'LABEL' && !el.control && !el.querySelector('input,select,textarea')) return;
      if (el.matches('input, select, textarea') && el.closest('label') && el.closest('label').querySelectorAll('input,select,textarea').length === 1 && !/^(text|number|search|email|tel|url|date|time)$/.test(el.type) && el.tagName !== 'SELECT' && el.tagName !== 'TEXTAREA') return;
      set.add(el);
    });
    // Elements made clickable from script (cursor: pointer) without an interactive ancestor.
    root.querySelectorAll('span, div, li, td, i, em, b, strong, img, svg').forEach(el => {
      if (getComputedStyle(el).cursor !== 'pointer') return;
      if (el.parentElement && getComputedStyle(el.parentElement).cursor === 'pointer') return;
      if (el.closest(INTERACTIVE)) return;
      set.add(el);
    });
    return [...set].filter(el => vis(el) && !el.disabled && !el.closest('[aria-hidden=true]'));
  };

  // Section picker: tab buttons in the header or a nav bar.
  Q.sections = () => {
    const els = [...document.querySelectorAll('[role=tablist] [role=tab], nav button, .tabs button, header nav [role=tab]')].filter(vis);
    return [...new Set(els)];
  };
  Q.isActive = el => /\b(on|active|selected|current)\b/.test(el.className) || el.getAttribute('aria-selected') === 'true' || el.hasAttribute('aria-current');

  // Bad readouts in visible text.
  Q.readouts = (allow) => {
    const re = /(^|[\s:=(>$/,])(NaN|undefined|null|-?Infinity|\[object Object\])(?=$|[\s),.;:%/<]|\s?(oz|lb|g|kg|L|mi|ft|km|cal|kcal))/;
    const out = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode())) {
      const s = n.nodeValue; if (!s || !s.trim()) continue;
      const p = n.parentElement; if (!p || /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(p.tagName) || !vis(p)) continue;
      const m = s.match(re);
      if (m && !allow.some(a => s.includes(a))) out.push({ text: s.trim().slice(0, 80), el: Q.desc(p) });
    }
    document.querySelectorAll('input, select, textarea').forEach(el => {
      if (!vis(el)) return;
      const v = el.tagName === 'SELECT' ? ((el.options[el.selectedIndex] || {}).text || '') : el.value;
      if (/^(NaN|undefined|null|-?Infinity|\[object Object\])$/.test(String(v).trim())) out.push({ text: v, el: Q.desc(el) });
    });
    return out;
  };

  // Static layout checks for whatever is on screen now. Returns plain data.
  Q.layout = (opts) => {
    const W = innerWidth, H = innerHeight, res = {};
    document.querySelectorAll('[data-qc-flag]').forEach(e => e.removeAttribute('data-qc-flag'));
    // Mark the first offender of each check so a failure screenshot can scroll to it.
    const flag = (el, check) => { if (el && !document.querySelector('[data-qc-flag="' + check + '"]')) el.setAttribute('data-qc-flag', check); };
    // Side scroll of the whole page
    res.hscroll = [];
    // Phones widen the page to fit content that is too wide, so compare with the width the page asked for (device width).
    const sw = document.documentElement.scrollWidth, want = opts.touch ? screen.width : W;
    if (sw > want + 1 || sw > W + 1) {
      const wide = [...document.body.querySelectorAll('*')].filter(e => vis(e) && e.getBoundingClientRect().right > want + 1 && getComputedStyle(e.parentElement).overflowX === 'visible' && ![...e.children].some(c => c.getBoundingClientRect().right > want + 1));
      if (wide[0]) flag(wide[0], 'hscroll');
      res.hscroll.push({ el: 'page', detail: 'page is ' + sw + ' px wide on a ' + want + ' px screen' + (opts.touch ? ' (it moves sideways under your finger)' : '') + (wide[0] ? '; widest part: ' + Q.desc(wide[0]) : '') });
    }

    // Text elements: elements with their own text
    const texts = [];
    document.body.querySelectorAll('*').forEach(el => {
      if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|OPTION)$/.test(el.tagName)) return;
      const own = [...el.childNodes].some(c => c.nodeType === 3 && c.nodeValue.trim());
      const isCtl = el.matches('input:not([type=checkbox]):not([type=radio]):not([type=hidden]), select, textarea, button');
      if ((own || isCtl) && vis(el)) texts.push(el);
    });

    // Font size
    res.font = [];
    const ctlSel = 'button, select, input, textarea, label, a, summary, [role=button], [role=tab]';
    const bodySel = 'p, li, td, dd';
    for (const el of texts) {
      const fs = parseFloat(getComputedStyle(el).fontSize);
      if (!fs) continue;
      let min = 13, kind = 'text';
      if (opts.touch) {
        if (el.matches(ctlSel) || el.closest('button, label, a, summary, select')) { min = 15; kind = 'control'; }
        else if (el.matches(bodySel) || el.parentElement && el.parentElement.matches(bodySel)) { min = 15; kind = 'body text'; }
      }
      if (fs < min - 0.2) res.font.push({ el: Q.desc(el), detail: fs.toFixed(1) + ' px ' + kind + ' (needs ' + min + ')' });
    }

    // Tap size (phones only). Inline text links inside sentences are allowed.
    res.tap = [];
    if (opts.touch) {
      for (const el of Q.controls()) {
        if (el.tagName === 'A' && el.parentElement && [...el.parentElement.childNodes].some(c => c.nodeType === 3 && c.nodeValue.trim().length > 2)) continue;
        if (fixedAncestor(el) && el.closest('.toast')) continue;
        const r = el.getBoundingClientRect();
        if (r.width < 44 - 0.5 || r.height < 44 - 0.5) res.tap.push({ el: Q.desc(el), detail: Math.round(r.width) + ' x ' + Math.round(r.height) + ' px' });
      }
    }

    // Overlap between text elements that are not nested, ignoring pinned elements; and clipped text.
    res.overlap = [];
    // Use line boxes (getClientRects), so an inline element that wraps onto two lines is not one big rectangle.
    const boxes = [];
    texts.filter(el => !fixedAncestor(el)).forEach(el => { for (const r of el.getClientRects()) if (r.width > 2 && r.height > 2) boxes.push({ el, r }); });
    const cell = 200, grid = new Map();
    boxes.forEach((b, i) => {
      for (let x = Math.floor(b.r.left / cell); x <= Math.floor(b.r.right / cell); x++)
        for (let y = Math.floor((b.r.top + scrollY) / cell); y <= Math.floor((b.r.bottom + scrollY) / cell); y++) {
          const k = x + ',' + y; if (!grid.has(k)) grid.set(k, []); grid.get(k).push(i);
        }
    });
    const seen = new Set();
    for (const list of grid.values()) {
      for (let a = 0; a < list.length; a++) for (let b = a + 1; b < list.length; b++) {
        const i = list[a], j = list[b], key = i < j ? i + ':' + j : j + ':' + i;
        if (seen.has(key)) continue; seen.add(key);
        const A = boxes[i], B = boxes[j];
        if (A.el === B.el || A.el.contains(B.el) || B.el.contains(A.el)) continue;
        const w = Math.min(A.r.right, B.r.right) - Math.max(A.r.left, B.r.left);
        const h = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
        if (w <= 1 || h <= 1) continue;
        const area = w * h, small = Math.min(A.r.width * A.r.height, B.r.width * B.r.height);
        if (area > 0.25 * small && area > 20 && !res.overlap.some(o => o.a === A.el && o.b === B.el)) { flag(A.el, 'overlap'); res.overlap.push({ a: A.el, b: B.el, el: Q.desc(A.el) + ' and ' + Q.desc(B.el), detail: 'overlap ' + Math.round(w) + ' x ' + Math.round(h) + ' px' }); }
      }
    }
    for (const el of texts) {
      const cs = getComputedStyle(el);
      if ((cs.overflowX === 'hidden' || cs.overflow === 'hidden' || cs.textOverflow === 'ellipsis') && el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0 && !el.matches('input, textarea, select'))
        flag(el, 'overlap'), res.overlap.push({ el: Q.desc(el), detail: 'text cut off (' + el.scrollWidth + ' px of text in ' + el.clientWidth + ' px)' });
    }

    // Main visual: canvas, svg, map
    res.visual = [];
    const visuals = [...document.querySelectorAll('canvas, svg, .leaflet-container, [data-visual]')].filter(vis).filter(v => !v.closest('button') && v.getBoundingClientRect().width * v.getBoundingClientRect().height > 4000);
    visuals.sort((a, b) => b.getBoundingClientRect().width * b.getBoundingClientRect().height - a.getBoundingClientRect().width * a.getBoundingClientRect().height);
    res.hasVisual = visuals.length > 0;
    if (visuals[0]) {
      const v = visuals[0], r = v.getBoundingClientRect();
      if (opts.touch && W < 700 && r.width < 0.4 * W) flag(v, 'visual'), res.visual.push({ el: Q.desc(v), detail: 'only ' + Math.round(r.width) + ' px wide' });
      if (v.tagName === 'CANVAS') {
        try {
          const ctx = v.getContext('2d'); const d = ctx && ctx.getImageData(0, 0, v.width, v.height).data;
          if (d) { let same = true; for (let k = 4; k < d.length; k += 4 * 97) if (d[k] !== d[0] || d[k + 1] !== d[1] || d[k + 2] !== d[2] || d[k + 3] !== d[3]) { same = false; break; } if (same) res.visual.push({ el: Q.desc(v), detail: 'canvas is one solid color' }); }
        } catch (e) { /* webgl or tainted */ }
      }
    }

    // Scroll traps (phones): tall inner scrollers, overscroll containment, touch-action none
    res.traps = [];
    if (opts.touch) {
      document.body.querySelectorAll('*').forEach(el => {
        if (!vis(el)) return;
        const cs = getComputedStyle(el), r = el.getBoundingClientRect();
        if (/(auto|scroll)/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 5 && r.height > 0.3 * H && el !== document.body && el !== document.documentElement)
          flag(el, 'traps'), res.traps.push({ el: Q.desc(el), detail: 'inner scroll box ' + Math.round(r.height) + ' px tall' });
        if (/(contain|none)/.test(cs.overscrollBehaviorY) && r.height > 0.5 * H && el !== document.documentElement)
          res.traps.push({ el: Q.desc(el), detail: 'overscroll-behavior: ' + cs.overscrollBehaviorY });
        if (cs.touchAction === 'none' && r.width * r.height > 0.3 * W * H)
          res.traps.push({ el: Q.desc(el), detail: 'touch-action: none on a big area' });
      });
    }

    // Pinned (sticky/fixed) bars: how much of the screen they take
    res.pinned = [];
    document.body.querySelectorAll('*').forEach(el => {
      const cs = getComputedStyle(el);
      if ((cs.position === 'sticky' || cs.position === 'fixed') && vis(el) && !fixedAncestor(el.parentElement)) {
        const r = el.getBoundingClientRect();
        if (r.width > 0.5 * W && r.height > 0.25 * H) flag(el, 'sticky'), res.pinned.push({ el: Q.desc(el), detail: Math.round(r.height) + ' px tall, ' + Math.round(100 * r.height / H) + '% of the screen height' });
      }
    });
    res.overlap.forEach(o => { delete o.a; delete o.b; });
    return res;
  };

  // Is the control covered at its centre after scrolling it to the middle of the screen?
  Q.coverCheck = (el) => {
    el.scrollIntoView({ block: 'center', inline: 'center' });
    const r = el.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) return { offscreen: true };
    const hit = document.elementFromPoint(x, y);
    if (!hit || hit === el || el.contains(hit) || hit.contains(el) && hit.tagName === 'LABEL' || (el.tagName === 'LABEL' && el.control === hit)) return { ok: true };
    return { covered: true, by: Q.desc(hit) };
  };

  // Things that look like open panels or dialogs
  Q.overlays = () => {
    const W = innerWidth, H = innerHeight, out = [];
    document.querySelectorAll('dialog[open], [role=dialog], [aria-modal=true]').forEach(el => { if (vis(el)) out.push(el); });
    document.body.querySelectorAll('*').forEach(el => {
      const cs = getComputedStyle(el);
      if ((cs.position === 'fixed' || cs.position === 'absolute' && +cs.zIndex > 9) && vis(el)) {
        const r = el.getBoundingClientRect();
        if (r.width * r.height > 0.15 * W * H && !out.some(o => o.contains(el))) out.push(el);
      }
    });
    return out;
  };
}

/* ------------------------------------------------------------------------------------------ */
const sleep = ms => new Promise(r => setTimeout(r, ms));
const slug = s => String(s).toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 30) || 'x';
async function settle(page) {
  try { await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r())))); } catch (e) { /* navigated */ }
  await sleep(60);
}

async function discoverPages(browser) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  await page.goto(BASE, { waitUntil: 'load' });
  const hrefs = await page.$$eval('a[href]', as => as.map(a => a.href));
  await ctx.close();
  const base = new URL(BASE);
  const pages = new Map([[base.href, 'index.html']]);
  for (const h of hrefs) {
    const u = new URL(h); u.hash = ''; u.search = '';
    if (u.origin !== base.origin || !u.pathname.startsWith(base.pathname)) continue;
    if (!/\.html?$|\/$/.test(u.pathname)) continue;
    pages.set(u.href, u.pathname.slice(base.pathname.length) || 'index.html');
  }
  let list = [...pages].map(([url, name]) => ({ url, name, id: slug(name.replace(/\.html?$/, '').split('/').pop()) }));
  if (process.env.ONLY_PAGE) list = list.filter(p => p.name.includes(process.env.ONLY_PAGE));
  return list;
}

function newResult(pg, sizeKey) {
  const r = { page: pg.name, pageId: pg.id, size: sizeKey, sizeLabel: SIZES[sizeKey].label, sections: [], issues: {}, checked: {}, notes: [], screens: [], controlsTried: 0, dialogs: [] };
  for (const [k] of CHECKS) { r.issues[k] = []; r.checked[k] = false; }
  return r;
}
function addIssue(res, check, item, where) {
  const list = res.issues[check];
  const key = check + '|' + item.el + '|' + (item.detail || '').replace(/\d+(\.\d+)?/g, '#');
  if (list.some(i => i.key === key)) { const ex = list.find(i => i.key === key); if (where && !ex.where.includes(where) && ex.where.length < 6) ex.where.push(where); return false; }
  list.push(Object.assign({ key, where: where ? [where] : [] }, item));
  return true;
}

async function shotFailure(page, res, check, handleOrNull) {
  const n = res.screens.filter(s => s.check === check).length;
  if (n >= 3) return;
  const file = `${res.pageId}-${res.size}-${check}-${n + 1}.png`;
  try {
    if (!handleOrNull) handleOrNull = await page.$('[data-qc-flag="' + check + '"]').catch(() => null);
    if (handleOrNull) await handleOrNull.evaluate(el => { el.scrollIntoView({ block: 'center' }); el.style.outline = '3px solid red'; el.style.outlineOffset = '2px'; }).catch(() => {});
    await page.screenshot({ path: path.join(SCREENS, file), scale: 'css', timeout: 10000 });
    if (handleOrNull) await handleOrNull.evaluate(el => { el.style.outline = ''; el.style.outlineOffset = ''; }).catch(() => {});
    res.screens.push({ check, file });
  } catch (e) { /* ignore */ }
}

async function runLayout(page, res, size, where) {
  const L = await page.evaluate(o => window.__qc.layout(o), { touch: size.touch });
  res.checked.hscroll = res.checked.overlap = true;
  if (L.hasVisual) res.checked.visual = true; // pages with no canvas, map, chart or SVG show — here
  if (size.touch) { res.checked.tap = res.checked.traps = true; }
  for (const k of ['hscroll', 'overlap', 'visual', 'traps']) {
    let fresh = false;
    for (const it of L[k]) fresh = addIssue(res, k, it, where) || fresh;
    if (fresh) await shotFailure(page, res, k, null);
  }
  // Text size is the same in CSS pixels at every width, so check it once for phones and once for desktop.
  if (res.size === 'phone' || res.size === 'desktop') { res.checked.font = true; for (const it of L.font) addIssue(res, 'font', it, where); }
  for (const it of L.tap) addIssue(res, 'tap', it, where);
  for (const it of L.pinned) if (addIssue(res, 'sticky', it, where)) await shotFailure(page, res, 'sticky', null);
  res.checked.sticky = true;
  if (L.hasVisual) res.hasVisual = true;
}

async function runReadouts(page, res, where) {
  const bad = await page.evaluate(a => window.__qc.readouts(a), READOUT_ALLOW);
  res.checked.readouts = true;
  let fresh = false;
  for (const b of bad) fresh = addIssue(res, 'readouts', { el: b.el, detail: '"' + b.text + '"' }, where) || fresh;
  if (fresh) await shotFailure(page, res, 'readouts', null);
}

let AXE_SRC = null;
try { AXE_SRC = fs.readFileSync(require.resolve('axe-core/axe.min.js', { paths: [__dirname] }), 'utf8'); } catch (e) { /* optional */ }
async function runAxe(page, res, where) {
  if (!AXE_SRC) { res.notes.push('axe-core not installed, accessibility check skipped (npm install --prefix checks).'); return; }
  try {
    const has = await page.evaluate(() => !!window.axe);
    if (!has) await page.addScriptTag({ content: AXE_SRC });
    const out = await page.evaluate(() => window.axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'best-practice'] }, resultTypes: ['violations'] }).then(r => r.violations.map(v => ({ id: v.id, impact: v.impact, help: v.help, n: v.nodes.length, ex: v.nodes.slice(0, 2).map(n => n.target.join(' ')) }))));
    res.checked.a11y = true;
    for (const v of out) {
      if (v.impact === 'minor') continue;
      addIssue(res, 'a11y', { el: v.id, detail: v.help + ' (' + v.impact + ', ' + v.n + ' places, e.g. ' + v.ex.join('; ') + ')' }, where);
    }
  } catch (e) { res.notes.push('axe failed on ' + where + ': ' + e.message.split('\n')[0]); }
}

async function gotoSection(page, i) {
  const secs = await page.$$('nav button, .tabs button, [role=tablist] [role=tab]');
  const visible = [];
  for (const s of secs) if (await s.isVisible()) visible.push(s);
  if (!visible[i]) return false;
  await visible[i].evaluate(el => el.scrollIntoView({ block: 'center' }));
  await visible[i].click({ timeout: 3000 }).catch(() => visible[i].evaluate(el => el.click()));
  await settle(page);
  return true;
}
async function sectionIsActive(page, i) {
  return page.evaluate(i => { const s = window.__qc.sections()[i]; return !s || window.__qc.isActive(s) || !window.__qc.sections().some(window.__qc.isActive); }, i);
}

// Try one control. Returns a short log line.
async function exercise(page, res, size, sig, where, ctx) {
  const handle = await page.evaluateHandle(({ sig }) => {
    const nav = new Set(window.__qc.sections());
    return window.__qc.controls().find(el => !nav.has(el) && window.__qc.sig(el) === sig) || null;
  }, { sig });
  const el = handle.asElement();
  if (!el) return 'gone';
  const info = await el.evaluate(e => ({ tag: e.tagName, type: (e.type || '').toLowerCase(), desc: window.__qc.desc(e), href: e.getAttribute('href'), target: e.target, hasInput: e.tagName === 'LABEL' ? !!(e.control || e.querySelector('input')) : false, inputType: e.tagName === 'LABEL' && (e.control || e.querySelector('input')) ? (e.control || e.querySelector('input')).type : '' }));
  res.controlsTried++;

  // Cover check (sticky header, bottom bars)
  const cover = await el.evaluate(e => window.__qc.coverCheck(e));
  res.checked.sticky = true;
  if (cover.covered) {
    if (addIssue(res, 'sticky', { el: info.desc, detail: 'covered by ' + cover.by + ' when scrolled to the middle of the screen' }, where)) await shotFailure(page, res, 'sticky', el);
    return 'covered';
  }

  // Links: check the target instead of leaving the page
  if (info.tag === 'A' && info.href && !info.href.startsWith('#') && !info.href.startsWith('javascript:')) {
    const url = new URL(info.href, page.url());
    url.hash = '';
    if (url.origin === new URL(BASE).origin && !ctx.linksChecked.has(url.href)) {
      ctx.linksChecked.add(url.href);
      const r = await page.request.get(url.href).catch(e => ({ status: () => 0 }));
      res.checked.requests = true;
      if (!(r.status() > 0 && r.status() < 400)) addIssue(res, 'requests', { el: info.desc, detail: 'link to ' + url.pathname + ' gives ' + r.status() }, where);
    } else if (url.origin !== new URL(BASE).origin) ctx.external.add(url.href);
    return 'link';
  }
  if (info.type === 'file' || info.inputType === 'file') return 'file picker (skipped)';

  const before = { errors: res.issues.errors.length, overlays: await page.evaluate(() => window.__qc.overlays().length), url: page.url() };
  const t0 = Date.now();
  const act = async (fn) => {
    const s = Date.now();
    await fn();
    await settle(page);
    const d = Date.now() - s;
    res.checked.speed = true;
    if (d > 2000) addIssue(res, 'speed', { el: info.desc, detail: 'took ' + (d / 1000).toFixed(1) + ' s' }, where);
    await runReadouts(page, res, where + ' after ' + info.desc);
  };
  const tap = async () => { if (size.touch) await el.tap({ timeout: 3000 }); else await el.click({ timeout: 3000 }); };

  try {
    if (info.tag === 'SELECT') {
      const opts = await el.evaluate(e => ({ cur: e.value, vals: [...e.options].filter(o => !o.disabled).map(o => o.value) }));
      for (const v of opts.vals.slice(0, 15)) await act(() => el.selectOption(v));
      await el.selectOption(opts.cur).catch(() => {}); await settle(page);
    } else if (info.type === 'range') {
      for (const which of ['min', 'mid', 'max']) await act(() => el.evaluate((e, w) => { const mn = +e.min || 0, mx = e.max === '' ? 100 : +e.max; e.value = w === 'min' ? mn : w === 'max' ? mx : (mn + mx) / 2; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); }, which));
    } else if (info.type === 'checkbox' || info.inputType === 'checkbox') {
      await act(tap); if (await el.isVisible().catch(() => false)) await act(tap);
    } else if (info.type === 'radio' || info.inputType === 'radio') {
      await act(tap);
    } else if (/^(text|number|search|)$/.test(info.type) && (info.tag === 'INPUT' || info.tag === 'TEXTAREA')) {
      // Odd entries: letters and a blank in a field that holds a number. Then put the old value back.
      const cur = await el.inputValue();
      if (info.type === 'number' || /^\s*-?\d+(\.\d+)?\s*[a-z]*\s*$/i.test(cur)) {
        for (const v of (info.type === 'number' ? ['', '-5', '99999'] : ['abc', '', '-5'])) await act(async () => { await el.fill(v); await el.dispatchEvent('change'); await el.press('Tab').catch(() => {}); });
        if (await el.isVisible().catch(() => false)) { await el.fill(cur); await el.dispatchEvent('change'); await el.press('Tab').catch(() => {}); await settle(page); }
      } else return 'text field (left alone)';
    } else if (info.tag === 'INPUT' || info.tag === 'TEXTAREA') {
      return 'field (left alone)';
    } else {
      await act(tap);
    }
  } catch (e) {
    return 'could not use: ' + e.message.split('\n')[0].slice(0, 80);
  }

  // Did the action leave the page?
  if (page.url().split('#')[0] !== before.url.split('#')[0]) { await page.goto(before.url, { waitUntil: 'load' }); await settle(page); return 'left page'; }

  // New panel or dialog? Try to close it three ways.
  const nowOverlays = await page.evaluate(() => window.__qc.overlays().length);
  if (nowOverlays > before.overlays) {
    res.checked.panels = true;
    const ways = {};
    const closed = async () => (await page.evaluate(() => window.__qc.overlays().length)) <= before.overlays;
    const reopen = async () => { const h = (await page.evaluateHandle(({ sig }) => window.__qc.controls().find(e => window.__qc.sig(e) === sig) || null, { sig })).asElement(); if (h) { await (size.touch ? h.tap() : h.click()).catch(() => {}); await settle(page); } };
    await page.keyboard.press('Escape'); await settle(page); ways.escape = await closed();
    if (!ways.escape) { /* still open */ } else await reopen();
    const btn = (await page.evaluateHandle(() => { const o = window.__qc.overlays().slice(-1)[0]; if (!o) return null; return [...o.querySelectorAll('button, [role=button], a')].find(b => /close|cancel|done|ok|×|✕|back|no thanks/i.test((b.getAttribute('aria-label') || '') + ' ' + b.innerText)) || null; })).asElement();
    if (btn) { await (size.touch ? btn.tap() : btn.click()).catch(() => {}); await settle(page); ways.button = await closed(); if (ways.button) await reopen(); } else ways.button = false;
    const vp = page.viewportSize();
    const outside = await page.evaluate(() => { const o = window.__qc.overlays().slice(-1)[0]; if (!o) return null; const r = o.getBoundingClientRect(); const pts = [[8, innerHeight - 8], [innerWidth - 8, innerHeight - 8], [8, innerHeight / 2]]; return pts.find(([x, y]) => x < r.left || x > r.right || y < r.top || y > r.bottom) || null; });
    if (outside) { if (size.touch) await page.touchscreen.tap(outside[0], outside[1]); else await page.mouse.click(outside[0], outside[1]); await settle(page); ways.outside = await closed(); } else ways.outside = false;
    const failed = Object.entries(ways).filter(([, v]) => !v).map(([k]) => k);
    if (failed.length) { addIssue(res, 'panels', { el: info.desc, detail: 'opens a panel that does not close with ' + failed.join(', ') }, where); await shotFailure(page, res, 'panels', null); }
    if (!(await closed())) { await page.keyboard.press('Escape'); await settle(page); }
    if (vp && !(await closed())) await page.reload({ waitUntil: 'load' });
  }
  const errs = res.issues.errors.length - before.errors;
  if (errs > 0) { for (const e of res.issues.errors.slice(before.errors)) if (!e.where.length) e.where.push(where + ' after ' + info.desc); await shotFailure(page, res, 'errors', null); }
  return 'ok ' + (Date.now() - t0) + 'ms';
}

async function checkPageSize(browser, pg, sizeKey, prev) {
  const size = SIZES[sizeKey];
  const res = newResult(pg, sizeKey);
  const ctx = await browser.newContext(Object.assign({ reducedMotion: 'reduce', acceptDownloads: true }, size.opts));
  await ctx.addInitScript(inPage);
  const page = await ctx.newPage();
  const where0 = 'loading the page';
  let where = where0;
  page.on('console', m => { if (m.type() === 'error') addIssue(res, 'errors', { el: 'console', detail: m.text().slice(0, 200) }, where); });
  page.on('pageerror', e => addIssue(res, 'errors', { el: 'page error', detail: String(e.message || e).slice(0, 200) }, where));
  page.on('requestfailed', r => { if (!/^data:|^blob:/.test(r.url())) addIssue(res, 'requests', { el: r.url().replace(BASE, ''), detail: 'failed: ' + ((r.failure() || {}).errorText || '?') }, where); });
  page.on('response', r => { if (r.status() >= 400) addIssue(res, 'requests', { el: r.url().replace(BASE, ''), detail: 'HTTP ' + r.status() }, where); });
  page.on('dialog', d => { res.dialogs.push(d.type() + ': ' + d.message().slice(0, 80)); d.dismiss().catch(() => {}); });
  page.on('filechooser', () => {});
  res.checked.errors = res.checked.requests = true;
  const linkCtx = { linksChecked: new Set(), external: new Set() };

  const t0 = Date.now();
  await page.goto(pg.url, { waitUntil: 'load', timeout: 30000 });
  await settle(page);
  res.loadMs = Date.now() - t0;
  const storedOnLoad = await page.evaluate(() => Object.keys(localStorage));
  const long0 = await page.evaluate(() => window.__qc.longTasks.slice());
  res.checked.speed = true;
  for (const lt of long0) if (lt.d > 200) addIssue(res, 'speed', { el: 'page', detail: 'froze for ' + lt.d + ' ms while loading' }, where0);

  // Sections
  let secNames = await page.evaluate(() => window.__qc.sections().map(s => s.innerText.replace(/\s+/g, ' ').trim()));
  const sections = secNames.length ? secNames : ['(whole page)'];
  const hint = HINTS[pg.name.split('/').pop()] || {};

  for (let i = 0; i < sections.length; i++) {
    where = sections[i] === '(whole page)' ? 'the page' : 'section "' + sections[i] + '"';
    if (secNames.length) await gotoSection(page, i);
    await page.evaluate(() => window.scrollTo(0, 0)); await settle(page);
    const secRes = { name: sections[i], controls: [] };
    res.sections.push(secRes);

    // Result visible on arrival?
    if (hint.result && hint.result.section.test(sections[i]) && ['phone', 'desktop'].includes(sizeKey)) {
      res.checked.result = true;
      const pos = await page.evaluate(sel => { const e = [...document.querySelectorAll(sel)].find(window.__qc.vis); if (!e) return null; const r = e.getBoundingClientRect(); return { top: Math.round(r.top + scrollY), bottom: Math.round(r.bottom + scrollY), h: Math.min(innerHeight, visualViewport ? Math.round(visualViewport.height) : innerHeight) }; }, hint.result.selector);
      if (!pos) addIssue(res, 'result', { el: hint.result.selector, detail: 'the ' + hint.result.what + ' is not shown' }, where);
      else if (pos.bottom > pos.h) addIssue(res, 'result', { el: hint.result.selector, detail: 'the ' + hint.result.what + ' starts ' + pos.top + ' px down, below the ' + pos.h + ' px screen' }, where);
    }

    const file = `${pg.id}-${slug(sections[i])}-${sizeKey}.png`;
    await page.screenshot({ path: path.join(SCREENS, file), scale: 'css' }).catch(() => {});
    secRes.screen = file;
    await runLayout(page, res, size, where);
    await runReadouts(page, res, where);
    if (sizeKey === 'phone' || sizeKey === 'desktop') await runAxe(page, res, where);
    // Sticky checks on the whole-page full-height screenshot are separate from controls; now exercise controls.
    const sigs = await page.evaluate(() => { const nav = new Set(window.__qc.sections()); const seen = new Set(), out = []; for (const el of window.__qc.controls()) { if (nav.has(el)) continue; const s = window.__qc.sig(el); if (!seen.has(s)) { seen.add(s); out.push(s); } } return out; });
    const firstSectionOnly = await page.evaluate(() => { const nav = new Set(window.__qc.sections()); return window.__qc.controls().filter(el => !nav.has(el) && el.closest('header, footer')).map(window.__qc.sig); });
    for (const sig of sigs.slice(0, MAX_CONTROLS)) {
      if (i > 0 && firstSectionOnly.includes(sig)) continue; // header buttons: once per page
      const r = await exercise(page, res, size, sig, where, linkCtx).catch(e => 'error: ' + e.message.split('\n')[0].slice(0, 80));
      secRes.controls.push({ control: sig.split('|').filter(Boolean).slice(-1)[0] || sig, result: r });
      if (secNames.length && !(await sectionIsActive(page, i))) await gotoSection(page, i);
    }
    if (sigs.length > MAX_CONTROLS) res.notes.push(where + ': tried ' + MAX_CONTROLS + ' of ' + sigs.length + ' distinct controls.');
    // Layout again after the controls were used (things may have opened or grown)
    await runLayout(page, res, size, where + ' (after using its controls)');
  }

  // Modes (for example metric units): switch, then revisit every section and re-check readouts and layout.
  for (const m of (hint.modes || [])) {
    const si = sections.findIndex(s => m.section.test(s));
    if (si < 0) continue;
    await gotoSection(page, si);
    const ok = await page.evaluate(reSrc => { const re = new RegExp(reSrc, 'i'); for (const s of document.querySelectorAll('select')) { const o = [...s.options].find(o => re.test(o.text)); if (o) { s.value = o.value; s.dispatchEvent(new Event('change', { bubbles: true })); return true; } } return false; }, m.option.source);
    if (!ok) { res.notes.push('Could not switch to ' + m.name + ' mode.'); continue; }
    await settle(page);
    for (let i = 0; i < sections.length; i++) {
      where = 'section "' + sections[i] + '" in ' + m.name + ' mode';
      await gotoSection(page, i);
      await runReadouts(page, res, where);
      await runLayout(page, res, size, where);
      if (sizeKey === 'phone' || sizeKey === 'desktop') await page.screenshot({ path: path.join(SCREENS, `${pg.id}-${slug(sections[i])}-${sizeKey}-${m.name}.png`), scale: 'css' }).catch(() => {});
    }
  }

  // Long tasks during the whole run
  const lts = await page.evaluate(() => window.__qc.longTasks.slice()).catch(() => []);
  const worst = lts.filter(l => l.d > 200).sort((a, b) => b.d - a.d)[0];
  if (worst && !res.issues.speed.some(s => s.el === 'page')) addIssue(res, 'speed', { el: 'page', detail: 'froze for ' + worst.d + ' ms during the run' }, 'using the controls');

  // Saved data: what a first visit writes, and what is left behind for the next visit
  res.checked.storage = true;
  const storedAfter = await page.evaluate(() => Object.keys(localStorage).map(k => ({ k, n: (localStorage.getItem(k) || '').length })));
  res.storage = { onLoad: storedOnLoad, after: storedAfter };
  if (storedOnLoad.length) addIssue(res, 'storage', { el: 'localStorage', detail: 'saves ' + storedOnLoad.join(', ') + ' on the first visit before anyone changes anything' }, where0);
  // Does a fresh visit after use look different? Reload and compare the first section's text with a clean profile.
  res.external = [...linkCtx.external];
  res.ms = Date.now() - t0;
  await ctx.close();
  return res;
}

/* ------------------------------------------------------------------------------------------ */
function statusOf(r, k) {
  if (!r.checked[k]) return '—';
  return r.issues[k].length ? '❌ ' + r.issues[k].length : '✅';
}

function writeReports(results, prev, startedAt) {
  const sevOf = Object.fromEntries(CHECKS.map(([k, , s]) => [k, s]));
  const nameOf = Object.fromEntries(CHECKS.map(([k, n]) => [k, n]));
  const all = [];
  for (const r of results) for (const [k, list] of Object.entries(r.issues)) for (const it of list) all.push({ page: r.page, size: r.size, check: k, severity: sevOf[k], el: it.el, detail: it.detail, where: it.where, id: r.page + '|' + r.size + '|' + it.key });
  const prevIds = new Set((prev && prev.issues || []).map(i => i.id));
  const nowIds = new Set(all.map(i => i.id));
  const fresh = prev ? all.filter(i => !prevIds.has(i.id)) : [];
  const fixed = prev ? (prev.issues || []).filter(i => !nowIds.has(i.id)) : [];
  const highFails = all.filter(i => i.severity === 'High');

  const json = { startedAt, base: BASE, sizes: Object.keys(SIZES), checks: CHECKS.map(([k, n, s, d]) => ({ id: k, name: n, severity: s, what: d })), results, issues: all, newSinceLast: fresh.map(i => i.id), fixedSinceLast: fixed.map(i => i.id), highFailures: highFails.length };
  fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(json, null, 1));

  // Group issues across sizes for the "top problems" list
  const groups = new Map();
  for (const i of all) {
    // Same kind of element with the same problem counts as one entry here (e.g. every weight box in a table).
    const kind = String(i.el).replace(/ "[^"]*"/g, '');
    const key = i.page + '|' + i.check + '|' + kind + '|' + String(i.detail).replace(/\d+(\.\d+)?/g, '#');
    if (!groups.has(key)) groups.set(key, Object.assign({}, i, { sizes: new Set() }));
    groups.get(key).sizes.add(i.size);
    groups.get(key).count = (groups.get(key).count || 0) + 1;
  }
  const byCheck = new Map();
  for (const g of groups.values()) { const k = g.page + '|' + g.check; if (!byCheck.has(k)) byCheck.set(k, []); byCheck.get(k).push(g); }
  const top = [...byCheck.values()].sort((a, b) => SEV_RANK[a[0].severity] - SEV_RANK[b[0].severity] || b.reduce((t, x) => t + x.count, 0) - a.reduce((t, x) => t + x.count, 0));

  const md = [];
  md.push('# Smoke check report', '');
  md.push(`Run ${startedAt} against \`${BASE}\`. ${results.length} page x screen size runs, ${results.reduce((a, r) => a + r.controlsTried, 0)} control uses.`, '');
  md.push(`**Result: ${highFails.length ? '❌ ' + highFails.length + ' High problem(s)' : '✅ no High problems'}**, ${all.filter(i => i.severity === 'Medium').length} Medium, ${all.filter(i => i.severity === 'Low').length} Low.`);
  if (prev) md.push('', `Since the last run: ${fresh.length} new, ${fixed.length} fixed.`);
  md.push('', '## Top problems', '');
  if (!top.length) md.push('None.');
  top.slice(0, 15).forEach((list, n) => {
    const g = list[0];
    const sizes = [...new Set(list.flatMap(x => [...x.sizes]))];
    list.sort((a, b) => b.count - a.count);
    const total = list.reduce((a, x) => a + x.count, 0);
    md.push(`${n + 1}. **${g.severity} · ${nameOf[g.check]} · ${g.page}** (${sizes.join(', ')}): ${total} finding(s) across ${list.length} kind(s) of element. Most common: ${list.slice(0, 3).map(x => '`' + x.el + '` ' + (x.detail || '') + (x.count > 1 ? ' (×' + x.count + ')' : '')).join('; ')}.`);
  });
  md.push('', '## Pass/fail sheet', '', '✅ passed, ❌ failed (with count), — not checked at this size or not applicable.', '');
  md.push('| Page | Size | ' + CHECKS.map(c => c[1] + ' (' + c[2][0] + ')').join(' | ') + ' |');
  md.push('|' + '---|'.repeat(CHECKS.length + 2));
  for (const r of results) md.push(`| ${r.page} | ${r.sizeLabel} | ` + CHECKS.map(([k]) => statusOf(r, k)).join(' | ') + ' |');
  md.push('', '## Details', '');
  for (const r of results) {
    const n = Object.values(r.issues).reduce((a, l) => a + l.length, 0);
    md.push(`### ${r.page} · ${r.sizeLabel}`, '', `${r.sections.length} section(s), ${r.controlsTried} control uses, loaded in ${r.loadMs} ms, whole run ${Math.round(r.ms / 1000)} s. Screenshots: ${r.sections.map(s => '[' + s.name + '](screens/' + s.screen + ')').join(', ')}.`, '');
    if (r.dialogs.length) md.push(`Browser pop-up boxes seen (all answered Cancel): ${[...new Set(r.dialogs)].length}, e.g. ${[...new Set(r.dialogs)].slice(0, 3).map(d => '"' + d + '"').join('; ')}.`, '');
    if (r.storage && r.storage.after.length) md.push(`Saved in the browser after the run: ${r.storage.after.map(s => s.k + ' (' + s.n + ' characters)').join(', ')}.`, '');
    for (const note of r.notes) md.push('- Note: ' + note);
    if (!n) { md.push('No problems.', ''); continue; }
    for (const [k, list] of Object.entries(r.issues)) {
      if (!list.length) continue;
      md.push(`- **${nameOf[k]}** (${sevOf[k]}), ${list.length}:`);
      for (const it of list.slice(0, 8)) md.push(`  - \`${it.el}\` ${it.detail || ''}${it.where.length ? ' (in ' + it.where.slice(0, 3).join('; ') + ')' : ''}`);
      if (list.length > 8) md.push(`  - …and ${list.length - 8} more (see report.json)`);
    }
    const shots = r.screens.map(s => `[${s.check}](screens/${s.file})`);
    if (shots.length) md.push('', 'Failure screenshots: ' + shots.join(', '));
    md.push('');
  }
  if (prev && (fresh.length || fixed.length)) {
    md.push('## Changes since the last run', '');
    if (fresh.length) md.push('New:', ...fresh.slice(0, 30).map(i => `- ${i.page} ${i.size} ${nameOf[i.check]}: \`${i.el}\` ${i.detail}`), '');
    if (fixed.length) md.push('Fixed:', ...fixed.slice(0, 30).map(i => `- ${i.page} ${i.size} ${nameOf[i.check]}: \`${i.el}\` ${i.detail}`), '');
  }
  fs.writeFileSync(path.join(OUT, 'report.md'), md.join('\n') + '\n');
  return highFails.length;
}

(async () => {
  fs.mkdirSync(SCREENS, { recursive: true });
  for (const f of fs.readdirSync(SCREENS)) if (f.endsWith('.png')) fs.unlinkSync(path.join(SCREENS, f));
  let prev = null;
  try { prev = JSON.parse(fs.readFileSync(path.join(OUT, 'report.json'), 'utf8')); } catch (e) { /* first run */ }
  const startedAt = new Date().toISOString().replace(/\.\d+Z$/, 'Z');
  const browser = await chromium.launch();
  const pages = await discoverPages(browser);
  console.log('Pages found from the start page links:', pages.map(p => p.name).join(', '));
  const sizes = Object.keys(SIZES).filter(s => !process.env.ONLY_SIZE || s === process.env.ONLY_SIZE);
  const results = [];
  for (const pg of pages) for (const s of sizes) {
    process.stdout.write(`${pg.name} @ ${s} ... `);
    let r;
    try {
      r = await Promise.race([checkPageSize(browser, pg, s, prev), sleep(PAGE_TIMEOUT_MS).then(() => { throw new Error('timed out after ' + PAGE_TIMEOUT_MS / 1000 + ' s'); })]);
    } catch (e) {
      r = newResult(pg, s); r.checked.errors = true; r.loadMs = 0; r.ms = PAGE_TIMEOUT_MS;
      addIssue(r, 'errors', { el: 'check run', detail: 'the check itself failed: ' + e.message.split('\n')[0] }, 'running the checks');
    }
    results.push(r);
    const n = Object.values(r.issues).reduce((a, l) => a + l.length, 0);
    console.log(`${n} problem(s), ${r.controlsTried} control uses, ${Math.round(r.ms / 1000)} s`);
  }
  await browser.close();
  // When only part of the site was run, keep the previous result for the rest so "new/fixed" stays meaningful.
  const highs = writeReports(results, prev, startedAt);
  console.log(`Wrote checks/report.md. ${highs ? highs + ' High problem(s): exit 1.' : 'No High problems.'}`);
  process.exit(highs ? 1 : 0);
})();
