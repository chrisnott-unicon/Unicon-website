#!/usr/bin/env python3
"""South African English and SI number formatting, in the prose only.

The site mixed American and British spellings in the same sentence
("Recognizing", "utilizing", "liters", "multi-story") and wrote thousands
with a comma ("17,000 m²") where SI and South African usage put a space
("17 000 m²").

The catch is that "color" and "center" are everywhere in this repo as CSS
properties and Tailwind class names, and "Organization" is a schema.org type.
Changing those would break the site. So this reads the visible prose only: the
text between tags, plus the title, the meta description, the Open Graph
descriptions and the alt and aria-label text a screen reader speaks. Script,
style and JSON-LD blocks are skipped, and so is every other attribute.

    python3 tools/english.py           report what is wrong
    python3 tools/english.py check     exit 1 if anything is wrong
    python3 tools/english.py fix       rewrite the prose
"""
from __future__ import annotations

import glob
import os
import re
import sys
from collections import Counter
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_TAGS = {"script", "style", "noscript", "template"}

# JSON-LD lives in a <script>, so skipping script tags hid it from both this
# and tools/brand.py - which is how the brand changeover left every article's
# author and publisher reading the old name, in the one place Google reads.
# These keys hold prose. @type, @context, @id, url, sameAs and the image keys
# deliberately do not: "Organization" is a schema type, not a word to respell.
LD_PROSE_KEYS = {"name", "alternateName", "legalName", "description",
                 "headline", "imageAlt", "caption", "text", "articleBody",
                 "jobTitle", "knowsAbout", "slogan"}
