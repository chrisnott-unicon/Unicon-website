# The webfonts

The site sets type in the two faces the Unicon Africa design system names,
served from this domain:

| Face          | Role                                | Licence |
| ------------- | ----------------------------------- | ------- |
| URW Gothic    | the brand face: everything but mono | AGPL v3 with a font exception |
| IBM Plex Mono | meta lines, figures, reference codes | SIL Open Font Licence 1.1 |

`tools/fonts.py build` turns the originals in `assets/fonts/src` into the
subset `.woff2` files the pages load. All four faces together come to about
68 kB.

## The stack

```
sans: "URW Gothic", "Century Gothic", "Didact Gothic", sans-serif
mono: "IBM Plex Mono", ui-monospace, "DejaVu Sans Mono", monospace
```

That is the system's stack, in its order. Because URW Gothic is served from
here it resolves for every visitor, so the rest is insurance. Century Gothic
is Monotype's, commercial, and must never be embedded in a page — it is in
the stack only for the many South African machines that already have it from
Office. Didact Gothic is the open last resort.

## Weights

URW Gothic has two uprights, Book and Demi. The type scale asks for 300 on
body and lead text and for 800 and 900 on headings, so each face is declared
over a range rather than at a number:

```
Book  font-weight: 100 400
Demi  font-weight: 700 900
```

A browser given `font-weight: 900` and a face declared at exactly 700 will
often draw a synthetic bolder version, which on a geometric sans turns to
mud. Declaring the range tells it to use Demi as drawn. The same trick stops
`font-light` being faked out of Book.

The site sets nothing in italic, so `URWGothic-BookOblique.ttf` is kept as
source but not served. If italics are ever wanted, add the face to `FACES` in
`tools/fonts.py` and in `tools/theme.py` rather than letting the browser
slant Book.

## Why these are served from here

Nothing on the page may call Google Fonts. A request to `fonts.gstatic.com`
hands a visitor's IP address to Google before they have answered the POPIA
banner, which is the thing the banner exists to prevent.

## On the URW Gothic licence

This is worth writing down, because the obvious reading of the licence file
is the wrong one and it cost a round trip already.

`assets/fonts/URWGothic-LICENSE.txt` is the AGPL v3 plus this:

> As a special exception, permission is granted to include these font
> programs in a Postscript or PDF file …

Read quickly, "PostScript or PDF" looks like a list of the only places the
font may go, which would rule out a website. It is not. The exception is
there so that a *document* carrying the font inside it does not inherit the
AGPL. It grants something extra; it takes nothing away.

Serving the font is plain distribution, which the AGPL already allows, on
two conditions that this repository meets:

1. **The licence travels with the font.** `URWGothic-LICENSE.txt` sits in
   `assets/fonts`, beside the files it covers, and is published with them.
2. **The corresponding source is available.** Subsetting makes a modified
   version, so the source has to be. The unmodified originals are in
   `assets/fonts/src`, `tools/fonts.py` is the script that modifies them,
   and this repository is public.

A page that links a font with `@font-face` references it rather than
embedding it, so the HTML and CSS here are not derivative works of the font
and are unaffected by its licence.

If the originals or the licence file are ever dropped from the repository,
drop the `.woff2` files in the same commit and let the stack fall through to
Century Gothic and Didact Gothic. `tools/fonts.py check` fails the build if
any of the three — original, served file, licence — goes missing.

IBM Plex Mono needs none of this argument: the SIL Open Font Licence permits
web use outright, and `IBMPlexMono-OFL.txt` ships beside it for condition 2
of the OFL.
