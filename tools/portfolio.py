#!/usr/bin/env python3
"""The project numbers, derived from the project database and nowhere else.

The home page used to say "91 projects delivered" in three places and "all 94
projects in the database" in a fourth, and the four sector cards carried
hand-typed counts while tools/portfolio.json held a fifth set that summed to
92. Every one of those numbers was typed by a person, so any of them could
drift, and three of them had.

There is one source of truth: tools/projects.json. This module reads it and
answers the questions the pages ask, so a count cannot be stated anywhere
without coming from here.

The two numbers are different things and are labelled differently on the site:

    completed   91  projects finished and handed over
    listed      94  rows a visitor can see in the database: the 91 plus the
                    3 under way. The cancelled and suspended rows are not
                    shown and are not counted.

Sector counts come from projects_page.sector_of, the same classifier that tags
every row on projects.html, grouped into the four the home page shows. They
therefore sum to `completed` by construction.

It writes the derived half of tools/portfolio.json - totals and sectors -
and leaves the curated half alone: named clients, repeat clients and
flagships are editorial choices, not arithmetic.

It is not imported by chrome.py or homepage.py. projects_page.py imports
chrome and calls chrome.footer() while it loads, so importing this module
from either of those would close a cycle. The numbers travel through
portfolio.json, and tools/consistency.py re-derives them to catch drift.

Run before homepage.py, chrome.py and projects_page.py.

Usage:
    python3 tools/portfolio.py build    write the derived figures
    python3 tools/portfolio.py check    fail if portfolio.json has drifted
    python3 tools/portfolio.py show     print them
"""
from __future__ import annotations

import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "tools", "portfolio.json")


def _pp():
    """projects_page, imported on use. It owns the sector classifier and the
    privacy rules, and it imports chrome while it loads, so it is kept out of
    this module's import time."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import projects_page
    return projects_page

# The home page shows four sectors; projects.html classifies into eight. This
# is the grouping, and it must stay exhaustive: a sector missing from here
# would quietly drop its projects out of the totals, so _groups() checks.
SECTOR_GROUPS = [
    ("Reservoirs & Water Treatment", "build/water-engineering.html", "fa-water",
     ["Bulk Water", "Wastewater"],
     "Reservoirs up to 10 Ml, water and wastewater treatment works, pump stations and pipelines."),
    ("Roads, Bridges & Earthworks", "build/civil-engineering.html", "fa-bridge-water",
     ["Bridges & Heavy Civils"],
     "River bridges, highway culverts, canals, drainage and cut-to-fill platform terracing."),
    ("Turnkey Building", "build/general-building.html", "fa-building",
     ["Commercial & Retail", "Education", "Healthcare", "Residential & Estate"],
     "Retail centres, medical suites, schools and multi-storey commercial work, designed and built."),
    ("Agricultural & Industrial", "build/agricultural-engineering.html", "fa-tractor",
     ["Industrial & Agri-Processing"],
     "Abattoirs, dairy parlours, feed and processing plants, saw mills, factory upgrades and effluent works."),
]


def rows() -> list[dict]:
    return _pp().DB


def _complete() -> list[dict]:
    pp = _pp()
    return [r for r in rows() if pp.clean(r.get("Status")) == "Complete"]


def _years(records: list[dict]) -> list[int]:
    out = []
    for r in records:
        for key in ("Start",):
            v = str(r.get(key) or "")
            for token in v.replace("/", "-").split("-"):
                if len(token) == 4 and token.isdigit():
                    out.append(int(token))
                    break
    return out


def totals() -> dict:
    pp = _pp()
    done = _complete()
    live = [r for r in rows() if pp.clean(r.get("Status")) == "In Progress"]
    years = _years(rows())
    # An employer with more than one project, which is the trust claim the
    # site makes. Private individuals are excluded: the privacy rule renders
    # them as "Private client", and counting them would merge unrelated people.
    employers = collections.Counter(
        pp.employer_of(r) for r in rows() if pp.employer_of(r) and pp.employer_of(r) != "Private client")
    latest = max(years) if years else 0
    return {
        "completed": len(done),
        "in_progress": len(live),
        "listed": len(done) + len(live),
        "first_year": min(years) if years else 0,
        "latest_year": latest,
        # Years elapsed, which is how the company states it: a firm trading
        # from 1991 is 35 years old in 2026, not 36.
        "years_active": latest - min(years) if years else 0,
        "repeat_clients": sum(1 for _, n in employers.items() if n > 1),
        "contract_forms": "JBCC & GCC",
    }


def sectors() -> list[dict]:
    """The four home-page sector cards, counted from the database."""
    pp = _pp()
    counts = collections.Counter(pp.sector_of(r) for r in _complete())
    covered = {s for _, _, _, members, _ in SECTOR_GROUPS for s in members}
    missing = set(pp.SECTORS) - covered
    if missing:
        raise SystemExit(f"tools/portfolio.py: {sorted(missing)} is in projects.html's sector "
                         f"list but no home-page group claims it, so its projects would "
                         f"vanish from the totals")
    out = [{"label": label, "href": href, "icon": icon, "note": note,
            "count": sum(counts[m] for m in members)}
           for label, href, icon, members, note in SECTOR_GROUPS]
    total = sum(s["count"] for s in out)
    if total != len(_complete()):
        raise SystemExit(f"tools/portfolio.py: sector counts sum to {total}, "
                         f"the database has {len(_complete())} completed projects")
    return out


def show() -> None:
    t = totals()
    width = max(len(k) for k in t)
    for k, v in t.items():
        print(f"  {k:<{width}}  {v}")
    print()
    rows_ = sectors()
    for s in rows_:
        print(f"  {s['label']:<18} {s['count']:>3}")
    print(f"  {'sum':<18} {sum(s['count'] for s in rows_):>3}")


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "show":
        show()
        return
    data = json.load(open(DATA, encoding="utf-8"))
    want = {"totals": totals(), "sectors": sectors()}
    stale = [k for k, v in want.items() if data.get(k) != v]
    if cmd == "check":
        if stale:
            print(f"tools/portfolio.json: {', '.join(stale)} no longer matches the project "
                  f"database. Run 'python3 tools/portfolio.py build'.", file=sys.stderr)
            sys.exit(1)
        t = want["totals"]
        print(f"portfolio.json matches the database: {t['completed']} completed, "
              f"{t['in_progress']} under way, {t['repeat_clients']} repeat clients.")
        return
    if not stale:
        print("Already up to date.")
        return
    # Keep the file's own ordering so the diff stays readable.
    out = {}
    for k in data:
        out[k] = want.get(k, data[k])
    for k in want:
        out.setdefault(k, want[k])
    open(DATA, "w", encoding="utf-8").write(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"tools/portfolio.json updated: {', '.join(stale)}")


if __name__ == "__main__":
    main()
