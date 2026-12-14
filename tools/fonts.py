"""The webfonts, built from the originals the design system ships.

The Unicon Africa design system names three typefaces and says which may be
embedded in a web page:

  URW Gothic     the brand face, bundled with the system, open licence
  Century Gothic Monotype, commercial. A fallback only; never embedded.
  Didact Gothic  SIL Open Font Licence. The last fallback.
  IBM Plex Mono  SIL Open Font Licence. The mono face.

So the two we may serve are URW Gothic and IBM Plex Mono, and the stack in
theme.py names Century Gothic between them for the many South African
machines that have it from Office.

`build` turns the originals in assets/fonts/src into the subset woff2 files
the site serves. It needs fontTools and brotli, so it is run by hand, not in
CI:

    python3 -m pip install 'fonttools[woff]' brotli
    python3 tools/fonts.py build

`check` needs neither, and runs in CI. It only confirms that every face
theme.py declares is on disk with its licence beside it, which is the thing
that actually breaks a deploy.

On the licence, because it is the reason this file carries a long comment:
URWGothic-LICENSE.txt is the AGPL v3 with an exception for including the
font in a PostScript or PDF document. That exception is about documents, so
that a PDF with the font inside it does not become AGPL. It is not a
restriction on serving the font: distributing an unmodified copy under the
AGPL is exactly what the AGPL permits, and a page that links a font with
@font-face references it rather than embedding it, so the page is not a
derivative work of the font.

Subsetting does make a modified version, so the corresponding source has to
be available. It is: assets/fonts/src holds the unmodified originals, this
file is the script that modifies them, and the repository is public. Keep it
that way. If the originals are ever removed, remove the woff2 files too and
fall back to the rest of the stack.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "fonts" / "src"
OUT = ROOT / "assets" / "fonts"

# family, weight, style, original, served file, licence that must sit beside it
FACES = [
    ("URW Gothic", "100 400", "normal",
     "URWGothic-Book.ttf", "urw-gothic-book.woff2", "URWGothic-LICENSE.txt"),
    ("URW Gothic", "700 900", "normal",
     "URWGothic-Demi.ttf", "urw-gothic-demi.woff2", "URWGothic-LICENSE.txt"),
    ("IBM Plex Mono", "400", "normal",
     "IBMPlexMono-Regular.ttf", "ibm-plex-mono-regular.woff2",
     "IBMPlexMono-OFL.txt"),
    ("IBM Plex Mono", "600", "normal",
     "IBMPlexMono-SemiBold.ttf", "ibm-plex-mono-semibold.woff2",
     "IBMPlexMono-OFL.txt"),
]

# URW Gothic ships Book, BookOblique and Demi. The site sets nothing in
# italic, so BookOblique is kept as source but not served. If italics are
# ever used, add it here rather than letting the browser slant Book.
UNSERVED = ["URWGothic-BookOblique.ttf"]

# What the pages actually contain, plus room to write ordinary English and
# the units a civil contractor uses, so that no glyph falls back mid-word.
# Latin-1 covers é and ñ in client and place names; the punctuation block
# covers the en dash, em dash, curly quotes and the ellipsis; the rest are
# the superscripts of m² and m³, the degree sign, and the arrows and bullets
# used as list marks.
UNICODES = (
    "U+0000-00FF,"       # Basic Latin and Latin-1 Supplement
    "U+0131,"            # dotless i
    "U+0152-0153,"       # OE oe
    "U+02BB-02BC,"       # modifier turned comma
    "U+02C6,U+02DA,U+02DC,"
    "U+2000-206F,"       # General Punctuation
    "U+2070,U+2074-2079,U+2080-2089,"   # super and subscript digits
    "U+20A0-20BF,"       # currency, for the rand sign
    "U+2122,U+2190-2193,U+2212,U+221E,U+2248,U+2260,U+2264-2265,"
    "U+25A0,U+25CF,U+2713"
)


def build() -> int:
    try:
        from fontTools.subset import Subsetter, Options
        from fontTools.ttLib import TTFont
    except ImportError:
        print("fonts: build needs fontTools and brotli:\n"
              "  python3 -m pip install 'fonttools[woff]' brotli", file=sys.stderr)
        return 1

    missing = [f for _, _, _, f, _, _ in FACES if not (SRC / f).exists()]
    if missing:
        print(f"fonts: originals missing from {SRC}: {', '.join(missing)}",
              file=sys.stderr)
        return 1

    for family, weight, style, original, served, _lic in FACES:
        opts = Options()
        opts.layout_features = ["kern", "liga", "clig", "calt", "ccmp",
                                "locl", "mark", "mkmk", "rlig"]
        opts.desubroutinize = False
        opts.hinting = True
        opts.notdef_outline = True
        opts.name_IDs = ["*"]          # keep the licence fields in the font
        opts.name_legacy = True
        opts.name_languages = ["*"]
        opts.flavor = "woff2"

        font = TTFont(SRC / original)
        sub = Subsetter(options=opts)
        sub.populate(unicodes=_ranges(UNICODES))
        sub.subset(font)
        font.flavor = "woff2"
        font.save(OUT / served)
        font.close()

        before = (SRC / original).stat().st_size
        after = (OUT / served).stat().st_size
        print(f"  {served:32s} {after/1024:6.1f} kB  "
              f"(from {original}, {before/1024:.0f} kB, {family} {weight} {style})")

    print(f"fonts: {len(FACES)} faces built into {OUT.relative_to(ROOT)}")
    return 0


def _ranges(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        part = part[2:] if part.upper().startswith("U+") else part
        if "-" in part:
            lo, hi = part.split("-")
            out.extend(range(int(lo, 16), int(hi, 16) + 1))
        else:
            out.append(int(part, 16))
    return out


def check() -> int:
    bad: list[str] = []

    for family, weight, style, original, served, lic in FACES:
        if not (OUT / served).exists():
            bad.append(f"{served} is not in assets/fonts — run tools/fonts.py build")
        if not (OUT / lic).exists():
            bad.append(f"{lic} must sit beside the font it covers ({served})")
        if not (SRC / original).exists():
            bad.append(f"{original} is the corresponding source for {served} "
                       f"and must stay in assets/fonts/src")
    for original in UNSERVED:
        if not (SRC / original).exists():
            bad.append(f"{original} is part of the family the design system "
                       f"ships and must stay in assets/fonts/src")

    # Whatever theme.py declares has to be what is on disk, or a page asks
    # for a font that 404s and silently falls back.
    import theme
    declared = set(theme.font_files())
    served = {f for _, _, _, _, f, _ in FACES}
    for name in sorted(declared - served):
        bad.append(f"theme.py declares {name}, which this file does not build")
    for name in sorted(served - declared):
        bad.append(f"{name} is built but no @font-face in theme.py uses it")

    stray = sorted(p.name for p in OUT.glob("*.woff2") if p.name not in served)
    for name in stray:
        bad.append(f"{name} is served by nothing — delete it")

    if bad:
        print("fonts: FAIL")
        for line in bad:
            print(f"  - {line}")
        return 1

    total = sum((OUT / f).stat().st_size for _, _, _, _, f, _ in FACES)
    print(f"fonts: PASS — {len(FACES)} faces, {total/1024:.0f} kB served, "
          f"originals and licences in place")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "build":
        raise SystemExit(build())
    if cmd == "check":
        raise SystemExit(check())
    print(f"usage: {sys.argv[0]} [build|check]", file=sys.stderr)
    raise SystemExit(2)
