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
| `icons/rural-solutions/` | 52 product icons. The disaster relief products borrow the nearest of these until they have their own | design system, Icons |
| `photos/rural-solutions/` | four booklet photographs | the Rural Solutions booklet |
| `images/` | concept renders of the packaged products, one folder per product slug. The `-card.webp` shows on the family page | the product design files |

The favicons are the one place the mark is used without the wordmark; see
`tools/theme.py` for why.

## The two coverage maps

`maps/africa-coverage.svg` and `maps/sadc-coverage-map.svg` both fill the
seven countries Unicon serves: South Africa, Lesotho, Namibia, Botswana,
Zimbabwe, Zambia and Tanzania.

`sadc-coverage-map.svg` is live on the home page, in the "Where We Will
Mobilise" band. `locations/sadc-region.html` names the same seven, in its
visible list and in its Service `areaServed`, so the map and the page agree.
Change one and change the others, or the site will state its reach two ways
again.

The `HILTON, KZN` marker on that map was added here, not by the design
system. It is placed from the map's own Durban and Maseru markers rather
than by eye, so if the map is ever re-exported the marker has to be put back
the same way.

`maps/africa-drafted.svg` marks only the yard at Hilton and makes no
coverage claim. It is not used.

## Photography

The design system also carries 25 photographs, about 7 MB. They are
deliberately **not** here. The site serves its photographs through the
wsrv.nl proxy from the separate GitHub photo repositories, which resizes
them and re-encodes to WebP per breakpoint; GitHub Pages cannot do either,
so committing full-size JPEGs here and serving them raw would be slower than
what the site does today. If they are wanted in this repository, they need
resized derivatives generated at the same time, not a straight copy.
