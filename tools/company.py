#!/usr/bin/env python3
"""Who the company is and where it is - held once, used everywhere.

The address was typed into the footer, the contact page and two places in the
structured data. The office may move, so four copies is three too many.
Everything here is consumed by tools/chrome.py, tools/schema.py and the
contact page, and tools/consistency.py fails any page that states an address
these values do not produce.

NAP consistency: the name, address and phone must keep matching the Google
Business Profile, or the local search results lose the entity match they rest
on. STREET is therefore spelled exactly as the Google listing spells it,
"Ave" and all, and is only laid out differently for reading. If the listing is
corrected, correct it here and the whole site follows.

The legal identifiers below are blank on purpose. A registration number, VAT
number, CIDB grading or ISO certificate is a claim a client may check, so each
renders only once its real value is filled in here; while a value is blank,
nothing is shown rather than a placeholder a reader would take as fact.

Usage:
    python3 tools/company.py        print the values and what is still missing
"""
from __future__ import annotations

# ---------------------------------------------------------------- identity
# Two different things, and they part company in 2027.
#
# BRAND is what the public calls us and what the site says in running text,
# in a page title and in alt text. The Unicon Africa design system makes
# Unicon Africa the group's public identity from 2027, and the word
# Construction falls out of the wordmark then.
#
# LEGAL_NAME is the entity that signs a contract. Chris confirmed on
# 19 December 2026 that the contracting entity is now Unicon Africa (Pty) Ltd,
# registration 2026/802982/07, so the brand and the entity have converged and
# the site says the same name in both places. Past project records that name
# the company that held a past contract are left alone: they are a statement
# about who signed then, not about who signs now.
#
# tools/brand.py does the changeover: it knows which occurrences are the
# brand and which are the entity, a social handle or a file name, and it
# refuses to touch the second kind. Run `python3 tools/brand.py check` to see
# the inventory before anything moves.
BRAND = "Unicon Africa"
# The name before the changeover. tools/brand.py treats it as the brand too,
# so a leftover is found and moved rather than sitting there looking
# deliberate - which is what happened to every article's JSON-LD, in the one
# place a search engine reads.
BRAND_PREVIOUS = "Unicon Construction"
LEGAL_NAME = "Unicon Africa (Pty) Ltd"

# Kept as the old name for the generators that already import it.
NAME = BRAND

# The master logo is one drawing: the faceted mark, UNICON, and AFRICA
# letter-spaced beneath it. The site used to set that last word as live text
# beside a wordmark that only read UNICON, because there was no drawing of
# the new lockup. There is now, and the design system says never to retype
# AFRICA or separate the mark from the wordmark, so the whole name comes
# from the image and LOGO_ALT is simply the brand.
LOGO_ALT = BRAND

# ----------------------------------------------------------------- address
# Split where it breaks for reading. STREET_FULL rejoins them for the
# structured data, which has to match the Google listing character for
# character.
# The old value read "Office 2 Level, One Offices, 10 Hilton Ave, Leonard",
# which was garbled. Chris gave the correct form on 19 December 2026.
BUILDING = ""
STREET = "10 Hilton Avenue, Leonard"
STREET_FULL = STREET
SUBURB = "Hilton"
PROVINCE = "KwaZulu-Natal"
POSTCODE = "3245"
COUNTRY = "South Africa"
COUNTRY_CODE = "ZA"
PLUS_CODE = "F73X+CP Hilton"
LAT, LNG = -29.5463952, 30.2993058
MAP = "https://maps.app.goo.gl/CYPtcrXV1PaPb5Zh9"

# ------------------------------------------------------------------ contact
PHONE_HREF = "tel:+27664834709"
PHONE_TEXT = "+27 66 483 4709"
WHATSAPP = "27664834709"
EMAIL = "info@uniconsa.co.za"

# ------------------------------------------------- legal identifiers, if held
# Fill a value in and it appears; leave it blank and nothing is claimed.
REGISTRATION = "2026/802982/07"   # confirmed by Chris, 19 December 2026
VAT = ""                 # VAT registration number
CIDB = ""                # CIDB grading, e.g. 7CE PE
ISO_9001 = ""            # certificate number; the footer badge waits on this

# What each blank identifier would unlock, for the report below.
_PENDING = {
    "REGISTRATION": "the registered number in the footer legal line",
    "VAT": "the VAT number in the footer legal line",
    "CIDB": "the CIDB grading in the footer legal line",
    "ISO_9001": "the ISO 9001 badge in the footer",
}


def address_lines() -> list[str]:
    """The address over four lines, which is how it reads properly. On one
    line and in capitals it reads as a garble."""
    lines = [BUILDING, STREET, f"{SUBURB}, {POSTCODE}", f"{PROVINCE}, {COUNTRY}"]
    return [x for x in lines if x]


def address_one_line() -> str:
    return ", ".join(x for x in [STREET_FULL, SUBURB, PROVINCE, POSTCODE, COUNTRY] if x)


def postal_address() -> dict:
    """schema.org PostalAddress."""
    return {"@type": "PostalAddress", "streetAddress": STREET_FULL,
            "addressLocality": SUBURB, "addressRegion": PROVINCE,
            "postalCode": POSTCODE, "addressCountry": COUNTRY_CODE}


def legal_line(year: str = "") -> str:
    """The footer legal line: the registered name, and whichever identifiers
    have been confirmed."""
    parts = [f"&copy; {year}{LEGAL_NAME}" if year else f"&copy; {LEGAL_NAME}"]
    if REGISTRATION:
        parts.append(f"Reg. No. {REGISTRATION}")
    if VAT:
        parts.append(f"VAT No. {VAT}")
    if CIDB:
        parts.append(f"CIDB {CIDB}")
    return " &middot; ".join(parts)


def missing() -> list[str]:
    return [f"{k}: would show {why}" for k, why in _PENDING.items() if not globals()[k]]


if __name__ == "__main__":
    print(f"  {LEGAL_NAME}")
    for line in address_lines():
        print(f"  {line}")
    print(f"  {PHONE_TEXT}  {EMAIL}")
    print(f"  {PLUS_CODE}  {LAT}, {LNG}")
    gaps = missing()
    print()
    if gaps:
        print("  not yet confirmed, so not shown on the site:")
        for g in gaps:
            print(f"    - {g}")
    else:
        print("  every legal identifier is filled in.")
