# Mean Well LOP-200-24 reference record

## Sources

| Source | URL | Use in model |
|---|---|---|
| Mean Well LOP-200 series product page | https://www.meanwell.com/productPdf.aspx?i=LOP-200 | 200 W open-frame electrical family and nominal 4 x 2 x 1 in envelope |
| Mean Well LOP-200-24 datasheet search landing page | https://www.meanwell.com/webapp/product/search.aspx?prod=LOP-200 | Model naming and output voltage cross-check |
| Mean Well product catalog | https://www.meanwell.com/ | Manufacturer naming and ratings |
| IEC terminal convention | https://en.wikipedia.org/wiki/IEC_60320 | Input terminal and protective earth naming |

## Reference files

- [lop200_sources.md](lop200_sources.md) this source list, dimensions, and retrieval note.
- [lop200_key_dimensions.csv](lop200_key_dimensions.csv) nominal envelope and shell detail dimensions.
- [lop200_reference_images.md](lop200_reference_images.md) image retrieval record. Product image binaries were not downloaded because the current proxy closed the TLS connection. The generated shell assembly and exploded PNGs are stored in [previews](../../previews/).

## Geometry decisions

- Nominal assembled envelope remains 101.6 x 50.8 x 25.4 mm.
- 2.2 mm black flame-retardant lower shell, 2.0 mm side walls and top cover.
- Four internal corner screw towers and lid screws are inside the nominal envelope.
- AC and DC terminal hoods are cut through the end walls with protective bezels.
- Top ventilation is represented as eight slots with raised pressed ribs.
- PCB, transformer, capacitor bank, heatsink and terminals are kept as a hidden internal assembly so the black shell visibly occludes them in the assembled view.
