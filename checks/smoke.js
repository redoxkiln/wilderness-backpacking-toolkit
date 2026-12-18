#!/usr/bin/env node
/* Layer 1 smoke checks for the Wilderness Backpacker Tools site.
   See docs/app-quality-checks.md, sections 1 and 1.4.

   What it does
   - Serves the repo folder itself (no Python needed) unless BASE is given.
   - Finds the pages from the start page's links (index.html), never a hand list.
   - Opens each page at phone (390x844), phone sideways (844x390) and desktop (1280x720),
     each in a fresh browser profile.
   - Loads the sample if the page has one, visits every tab, and on each tab presses every
     button, tries every dropdown option, slider (min/mid/max), checkbox, and clears each
     number box once. Delete buttons go last.
   - After each step it looks for errors and bad readouts (NaN, undefined, ...).
   - Writes checks/report.md, checks/report.json and checks/screens/*.png.
   - Exits 1 if any High check fails, so it can gate a push.

   Run:  node checks/smoke.js            (options: SIZES=phone,desktop PAGES=food ONLY_LOAD=1 BASE=https://...)
   Needs: playwright and axe-core (cd checks && npm install && npx playwright install chromium). */
'use strict';
const fs = require('fs');
const path = require('path');
const http = require('http');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const OUT = __dirname;
const SHOTS = path.join(OUT, 'screens');
const SIZES_ALL = {
  phone: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 3 },
  sideways: { viewport: { width: 844, height: 390 }, isMobile: true, hasTouch: true, deviceScaleFactor: 3 },
  desktop: { viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 },
};
const SIZES = Object.fromEntries(Object.entries(SIZES_ALL).filter(([k]) => !process.env.SIZES || process.env.SIZES.split(',').includes(k)));
const PAGE_TIMEOUT = +(process.env.PAGE_TIMEOUT || 240000);
const MAX_ACTIONS_PER_TAB = +(process.env.MAX_ACTIONS || 60);
const MAX_OPTIONS = 12;
// The tools are desktop-first but must still be usable on a phone (Andrew, 2026-12-12).
// PROFILE=desktop-first (default): phones must be usable (taps >= 32 px, text >= 13 px).
// PROFILE=strict: the playbook's full phone rules (taps >= 44 px, controls/body text >= 15 px).
const STRICT = process.env.PROFILE === 'strict';
const PHONE_RULES = STRICT ? { tap: 44, text: 15, minor: 13 } : { tap: 32, text: 13, minor: 12 };

// Known-good strings that look like bad readouts. Add here rather than loosening the regex.
const ALLOW = [/null and void/i];

const CHECKS = [
  ['errors', 'Script errors', 'High'],
  ['requests', 'Missing files', 'High'],
  ['readouts', 'Bad readouts', 'High'],
  ['panels', 'Panels close', 'High'],
  ['covered', 'Hidden controls', 'High'],
  ['traps', 'Scroll traps', 'High'],
  ['visual', 'Main picture', 'High'],
  ['hscroll', 'Sideways scroll', 'Medium'],
  ['tap', 'Tap size', 'Medium'],
  ['text', 'Text size', 'Medium'],
  ['overlap', 'Overlap/clipped', 'Medium'],
  ['a11y', 'Accessibility', 'Medium'],
  ['stored', 'Saved data', 'Medium'],
  ['speed', 'Speed', 'Low'],
];
const SEV = Object.fromEntries(CHECKS.map(([k, , s]) => [k, s]));
const SEV_RANK = { High: 0, Medium: 1, Low: 2 };

// ---------- static server ----------
function serve() {
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
    '.jpg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.gpx': 'application/gpx+xml' };
  const srv = http.createServer((req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    if (p.endsWith('/')) p += 'index.html';
    const f = path.join(ROOT, p);
    if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream' });
    fs.createReadStream(f).pipe(res);
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)));
}

