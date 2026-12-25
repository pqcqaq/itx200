# FLEX-ATX 500 W reference record

The model uses the existing assembly envelope 150 x 81.5 x 40.5 mm and the rear-panel convention used by FLEX-ATX 1U supplies. The reference images and public data were checked before rebuilding the shell.

## Sources

| Source | URL | Use in model |
|---|---|---|
| Enhance ENP-7660B product page | https://www.enhance-electronics.com/products/item/ENP-7660B | FLEX-ATX 600 W class 1U envelope, rear fan / IEC / output direction |
| FSP FlexGURU product family | https://www.fsp-group.com/en/product/FlexGURU500W.html | FLEX-ATX 500 W family appearance, IEC C14 and fan arrangement |
| SilverStone FX500 product page | https://www.silverstonetek.com/en/product/info/power-supplies/FX500/ | 500 W FLEX-ATX dimensions and connector-side layout |
| IEC C14 inlet outline reference | https://www.schurter.com/en/datasheet/6100.3200 | C14 opening, three contact positions, bezel proportions |
| IEC 60320 C14 overview | https://en.wikipedia.org/wiki/IEC_60320 | Public geometry and naming cross-check |

## Reference files

- [flex_atx_sources.md](flex_atx_sources.md) this source list, URL log, and assumptions.
- [flex_atx_key_dimensions.csv](flex_atx_key_dimensions.csv) nominal envelope and feature dimensions used in the model.
- [flex_atx_reference_images.md](flex_atx_reference_images.md) image retrieval record. Direct image downloads were blocked by the current network proxy, so the file records the public image URLs and the reason no binary image was stored. FreeCAD previews generated from the reconstructed model are [psu_wiring_overall.png](../../previews/psu_wiring_overall.png) and [psu_wiring_closeup.png](../../previews/psu_wiring_closeup.png).

## Image retrieval note

The product pages were reachable as URL references, but direct image downloads were rejected by the sandbox proxy during this run. No image was fabricated. The preview PNGs above are generated from the CAD model and are marked as model previews rather than manufacturer photos.

## Geometry decisions

- Shell envelope: 150 x 81.5 x 40.5 mm.
- Rear 40 mm fan centered at local x=23.5 mm and z=20.5 mm.
- IEC C14 at the rear-right, with a recessed bezel and rocker switch beside it.
- Three rear mounting bosses, matching the existing case mounting datum.
- Two front output glands at local x=18 mm and x=59 mm. All DC cable paths start at these glands and travel into the case. No cable returns through the PSU shell.
- Top cover has twelve pressed vent slots and a separate rating plate.
