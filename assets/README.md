# Brand assets

Everything here comes from the Unicon Africa design system in Claude Design,
the same workspace the logo was drawn in. The design system is the master: if
a file here and a file there disagree, the design system wins, and the fix is
to re-import rather than to edit in place.

| folder | what it holds | from |
|---|---|---|
| `logo/` | the master lockup in black and white, SVG and PNG, plus the favicon set cut from the mark | design system, Logos |
| `fonts/` | URW Gothic and IBM Plex Mono, subset to woff2, with the originals in `fonts/src/` and a licence beside each | see `tools/FONTS.md` |
| `maps/` | six treatments of Africa and one of the SADC region | design system, Maps |
| `countries/` | flag, filled outline and drafted outline for each of seven countries | design system, Countries |
| `icons/rural-solutions/` | 52 product icons | design system, Icons |
| `photos/rural-solutions/` | four booklet photographs | the Rural Solutions booklet |

The favicons are the one place the mark is used without the wordmark; see
`tools/theme.py` for why.

## A caution on the two coverage maps

`maps/africa-coverage.svg` and `maps/sadc-coverage-map.svg` both fill six
countries in brand green: South Africa, Namibia, Botswana, Zimbabwe, Zambia
and Tanzania.

`locations/sadc-region.html` lists ten under "Where We Will Mobilise" —
those six, less Tanzania's pairing, plus Mozambique, Eswatini, Lesotho,
Malawi and the DRC. **The map and the page do not agree.** Putting either
coverage map on the site therefore states a reach the site itself does not
claim, in one direction or the other.

Neither is used anywhere yet, and neither should be until the two lists are
reconciled. That is a question about the business, not about the markup.
`maps/africa-drafted.svg`, which is on the home page, makes no coverage
claim at all: it marks only the yard at Hilton.

## Photography

The design system also carries 25 photographs, about 7 MB. They are
deliberately **not** here. The site serves its photographs through the
wsrv.nl proxy from the separate GitHub photo repositories, which resizes
them and re-encodes to WebP per breakpoint; GitHub Pages cannot do either,
so committing full-size JPEGs here and serving them raw would be slower than
what the site does today. If they are wanted in this repository, they need
resized derivatives generated at the same time, not a straight copy.