// ---------- in-page checks (run inside the browser) ----------
function inPageChecks({ phone, allow, screenW, rules }) {
  // On a phone, content wider than the screen widens the layout viewport (innerWidth), so compare
  // with the real screen width instead.
  const vw = screenW, vh = innerHeight * (screenW / innerWidth);
  // checkVisibility also hides things inside closed <details> and display:none ancestors.
  const vis = el => { const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && el.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true }); };
  const label = el => {
    const t = (el.getAttribute('aria-label') || el.innerText || el.value || el.getAttribute('title') || el.name || el.id || el.tagName).trim();
    return el.tagName.toLowerCase() + ' "' + t.replace(/\s+/g, ' ').slice(0, 40) + '"';
  };
  const out = { readouts: [], hscroll: null, tap: [], text: [], overlap: [], clipped: [], traps: [], visual: [] };

  // Bad readouts: whole tokens only, in visible text and in input values.
  const bad = /(^|[\s:=(\[$~+\-])(NaN|undefined|null|-?Infinity|\[object Object\])(?=$|[\s).,;:%\]])/;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walker.nextNode());) {
    const t = n.nodeValue; if (!t || !bad.test(t)) continue;
    const p = n.parentElement; if (!p || !vis(p) || /SCRIPT|STYLE|TEXTAREA/.test(p.tagName)) continue;
    if (allow.some(a => new RegExp(a, 'i').test(t))) continue;
    out.readouts.push(t.trim().replace(/\s+/g, ' ').slice(0, 80));
  }
  document.querySelectorAll('input:not([type=file]):not([type=checkbox]):not([type=radio])').forEach(i => {
    if (vis(i) && bad.test(' ' + i.value + ' ')) out.readouts.push(label(i) + ' shows "' + i.value + '"');
  });

  // Sideways scroll
  const sw = document.documentElement.scrollWidth;
  if (sw > vw + 1) {
    // Report the outermost element that sticks out, which is the one to fix.
    let widest = null;
    for (const e of document.querySelectorAll('body *')) { const r = e.getBoundingClientRect(); if (r.right > vw + 1 && vis(e)) { widest = e; break; } }
    out.hscroll = 'page is ' + sw + ' px wide on a ' + vw + ' px screen' + (widest ? ' (widest: ' + label(widest) + ')' : '') + (phone ? '; a phone will shrink the whole page to fit or make it scroll sideways' : '');
  }

  const interactive = [...document.querySelectorAll('a[href], button, input:not([type=hidden]), select, textarea, [role=button], [role=tab], summary, label.btn')].filter(vis);

  // Tap targets (phone sizes). Inline text links inside a sentence are allowed.
  if (phone) for (const el of interactive) {
    if (el.tagName === 'A' && el.parentElement && /P|LI|SPAN|TD|SMALL|EM/.test(el.parentElement.tagName) && el.parentElement.innerText.trim().length > el.innerText.trim().length + 3) continue;
    if (el.type === 'file' && el.closest('label')) continue; // the label is the target
    let r = el.getBoundingClientRect();
    if ((el.type === 'checkbox' || el.type === 'radio') && el.closest('label')) r = el.closest('label').getBoundingClientRect();
    if (r.width < rules.tap || r.height < rules.tap) out.tap.push(label(el) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
  }

  // Text size
  const seen = new Set();
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = tw.nextNode());) {
    const p = n.parentElement; if (!p || seen.has(p) || !n.nodeValue.trim() || !vis(p)) continue; seen.add(p);
    if (/SCRIPT|STYLE|OPTION/.test(p.tagName)) continue;
    const fs = parseFloat(getComputedStyle(p).fontSize);
    const isControl = !!p.closest('button, select, input, label, a, th, td, p, li');
    const min = phone ? (isControl ? rules.text : rules.minor) : 13;
    if (fs < min) out.text.push(Math.round(fs * 10) / 10 + 'px: "' + n.nodeValue.trim().replace(/\s+/g, ' ').slice(0, 30) + '"');
  }
  for (const el of interactive) if (el.tagName === 'INPUT' || el.tagName === 'SELECT' || el.tagName === 'TEXTAREA') {
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < (phone ? rules.text : 13)) out.text.push(Math.round(fs * 10) / 10 + 'px: ' + label(el));
  }

  // Clipped labels
  document.querySelectorAll('body *').forEach(e => {
    if (!vis(e) || !e.innerText || e.children.length > 3) return;
    const s = getComputedStyle(e);
    if ((s.overflow === 'hidden' || s.overflowX === 'hidden' || s.textOverflow === 'ellipsis') && e.scrollWidth > e.clientWidth + 1)
      out.clipped.push(label(e));
  });

  // Overlapping text boxes (leaf text elements on screen)
  const floating = e => { for (let a = e; a && a !== document.body; a = a.parentElement) { const p = getComputedStyle(a).position; if (p === 'fixed' || p === 'sticky') return true; } return false; };
  const leaves = [...seen].filter(e => !floating(e) && e.getBoundingClientRect().bottom > 0 && e.getBoundingClientRect().top < vh * 3).slice(0, 500);
  const boxes = leaves.map(e => [e, [...e.getClientRects()]]);
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const [a, ra] = boxes[i], [b, rb] = boxes[j];
    if (a.contains(b) || b.contains(a)) continue;
    const hit = ra.some(x => rb.some(y => Math.min(x.right, y.right) - Math.max(x.left, y.left) > 3 && Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top) > 3));
    if (hit && out.overlap.length < 20) out.overlap.push(label(a) + ' overlaps ' + label(b));
  }

  // Scroll traps (phone): big areas that block page scrolling, or tall fixed-height inner scrollers.
  if (phone) document.querySelectorAll('body *').forEach(e => {
    if (!vis(e)) return; const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    const big = r.width > vw * 0.6 && r.height > vh * 0.4;
    if (!big) return;
    if (s.touchAction === 'none') out.traps.push(label(e) + ' blocks swipes (touch-action:none)');
    if (/contain|none/.test(s.overscrollBehaviorY) && e !== document.body && e !== document.documentElement) out.traps.push(label(e) + ' stops scroll chaining (overscroll-behavior)');
    if (/auto|scroll/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 20) out.traps.push(label(e) + ' is a ' + Math.round(r.height) + ' px tall inner scroller');
  });

  // Main picture: canvas / svg / map containers
  document.querySelectorAll('canvas, svg, .leaflet-container, img').forEach(e => {
    if (!vis(e)) return; const r = e.getBoundingClientRect();
    if (e.tagName === 'svg' && r.width < 120) return; // icons
    if (e.tagName === 'IMG') { if (!e.complete || e.naturalWidth === 0) out.visual.push('image did not load: ' + (e.getAttribute('src') || '')); return; }
    if (phone && r.width < vw * 0.4 && r.height > 100) out.visual.push(label(e) + ' is only ' + Math.round(r.width) + ' px wide');
    if (e.tagName === 'CANVAS') { try { const c = e.getContext('2d'); const d = c && c.getImageData(0, 0, e.width, e.height).data;
      if (d) { let same = true; for (let i = 4; i < d.length; i += 4 * 97) if (d[i] !== d[0] || d[i + 1] !== d[1] || d[i + 2] !== d[2]) { same = false; break; } if (same) out.visual.push('canvas is blank'); } } catch (e) {} }
  });
  return out;
}

