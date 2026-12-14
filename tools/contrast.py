#!/usr/bin/env python3.13
"""Design-system contrast audit.

Resolves the Tailwind colour, size and weight utilities on every element,
works out the ground each piece of text actually sits on, and reports the
pairs that fail WCAG AA.

This exists because the Unicon Africa design system names two contrast gaps
on the live site, and grepping for a colour class cannot tell you what ground
it lands on: text-gray-400 is correct on unicon-black (7.6:1) and far too
faint on white (2.5:1), and the same is true of text-unicon-green. Only the
ancestor chain settles it.

    python3.13 tools/contrast.py             audit every page
    python3.13 tools/contrast.py index.html  audit named pages
    python3.13 tools/contrast.py check       exit 1 if any text fails AA
    python3.13 tools/contrast.py fix         rewrite the classes that fail

It reads the markup rather than rendering it, so it needs no browser and no
network. The cost of that is the three cases it cannot judge, which it counts
and sets aside instead of guessing: text over a photograph, text whose size is
given in viewport units, and grounds painted by a CSS rule rather than a
utility class.
"""
from __future__ import annotations

import os
import re
import sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "tools", "node_modules"}

# Only the Tailwind palette entries this site actually uses, plus the unicon
# theme. A class outside this map is reported as unresolved rather than
# silently treated as inheriting.
PALETTE = {
    "white": "#ffffff", "black": "#000000",
    "gray-50": "#f9fafb", "gray-100": "#f3f4f6", "gray-200": "#e5e7eb",
    "gray-300": "#d1d5db", "gray-400": "#9ca3af", "gray-500": "#6b7280",
    "gray-600": "#4b5563", "gray-700": "#374151", "gray-800": "#1f2937",
    "gray-900": "#111827",
    "red-50": "#fef2f2", "red-500": "#ef4444", "red-600": "#dc2626", "red-700": "#b91c1c",
    "amber-400": "#fbbf24", "amber-500": "#f59e0b",
    # The unicon theme, as tools/theme.py writes it into every page.
    "unicon-black": "#0a0a0a", "unicon-dark": "#1c1c1c", "unicon-slate": "#f4f4f5",
    "unicon-green": "#475c4d", "unicon-green-on-dark": "#7f9c87",
    "unicon-green-tint": "#edefed", "unicon-nav-hover": "#161a17",
    "unicon-border": "#e5e7eb", "unicon-line-dark": "#1f2937",
    "unicon-ink-soft": "#374151",
    "unicon-muted": "#4b5563", "unicon-subtle": "#6b7280",
    "unicon-on-dark-muted": "#9ca3af",
    "unicon-line-drafting": "#1f5a7a", "unicon-hatch-line": "#56697a",
    "unicon-hatch-on-dark": "#c5d0d6", "unicon-annotation": "#8a4a14",
    "unicon-line-construction": "#9ca3af",
}

# Only a breakpoint prefix still describes how the element rests. A class
# behind selection:, hover:, focus: or a pseudo-element variant paints
# something other than the resting state, so it must not be read as the
# element's own colour - <body class="selection:bg-unicon-green
# selection:text-white"> would otherwise make the whole document green.
RESPONSIVE = {"sm", "md", "lg", "xl", "2xl"}

SIZES = {"xs": 12, "sm": 14, "base": 16, "lg": 18, "xl": 20, "2xl": 24, "3xl": 30,
         "4xl": 36, "5xl": 48, "6xl": 60, "7xl": 72, "8xl": 96, "9xl": 128}
WEIGHTS = {"thin": 100, "extralight": 200, "light": 300, "normal": 400, "medium": 500,
           "semibold": 600, "bold": 700, "extrabold": 800, "black": 900}

# Fallback for a page whose <style> block has no body rule. The real values
# are read per page: four pages are dark documents (white on #050505 or
# #0a0a0a), and assuming the light default there would report every heading
# on them as invisible.
BODY = ("#0a0a0a", "#ffffff")

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
IGNORE = {"script", "style", "noscript", "svg", "path", "template", "head",
          "title", "option", "select", "textarea"}

UNRESOLVED_BG = "?"


