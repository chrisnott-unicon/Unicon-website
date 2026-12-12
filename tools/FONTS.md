# Fonts

The served files are in `assets/fonts/`. This note is here rather than there
because GitHub Pages runs Jekyll by default, which would turn a Markdown file
inside a served directory into a page on the live site.

## assets/fonts/jost-var.woff2

Jost, by the Jost Project Authors, under the **SIL Open Font License 1.1**
(`jost-OFL.txt`, and the licence is embedded in the font's own metadata).
Upstream: https://github.com/google/fonts/tree/main/ofl/jost

A variable font, weight axis 100–900, subset to Latin and Latin Extended-A
plus the punctuation, arrows and superscripts the site uses. 35 KB.

**Why it is here and not loaded from Google.** Serving it ourselves means no
visitor's IP address reaches Google before they have agreed to anything,
which is the whole point of the consent gate in `tools/chrome.py`, and it
keeps `legal/privacy-policy.html` accurate — that page lists every third
party the site loads from, and this adds none.

**Why Jost and not URW Gothic.** The Unicon Africa design system bundles URW
Gothic, which is the authentic fallback for Century Gothic. Its upstream
licence is AGPL v3 with an exception that covers *including the font in a
PostScript or PDF document* and nothing else, so it cannot be served as a
webfont. Jost is the closest geometric sans in the Futura tradition that is
free to host and carries the full weight range the design system's type
styles need (300, 400, 700, 800, 900).

It sits last among the named families, so a machine with Century Gothic
installed — any Windows or Office machine — still renders the authentic
face. Jost is what a phone or a Mac gets instead of Roboto or San Francisco.