// ---------- helpers ----------
const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40);
const uniq = a => [...new Set(a)];
async function settle(page) {
  await page.waitForLoadState('domcontentloaded').catch(() => {});
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))).catch(() => {});
}

async function discoverPages(browser, base) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  await page.goto(base);
  const links = await page.$$eval('a[href]', as => as.map(a => ({ href: a.href, text: a.innerText.trim() })));
  await ctx.close();
  const origin = new URL(base).origin;
  const pages = [{ name: 'start-page', url: base }];
  for (const l of links) {
    const u = new URL(l.href); u.hash = '';
    // Only pages of this site: same origin and inside the start page's folder (not the owner's main site).
    if (u.origin !== origin || !u.pathname.startsWith(new URL(base).pathname) || !/\.html?$|\/$/.test(u.pathname)) continue;
    if (pages.some(p => p.url === u.href)) continue;
    pages.push({ name: slug(path.basename(u.pathname, '.html')) || 'page', url: u.href });
  }
  return pages;
}

// Find the elements that switch sections: buttons inside a <nav> or a tablist.
async function tabNames(page) {
  return page.$$eval('nav button, [role=tablist] [role=tab], nav [role=tab]', bs =>
    bs.filter(b => b.offsetParent !== null).map(b => b.innerText.trim()).filter(Boolean));
}
async function clickTab(page, name) {
  const loc = page.locator('nav button, [role=tablist] [role=tab], nav [role=tab]').filter({ hasText: name }).first();
  await loc.scrollIntoViewIfNeeded().catch(() => {});
  await loc.click({ timeout: 5000 });
  await settle(page);
}