def resting(cls: str) -> tuple[str, bool] | None:
    """The utility as it rests, and whether a breakpoint gates it."""
    *prefixes, bare = cls.split(":")
    if any(p not in RESPONSIVE for p in prefixes):
        return None
    return bare, bool(prefixes)


def rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexs(c: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(v):02x}" for v in c)


def over(fg: tuple[float, float, float], alpha: float,
         bg: tuple[float, float, float]) -> tuple[float, float, float]:
    return tuple(f * alpha + b * (1 - alpha) for f, b in zip(fg, bg))


def luminance(c: tuple[float, float, float]) -> float:
    def f(v: float) -> float:
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (f(v) for v in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def colour_of(token: str) -> tuple[str, float] | None:
    """Resolve the colour part of a text-* or bg-* class to (hex, alpha)."""
    alpha = 1.0
    if "/" in token:
        token, _, pct = token.partition("/")
        try:
            alpha = int(pct) / 100
        except ValueError:
            return None
    if token.startswith("[") and token.endswith("]"):
        inner = token[1:-1]
        if re.fullmatch(r"#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}", inner):
            return inner.lower(), alpha
        return None
    if token in PALETTE:
        return PALETTE[token], alpha
    return None


def size_of(classes: list[str]) -> float | None:
    """The rendered font size in px, taking the unprefixed (mobile) value."""
    best = None
    for c in classes:
        got = resting(c)
        if got is None:
            continue
        bare, prefixed = got
        if not bare.startswith("text-"):
            continue
        token = bare[5:]
        px: float | None = None
        if token in SIZES:
            px = SIZES[token]
        elif token.startswith("[") and token.endswith("]"):
            m = re.fullmatch(r"\[(\d+(?:\.\d+)?)(px|rem|vw|vh)\]", token)
            if not m:
                continue
            value, unit = float(m.group(1)), m.group(2)
            if unit == "px":
                px = value
            elif unit == "rem":
                px = value * 16
            else:
                px = -1.0  # viewport unit: size not knowable from the markup
        if px is None:
            continue
        if not prefixed:
            return px
        best = px if best is None else min(best, px)
    return best


def weight_of(classes: list[str]) -> int | None:
    for c in classes:
        got = resting(c)
        if got is None:
            continue
        bare = got[0]
        if bare.startswith("font-") and bare[5:] in WEIGHTS:
            return WEIGHTS[bare[5:]]
    return None


class Node:
    __slots__ = ("tag", "classes", "style", "text", "parent", "fg", "fga", "bg",
                 "size", "weight", "raw", "pos")

    def __init__(self, tag: str, classes: list[str], style: str, parent):
        self.tag = tag
        self.classes = classes
        self.style = style
        self.parent = parent
        self.text: list[str] = []
        self.fg = self.bg = None
        self.fga = 1.0
        self.size = self.weight = None
        self.raw = ""
        self.pos = (0, 0)


class Tree(HTMLParser):
    """Builds just enough of a tree to resolve inherited colour and ancestor grounds."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", [], "", None)
        self.cur = self.root
        self.nodes: list[Node] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in IGNORE:
            self.skip += 1
            return
        if self.skip:
            return
        node = Node(tag, (a.get("class") or "").split(), a.get("style") or "", self.cur)
        node.raw = self.get_starttag_text() or ""
        node.pos = self.getpos()
        self.nodes.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_endtag(self, tag):
        if tag in IGNORE:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or tag in VOID:
            return
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        if self.skip:
            return
        if data.strip():
            self.cur.text.append(data.strip())


def own_background(node: Node) -> tuple[str, float] | None:
    """This element's own background: (hex, alpha), ('?', 1) if a rule paints it."""
    m = re.search(r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,6})", node.style)
    if m:
        return m.group(1).lower(), 1.0
    for c in node.classes:
        got = resting(c)
        if got is None:
            continue
        bare = got[0]
        if bare in ("bg-transparent", "bg-pattern", "bg-cover", "bg-center", "bg-no-repeat"):
            continue
        if not bare.startswith("bg-"):
            continue
        token = bare[3:]
        if token.startswith("[url(") or token.startswith("[linear-gradient"):
            return UNRESOLVED_BG, 1.0
        if re.fullmatch(r"(gradient|opacity|clip|blend|fixed|local|scroll|origin|repeat|auto|contain|top|bottom|left|right)(-.*)?", token):
            continue
        got = colour_of(token)
        if got is None:
            return UNRESOLVED_BG, 1.0
        return got
    if re.search(r"background", node.style):
        return UNRESOLVED_BG, 1.0
    return None


