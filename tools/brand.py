#!/usr/bin/env python3
"""The public brand name, and the changeover to Unicon Africa.

The Unicon Africa design system makes Unicon Africa the group's public
identity from 2027, and the word Construction falls out of the wordmark then.
The registered entity does not follow: the same system keeps Unicon
Construction KZN (Pty) Ltd and Unicon Construction SA (Pty) Ltd contracting
South African work. So the site will read Unicon Africa and still contract as
Unicon Construction SA (Pty) Ltd, and a rename that cannot tell those apart
would quietly rewrite the company that signs the contracts.

That is what this is for. It reads the prose only - the text between tags plus
the title, meta description, Open Graph and alt text - the same way
tools/english.py does, and classifies every occurrence:

    brand       the public name. This is what moves.
    entity      Unicon Construction SA (Pty) Ltd and the KZN company. Never.
    handle      the LinkedIn and Facebook account names in a URL. Never.
    file        a photograph or logo file name. Never.

    python3 tools/brand.py              the inventory, by class
    python3 tools/brand.py check        fail on an occurrence it cannot class
    python3 tools/brand.py rename       rewrite the brand to company.BRAND_NEXT

What it cannot do, and what has to happen alongside it, is listed by
`python3 tools/brand.py handover`.
"""
from __future__ import annotations

import glob
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import company  # noqa: E402
import english  # noqa: E402  (reuses its prose-span parser)

# Longest first: each is masked out before the brand is looked for, so
# "Unicon Construction SA (Pty) Ltd" never reads as the brand plus "SA".
PROTECTED = [
    ("entity", re.compile(r"Unicon Construction (?:SA|KZN) \(Pty\) Ltd")),
    ("entity", re.compile(r"Unicon Construction SA\b")),
    ("handle", re.compile(r"unicon-construction|uniconconstruction")),
    ("file", re.compile(r"Unicon[ _-]?Construction[^\"'<>]*?\.(?:jpe?g|png|webp|svg)",
                        re.IGNORECASE)),
]
# Both the current name and the one before it: after a changeover a leftover
# of the old name is still the brand, and still has to move.
_NAMES = [company.BRAND] + ([company.BRAND_PREVIOUS]
                            if getattr(company, "BRAND_PREVIOUS", "") else [])
BRAND = re.compile("|".join(re.escape(n) for n in _NAMES) + r"\b")
# A spelling that is neither the brand nor anything protected: someone typed
# it by hand and it will be missed by the changeover.
STRAY = re.compile(r"\bUNICON CONSTRUCTION\b"
                   r"|\bUnicon construction\b(?!\s+[a-z])"
                   r"|\bunicon Construction\b")

SKIP_DIRS = {".git", "node_modules", "assets"}