// Is the centre of the element covered by something else (sticky header, bottom bar)?
async function coveredBy(handle) {
  return handle.evaluate(el => {
    el.scrollIntoView({ block: 'center', inline: 'center' });
    const r = el.getBoundingClientRect(); if (!r.width) return null;
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) return null;
    const top = document.elementFromPoint(x, y);
    if (!top || top === el || el.contains(top) || top.contains(el) || (el.labels && [...el.labels].some(l => l.contains(top)))) return null;
    return (top.tagName.toLowerCase() + (top.className ? '.' + String(top.className).split(' ')[0] : '') + ' "' + (top.innerText || '').trim().slice(0, 25) + '"');
  }).catch(() => null);
}

async function describe(h) {
  return h.evaluate(el => {
    const t = (el.getAttribute('aria-label') || el.innerText || el.value || el.title || el.name || '').trim().replace(/\s+/g, ' ').slice(0, 40);
    return el.tagName.toLowerCase() + (el.type && el.tagName === 'INPUT' ? '[' + el.type + ']' : '') + ' "' + t + '"';
  }).catch(() => '?');
}

const DIALOG_SEL = 'dialog[open], [role=dialog], [aria-modal=true], .modal, .overlay, .drawer, .toast-modal';
async function openDialogs(page) {
  return page.$$eval(DIALOG_SEL, ds => ds.filter(d => { const r = d.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(d).display !== 'none'; }).length).catch(() => 0);
}

// Open dialog: try Escape, then a close button, then a tap outside. Re-open between tries is not
// generic, so we record which way finally closed it.
async function closeDialog(page, sizeIsTouch) {
  const ways = [];
  await page.keyboard.press('Escape'); await settle(page);
  if (!(await openDialogs(page))) return { closed: true, by: 'Escape' };
  ways.push('Escape');
  const btn = page.locator(DIALOG_SEL).locator('button, [role=button]').filter({ hasText: /close|cancel|done|no thanks|×|✕|ok/i }).first();
  if (await btn.count()) { await btn.click({ timeout: 3000 }).catch(() => {}); await settle(page); if (!(await openDialogs(page))) return { closed: true, by: 'close button', failed: ways }; }
  ways.push('close button');
  const vp = page.viewportSize();
  if (sizeIsTouch) await page.touchscreen.tap(5, vp.height - 5).catch(() => {}); else await page.mouse.click(5, vp.height - 5);
  await settle(page);
  if (!(await openDialogs(page))) return { closed: true, by: 'tap outside', failed: ways };
  ways.push('tap outside');
  return { closed: false, failed: ways };
}