def body_colours(text: str) -> tuple[str, str]:
    """The (colour, background) the page's own body rule sets."""
    m = re.search(r"body\s*\{([^}]*)\}", text)
    if not m:
        return BODY
    rule = m.group(1)
    fg = re.search(r"(?<!-)\bcolor\s*:\s*(#[0-9a-fA-F]{3,6})", rule)
    bg = re.search(r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,6})", rule)
    return (fg.group(1).lower() if fg else BODY[0],
            bg.group(1).lower() if bg else BODY[1])


def resolve(nodes: list[Node], body: tuple[str, str] = BODY) -> None:
    """Fill in inherited colour, size and weight, and each node's ground."""
    for node in nodes:
        parent = node.parent
        fg = fga = None
        m = re.search(r"(?<!-)\bcolor\s*:\s*(#[0-9a-fA-F]{3,6})", node.style)
        if m:
            fg, fga = m.group(1).lower(), 1.0
        else:
            for c in node.classes:
                rest = resting(c)
                if rest is None or not rest[0].startswith("text-"):
                    continue
                got = colour_of(rest[0][5:])
                if got:
                    fg, fga = got
                    break
        if fg is None:
            fg = parent.fg if parent.fg is not None else body[0]
            fga = parent.fga if parent.fg is not None else 1.0
        node.fg, node.fga = fg, fga

        own = own_background(node)
        if own is None:
            node.bg = parent.bg if parent.bg is not None else [(body[1], 1.0)]
        elif own[0] == UNRESOLVED_BG:
            node.bg = [(UNRESOLVED_BG, 1.0)]
        elif own[1] >= 0.999:
            node.bg = [own]
        else:
            # A translucent layer: keep it stacked on what is beneath so the
            # composite is right (bg-unicon-green/20 on unicon-black).
            beneath = parent.bg if parent.bg is not None else [(body[1], 1.0)]
            node.bg = ([own] + beneath) if beneath[0][0] != UNRESOLVED_BG else [(UNRESOLVED_BG, 1.0)]

        size = size_of(node.classes)
        node.size = size if size is not None else (parent.size if parent.size is not None else 16.0)
        weight = weight_of(node.classes)
        node.weight = weight if weight is not None else (parent.weight if parent.weight is not None else 400)


def flatten(stack: list[tuple[str, float]]) -> tuple[float, float, float] | None:
    if stack[0][0] == UNRESOLVED_BG:
        return None
    out = rgb(stack[-1][0])
    for h, a in reversed(stack[:-1]):
        out = over(rgb(h), a, out)
    return out


def audit(rel: str) -> tuple[list[dict], dict[str, int]]:
    text = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
    tree = Tree()
    tree.feed(text)
    resolve(tree.nodes, body_colours(text))
    starts = line_starts(text)
    spans = generated_spans(text)

    fails: list[dict] = []
    counts = {"checked": 0, "on_image": 0, "viewport_size": 0}
    for node in tree.nodes:
        if not " ".join(node.text).strip():
            continue
        ground = flatten(node.bg)
        if ground is None:
            counts["on_image"] += 1
            continue
        if node.size is not None and node.size < 0:
            counts["viewport_size"] += 1
            continue
        counts["checked"] += 1
        fg = rgb(node.fg)
        if node.fga < 0.999:
            fg = over(fg, node.fga, ground)
        large = node.size >= 24 or (node.size >= 18.66 and node.weight >= 700)
        need = 3.0 if large else 4.5
        r = ratio(fg, ground)
        if r + 0.005 < need:
            label = node.tag
            cls = [c for c in node.classes if c.startswith(("text-", "bg-", "font-"))][:4]
            if cls:
                label += "." + ".".join(cls)
            line, col = node.pos
            fails.append({
                "fg": hexs(fg), "bg": hexs(ground), "need": need,
                "ratio": round(r, 2), "label": label,
                "block": owner(spans, starts[line - 1] + col),
                "text": re.sub(r"\s+", " ", " ".join(node.text))[:46],
            })
    return fails, counts


