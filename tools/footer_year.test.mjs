// The copyright year in the shared footer.
//
//   node tools/footer_year.test.mjs
//
// The footer carries <span id="year-footer"></span> and nothing else. For a
// long time each page filled it from its own script, so the span and the code
// that fills it were held in different places by different hands. The moment
// 404.html was put on the shared footer it showed "(c) Unicon Construction SA
// (Pty) Ltd" with no year at all, because that page had no such script and
// nothing anywhere said it needed one.
//
// tools/chrome.py now emits the script as part of the footer, so the two
// cannot be separated. This asserts that, and would have caught the blank
// year on the one page that had it.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, dirname, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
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

// Anything that would put a year into the span.
const FILLS = /getElementById\(\s*['"]year-footer['"]\s*\)/;

let withSpan = 0;
const blank = [];
for (const file of pages()) {
  const html = readFileSync(file, 'utf8');
  if (!html.includes('id="year-footer"')) continue;
  withSpan += 1;
  if (!FILLS.test(html)) blank.push(relative(ROOT, file));
}

assert.ok(withSpan > 0, 'no page carried the year span - the selector is wrong');
assert.deepEqual(
  blank, [],
  `these pages show the copyright line with no year, because they carry ` +
  `<span id="year-footer"> and nothing that fills it:\n  ` + blank.join('\n  ') +
  `\nThe footer in tools/chrome.py ships the script with the span; run ` +
  `'python3 tools/chrome.py build'.`,
);
console.log(`  ok  the year is filled on all ${withSpan} page(s) carrying the footer`);

// And the shared footer is where it comes from, so a page cannot be left to
// remember it on its own again.
const shared = readFileSync(join(ROOT, 'tools', 'chrome.py'), 'utf8');
const foot = shared.slice(shared.indexOf('def footer('), shared.indexOf('</script>', shared.indexOf('def footer(')));
assert.ok(
  FILLS.test(foot),
  'tools/chrome.py footer() no longer emits the year script. Put it back, or ' +
  'every page is one edit away from a blank year again.',
);
console.log('  ok  it ships with the footer markup, not from each page');

console.log('\nall footer-year assertions passed');