// ---------- one page at one size ----------
async function runOne(browser, pg, sizeName, axeSource) {
  const size = SIZES[sizeName];
  const phone = sizeName !== 'desktop';
  const ctx = await browser.newContext({ ...size, reducedMotion: 'reduce' });
  const page = await ctx.newPage();
  const R = { page: pg.name, size: sizeName, url: pg.url, fails: {}, notes: [], tabs: [], shots: [], actions: 0, alerts: [] };
  // Each distinct finding is kept once, with the step where it was first seen.
  const seenMsg = {};
  const fail = (k, msg, where) => { const key = k + '|' + msg; if (seenMsg[key]) return; seenMsg[key] = 1;
    (R.fails[k] = R.fails[k] || []).push(msg + (where ? '  (first seen: ' + where + ')' : '')); };
  let where = 'load';

  page.on('console', m => { if (m.type() === 'error') fail('errors', 'console: ' + m.text().slice(0, 200), where); });
  page.on('pageerror', e => fail('errors', 'page error: ' + String(e.message).slice(0, 200), where));
  page.on('requestfailed', r => { if (!/^data:|^blob:/.test(r.url())) fail('requests', r.url() + ' (' + (r.failure() || {}).errorText + ')', where); });
  page.on('response', r => { if (r.status() >= 400) fail('requests', r.status() + ' ' + r.url(), where); });
  page.on('dialog', d => { R.alerts.push('[' + where + '] ' + d.type() + ': ' + d.message().slice(0, 100)); d.type() === 'beforeunload' ? d.dismiss() : d.accept(); });
  page.on('popup', p => p.close().catch(() => {}));
  page.on('filechooser', () => {});
  await page.addInitScript(() => {
    window.print = () => console.log('[smoke] print() called');
    window.__long = [];
    try { new PerformanceObserver(l => l.getEntries().forEach(e => window.__long.push(Math.round(e.duration)))).observe({ type: 'longtask', buffered: true }); } catch (e) {}
  });

  const check = async (tag) => {
    const res = await page.evaluate(inPageChecks, { phone, allow: ALLOW.map(r => r.source), screenW: size.viewport.width, rules: PHONE_RULES }).catch(e => ({ err: e.message }));
    if (res.err) return R.notes.push('check failed at ' + tag + ': ' + res.err);
    res.readouts.forEach(x => fail('readouts', x, tag));
    if (res.hscroll) fail('hscroll', res.hscroll, tag);
    R.wide = !!res.hscroll;
    res.tap.forEach(x => fail('tap', x, tag));
    res.text.forEach(x => fail('text', x, tag));
    res.overlap.forEach(x => fail('overlap', x, tag));
    res.clipped.forEach(x => fail('overlap', 'cut off: ' + x, tag));
    if (res.wide) R.wide = true;
    res.traps.forEach(x => fail('traps', x, tag));
    res.visual.forEach(x => fail('visual', x, tag));
  };
  const shot = async (name, full) => {
    const f = `${pg.name}-${name}-${sizeName}.png`.replace(/--+/g, '-');
    await page.screenshot({ path: path.join(SHOTS, f), fullPage: !!full }).catch(() => {});
    R.shots.push(f); return f;
  };
  const axe = async (tag) => {
    if (!axeSource) return;
    await page.addScriptTag({ content: axeSource }).catch(() => {});
    const v = await page.evaluate(async () => {
      const r = await window.axe.run(document, { resultTypes: ['violations'] });
      return r.violations.filter(x => x.impact === 'serious' || x.impact === 'critical').map(x => x.id + ' (' + x.nodes.length + ')');
    }).catch(e => ['axe failed: ' + e.message]);
    if (v.length) fail('a11y', v.join(', '), tag);
  };

  const work = (async () => {
    const t0 = Date.now();
    await page.goto(pg.url, { waitUntil: 'load' });
    await settle(page);
    R.loadMs = Date.now() - t0;
    await check('load');
    await shot('first-visit');

    // Main action: load the sample, if the page has one.
    const sample = page.getByRole('button', { name: /sample|example|try this/i }).first();
    if (await sample.count() && await sample.isVisible()) {
      where = 'load sample';
      const cov = await coveredBy(await sample.elementHandle());
      if (cov) fail('covered', 'sample button is under ' + cov, where);
      const t1 = Date.now();
      await sample.click({ timeout: 5000 }).catch(e => fail('covered', 'could not press sample button: ' + e.message.split('\n')[0], where));
      await settle(page);
      R.mainActionMs = Date.now() - t1;
      await check(where);
    }
    if (process.env.ONLY_LOAD) return;

    const tabs = (await tabNames(page)).length ? await tabNames(page) : ['(single page)'];
    for (const tab of tabs) {
      where = tab;
      if (tab !== '(single page)') {
        try { await clickTab(page, tab); } catch (e) { fail('covered', 'could not open tab "' + tab + '": ' + e.message.split('\n')[0], tab); continue; }
      }
      R.tabs.push(tab);
      if (await page.getByRole('button', { name: /clear|reset|start over|new trip|delete my/i }).count().catch(() => 0)) R.hasClear = true;
      await page.evaluate(() => scrollTo(0, 0));
      await check(tab);
      await shot(slug(tab) || 'page', false);
      await shot(slug(tab) + '-full', true);
      if (sizeName !== 'sideways') await axe(tab);
      let n = 0;

      // Dropdowns: every option (capped), then back to the first one.
      for (const s of await page.$$('main select, body > select, section select, select')) {
        if (n >= MAX_ACTIONS_PER_TAB) break;
        if (!(await s.isVisible().catch(() => false))) continue;
        const desc = await describe(s);
        const cov = await coveredBy(s); if (cov) fail('covered', desc + ' is under ' + cov, tab);
        const vals = (await s.$$eval('option', os => os.map(o => o.value)).catch(() => [])).slice(0, MAX_OPTIONS);
        const orig = await s.inputValue().catch(() => null);
        for (const v of vals) { where = tab + ' › ' + desc + ' = ' + v; await s.selectOption(v).catch(() => {}); await settle(page); n++; await check(where); if (!(await s.isVisible().catch(() => false))) break; }
        if (orig !== null) await s.selectOption(orig).catch(() => {});
        where = tab;
      }
      // Sliders: min / mid / max
      for (const r of await page.$$('input[type=range]')) {
        if (!(await r.isVisible().catch(() => false))) continue;
        const desc = await describe(r);
        for (const pos of ['min', 'mid', 'max']) {
          where = tab + ' › ' + desc + ' at ' + pos;
          await r.evaluate((el, pos) => { const lo = +el.min || 0, hi = +(el.max || 100); el.value = pos === 'min' ? lo : pos === 'max' ? hi : (lo + hi) / 2; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); }, pos);
          await settle(page); n++; await check(where);
        }
      }
      // Checkboxes: on and off again
      for (const c of await page.$$('input[type=checkbox]')) {
        if (n >= MAX_ACTIONS_PER_TAB) break;
        if (!(await c.isVisible().catch(() => false))) continue;
        const desc = await describe(c); where = tab + ' › tick ' + desc;
        const cov = await coveredBy(c); if (cov) fail('covered', desc + ' is under ' + cov, tab);
        await c.click({ timeout: 3000 }).catch(() => {}); await settle(page); await check(where);
        await c.click({ timeout: 3000 }).catch(() => {}); await settle(page); n++;
      }
      // Number boxes: clear once (people do this while typing), check the readouts, then put it back.
      for (const i of (await page.$$('input[type=number]')).slice(0, 15)) {
        if (n >= MAX_ACTIONS_PER_TAB) break;
        if (!(await i.isVisible().catch(() => false))) continue;
        const desc = await describe(i); where = tab + ' › empty ' + desc;
        const orig = await i.inputValue().catch(() => '');
        await i.fill('').catch(() => {}); await i.dispatchEvent('change').catch(() => {}); await settle(page); await check(where);
        const again = await i.isVisible().catch(() => false);
        if (again) { await i.fill(orig).catch(() => {}); await i.dispatchEvent('change').catch(() => {}); await settle(page); }
        n++;
      }
      // Buttons: everything except tabs, file pickers and links away. Deletes go last.
      const btnSel = 'main button, section button, [role=button], main summary';
      const labels = await page.$$eval(btnSel, bs => bs.filter(b => b.offsetParent !== null && !b.closest('nav')).map(b => (b.innerText || b.getAttribute('aria-label') || b.title || '').trim()));
      const ordered = uniq(labels).filter(Boolean).sort((a, b) => (/delete|remove|clear|reset|untick|start over|new trip|^×$|^✕$/i.test(a) ? 1 : 0) - (/delete|remove|clear|reset|untick|start over|new trip|^×$|^✕$/i.test(b) ? 1 : 0));
      for (const text of ordered) {
        if (n >= MAX_ACTIONS_PER_TAB) break;
        const loc = page.locator(btnSel).filter({ hasText: text }).first();
        if (!(await loc.count()) || !(await loc.isVisible().catch(() => false))) continue;
        const h = await loc.elementHandle(); const desc = await describe(h);
        where = tab + ' › ' + desc;
        const cov = await coveredBy(h); if (cov) { fail('covered', desc + ' is under ' + cov, tab); continue; }
        const before = await openDialogs(page);
        const t1 = Date.now();
        let clickFailed = false;
        await loc.click({ timeout: 4000 }).catch(e => { clickFailed = true;
          const why = (e.message.match(/- (<.*intercepts pointer events)/) || [, e.message.split('\n')[0]])[1];
          if (R.wide && phone) R.notes.push('could not press ' + desc + ' on the ' + tab + ' tab while the page was too wide (' + why + ')');
          else fail('covered', 'could not press ' + desc + ': ' + why, tab); });
        await settle(page); n++;
        if (!clickFailed && Date.now() - t1 > 2000) fail('speed', desc + ' took ' + (Date.now() - t1) + ' ms', tab);
        if (page.url().split('#')[0] !== pg.url.split('#')[0]) { R.notes.push(desc + ' leaves the page'); await page.goBack().catch(() => {}); await settle(page); continue; }
        await check(where);
        if ((await openDialogs(page)) > before) {
          await shot(slug(tab + '-' + text) + '-dialog');
          const c = await closeDialog(page, phone);
          if (!c.closed) fail('panels', desc + ' opened a panel that would not close by ' + c.failed.join(', '), tab);
          else if (c.failed && c.failed.length) fail('panels', desc + ' panel closes by ' + c.by + ' but not by ' + c.failed.join(' or '), tab);
        }
        // Get back to the tab we're testing if the button switched sections.
        if (tab !== '(single page)') { const active = await page.$$eval('nav button.on, nav button[aria-selected=true], nav button.active, nav [aria-current]', b => b.map(x => x.innerText.trim())).catch(() => []); if (active.length && !active.includes(tab)) await clickTab(page, tab).catch(() => {}); }
      }
      R.actions += n;
    }
    where = 'end';
    const long = await page.evaluate(() => window.__long || []).catch(() => []);
    const worst = long.length ? Math.max(...long) : 0;
    if (worst > 200) fail('speed', long.filter(x => x > 200).length + ' freezes over 200 ms (worst ' + worst + ' ms)', 'whole run');
    if (R.mainActionMs > 2000) fail('speed', 'loading the sample took ' + R.mainActionMs + ' ms', 'load sample');
    const keys = await page.evaluate(() => Object.keys(localStorage)).catch(() => []);
    R.storedKeys = keys;
    if (keys.length) {
      const hasClear = R.hasClear || await page.getByRole('button', { name: /clear|reset|start over|new trip|delete my/i }).count().catch(() => 0);
      R.notes.push('saves in this browser: ' + keys.join(', ') + (hasClear ? '' : ' (no clear button found)'));
      if (!hasClear) fail('stored', 'saves ' + keys.join(', ') + ' with no visible clear/reset button', 'end');
    }
  })();

  let timer;
  try {
    await Promise.race([work, new Promise((_, rej) => { timer = setTimeout(() => rej(new Error('timed out after ' + PAGE_TIMEOUT / 1000 + ' s')), PAGE_TIMEOUT); })]);
  } catch (e) {
    fail('errors', 'harness: ' + e.message.split('\n')[0], where);
    await shot('timeout');
  }
  clearTimeout(timer);
  await ctx.close().catch(() => {});
  for (const k of Object.keys(R.fails)) R.fails[k] = uniq(R.fails[k]);
  return R;
}

