# Rebuilt GPU, PSU and PCIe riser source basis

## GPU

- Official product page: https://www.gigabyte.com/Graphics-Card/GV-N4060OC-8GL/sp
- Official values used: 182 mm length, 69 mm width, 40 mm height, low-profile PCB, low-profile bracket.
- Construction cues from official GIGABYTE WINDFORCE 3X family page: https://www.gigabyte.com/Graphics-Card/GV-N2070GAMING-OC-8GC
- Photo-derived details: 42 mm fan diameter, nine blades per fan, guard ring dimensions, fin pitch, exact port layout and auxiliary socket placement.

## PSU

- FSP product family: https://www.fsp-group.com/en/product/FlexGURU500W.html
- SilverStone reference: https://www.silverstonetek.com/en/product/info/power-supplies/FX500/
- IEC C14 reference: https://www.schurter.com/en/datasheet/6100.3200
- Project dimension record used for the shell: 150 x 81.5 x 40.5 mm.
- Explicit topology included: ATX 24-pin, CPU EPS 8-pin and GPU PCIe 8-pin.
- Photo-derived details: internal PCB, exact fan blade profile, cable gauge, connector keying and precise output gland offsets.

## PCIe riser

- Project evidence and detailed specification: references/riser/DETAILED_SPEC.md
- Project dimensions used: dual-reverse PCIe 4.0, 108 mm connector mounting pitch, 200 mm cable path.
- Photo-derived details: connector shell dimensions, pin pitch, ribbon width, strain relief geometry and bend radii. No manufacturer dimensioned engineering drawing was found in the existing source archive.
