# GPU detailed specification and review checklist

## Coordinate and envelope

- ITX200 assembly card axis is +Y.
- GPU group envelope is X 43.10..110.00, Y 13.80..198.50, Z 56.45..99.25 mm.
- Official card envelope used for the body is 182 × 69 × 40 mm.
- The Y extension to 198.5 mm is the rear bracket and port hardware inside the 200 mm enclosure limit.

## Visible construction

- Low profile PCB with a 0.6 to 0.8 mm visual edge treatment in the CAD appearance.
- Slotted backplate with four corner fastener locations.
- Aluminium base plate and a side fin stack of 34 individually inspectable fins.
- Clipped angular shroud with three 42 mm modeled fan openings.
- Each fan has a stepped guard ring, four visible guard screws, nine swept blades and a hub cap.
- Half-height rear bracket with three separate metal port shells, insulating tongues and two fastener details per port.
- Auxiliary power socket is represented as a separate side feature.

## Values that are official versus interpreted

| Value | Status | Record |
|---|---|---|
| 182 × 69 × 40 mm | Official | GIGABYTE GV-N4060OC-8GL product page |
| Low-profile bracket | Official | GIGABYTE product page |
| Three fan arrangement | User image evidence | [USER_IMAGE_EVIDENCE.md](USER_IMAGE_EVIDENCE.md) |
| 42 mm thin fan opening | CAD interpretation | Chosen to fit the low-profile envelope |
| Nine blades per fan | CAD appearance interpretation | CAD interpretation. Blade count remains unverified. |
| 34 side fins | CAD construction choice | Kept as separate solids for inspection |
| Port shell depth and hidden PCB cutouts | Unverified | Must be confirmed from a physical card or drawing before manufacturing |

## Manufacturing review points

1. Confirm the exact GPU part number before exporting a production bracket. The installed photo shows a GIGABYTE triple-fan card. The separate bracket views with DVI do not establish its model or port layout.
2. Measure the physical rear bracket hole centers and connector shell depth before printing the bracket.
3. Treat the fan and fin values as a visual fit model until the physical card is available.