// ---------- report ----------
function plain(k, n) {
  return {
    errors: 'the page threw script errors', requests: 'a file the page needs is missing', readouts: 'a number shows as NaN/undefined/null',
    panels: 'a pop-up panel would not close every way', covered: 'a control is hidden under something else', traps: 'a big area can trap scrolling on a phone',
    visual: 'a picture or image is blank, missing or tiny', hscroll: 'the page scrolls sideways', tap: 'buttons or boxes are smaller than a fingertip (' + PHONE_RULES.tap + ' px)',
    text: 'some text is too small to read comfortably', overlap: 'some text overlaps or is cut off', a11y: 'accessibility problems (labels, contrast)',
    stored: 'saved data with no way to clear it', speed: 'something was slow or froze',
  }[k];
}
function writeReport(results, prev) {
  const rows = [];
  const top = [];
  const sevOf = (k, size) => (!STRICT && size !== 'desktop' && SEV[k] === 'Medium') ? 'Low' : SEV[k];
  for (const r of results) for (const [k, list] of Object.entries(r.fails)) top.push({ sev: sevOf(k, r.size), k, page: r.page, size: r.size, n: list.length, first: list[0] });
  top.sort((a, b) => SEV_RANK[a.sev] - SEV_RANK[b.sev] || b.n - a.n);
  const key = x => x.page + '|' + x.size + '|' + x.k;
  const prevKeys = new Set((prev && prev.results || []).flatMap(r => Object.keys(r.fails).map(k => r.page + '|' + r.size + '|' + k)));
  const nowKeys = new Set(top.map(key));
  const highs = top.filter(t => t.sev === 'High').length;

  let md = '# Smoke check report\n\n';
  md += `Run ${new Date().toISOString().slice(0, 16).replace('T', ' ')} UTC against ${results[0] ? new URL(results[0].url).origin : ''}. `;
  md += `Profile: ${STRICT ? 'strict (full phone rules)' : 'desktop-first (desktop is primary; phones must be usable)'}. ${results.length} page x size runs, ${results.reduce((a, r) => a + r.actions, 0)} control actions. `;
  md += highs ? `**${highs} High failures.**\n\n` : '**No High failures.**\n\n';
  if (prev) {
    const added = [...nowKeys].filter(k => !prevKeys.has(k)), fixed = [...prevKeys].filter(k => !nowKeys.has(k));
    md += `Since last run: ${added.length} new, ${fixed.length} fixed.` + (added.length ? ' New: ' + added.join(', ') + '.' : '') + (fixed.length ? ' Fixed: ' + fixed.join(', ') + '.' : '') + '\n\n';
  }
  md += '## Top problems\n\n';
  const grouped = {};
  for (const t of top) { const g = t.sev + '|' + t.page + '|' + t.k; (grouped[g] = grouped[g] || { ...t, sizes: [] }).sizes.push(t.size); }
  Object.values(grouped).slice(0, 15).forEach((t, i) => { md += `${i + 1}. **${t.sev}** · ${t.page} (${t.sizes.join(', ')}): ${plain(t.k)}. Example: ${t.first.replace(/\|/g, '/')}\n`; });
  if (!top.length) md += 'None.\n';
  md += '\n## Pass/fail sheet\n\n| Page | Size | ' + CHECKS.map(c => c[1]).join(' | ') + ' |\n|---|---|' + CHECKS.map(() => '---').join('|') + '|\n';
  for (const r of results) md += `| ${r.page} | ${r.size} | ` + CHECKS.map(([k]) => r.fails[k] ? '❌ ' + r.fails[k].length : '✅').join(' | ') + ' |\n';
  md += '\nHigh: script errors, missing files, bad readouts, panels, hidden controls, scroll traps, main picture (any size). Medium: the rest on desktop' + (STRICT ? ' and phones' : '; on phones these count as Low') + '. Speed is Low. Numbers are how many distinct findings.\n';
  md += '\n## Details\n\n';
  for (const r of results) {
    md += `### ${r.page} · ${r.size}\n\nTabs visited: ${r.tabs.join(', ') || '(none)'}. Load ${r.loadMs} ms` + (r.mainActionMs != null ? `, sample ${r.mainActionMs} ms` : '') + `. Screenshots: ${r.shots.slice(0, 3).map(s => '`screens/' + s + '`').join(', ')}${r.shots.length > 3 ? ' and ' + (r.shots.length - 3) + ' more' : ''}.\n\n`;
    for (const [k, list] of Object.entries(r.fails)) { md += `- **${SEV[k]} ${CHECKS.find(c => c[0] === k)[1]}** (${list.length})\n`; list.slice(0, 8).forEach(x => md += `  - ${x.replace(/\|/g, '/')}\n`); if (list.length > 8) md += `  - ...and ${list.length - 8} more (see report.json)\n`; }
    r.notes.forEach(x => md += `- Note: ${x}\n`);
    if (r.alerts.length) md += `- Pop-up messages seen: ${r.alerts.length} (first: ${r.alerts[0].replace(/\|/g, '/')})\n`;
    md += '\n';
  }
  md += '## Not checked automatically\n\n- Results below the fold and "does it look good" are judged from the screenshots (see `visual-review.md`).\n- Browser zoom 125% and tablet sizes.\n- 4x CPU throttle.\n- The route planner\'s `map.html` is built on the owner\'s PC from the map area, so it is not on the site and is not covered here.\n';
  fs.writeFileSync(path.join(OUT, 'report.md'), md);
  fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify({ when: new Date().toISOString(), results }, null, 1));
  return highs;
}

