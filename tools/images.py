#!/usr/bin/env python3
"""Check that every photograph the site points at actually loads.

Five pages shipped with a share card pointing at a file that was not in the
repository they named, and nothing noticed: the markup was valid, the link
checker only looks at pages on this site, and a 404 on an image is silent -
a blank share card, or a gap on the page where a photograph should be.

This fetches every externally hosted image the site references and reports
what does not come back 200.

The subtlety is the image proxy. A URL like

    https://wsrv.nl/?url=raw.githubusercontent.com/owner/repo/main/A%2520B.jpg

is correct: the %2520 is the query parameter's encoding of %20, which the
proxy decodes once before fetching "A%20B.jpg". Reading the parameter without
decoding it reports a false 404 on a file that is perfectly fine. Pages use
single encoding too, which the proxy also copes with, so the parameter is
decoded once and the path re-encoded to what the host is finally asked for.

Images the site serves itself are checked too, against the filesystem. That
half needs no network and so does run in the build - a photograph that was
renamed or never committed is the same blank gap, and there is no reason to
wait for a campaign to find out.

    python3 tools/images.py          report what does not load
    python3 tools/images.py local    only the files in this repository
    python3 tools/images.py check    exit 1 if anything is missing

The hosted half needs the network, so it is a tool to run before a campaign
rather than a step in the build: a page should not fail to ship because
someone else's host is having a bad morning.
"""
from __future__ import annotations

import glob
import os
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIMEOUT = 20
# Hosts a sandboxed run often cannot reach. They are reported as unchecked
# rather than counted as passing, because "I could not look" is not "fine".
REF = re.compile(r'(?:src|content|href)="([^"]+)"')


def targets() -> dict[str, set[str]]:
    """Every externally hosted image, to the pages that reference it."""
    out: dict[str, set[str]] = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)):
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        text = open(f, encoding="utf-8", errors="replace").read()
        for m in REF.finditer(text):
            url = resolve(m.group(1).replace("&amp;", "&"))
            if url:
                out.setdefault(url, set()).add(rel)
    return out


def resolve(ref: str) -> str | None:
    """The URL actually fetched, unwrapping the image proxy."""
    if ref.startswith("https://wsrv.nl/"):
        q = urllib.parse.urlparse(ref).query
        inner = urllib.parse.parse_qs(q).get("url", [""])[0]   # decoded once
        if not inner:
            return None
        url = inner if inner.startswith("http") else "https://" + inner
        # Decoding the parameter can leave a raw space, because the page may
        # have encoded the inner URL once rather than twice. The proxy copes
        # either way; a direct fetch does not, so the path is re-encoded to
        # what the host is actually asked for.
        parts = urllib.parse.urlsplit(url)
        return urllib.parse.urlunsplit(
            parts._replace(path=urllib.parse.quote(parts.path, safe="/%")))
    if ref.startswith("https://raw.githubusercontent.com/"):
        return ref
    return None


# Anything the site serves itself, whether written root-relative in a src or
# absolute in an og:image: the brand files and fonts under /assets, and the
# article images under /communications/insights/img. These cost nothing to
# check and need no network, so unlike the hosted images they run in CI.
LOCAL = re.compile(r'(?:src|content|href)="(?:https://www\.uniconsa\.co\.za)?'
                   r'((?:/assets/|/communications/insights/img/)[^"#?]+)"')


def local_targets() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)):
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        text = open(f, encoding="utf-8", errors="replace").read()
        for m in LOCAL.finditer(text):
            out.setdefault(urllib.parse.unquote(m.group(1)), set()).add(rel)
    return out


def check_local() -> int:
    """Every file under /assets the pages ask for is actually in the repo."""
    found = local_targets()
    missing = {p: pages for p, pages in found.items()
               if not os.path.isfile(os.path.join(ROOT, p.lstrip("/")))}
    print(f"{len(found)} file(s) the site loads from its own domain")
    if not missing:
        print(f"  all {len(found)} are in the repository")
        return 0
    for path, pages in sorted(missing.items()):
        print(f"\n  missing  {path}")
        for page in sorted(pages):
            print(f"           referenced by {page}")
    return len(missing)


def head(url: str) -> tuple[str, int | str]:
    req = urllib.request.Request(url, method="HEAD",
                                 headers={"User-Agent": "link-check"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return url, r.status
    except urllib.error.HTTPError as e:
        return url, e.code
    except Exception as e:                       # DNS, TLS, proxy, timeout
        return url, type(e).__name__


def main() -> int:
    bad_local = check_local()
    if "local" in sys.argv[1:]:
        if not bad_local:
            print("\nEvery file the site loads from its own domain is present.")
        return 1 if bad_local else 0

    print()
    found = targets()
    print(f"{len(found)} externally hosted image(s) referenced")
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = dict(pool.map(head, found))

    missing = {u: c for u, c in results.items() if c == 404}
    unreachable = {u: c for u, c in results.items() if c != 200 and c != 404}
    ok = len(results) - len(missing) - len(unreachable)
    print(f"  {ok} load, {len(missing)} missing, {len(unreachable)} could not be checked")

    for url, code in sorted(missing.items()):
        print(f"\n  {code}  {url}")
        for page in sorted(found[url]):
            print(f"        referenced by {page}")
    if unreachable:
        print("\n  not checked, so not counted as passing:")
        for url, code in sorted(unreachable.items(), key=lambda kv: str(kv[0]))[:10]:
            print(f"    {code}  {url[:96]}")
    if not missing and not unreachable:
        print("\nEvery photograph the site points at loads.")
    return 1 if ((missing or bad_local) and "check" in sys.argv[1:]) else 0


if __name__ == "__main__":
    sys.exit(main())