LD_BLOCK = re.compile(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
LD_PAIR = re.compile(r'"(' + "|".join(sorted(LD_PROSE_KEYS)) + r')"\s*:\s*"((?:[^"\\]|\\.)*)"')
# Attributes whose value a reader or a screen reader actually hears.
SPOKEN_ATTRS = {"alt", "aria-label", "title", "content"}

# (pattern, replacement). Case is preserved for a capitalised first letter.
# Only words whose South African form is not in dispute are here: "judgment",
# "program" and "license" are left alone, because each has a sense in which
# the other spelling is correct.
RULES: list[tuple[str, str]] = [
    (r"\b([Uu])tiliz(e|es|ed|ing|ation)\b", r"\1tilis\2"),
    (r"\b([Oo])ptimiz(e|es|ed|ing|ation)\b", r"\1ptimis\2"),
    (r"\b([Rr])ecogniz(e|es|ed|ing|able)\b", r"\1ecognis\2"),
    (r"\b([Ss])pecializ(e|es|ed|ing|ation)\b", r"\1pecialis\2"),
    (r"\b([Oo])rganiz(e|es|ed|ing|ation|ations)\b", r"\1rganis\2"),
    (r"\b([Pp])rioritiz(e|es|ed|ing)\b", r"\1rioritis\2"),
    (r"\b([Mm])aximiz(e|es|ed|ing)\b", r"\1aximis\2"),
    (r"\b([Mm])inimiz(e|es|ed|ing)\b", r"\1inimis\2"),
    (r"\b([Rr])ealiz(e|es|ed|ing|ation)\b", r"\1ealis\2"),
    (r"\b([Mm])oderniz(e|es|ed|ing|ation)\b", r"\1odernis\2"),
    (r"\b([Vv])isualiz(e|es|ed|ing|ation)\b", r"\1isualis\2"),
    (r"\b([Ss])tandardiz(e|es|ed|ing|ation)\b", r"\1tandardis\2"),
    (r"\b([Cc])ustomiz(e|es|ed|ing|ation)\b", r"\1ustomis\2"),
    (r"\b([Ee])mphasiz(e|es|ed|ing)\b", r"\1mphasis\2"),
    (r"\b([Aa])naliz(e|es|ed|ing)\b", r"\1nalys\2"),
    (r"\b([Ll])iter(s?)\b", r"\1itre\2"),
    (r"\b([Cc])enter(s?)\b", r"\1entre\2"),
    (r"\b([Bb])ehavior(s?|al)\b", r"\1ehaviour\2"),
    (r"\b([Ll])abor\b", r"\1abour"),
    (r"\b([Dd])efense\b", r"\1efence"),
    (r"\b([Ff])ulfill(s?|ed|ing|ment)\b", r"\1ulfil\2"),
    (r"\b([Mm])ulti-story\b", r"\1ulti-storey"),
    (r"\b(square )meter(s?)\b", r"\1metre\2"),
    # "17,000sqm" is both an American thousands separator and an informal
    # unit. The lookbehind leaves the digit out of the match so this and the
    # comma rule below never touch the same characters.
    (r"(?<=\d)\s*sqm\b", " m²"),
    # A comma thousands separator in front of a unit. SI, and South African
    # usage, put a non-breaking space there so the number cannot wrap.
    (r"\b(\d{1,3}),(\d{3})(?=\s*(?:m²|m2|m³|m3|sqm|mm|km|ha|litres?|Ml|kl|kg|t\b|tonnes?))",
     "\\1\u00a0\\2"),
]
COMPILED = [(re.compile(p), r) for p, r in RULES]

# A name is spelled the way its owner spells it. An American institution
# cited in an article keeps its American spelling, and "correcting" it would
# make the citation wrong. These phrases are matched first and anything
# inside one is left alone.
PROPER_NOUNS = re.compile("|".join(re.escape(n) for n in (
    "Feinstein International Center",
)))


class Prose(HTMLParser):
    """Collects the spans of a page that hold prose, as (start, end) offsets."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.spans: list[tuple[int, int]] = []
        self.skip = 0
        self._starts = [0]
        running = 0
        for line in text.split("\n"):
            running += len(line) + 1
            self._starts.append(running)
        self.feed(text)
        self.spans.extend(ld_spans(text))
        self.spans.sort()

    def _at(self) -> int:
        line, col = self.getpos()
        return self._starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self.skip += 1
            return
        if self.skip:
            return
        raw = self.get_starttag_text() or ""
        base = self._at()
        for name, value in attrs:
            if name not in SPOKEN_ATTRS or not value:
                continue
            # Locate this attribute's value inside the tag text so the span is
            # exact; a value that cannot be placed is left alone.
            m = re.search(re.escape(name) + r'\s*=\s*"' + re.escape(value) + '"', raw)
            if m:
                off = m.start() + m.group(0).index('"') + 1
                self.spans.append((base + off, base + off + len(value)))

    def handle_startendtag(self, tag, attrs):
        if tag in SKIP_TAGS:
            return
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if self.skip or not data.strip():
            return
        at = self._at()
        self.spans.append((at, at + len(data)))


def ld_spans(text: str) -> list[tuple[int, int]]:
    """The prose values inside every JSON-LD block, as (start, end)."""
    out = []
    for block in LD_BLOCK.finditer(text):
        base = block.start(1)
        for pair in LD_PAIR.finditer(block.group(1)):
            out.append((base + pair.start(2), base + pair.end(2)))
    return out


def pages() -> list[str]:
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)):
        out.append(os.path.relpath(f, ROOT).replace(os.sep, "/"))
    return out


def scan(text: str) -> list[tuple[int, int, str, str]]:
    """(start, end, found, replacement) for every hit inside prose."""
    hits = []
    for a, b in Prose(text).spans:
        chunk = text[a:b]
        kept = [(m.start(), m.end()) for m in PROPER_NOUNS.finditer(chunk)]
        for rx, rep in COMPILED:
            for m in rx.finditer(chunk):
                new = m.expand(rep)
                if new == m.group(0):
                    continue
                if any(s < m.end() and m.start() < e for s, e in kept):
                    continue            # inside a name, so not ours to respell
                hits.append((a + m.start(), a + m.end(), m.group(0), new))
    # Later edits first, so applying them cannot shift the earlier offsets.
    return sorted(set(hits), reverse=True)


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    found: Counter = Counter()
    where: dict[str, set] = {}
    changed = 0
    for rel in pages():
        path = os.path.join(ROOT, rel)
        text = open(path, encoding="utf-8").read()
        hits = scan(text)
        if not hits:
            continue
        for _, _, old, new in hits:
            found[f"{old} -> {new}"] += 1
            where.setdefault(f"{old} -> {new}", set()).add(rel)
        if cmd == "fix":
            for a, b, _, new in hits:
                text = text[:a] + new + text[b:]
            open(path, "w", encoding="utf-8").write(text)
            changed += 1

    if not found:
        print(f"{len(pages())} pages: prose is South African English, "
              f"numbers are spaced.")
        return 0
    total = sum(found.values())
    verb = "rewrote" if cmd == "fix" else "found"
    print(f"{verb} {total} spelling and number issues in prose, "
          f"on {len(set().union(*where.values()))} pages")
    for k, n in found.most_common():
        print(f"  {n:>4}  {k}   ({len(where[k])} page(s))")
    if cmd == "fix":
        print(f"\n{changed} file(s) rewritten.")
        return 0
    return 1 if cmd == "check" else 0


if __name__ == "__main__":
    sys.exit(main())
