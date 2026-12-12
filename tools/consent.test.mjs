// Exercises the generated consent gate. The one thing that matters here is
// that nothing is fetched from Google until a visitor has agreed to it, which
// is what POPIA section 69 asks for and what a check on the markup alone
// cannot tell you.
//
//   node tools/consent.test.mjs
//
// It pulls the three generated scripts straight out of index.html and runs
// them in a stub DOM, so it tests what the site actually ships.
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const page = readFileSync(join(ROOT, 'index.html'), 'utf8');

function script(name) {
  const a = page.indexOf(`<!-- CHROME:${name}:START`);
  const b = page.indexOf(`<!-- CHROME:${name}:END`);
  if (a < 0 || b < 0) throw new Error(`index.html has no CHROME:${name} block`);
  const block = page.slice(a, b);
  const parts = [...block.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  if (!parts.length) throw new Error(`CHROME:${name} holds no script`);
  return parts.join('\n');
}

const SCRIPTS = { analytics: script('ANALYTICS'), consent: script('CONSENT') };
function el(id) {
  const classes = new Set(['translate-y-full']);
  return {
    id, hidden: true, checked: false, textContent: '', offsetHeight: 120,
    listeners: {},
    classList: {
      add: (c) => classes.add(c),
      remove: (c) => classes.delete(c),
      contains: (c) => classes.has(c),
      toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)),
    },
    setAttribute() {}, getAttribute: () => null, querySelector: () => null,
    addEventListener(ev, fn) { (this.listeners[ev] ||= []).push(fn); },
    click() { (this.listeners.click || []).forEach((f) => f({ target: this })); },
  };
}

function makeWorld({ stored = null, webdriver = false, ua = 'Mozilla/5.0 (Macintosh) Chrome/131' } = {}) {
  const nodes = {};
  for (const id of ['cookie-banner', 'consent-accept', 'consent-decline',
                    'consent-settings-btn', 'consent-settings', 'consent-analytics']) {
    nodes[id] = el(id);
  }
  const appended = [];
  const store = new Map(stored === null ? [] : [['unicon_consent', stored]]);
  const timers = [];
  const win = {
    dataLayer: undefined,
    navigator: { userAgent: ua, webdriver },
    location: { href: 'https://www.uniconsa.co.za/', pathname: '/' },
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, v),
    },
    document: {
      referrer: 'https://www.google.com/',
      title: 'Unicon',
      head: { appendChild: (n) => appended.push(n) },
      documentElement: { style: { setProperty() {} }, setAttribute() {} },
      createElement: () => ({ set src(v) { this._src = v; }, get src() { return this._src; } }),
      getElementById: (id) => nodes[id] || null,
      addEventListener() {},
    },
    addEventListener() {},
    setTimeout: (fn) => { timers.push(fn); return timers.length; },
  };
  win.window = win;
  const ctx = vm.createContext(win);
  for (const name of ['analytics', 'consent']) {
    vm.runInContext(SCRIPTS[name], ctx);
  }
  return { win, nodes, appended, store, timers, loaded: () => appended.filter((n) => /gtag\/js/.test(n.src || '')) };
}

// 1. A fresh visitor: consent defaults queued, nothing fetched, banner shown.
{
  const w = makeWorld();
  assert.equal(w.loaded().length, 0, 'gtag.js must not load before consent');
  const def = w.win.dataLayer.find((a) => a[0] === 'consent' && a[1] === 'default');
  assert.ok(def, 'Consent Mode v2 defaults must be pushed first');
  for (const k of ['ad_storage', 'ad_user_data', 'ad_personalization', 'analytics_storage']) {
    assert.equal(def[2][k], 'denied', `${k} must default to denied`);
  }
  assert.equal(w.timers.length, 1, 'the banner is scheduled to open');
  console.log('  ok  fresh visit: everything denied, nothing fetched');
}

// 2. A key event before a choice is queued, not sent, and replayed on accept.
{
  const w = makeWorld();
  w.win.gtag('event', 'contact_click', { method: 'phone' });
  assert.equal(w.loaded().length, 0, 'a key event must not pull in gtag.js');
  w.nodes['consent-accept'].click();
  assert.equal(w.loaded().length, 1, 'accepting loads gtag.js once');
  assert.equal(w.store.get('unicon_consent'), 'granted');
  const upd = w.win.dataLayer.find((a) => a[0] === 'consent' && a[1] === 'update');
  assert.equal(upd[2].analytics_storage, 'granted');
  const names = w.win.dataLayer.map((a) => a[1]);
  assert.ok(names.includes('page_view'), 'the page_view is sent on acceptance');
  assert.ok(w.win.dataLayer.some((a) => a[1] === 'contact_click'),
            'the queued key event is replayed');
  console.log('  ok  accept: loads once, replays the queue, page_view sent');
}

// 3. Declining fetches nothing, ever, and drops the queue.
{
  const w = makeWorld();
  w.win.gtag('event', 'form_start', {});
  w.nodes['consent-decline'].click();
  assert.equal(w.store.get('unicon_consent'), 'denied');
  assert.equal(w.loaded().length, 0, 'declining must fetch nothing');
  w.win.gtag('event', 'generate_lead', {});
  assert.equal(w.loaded().length, 0, 'a later key event must still fetch nothing');
  assert.ok(!w.win.dataLayer.some((a) => a && a[1] === 'generate_lead'),
            'events after a decline are not recorded');
  console.log('  ok  decline: nothing fetched then or later');
}

// 4. A returning visitor who accepted is loaded straight away, with no banner.
{
  const w = makeWorld({ stored: 'granted' });
  assert.equal(w.loaded().length, 1, 'stored consent loads gtag.js');
  assert.equal(w.timers.length, 0, 'and does not ask again');
  console.log('  ok  returning visitor: loaded, not asked again');
}

// 5. A returning visitor who declined stays unloaded and unasked.
{
  const w = makeWorld({ stored: 'denied' });
  assert.equal(w.loaded().length, 0);
  assert.equal(w.timers.length, 0, 'a declined visitor is not nagged');
  console.log('  ok  declined visitor: still nothing, not asked again');
}

// 6. A driver-controlled browser is refused even with consent stored.
{
  const w = makeWorld({ stored: 'granted', webdriver: true });
  assert.equal(w.loaded().length, 0, 'webdriver must never load GA');
  console.log('  ok  webdriver: refused despite stored consent');
}
{
  const w = makeWorld({ stored: 'granted', ua: 'Mozilla/5.0 HeadlessChrome/131' });
  assert.equal(w.loaded().length, 0, 'a headless UA must never load GA');
  console.log('  ok  headless UA: refused despite stored consent');
}

// 7. Settings open: the checkbox is the answer, not the button's wording.
{
  const w = makeWorld();
  w.nodes['consent-settings-btn'].click();          // reveals the panel
  assert.equal(w.nodes['consent-settings'].hidden, false);
  w.nodes['consent-analytics'].checked = false;
  w.nodes['consent-accept'].click();                // "Save choices" with it off
  assert.equal(w.store.get('unicon_consent'), 'denied');
  assert.equal(w.loaded().length, 0, 'saving with analytics off must not load GA');
  console.log('  ok  settings: unticked analytics saves as declined');
}
{
  const w = makeWorld();
  w.nodes['consent-settings-btn'].click();
  w.nodes['consent-analytics'].checked = true;
  w.nodes['consent-accept'].click();
  assert.equal(w.store.get('unicon_consent'), 'granted');
  assert.equal(w.loaded().length, 1);
  console.log('  ok  settings: ticked analytics saves as granted');
}

console.log('\nall consent-gate assertions passed');
