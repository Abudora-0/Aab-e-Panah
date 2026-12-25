# Third-party frontend assets

The browser uses locally served copies so core UI features do not require a CDN.

| Library | Version | License | Local files |
| --- | --- | --- | --- |
| GSAP and ScrollTrigger | 3.15.1 | Standard no charge license | `gsap/gsap.min.js`, `gsap/ScrollTrigger.min.js` |
| Leaflet | 1.9.4 | BSD 2-Clause | `leaflet/leaflet.js`, `leaflet/leaflet.css`, `leaflet/images/`, `leaflet/LICENSE` |
| Lucide static SVG sprite | 1.80.0 | ISC | `lucide/sprite.svg`, `lucide/LICENSE` |
| Bricolage Grotesque | 5.3.0 | SIL Open Font License 1.1 | `fonts/bricolage-grotesque-latin-400-normal.woff2`, `fonts/bricolage-grotesque-latin-600-normal.woff2`, `fonts/bricolage-grotesque-latin-700-normal.woff2` |
| Instrument Sans | 5.3.0 | SIL Open Font License 1.1 | `fonts/instrument-sans-latin-400-normal.woff2`, `fonts/instrument-sans-latin-600-normal.woff2`, `fonts/instrument-sans-latin-700-normal.woff2` |
| JetBrains Mono | 5.3.0 | SIL Open Font License 1.1 | `fonts/jetbrains-mono-latin-400-normal.woff2` |

Font license texts are included in `fonts/`. GSAP identifies its license in the package metadata and at https://gsap.com/standard-license.

## Data

`../data/pakistan_districts.json` combines district boundaries from OCHA and WFP (CC BY-IGO, https://data.humdata.org/dataset/cod-ab-pak) with flood exposure from FAO (CC BY 4.0, https://data.humdata.org/dataset/fao-eve-flood-exposure). The shapes were simplified. Map tiles come from OpenStreetMap contributors (ODbL, https://www.openstreetmap.org/copyright).