# --- repair -----------------------------------------------------------------

# Where a colour lands on the wrong ground these are the tokens to try, in
# order, until one meets AA. The ladders follow the design system: the brand
# green steps to green-on-dark on a dark band, a grey meta line on a light
# card steps to subtle and then muted, and text sitting on a brand fill
# becomes on-brand white.
LADDERS = {
    True: {  # dark ground
        "green": ["unicon-green-on-dark", "gray-300", "white"],
        "grey": ["gray-400", "gray-300", "white"],
        "ink": ["white"],
        "red": ["red-500", "white"],
        "paper": ["white"],
        "other": ["gray-300", "white"],
    },
    False: {  # light ground
        "green": ["unicon-green", "unicon-black"],
        "grey": ["unicon-subtle", "unicon-muted", "gray-700", "unicon-black"],
        "ink": ["unicon-black"],
        "red": ["red-600", "red-700"],
        "paper": ["unicon-black"],
        "other": ["unicon-muted", "unicon-black"],
    },
}

FAMILY = {
    "#475c4d": "green", "#7f9c87": "green",
    "#d1d5db": "grey", "#9ca3af": "grey", "#6b7280": "grey",
    "#4b5563": "grey", "#374151": "grey", "#e5e7eb": "grey",
    "#0a0a0a": "ink", "#000000": "ink", "#1c1c1c": "ink", "#111827": "ink",
    "#1f2937": "ink",
    "#ffffff": "paper",
    "#ef4444": "red", "#dc2626": "red", "#b91c1c": "red",
}

MARKER = re.compile(rb"<!--\s*([A-Z0-9_]+(?::[A-Z0-9_]+)*):(START|END)\b")
CLASS_ATTR = re.compile(r"""(\sclass\s*=\s*)(["'])(.*?)\2""", re.S)


def is_dark(ground: tuple[float, float, float]) -> bool:
    return luminance(ground) < 0.18


def remedy(fg: str, ground: tuple[float, float, float], need: float) -> str | None:
    """The first token up the ladder that clears AA on this ground."""
    family = FAMILY.get(fg, "other")
    for token in LADDERS[is_dark(ground)][family]:
        if ratio(rgb(PALETTE[token]), ground) + 0.005 >= need:
            return token
    return None


def generated_spans(text: str) -> list[tuple[int, int, str]]:
    """Ranges owned by a generator, which must be fixed at the source."""
    spans, open_at = [], {}
    for m in re.finditer(r"<!--\s*([A-Z0-9_]+(?::[A-Z0-9_]+)*):(START|END)\b", text):
        name, kind = m.group(1), m.group(2)
        if kind == "START":
            open_at[name] = m.start()
        elif name in open_at:
            spans.append((open_at.pop(name), m.end(), name))
    return spans


def line_starts(text: str) -> list[int]:
    out, running = [], 0
    for line in text.split("\n"):
        out.append(running)
        running += len(line) + 1
    return out


def owner(spans: list[tuple[int, int, str]], at: int) -> str:
    """The generated block a position falls in, or '-' for hand-written markup."""
    for a, b, name in spans:
        if a <= at < b:
            return name
    return "-"


def own_colour_class(node: Node) -> str | None:
    """The class that gives this element its own text colour, if it has one."""
    for c in node.classes:
        rest = resting(c)
        if rest is None or not rest[0].startswith("text-"):
            continue
        if colour_of(rest[0][5:]):
            return c
    return None