def pages() -> list[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for n in sorted(filenames):
            if n.endswith(".html"):
                out.append(os.path.relpath(os.path.join(dirpath, n), ROOT).replace(os.sep, "/"))
    return sorted(out)


def sources() -> list[str]:
    """The generator sources. Most of the brand went through company.BRAND
    when this was written, so what is left here is worth seeing."""
    return sorted(os.path.relpath(f, ROOT).replace(os.sep, "/")
                  for f in glob.glob(os.path.join(ROOT, "tools", "*.py"))
                  + glob.glob(os.path.join(ROOT, "tools", "*.tpl"))
                  + glob.glob(os.path.join(ROOT, "tools", "*.json"))
                  if not f.endswith(("brand.py", "company.py")))


def classify(text: str, spans: list[tuple[int, int]] | None):
    """(start, end, kind) for every occurrence, kind from PROTECTED or 'brand'.

    `spans` limits the search to prose; None searches the whole file, which is
    what a generator source needs.
    """
    taken: list[tuple[int, int, str]] = []
    for kind, rx in PROTECTED:
        for m in rx.finditer(text):
            taken.append((m.start(), m.end(), kind))
    found = list(taken)
    windows = spans if spans is not None else [(0, len(text))]
    for a, b in windows:
        for m in BRAND.finditer(text, a, b):
            if any(s < m.end() and m.start() < e for s, e, _ in taken):
                continue
            found.append((m.start(), m.end(), "brand"))
    return sorted(set(found))


def scan(path: str, prose_only: bool):
    full = os.path.join(ROOT, path)
    text = open(full, encoding="utf-8").read()
    spans = english.Prose(text).spans if prose_only else None
    return text, classify(text, spans)


# The design system is explicit: "Don't write 'Unicon Africa since 1991': the
# company is new, the track record is the group's." That is correct copy
# today, when the brand is Unicon Construction, and becomes a false claim the
# moment the brand changes. So these are listed either way and only fail once
# the brand is the Africa one.
FOUNDING = re.compile(r"\b(?:since\s+)?(?:est\.?\s*)?19\d\d\b|\bEst\.", re.IGNORECASE)


def founding_claims() -> list[tuple[str, str]]:
    """Brand mentions that share a sentence with a founding year."""
    out = []
    for path in pages():
        full = os.path.join(ROOT, path)
        text = open(full, encoding="utf-8").read()
        spans = english.Prose(text).spans
        for a, b, kind in classify(text, spans):
            if kind != "brand":
                continue
            here = next(((x, y) for x, y in spans if x <= a and b <= y), None)
            if here is None:
                continue
            phrase = text[here[0]:here[1]]
            if FOUNDING.search(phrase):
                out.append((path, re.sub(r"\s+", " ", phrase).strip()[:120]))
    return out


def inventory():
    counts: Counter = Counter()
    where: dict[str, set] = {}
    strays: list[str] = []
    for path, prose in [(p, True) for p in pages()] + [(s, False) for s in sources()]:
        text, found = scan(path, prose)
        for _, _, kind in found:
            counts[kind] += 1
            where.setdefault(kind, set()).add(path)
        for m in STRAY.finditer(text):
            strays.append(f"{path}: {m.group(0)!r}")
    return counts, where, strays


def rename(target: str) -> int:
    changed = 0
    for path, prose in [(p, True) for p in pages()] + [(s, False) for s in sources()]:
        text, found = scan(path, prose)
        edits = [(a, b) for a, b, k in found if k == "brand"]
        if not edits:
            continue
        for a, b in sorted(edits, reverse=True):
            text = text[:a] + target + text[b:]
        open(os.path.join(ROOT, path), "w", encoding="utf-8").write(text)
        changed += 1
    return changed


HANDOVER = """These do not live in this repository and have to move with it:

  - The wordmark. Both logo files in assets/logo/ read UNICON CONSTRUCTION.
    A wordmark without the word has to be drawn; cropping it off is the
    approximation the design system forbids.
  - The Google Business Profile name. The site's name, address and phone are
    kept matched to it on purpose, so changing one means changing both, and
    the local search results will move while Google re-establishes the entity.
  - linkedin.com/company/unicon-construction and facebook.com/uniconconstruction.
    Renaming an account is done on the platform; the links here follow after.
  - The Formspree endpoint and the GA4 property keep their names. Nothing a
    visitor sees, and renaming a GA4 property loses the history behind it.
  - info@uniconsa.co.za and the uniconsa.co.za domain. A domain change is a
    separate job with its own redirects, and nothing here assumes one."""


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    if cmd == "handover":
        print(HANDOVER)
        return 0

    if cmd == "rename":
        target = sys.argv[2] if len(sys.argv) > 2 else getattr(company, "BRAND_NEXT", "")
        if not target:
            print("brand.py rename <new name>, or set BRAND_NEXT in tools/company.py",
                  file=sys.stderr)
            return 2
        n = rename(target)
        print(f"rewrote the brand to {target!r} in {n} file(s).")
        print(f"\nNow set BRAND in tools/company.py to {target!r} and rebuild, then:\n")
        print(HANDOVER)
        return 0

    counts, where, strays = inventory()
    total = sum(counts.values())
    print(f"{len(pages())} pages and {len(sources())} generator sources, "
          f"{total} occurrences of the name")
    for kind in ("brand", "entity", "handle", "file"):
        if counts[kind]:
            print(f"  {counts[kind]:>4}  {kind:<8} on {len(where[kind])} file(s)"
                  + ("" if kind == "brand" else "  - left alone by a rename"))
    if strays:
        print(f"\n{len(strays)} occurrence(s) spelled in a way a rename would miss:")
        for s in strays[:20]:
            print(f"  - {s}")
        return 1 if cmd == "check" else 0
    claims = founding_claims()
    if claims:
        seen, shown = set(), []
        for path, window in claims:
            if path not in seen:
                seen.add(path)
                shown.append((path, window))
        wrong = "Africa" in company.BRAND
        print(f"\n{len(claims)} brand mention(s) on {len(seen)} page(s) sit next to a "
              f"founding year.")
        print("  The design system says not to write the Africa brand as dating from "
              "1991:\n  the company is new and the record is the group's. True of "
              f"{company.BRAND!r},")
        print("  so these need rewording when the brand changes." if not wrong
              else "  and the brand has changed, so these are now a false claim.")
        for path, window in shown:
            print(f"    - {path}\n        ...{window}...")
        if wrong and cmd == "check":
            return 1

    if cmd == "check":
        print("\nEvery occurrence is classified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
