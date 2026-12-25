# GIGABYTE GV-N4060OC-8GL V2 sources and dimensions

## Product references

- Official specification: https://www.gigabyte.com/Graphics-Card/GV-N4060OC-8GL/sp
- Exact-SKU official product gallery: https://www.aorus.com/graphics-cards/GV-N4060OC-8GL/Gallery
- Local specification capture: [gigabyte_gv_n4060oc_8gl_page.png](gigabyte_gv_n4060oc_8gl_page.png)
- The exact-SKU gallery shows the black triple-fan shroud and fan set, low-profile bracket, side cooling stack, rear plate and 8-pin power input. Officially listed values include the 182 x 69 x 40 mm envelope, low-profile PCB, one 8-pin input, two DisplayPort 1.4a outputs and two HDMI 2.1a outputs.
- Fine fan and connector dimensions are visual-fit estimates because the gallery does not publish a mechanical drawing. The gallery photographs are color references and the manufacturer notes that photograph colors may vary.

## Dimension record

| Dimension or feature | Value | Basis | Model use |
|---|---:|---|---|
| Card length | 182 mm | Official SKU specification | Y=0..182 |
| Card width | 69 mm | Official SKU specification | X=0..69 |
| Card height | 40 mm | Official SKU specification | Z=0..40 |
| Fan count | 3 | Exact-SKU gallery | Centers (34.5,32), (34.5,91), (34.5,150) mm |
| Fan aperture diameter | 42 mm | Photo-scaled estimate | 42 mm circular shroud apertures |
| Fan frame size | 44 x 44 mm | Photo-scaled estimate | Square fan frames |
| Impeller | 9 swept blades | Photo-scaled visual interpretation | Three lofted curved blade sets |
| Fan frame depth | 5 mm | Photo-scaled estimate | Low-profile assembly under the official height envelope |
| PCIe contact bank | x16, 82 pitch stations per face, 1 mm pitch | PCI Express edge arrangement | Keyed relief at Y=89.4..92.6 mm leaves 78 visible pads per face |
| PCIe insertion datum | X=2.0 mm, Z=2.8 mm, Y=50.5..132.1 mm | CAD placement datum | Male edge runs parallel to +Y along the long PCB edge |
| Output arrangement | 2 DisplayPort + 2 HDMI | Official SKU specification | Four connector shells and openings on the bracket |
| Auxiliary input | 1 x 8-pin | Official SKU specification | One side connector |
| Fin bank | 35 profiles | Visual-fit estimate | Appearance only |

## Datum and envelope

The model origin is at the lower/front PCB corner. X is the card width axis, Y is the long axis toward the rear I/O bracket, and Z is card thickness/height. The PCIe male connector is on the long PCB edge at X=2 mm. The contact bank spans Y=50.5..132.1 mm, with keyed relief at Y=89.4..92.6 mm. The PCB insertion datum is its edge at X=2.0 mm and mid-plane Z=2.8 mm. The mating slot should be centered on this line and span the same Y contact interval.

## Reopen validation

The standalone file `cad/components/rebuilt/ITX200_GPU_ASTRA_V2.FCStd` was saved, closed and reopened in FreeCAD. The reopened group has 24 valid shape objects and a compound bound box of 69 x 182 x 40 mm at X=0..69, Y=0..182 and Z=0..40. It contains three fan frames, 27 curved blade solids, six pieces forming three G-style hub marks, 12 mounting screws, and 156 visible gold pads, 78 on each face after the mechanical key gap. The visible dimensions and the PCIe datum are photo-scaled visual-fit geometry, not production drawing dimensions. The installed-scale preview places the updated model at (43.1, 13.8, 56) mm in a temporary review scene. The assembly file itself was not changed.

## Preview images

- Fan face: [fan_face.png](../../previews/gpu/oem_fan_v3/fan_face.png)
- Isometric: [isometric.png](../../previews/gpu/oem_fan_v3/isometric.png)
- Side: [side.png](../../previews/gpu/oem_fan_v3/side.png)
- Bracket: [bracket.png](../../previews/gpu/oem_fan_v3/bracket.png)
- Edge connector: [edge_connector.png](../../previews/gpu/oem_fan_v3/edge_connector.png)
- Installed scale: [installed_scale.png](../../previews/gpu/oem_fan_v3/installed_scale.png)
