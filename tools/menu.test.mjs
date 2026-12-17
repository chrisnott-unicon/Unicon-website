// Exercises the mobile drawer, on two fronts.
//
//   node tools/menu.test.mjs
//
// First the structure, across every generated page. The drawer spent a long
// time broken because it sat inside nav#navbar, which carries backdrop-blur.
// An element with backdrop-filter becomes the containing block for its fixed
// descendants, so inset-y-0 resolved against the 70px header and the panel
// opened as a 320 by 144 box over its own close button. Nothing in the
// markup looked wrong, and the bug survived a check that confirmed the
// hamburger was visible at every width without once opening it.
//
// So the first half of this file asserts the cause rather than the symptom:
// the drawer is a child of body, and nothing between it and body carries a
// class that would make a containing block. That is the assertion that would
// have caught it.
//
// Measuring the open panel's height needs a real browser and CI has none, so
// the height is checked by hand with Playwright at 390x844 before a deploy.
// The structural half below is the part that runs on every push.
//
// Then the behaviour, in a stub DOM, from the script the site actually
// ships: opening, closing by each route, the scroll lock, the backdrop and
// aria-expanded.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, dirname, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');

function pages(dir = ROOT, out = []) {
  for (const name of readdirSync(dir)) {
    if (name === '.git' || name === 'node_modules') continue;
    const p = join(dir, name);
    if (statSync(p).isDirectory()) pages(p, out);
    else if (name.endsWith('.html')) out.push(p);
  }
  return out;
}

// Classes that create a containing block for a fixed descendant, or that
// would clip one. Tailwind spells them this way.
const TRAPS = /\b(backdrop-blur|backdrop-filter|blur-|filter\b|transform\b|translate-|scale-|rotate-|perspective|contain-)/;

