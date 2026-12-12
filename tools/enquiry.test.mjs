// Exercises the home page's quick enquiry form in a stub DOM: that the GA4
// key event names are the ones GA4 is configured for, that an enquiry nobody
// can answer is held back, and that the two spam defences refuse silently.
//
//   node tools/enquiry.test.mjs
//
// It pulls the generated script out of index.html, so it tests what ships.
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const page = readFileSync(join(ROOT, 'index.html'), 'utf8');
const a = page.indexOf('<!-- HOME:FORM:START');
const b = page.indexOf('<!-- HOME:FORM:END');
if (a < 0 || b < 0) throw new Error('index.html has no HOME:FORM block');
const js = [...page.slice(a, b).matchAll(/<script>([\s\S]*?)<\/script>/g)]
  .map((m) => m[1]).join('\n');
if (!js.trim()) throw new Error('HOME:FORM holds no script');
function field(value = '') { return { value, focus() {} }; }
function world({ now = () => Date.now(), elapsed = 5000 } = {}) {
  const els = {};
  const events = [];
  const posted = [];
  const form = {
    listeners: {},
    elements: { name: field(), phone: field(), bot_trap: field() },
    addEventListener(ev, fn) { (this.listeners[ev] ||= []).push(fn); },
    reset() { this.wasReset = true; },
    fire(ev, arg) { (this.listeners[ev] || []).forEach((f) => f(arg)); },
  };
  els['quick-enquiry-form'] = form;
  for (const id of ['quick-enquiry-send', 'quick-enquiry-error', 'quick-enquiry-done']) {
    els[id] = { textContent: '', innerHTML: '', disabled: false,
                classList: { add() {}, remove() {} } };
  }
  const t0 = Date.now() - elapsed;
  const ctx = vm.createContext({
    document: { getElementById: (id) => els[id] || null },
    FormData: class { constructor(f) { this.f = f; } },
    fetch: (url, opts) => { posted.push({ url, opts }); return Promise.resolve({ ok: true }); },
    gtag: (...a) => events.push(a),
    Date: Object.assign(function () {}, { now: () => t0 + elapsed }),
    Promise,
  });
  // The script reads Date.now() once at load for the fill-time floor, so the
  // clock has to be in place before it runs.
  ctx.Date.now = () => t0;
  vm.runInContext(js, ctx);
  ctx.Date.now = () => t0 + elapsed;
  return { form, els, events, posted };
}

// form_start fires once, on the first keystroke, and not again.
{
  const w = world();
  w.form.fire('input');
  w.form.fire('input');
  const starts = w.events.filter((e) => e[1] === 'form_start');
  assert.equal(starts.length, 1, 'form_start fires exactly once');
  assert.equal(starts[0][2].form_id, 'home_quick_enquiry');
  console.log('  ok  form_start fires once with its form_id');
}

// A missing name or a short phone number stops the send.
{
  const w = world();
  w.form.elements.name.value = '';
  w.form.fire('submit', { preventDefault() {} });
  assert.equal(w.posted.length, 0, 'no name, no send');
  w.form.elements.name.value = 'Thandi';
  w.form.elements.phone.value = '12345';
  w.form.fire('submit', { preventDefault() {} });
  assert.equal(w.posted.length, 0, 'too few digits, no send');
  console.log('  ok  validation holds back an unanswerable enquiry');
}

// A filled form posts once and records generate_lead.
{
  const w = world();
  w.form.elements.name.value = 'Thandi';
  w.form.elements.phone.value = '066 483 4709';
  w.form.fire('submit', { preventDefault() {} });
  assert.equal(w.posted.length, 1, 'posts once');
  assert.match(w.posted[0].url, /formspree\.io\/f\//);
  await new Promise((r) => setTimeout(r, 0));
  const leads = w.events.filter((e) => e[1] === 'generate_lead');
  assert.equal(leads.length, 1, 'generate_lead fires once');
  assert.equal(leads[0][2].method, 'home_quick_form');
  console.log('  ok  a complete enquiry posts once and records generate_lead');
}

// The honeypot and the fill-time floor both refuse silently.
{
  const w = world();
  w.form.elements.name.value = 'Bot';
  w.form.elements.phone.value = '0664834709';
  w.form.elements.bot_trap.value = 'filled';
  w.form.fire('submit', { preventDefault() {} });
  assert.equal(w.posted.length, 0, 'the honeypot refuses the send');
  console.log('  ok  honeypot refuses');
}
{
  const w = world({ elapsed: 500 });
  w.form.elements.name.value = 'Bot';
  w.form.elements.phone.value = '0664834709';
  w.form.fire('submit', { preventDefault() {} });
  assert.equal(w.posted.length, 0, 'under three seconds is refused');
  console.log('  ok  minimum fill time refuses');
}
console.log('\nall quick-enquiry assertions passed');
