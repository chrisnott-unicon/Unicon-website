#!/usr/bin/env python3
"""The Unicon Africa drafting graphics, as repeating CSS bands.

The design system's graphic language is African geometric motifs drawn as if
they were on an engineering sheet: precise line, 45-degree hatching, one wash
per field, built on a 32px module. It names the website's section dividers and
hero as places it belongs.

Each motif is a tile drawn once as an SVG data URI and repeated along the x
axis, so a divider costs no request, scales to any width and stays crisp at
any zoom. The tiles are 64 wide, two 32px pitches, which keeps the repeat from
reading as a stripe.

Two grounds, because the colours differ:

    .motif-*        on surface: unicon-black linework over an ochre-tint wash
    .motif-*-dark   on a unicon-black slab: motif-line linework, no wash

Rules from the system that are enforced here rather than left to whoever uses
them: one motif per graphic, linework at line-medium with hatching at
line-fine and 45 degrees, no gradients, and nothing behind body text - these
are band dividers, so there is no text on them at all.

The geometry is original, in the spirit of Southern and East African pattern
making. It is deliberately not any specific community's ceremonial pattern and
carries no people's name.

Usage:
    python3 tools/drafting.py        print the CSS and the contrast check
"""
from __future__ import annotations

import sys

# Palette, from tools/theme.py. Change one, change both.
#
# These were an ochre wash with an ochre accent until the design system
# dropped ochre and gave drafted graphics their own pens. The wash is now
# green-tint, which is the brand green at a tenth on white, and the accent is
# the drafting blue the system names for dimension and grid lines. On a black
# slab the linework is that same blue at its dark value, which is the pen the
# system gives for drafting on a dark ground.
INK = "#0a0a0a"          # unicon-black
WASH = "#edefed"         # green-tint
MOTIF = "#7fb6d6"        # line-drafting on a dark ground

HEAVY, MEDIUM, FINE, HAIRLINE = 2, 1.5, 1, 0.75
PITCH = 32               # space-8, the module everything is built on
HATCH = 6                # hatching pitch, at 45 degrees


def _svg(body: str, w: int, h: int) -> str:
    """An SVG tile as a CSS url(), minimal and quoted for a data URI."""
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' "
           f"viewBox='0 0 {w} {h}'>{body}</svg>")
    for a, b in (("#", "%23"), ("<", "%3C"), (">", "%3E"), ('"', "'"), ("\n", "")):
        svg = svg.replace(a, b)
    return f"url(\"data:image/svg+xml,{svg}\")"


def _hatch_def(colour: str, name: str) -> str:
    return (f"<defs><pattern id='{name}' width='{HATCH}' height='{HATCH}' "
            f"patternTransform='rotate(45)' patternUnits='userSpaceOnUse'>"
            f"<line x1='0' y1='0' x2='0' y2='{HATCH}' stroke='{colour}' "
            f"stroke-width='{HAIRLINE}'/></pattern></defs>")


def chevron(ink: str, wash: str | None) -> str:
    """Two parallel zigzags at 32px pitch and 16px rise, the band between them
    washed and hatched."""
    h, rise = 40, 16
    top, bottom = 6, 6 + rise
    up = f"M0 {top + rise} L{PITCH // 2} {top} L{PITCH} {top + rise} " \
         f"L{PITCH + PITCH // 2} {top} L{2 * PITCH} {top + rise}"
    low = f"M0 {bottom + rise} L{PITCH // 2} {bottom} L{PITCH} {bottom + rise} " \
          f"L{PITCH + PITCH // 2} {bottom} L{2 * PITCH} {bottom + rise}"
    fill = ""
    if wash:
        band = (f"{up} L{2 * PITCH} {bottom + rise} L{PITCH + PITCH // 2} {bottom} "
                f"L{PITCH} {bottom + rise} L{PITCH // 2} {bottom} L0 {bottom + rise} Z")
        fill = (f"<path d='{band}' fill='{wash}'/>"
                f"<path d='{band}' fill='url(%23ch)'/>")
    return _svg(
        _hatch_def(ink, "ch") + fill
        + f"<path d='{up}' fill='none' stroke='{ink}' stroke-width='{MEDIUM}' "
          f"stroke-linecap='square'/>"
        + f"<path d='{low}' fill='none' stroke='{ink}' stroke-width='{MEDIUM}' "
          f"stroke-linecap='square'/>",
        2 * PITCH, h)