def fix_page(rel: str) -> tuple[int, int, list[str]]:
    """Rewrite the colour classes that fail AA. Returns (fixed, in_generated, notes)."""
    path = ROOT / rel
    text = path.read_text(encoding="utf-8", errors="replace")
    tree = Tree()
    tree.feed(text)
    resolve(tree.nodes, body_colours(text))

    starts = line_starts(text)
    spans = generated_spans(text)

    edits: list[tuple[int, int, str]] = []
    in_generated, notes = 0, []
    for node in tree.nodes:
        if not " ".join(node.text).strip():
            continue
        ground = flatten(node.bg)
        if ground is None or (node.size is not None and node.size < 0):
            continue
        fg = rgb(node.fg)
        if node.fga < 0.999:
            fg = over(fg, node.fga, ground)
        large = node.size >= 24 or (node.size >= 18.66 and node.weight >= 700)
        need = 3.0 if large else 4.5
        if ratio(fg, ground) + 0.005 >= need:
            continue

        token = remedy(hexs(fg), ground, need)
        if token is None:
            notes.append(f"{rel}: no token on the ladder clears {need}:1 for "
                         f"{hexs(fg)} on {hexs(ground)}")
            continue

        line, col = node.pos
        at = starts[line - 1] + col
        if text[at:at + len(node.raw)] != node.raw:
            notes.append(f"{rel}: could not locate <{node.tag}> at line {line}")
            continue
        if owner(spans, at) != "-":
            in_generated += 1
            continue

        current = own_colour_class(node)
        if current:
            prefix = current[:-len(current.split(":")[-1])]
            replacement = [prefix + "text-" + token if c == current else c
                           for c in node.classes]
        else:
            replacement = node.classes + ["text-" + token]
        new_value = " ".join(replacement)

        m = CLASS_ATTR.search(node.raw)
        if m:
            raw = node.raw[:m.start(3)] + new_value + node.raw[m.end(3):]
        else:
            raw = re.sub(r"^<(\w+)", lambda g: f'<{g.group(1)} class="{new_value}"',
                         node.raw, count=1)
        edits.append((at, len(node.raw), raw))

    for at, length, raw in sorted(edits, reverse=True):
        text = text[:at] + raw + text[at + length:]
    if edits:
        path.write_text(text, encoding="utf-8")
    return len(edits), in_generated, notes


def pages(args: list[str]) -> list[str]:
    if args:
        return args
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        out += [str(Path(dirpath, n).relative_to(ROOT)) for n in filenames if n.endswith(".html")]
    return sorted(out)


def main() -> int:
    args = [a for a in sys.argv[1:] if a not in ("check", "fix")]
    check = "check" in sys.argv[1:]
    targets = pages(args)

    if "fix" in sys.argv[1:]:
        fixed = generated = 0
        notes: list[str] = []
        for rel in targets:
            f, g, n = fix_page(rel)
            fixed += f
            generated += g
            notes += n
        print(f"rewrote {fixed} colour classes across {len(targets)} pages")
        if generated:
            print(f"{generated} failing nodes sit inside generated blocks - fix the "
                  f"generator in tools/ and regenerate, or they will come back")
        for n in notes[:20]:
            print("  " + n)
        return 0

    groups: dict[tuple, dict] = defaultdict(lambda: {"n": 0, "pages": set(), "examples": []})
    totals = {"checked": 0, "on_image": 0, "viewport_size": 0}
    for rel in targets:
        fails, counts = audit(rel)
        for k in totals:
            totals[k] += counts[k]
        for f in fails:
            g = groups[(f["fg"], f["bg"], f["need"], f["block"])]
            g["n"] += 1
            g["pages"].add(rel)
            g["ratio"] = f["ratio"]
            if len(g["examples"]) < 2:
                g["examples"].append(f'{rel}  {f["label"]}  "{f["text"]}"')

    print(f"{len(targets)} pages, {totals['checked']} text nodes measured "
          f"({totals['on_image']} over photographs, {totals['viewport_size']} sized in "
          f"viewport units - both set aside)")
    if not groups:
        print("PASS - every measurable text node meets WCAG AA")
        return 0

    order = sorted(groups.items(), key=lambda kv: -kv[1]["n"])
    print(f"FAIL - {sum(g['n'] for _, g in order)} nodes below AA "
          f"in {len(order)} colour pairs\n")
    for (fg, bg, need, block), g in order:
        where = "hand-written" if block == "-" else f"generated block {block}"
        print(f"  {fg} on {bg}   {g['ratio']}:1, needs {need}:1   "
              f"{g['n']} nodes on {len(g['pages'])} pages, {where}")
        for ex in g["examples"]:
            print(f"      {ex}")
        print()
    return 1 if check else 0


if __name__ == "__main__":
    sys.exit(main())