let checked = 0;
for (const file of pages()) {
  const html = readFileSync(file, 'utf8');
  const at = html.indexOf('id="mobile-menu"');
  if (at < 0) continue;
  checked += 1;
  const where = relative(ROOT, file);

  const nav = html.match(/<nav id="navbar"[\s\S]*?<\/nav>/);
  assert.ok(
    !(nav && nav[0].includes('id="mobile-menu"')),
    `${where}: the drawer is inside <nav>, which carries backdrop-blur. ` +
    `It must be a sibling, or it opens sized to the header.`,
  );

  // Walk the open tags between <body> and the drawer; any still unclosed is
  // an ancestor of it.
  const between = html.slice(html.indexOf('<body'), at);
  const stack = [];
  for (const m of between.matchAll(/<(\/?)(div|main|section|header|article|aside|nav|form)\b([^>]*)>/g)) {
    if (m[1]) stack.pop();
    else if (!m[3].endsWith('/')) stack.push(m[0]);
  }
  for (const tag of stack) {
    assert.ok(
      !TRAPS.test(tag),
      `${where}: the drawer sits inside ${tag.slice(0, 90)}, whose classes make ` +
      `it the containing block for a fixed child. The panel will not fill the viewport.`,
    );
  }

  // One script works the drawer, and it is the shared one. projects.html
  // carried a second, private toggle for a while; with both installed each
  // click ran both handlers and the panel opened and shut in the same tick.
  const blocks = [...html.matchAll(/<!-- CHROME:MENU:START[\s\S]*?<!-- CHROME:MENU:END -->/g)];
  assert.equal(
    blocks.length, 1,
    `${where}: expected exactly one CHROME:MENU block, found ${blocks.length}. ` +
    `A page with the drawer markup and no script cannot open it.`,
  );
  const outside = html.replace(blocks[0][0], '');
  assert.ok(
    !/getElementById\(['"]mobile-menu-btn['"]\)/.test(outside),
    `${where}: a second script outside the CHROME:MENU block reaches for ` +
    `mobile-menu-btn. Two toggles on one button cancel each other.`,
  );
}
assert.ok(checked > 0, 'no page carried a drawer - the selector is wrong');
console.log(`  ok  drawer is a free-standing child of body, worked by one script, on ${checked} page(s)`);

// ------------------------------------------------------------- behaviour
const page = readFileSync(join(ROOT, 'index.html'), 'utf8');
const a = page.indexOf('<!-- CHROME:MENU:START');
const b = page.indexOf('<!-- CHROME:MENU:END');
assert.ok(a >= 0 && b >= 0, 'index.html has no CHROME:MENU block');
const source = [...page.slice(a, b).matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]).join('\n');
assert.ok(source.trim(), 'the CHROME:MENU block holds no script');

function node(id, classes = []) {
  const set = new Set(classes);
  const self = {
    id, style: {}, listeners: {}, focused: 0,
    classList: {
      add: (c) => set.add(c), remove: (c) => set.delete(c),
      contains: (c) => set.has(c),
      toggle: (c, on) => (on ? set.add(c) : set.delete(c)),
    },
    attrs: {},
    setAttribute(k, v) { this.attrs[k] = v; },
    getAttribute(k) { return this.attrs[k] ?? null; },
    querySelector: () => null,
    querySelectorAll: () => [],
    contains(n) { return n === self; },
    focus() { this.focused += 1; },
    addEventListener(ev, fn) { (this.listeners[ev] ||= []).push(fn); },
    fire(ev, e = {}) { (this.listeners[ev] || []).forEach((f) => f({ target: self, stopPropagation() {}, ...e })); },
  };
  return self;
}

function world() {
  const btn = node('mobile-menu-btn');
  const icon = node('icon', ['fa-bars']);
  btn.querySelector = () => icon;
  const menu = node('mobile-menu', ['translate-x-full']);
  const back = node('mobile-menu-backdrop', ['opacity-0', 'pointer-events-none']);
  const shut = node('mobile-menu-close');
  const link = node('a');
  menu.querySelectorAll = () => [link];
  const nodes = {
    'mobile-menu-btn': btn, 'mobile-menu': menu,
    'mobile-menu-backdrop': back, 'mobile-menu-close': shut,
  };
  const doc = {
    documentElement: {
      style: { overflow: '' },                    // as a browser reports it
      attrs: {},
      setAttribute(k, v) { this.attrs[k] = v; },
      getAttribute(k) { return this.attrs[k] ?? null; },
    },
    activeElement: null,
    listeners: {},
    getElementById: (id) => nodes[id] || null,
    addEventListener(ev, fn) { (this.listeners[ev] ||= []).push(fn); },
    fire(ev, e) { (this.listeners[ev] || []).forEach((f) => f(e)); },
  };
  const win = {
    innerWidth: 390, listeners: {},
    addEventListener(ev, fn) { (this.listeners[ev] ||= []).push(fn); },
    fire(ev) { (this.listeners[ev] || []).forEach((f) => f({})); },
  };
  const ctx = { document: doc, window: win, Array };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(source, ctx);
  return { btn, menu, back, shut, link, doc, win, icon,
           open: () => !menu.classList.contains('translate-x-full') };
}

{
  const w = world();
  assert.equal(w.open(), false, 'the drawer starts closed');
  w.btn.fire('click');
  assert.equal(w.open(), true);
  assert.equal(w.btn.getAttribute('aria-expanded'), 'true');
  assert.equal(w.icon.classList.contains('fa-xmark'), true, 'the toggle shows a cross while open');
  assert.equal(w.back.classList.contains('opacity-0'), false, 'the backdrop shows');
  assert.equal(w.doc.documentElement.style.overflow, 'hidden', 'the page behind is locked');
  assert.ok(w.shut.focused > 0, 'focus moves into the drawer');
  assert.equal(w.doc.documentElement.getAttribute('data-menu'), 'open',
    'the WhatsApp button is told to get out of the way');
  w.shut.fire('click');
  assert.equal(w.doc.documentElement.getAttribute('data-menu'), 'closed',
    'and to come back when the drawer closes');
  console.log('  ok  opens: backdrop up, page locked, focus moved, button stood down');
}
{
  const w = world();
  w.btn.fire('click');
  w.shut.fire('click');
  assert.equal(w.open(), false);
  assert.equal(w.btn.getAttribute('aria-expanded'), 'false');
  assert.equal(w.doc.documentElement.style.overflow, '', 'scrolling is restored');
  assert.equal(w.back.classList.contains('pointer-events-none'), true, 'the backdrop stops catching taps');
  assert.equal(w.icon.classList.contains('fa-bars'), true, 'the toggle shows bars again');
  console.log('  ok  the close button closes it and restores the page');
}
{
  const w = world();
  w.btn.fire('click');
  w.back.fire('click');
  assert.equal(w.open(), false);
  console.log('  ok  a tap on the backdrop closes it');
}
{
  const w = world();
  w.btn.fire('click');
  w.link.fire('click');
  assert.equal(w.open(), false);
  console.log('  ok  a tap on a menu link closes it');
}
{
  const w = world();
  w.btn.fire('click');
  w.doc.fire('keydown', { key: 'Escape' });
  assert.equal(w.open(), false);
  console.log('  ok  Escape closes it');
}
{
  const w = world();
  w.btn.fire('click');
  w.doc.fire('click', { target: node('somewhere-else') });
  assert.equal(w.open(), false);
  console.log('  ok  a tap outside closes it');
}
{
  // Left open behind the desktop row, it would hold the scroll lock with
  // nothing on screen to release it.
  const w = world();
  w.btn.fire('click');
  w.win.innerWidth = 1280;
  w.win.fire('resize');
  assert.equal(w.open(), false);
  assert.equal(w.doc.documentElement.style.overflow, '', 'and the lock comes off with it');
  console.log('  ok  growing past 1280 closes it and unlocks the page');
}
{
  // Closing an already-closed drawer must not bank 'hidden' as the value to
  // restore later, which would lock the page the next time it opened.
  const w = world();
  w.doc.fire('keydown', { key: 'Escape' });
  w.btn.fire('click');
  w.shut.fire('click');
  assert.equal(w.doc.documentElement.style.overflow, '', 'no stale overflow is restored');
  console.log('  ok  repeated closes do not strand the scroll lock');
}

console.log('\nall mobile-drawer assertions passed');