(async () => {
  fs.mkdirSync(SHOTS, { recursive: true });
  for (const f of fs.readdirSync(SHOTS)) if (f.endsWith('.png')) fs.unlinkSync(path.join(SHOTS, f));
  let prev = null; try { prev = JSON.parse(fs.readFileSync(path.join(OUT, 'report.json'), 'utf8')); } catch (e) {}
  let axeSource = null; try { axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch (e) { console.warn('axe-core not found; skipping accessibility check'); }
  let srv = null, base = process.env.BASE;
  if (!base) { srv = await serve(); base = `http://127.0.0.1:${srv.address().port}/`; }
  const browser = await chromium.launch();
  let pages = await discoverPages(browser, base);
  if (process.env.PAGES) pages = pages.filter(p => process.env.PAGES.split(',').some(x => p.name.includes(x)));
  console.log('Pages:', pages.map(p => p.name).join(', '));
  const results = [];
  for (const pg of pages) for (const s of Object.keys(SIZES)) {
    process.stdout.write(`${pg.name} @ ${s} ... `);
    const r = await runOne(browser, pg, s, axeSource);
    console.log(Object.keys(r.fails).length ? 'fails: ' + Object.keys(r.fails).join(', ') : 'ok', `(${r.actions} actions)`);
    results.push(r);
  }
  await browser.close(); if (srv) srv.close();
  const highs = writeReport(results, prev);
  console.log(`\nWrote checks/report.md. ${highs} High failure(s).`);
  process.exit(highs ? 1 : 0);
})();