def lozenge(ink: str, wash: str | None) -> str:
    """Diamonds 32 x 32 on the band centreline, alternate ones hatched."""
    h = 40
    cy = h // 2
    r = PITCH // 2
    def dia(cx: int) -> str:
        return f"M{cx - r} {cy} L{cx} {cy - r + 4} L{cx + r} {cy} L{cx} {cy + r - 4} Z"
    plain, hatched = dia(r), dia(PITCH + r)
    washes = ""
    if wash:
        washes = f"<path d='{plain}' fill='{wash}'/>"
    return _svg(
        _hatch_def(ink, "lz") + washes
        + f"<path d='{hatched}' fill='url(%23lz)'/>"
        + f"<path d='{plain}' fill='none' stroke='{ink}' stroke-width='{MEDIUM}'/>"
        + f"<path d='{hatched}' fill='none' stroke='{ink}' stroke-width='{MEDIUM}'/>"
        + f"<line x1='0' y1='{cy}' x2='{2 * PITCH}' y2='{cy}' stroke='{ink}' "
          f"stroke-width='{FINE}' stroke-dasharray='4 3'/>",
        2 * PITCH, h)


def frieze(ink: str, wash: str | None) -> str:
    """A row of 32px triangles, point up, alternately outlined and hatched."""
    h = 36
    base = h - 6
    def tri(x: int) -> str:
        return f"M{x} {base} L{x + PITCH // 2} {base - PITCH // 2} L{x + PITCH} {base} Z"
    washes = f"<path d='{tri(0)}' fill='{wash}'/>" if wash else ""
    return _svg(
        _hatch_def(ink, "fr") + washes
        + f"<path d='{tri(PITCH)}' fill='url(%23fr)'/>"
        + f"<path d='{tri(0)}' fill='none' stroke='{ink}' stroke-width='{MEDIUM}' "
          f"stroke-linejoin='miter'/>"
        + f"<path d='{tri(PITCH)}' fill='none' stroke='{ink}' stroke-width='{MEDIUM}' "
          f"stroke-linejoin='miter'/>"
        + f"<line x1='0' y1='{base}' x2='{2 * PITCH}' y2='{base}' stroke='{ink}' "
          f"stroke-width='{HEAVY}' stroke-linecap='square'/>",
        2 * PITCH, h)


MOTIFS = {"chevron": chevron, "lozenge": lozenge, "frieze": frieze}


def css() -> str:
    """The motif classes, for the shared stylesheet in tools/theme.py."""
    out = ["        /* Unicon Africa drafting graphics, generated by tools/drafting.py.",
           "           Band dividers only: one motif per band, never behind text. */"]
    for name, fn in MOTIFS.items():
        light = fn(INK, WASH)
        dark = fn(MOTIF, None)
        out.append(f"        .motif-{name} {{ background-image: {light}; "
                   f"background-repeat: repeat-x; background-position: center; }}")
        out.append(f"        .motif-{name}-dark {{ background-image: {dark}; "
                   f"background-repeat: repeat-x; background-position: center; }}")
    out.append("        .motif-chevron, .motif-chevron-dark, .motif-lozenge,")
    out.append("        .motif-lozenge-dark { height: 40px; }")
    out.append("        .motif-frieze, .motif-frieze-dark { height: 36px; }")
    return "\n".join(out)


def _lum(h: str) -> float:
    h = h.lstrip("#")
    def f(v: float) -> float:
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (f(int(h[i:i + 2], 16)) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def check() -> int:
    """Motif linework has to clear 3:1 on its ground, as a graphic."""
    pairs = [("ink on surface", INK, "#ffffff"), ("ink on green-tint", INK, WASH),
             ("motif-line on unicon-black", MOTIF, INK)]
    bad = 0
    for label, fg, bg in pairs:
        hi, lo = sorted((_lum(fg), _lum(bg)), reverse=True)
        ratio = (hi + 0.05) / (lo + 0.05)
        ok = ratio >= 3
        bad += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} {label:<28} {ratio:.1f}:1")
    return bad


if __name__ == "__main__":
    bad = check()
    print()
    print(css())
    sys.exit(1 if bad else 0)
