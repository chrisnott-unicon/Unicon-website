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

## The two coverage maps, and what they disagree with

`maps/africa-coverage.svg` and `maps/sadc-coverage-map.svg` both fill seven
countries in brand green: South Africa, Lesotho, Namibia, Botswana,
Zimbabwe, Zambia and Tanzania.

`sadc-coverage-map.svg` is **live** on the home page, in the "Where We Will
Mobilise" band, at Chris's instruction: the plain outline did not show which
countries Unicon aims to serve. The `HILTON, KZN` marker on it was added
here, not by the design system; it is placed from the map's own Durban and
Maseru markers, not estimated by eye.

**It does not agree with `locations/sadc-region.html`.** That page lists ten
countries under the same heading:

| | |
|---|---|
| on the page, not filled on the map | Mozambique, Eswatini, Malawi, DRC |
| filled on the map, not on the page | South Africa |

So a visitor who reads the home page band and then opens the SADC page sees
two different answers to the same question. The page was left as it is on
instruction. Reconciling the two is a question about the business, not about
the markup, and until it is settled the site states its reach two ways.

`maps/africa-drafted.svg` makes no coverage claim at all - it marks only the
yard at Hilton - and is no longer used.

## Photography

The design system also carries 25 photographs, about 7 MB. They are
deliberately **not** here. The site serves its photographs through the
wsrv.nl proxy from the separate GitHub photo repositories, which resizes
them and re-encodes to WebP per breakpoint; GitHub Pages cannot do either,
so committing full-size JPEGs here and serving them raw would be slower than
what the site does today. If they are wanted in this repository, they need
resized derivatives generated at the same time, not a straight copy.
