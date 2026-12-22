#!/usr/bin/env python3
"""Assert the whole site still hangs together.

This exists because the site had drifted badly: six different top-level menus,
twenty different footers, eleven pages with no analytics, thirty-three with no
favicon, six with no navigation at all, and root-relative links that resolved
to a directory with no index page. Every one of those was invisible until
someone went looking. This makes them visible on every pull request.

Usage:
    python3 tools/consistency.py        report and exit 1 on any failure
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://www.uniconsa.co.za"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}

# Every content page must carry these exactly once.
REQUIRED = {
    r'<nav id="navbar"': "site navigation",
    r'id="mobile-menu"': "mobile menu",
    r"<footer": "footer",
    r'id="cookie-banner"': "POPIA consent banner",
    r'class="whatsapp-fab"': "WhatsApp button",   # except NO_FAB, below
    r'<link rel="canonical"': "canonical tag",
    # Two rel="icon" links ship together, SVG first and a PNG behind it for
    # browsers that take no SVG, so the SVG is what gets counted.
    r'rel="icon" href="/assets/logo/favicon\.svg"': "favicon",
    r'rel="apple-touch-icon"': "home screen icon",
    r'property="og:title"': "Open Graph title",
    # GA is loaded only after a human interacts (tools/chrome.py analytics()).
    # An ungated snippet would start counting bots again the moment it shipped.
    r"<!-- CHROME:ANALYTICS:START": "gated GA4 block",
    r"googletagmanager\.com/gtag/js\?id=' \+ ID": "GA4 loader inside the gate",
    r"document\.addEventListener\('DOMContentLoaded'": "shared script",
    # contact_click is a GA4 key event. It used to be pasted in by hand and one
    # generator quietly dropped it, so the block is owned by chrome.py and its
    # presence is asserted here.
    r"<!-- CHROME:TRACKING:START": "contact_click tracking block",
    r"'contact_click'": "contact_click event",
    # Every page used to carry its own copy of the Tailwind config and the
    # copies had drifted, so a design token existed on some pages and not
    # others. tools/theme.py owns the one copy.
    r"<!-- THEME:START": "design token block",
    r"'green-on-dark': '#7f9c87'": "green-on-dark token",
    # POPIA section 69 wants consent that is voluntary, specific and informed.
    # The old banner had one button and told the visitor that carrying on
    # reading was consent. These four assert the parts that make the new one
    # mean something: the banner, a real way to say no, the Consent Mode v2
    # default, and the key the answer is stored under.
    r"<!-- CHROME:CONSENT:START": "POPIA consent banner",
    r'id="consent-decline"': "decline button",
    r"analytics_storage: 'denied'": "Consent Mode v2 denied default",
    r"var KEY = 'unicon_consent'": "consent storage key",
}


# Careers and Supplier Registration each have a form, and an applicant or a
# supplier who opens a WhatsApp chat instead leaves no record anybody can
# filter, count or come back to. Both pages drop the floating button so the
# form is the only route, which is the point of having built them.
NO_FAB = {"contact/join-unicon.html", "contact/supplier-network.html"}


# Hand-written classes, as opposed to Tailwind utilities. tools/theme.py owns
# the first row and a half - the WhatsApp button, the nav dropdown hooks and
# the sideways-scroll cue moved there so they could be changed in one place -
# and the rest belong to the page that uses them.
CUSTOM_CLASSES = {
    "bg-pattern", "bg-blueprint", "bg-blueprint-dark", "link-underline",
    "whatsapp-fab", "nav-item", "nav-dropdown", "scroll-cue-dark",
    "animate-fade-up", "timeline-line", "no-scrollbar",
    "hero-img", "hero-img-container", "text-outline",
}


class Balance(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append(f"stray </{tag}>")
        elif self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack[-1] != tag:
                self.errors.append(f"unclosed <{self.stack.pop()}>")
            self.stack.pop()
        else:
            self.errors.append(f"stray </{tag}>")


sys.path.insert(0, os.path.join(ROOT, "tools"))
import company  # noqa: E402  (identity, address and contact details)


def project_counts(pages: list[str]) -> list[str]:
    """Every project count on the site has to come out of the database.

    The home page used to say "91 projects delivered" in three places and
    "all 94 projects in the database" in a fourth, while the four sector
    cards carried hand-typed numbers and portfolio.json held a fifth set that
    summed to 92. All five were typed by a person. This re-derives them and
    checks the pages against the answer.
    """
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import portfolio

    fails = []
    want = {"totals": portfolio.totals(), "sectors": portfolio.sectors()}
    have = json.load(open("tools/portfolio.json", encoding="utf-8"))
    for key, value in want.items():
        if have.get(key) != value:
            fails.append(f"tools/portfolio.json: {key} no longer matches the project database "
                         f"- run 'python3 tools/portfolio.py build'")

    total = want["totals"]["completed"]
    # A card states its own slice, so a phrase may be the completed total, one
    # of the home page's four sector groups, or one of the Build hub's eight
    # disciplines. All three come out of the same database; a number that is
    # none of them was typed by hand.
    import build_pages
    rows = build_pages.load_projects()
    content = json.load(open("tools/build_pages.json", encoding="utf-8"))
    picks = [build_pages.select(rows, c["select"])
             for slug, c in content.items() if not slug.startswith("_")]
    disciplines = {len(p) for p in picks}
    disciplines |= {sum(1 for r in p if r["status"] == "Complete") for p in picks}
    allowed = {total} | {s["count"] for s in want["sectors"]} | disciplines
    allowed.discard(0)
    # A stat tile is a number in one element and its label in the next.
    labelled = {"projects completed": total, "projects delivered": total,
                "years in business": want["totals"]["years_active"],
                "repeat clients": want["totals"]["repeat_clients"]}
    tile = re.compile(r">\s*(\d{1,4})\s*</(?:p|div|span|dd)>\s*"
                      r"<(?:p|div|span|dt)[^>]*>\s*([A-Za-z ]+?)\s*<", re.I)
    phrase = re.compile(r"\b(\d{1,4}) (?:completed projects|projects delivered|"
                        r"projects completed|project(?:s)? in the database)\b", re.I)
    for f in pages:
        src = open(f, encoding="utf-8").read()
        for m in tile.finditer(src):
            expect = labelled.get(m.group(2).strip().lower())
            if expect is not None and int(m.group(1)) != expect:
                fails.append(f"{f}: a tile labelled {m.group(2).strip()!r} says {m.group(1)}, "
                             f"the database says {expect}")
        for m in phrase.finditer(src):
            if int(m.group(1)) not in allowed:
                fails.append(f"{f}: {m.group(0)!r} matches neither the completed total "
                             f"({total}) nor any sector count "
                             f"({', '.join(str(n) for n in sorted(allowed - {total}))})")
    return fails


def main() -> None:
    os.chdir(ROOT)
    files = sorted(f.replace(os.sep, "/") for f in glob.glob("**/*.html", recursive=True))
    local = set(files)
    dirs = {os.path.dirname(f) for f in files if os.path.dirname(f)}
    fails: list[str] = project_counts(files)
    content = 0

    for f in files:
        s = open(f, encoding="utf-8").read()
        stub = 'http-equiv="refresh"' in s
        exempt = stub or f == "404.html"

        b = Balance()
        b.feed(s)
        if b.errors or b.stack:
            fails.append(f"{f}: unbalanced HTML - "
                         + ", ".join(b.errors[:3] + [f"unclosed <{t}>" for t in b.stack[:3]]))

        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
            try:
                json.loads(m.group(1))
            except Exception as e:
                fails.append(f"{f}: invalid JSON-LD - {e}")

        # Page links are absolute, so a GitHub Pages path is never ambiguous.
        # An asset the site serves itself - the font, for one - is the opposite
        # case: root-relative is correct there, because an absolute URL hard
        # codes the domain and stops the page previewing locally.
        for h in re.findall(r'href="(/[^"/][^"]*)"', s):
            if h.startswith("/assets/"):
                continue
            fails.append(f"{f}: root-relative link {h} - use the absolute form")
        for m in re.finditer(r'href="' + re.escape(BASE) + r'/([^"#?]*)', s):
            p = m.group(1) or "index.html"
            if p.endswith("/"):
                p += "index.html"
            if not p.endswith(".html"):
                continue
            p = p.replace("&amp;", "&")
            if p not in local:
                why = " (a directory of that name exists, so this 404s)" if p[:-5] in dirs else ""
                fails.append(f"{f}: dead link -> {p}{why}")

        if exempt:
            continue
        content += 1

        if re.search(r'<script async src="https://www\.googletagmanager\.com/gtag/js', s):
            fails.append(f"{f}: loads gtag.js directly - GA must go through the "
                         f"consent gate in tools/chrome.py")

        # The old banner stored an acknowledgement. Honouring that key again
        # would turn analytics on for everyone who clicked the old button,
        # which is the opposite of an opt-in.
        if "unicon_cookie_consent" in s:
            fails.append(f"{f}: still reads the old unicon_cookie_consent key - "
                         f"an acknowledgement is not an opt-in")

        # A second config would silently win or lose depending on load order,
        # and either way the page stops matching the design system.
        if len(re.findall(r"tailwind\.config", s)) != 1:
            fails.append(f"{f}: {len(re.findall(r'tailwind.config', s))} Tailwind configs - "
                         f"the only one belongs to tools/theme.py")

        # A class with no rule behind it fails silently: the footer put
        # .link-underline on 23 pages that had no rule for it, so the hover
        # drew nothing and nobody noticed. Tailwind utilities are not checked
        # here, only the hand-written ones.
        styles = " ".join(re.findall(r"<style>(.*?)</style>", s, re.S))
        defined = set(re.findall(r"\.([a-zA-Z][\w-]*)", styles))
        used = set()
        for attr in re.findall(r'class="([^"]*)"', s):
            used |= {c.split(":")[-1] for c in attr.split()}
        for name in sorted(CUSTOM_CLASSES & used - defined):
            fails.append(f"{f}: uses .{name} but no stylesheet on the page defines it")

        # tools/english.py cannot read inside a JSON-LD block, because that is
        # where the schema.org type names live and "Organization" must not be
        # respelled. Its one prose value is the description, which is a copy of
        # the meta tag, so the copy is checked instead.
        meta_desc = re.search(r'<meta name="description" content="(.*?)">', s, re.S)
        for m in re.finditer(r'"description":\s*"(.*?)(?<!\\)"', s, re.S):
            if meta_desc and m.group(1).startswith("Unicon") and \
                    m.group(1) != meta_desc.group(1) and \
                    m.group(1).replace("&amp;", "&") != meta_desc.group(1).replace("&amp;", "&"):
                if len(m.group(1)) > 40 and len(meta_desc.group(1)) > 40 and \
                        m.group(1)[:40] == meta_desc.group(1)[:40]:
                    fails.append(f"{f}: the JSON-LD description and the meta description "
                                 f"have drifted apart")

        # A share card is the first thing anyone sees of a link, and two ways
        # of getting it wrong are silent: a raw space, which some platforms
        # will not fetch at all, and the wordmark, which is 591x194 and
        # transparent and so letterboxes or renders on an unpredictable
        # ground everywhere it is posted.
        og = re.search(r'<meta property="og:image" content="([^"]*)"', s)
        if og:
            if " " in og.group(1):
                fails.append(f"{f}: the og:image URL has a raw space - encode it as %20")
            if "/assets/logo/" in og.group(1):
                fails.append(f"{f}: the og:image is the wordmark - a share card needs a "
                             f"photograph, not a transparent 591x194 logo")

        # The address lived in the footer, the contact page and two places in
        # the structured data. tools/company.py holds it now, and the office
        # may move, so a fifth copy must not creep back in.
        for m in re.finditer(r'[^<>"]*\bHilton Ave\b[^<>"]*', s):
            got = m.group(0).strip().rstrip(",")
            if got not in (company.STREET, company.STREET_FULL):
                fails.append(f"{f}: address {got!r} is not what tools/company.py produces "
                             f"({company.STREET!r} or the joined form)")

        for pat, name in REQUIRED.items():
            if f in NO_FAB and "whatsapp-fab" in pat:
                # These two pages are meant to be answered on their form, not
                # on a chat thread nobody can track, so the floating button is
                # deliberately absent. Asserted the other way round below.
                if 'class="whatsapp-fab"' in s:
                    fails.append(f"{f}: the floating WhatsApp button is back; "
                                 f"this page is meant to collect its enquiries on its form")
                continue
            n = len(re.findall(pat, s))
            if n != 1:
                fails.append(f"{f}: {name} appears {n}x, expected once")

        t = re.search(r"<title>(.*?)</title>", s, re.S)
        d = re.search(r'<meta name="description" content="(.*?)">', s, re.S)
        if not t or len(t.group(1)) > 60:
            fails.append(f"{f}: title missing or over 60 chars ({len(t.group(1)) if t else 0})")
        if not d or len(d.group(1)) > 160:
            fails.append(f"{f}: description missing or over 160 chars ({len(d.group(1)) if d else 0})")

        # the WhatsApp button opens a new tab, so it needs rel and a label
        fab = re.search(r'<a href="(https://wa\.me/[^"]*)"([^>]*)class="whatsapp-fab"', s)
        if fab:
            if "27664834709" not in fab.group(1):
                fails.append(f"{f}: WhatsApp button points at an unexpected number")
            if "noopener" not in fab.group(2):
                fails.append(f"{f}: WhatsApp button is missing rel=\"noopener noreferrer\"")
        if 'href="whatsapp://' in s:
            fails.append(f"{f}: whatsapp:// link - desktop browsers ignore it, use https://wa.me/")

        # The button sits on top of the consent banner unless it is lifted out of
        # the way, which costs the banner part of its Accept button on mobile.
        if "whatsapp-fab" in s and 'id="cookie-banner"' in s:
            if "var(--fab-lift" not in s:
                fails.append(f"{f}: WhatsApp button does not reserve room for the consent banner "
                             f"(missing var(--fab-lift) in its CSS rule)")
            elif "'--fab-lift'" not in s and '"--fab-lift"' not in s:
                fails.append(f"{f}: nothing sets --fab-lift, so the WhatsApp button never moves")

    if fails:
        print(f"{len(fails)} consistency problem(s):", file=sys.stderr)
        for x in fails:
            print("  -", x, file=sys.stderr)
        sys.exit(1)
    print(f"{len(files)} pages checked ({content} content pages): navigation, footer, consent "
          f"banner, WhatsApp button, analytics, favicon, Open Graph, metadata and links all consistent.")


if __name__ == "__main__":
    main()
