# GIGABYTE low-profile triple-fan appearance reference archive

## Source 1, official specification page
- Product: GIGABYTE GeForce RTX 4060 OC Low Profile 8G
- Model: GV-N4060OC-8GL
- URL: https://www.gigabyte.com/Graphics-Card/GV-N4060OC-8GL/sp
- Checked: 2026-12-25
- Local snapshot: [gigabyte_gv_n4060oc_8gl_snapshot.yml](gigabyte_gv_n4060oc_8gl_snapshot.yml)
- Local extracted result: [gigabyte_gv_n4060oc_8gl_find.yml](gigabyte_gv_n4060oc_8gl_find.yml)
- Local page capture: [gigabyte_gv_n4060oc_8gl_page.png](gigabyte_gv_n4060oc_8gl_page.png)
- Official values captured: card size L=182 W=69 H=40 mm, PCB form Low profile, accessory includes Low Profile Bracket.

## Source 2, official WINDFORCE triple-fan construction reference
- Product family page: GIGABYTE GeForce RTX 2070 GAMING OC 3X 8G
- URL: https://www.gigabyte.com/Graphics-Card/GV-N2070GAMING-OC-8GC
- Search finding captured during research: [gigabyte_windforce_triple_fan_search.yml](gigabyte_windforce_triple_fan_search.yml)
- Construction cue: WINDFORCE 3X uses three 80 mm unique-blade fans, alternate spinning fan arrangement, composite copper heat pipes and 3D active fan behavior.
- This cue informed the visible shroud ribs, stepped guard rings and swept fan blades in the new FreeCAD group. The actual low-profile model uses 42 mm thin fans to preserve the supplied half-height envelope.

## Model interpretation
- The supplied photograph shows a compact GIGABYTE-style three-fan card. The reference specification gives 182 × 69 × 40 mm. See [model validation](VALIDATION.md) for the measured CAD bounds. The separate DVI bracket photos do not identify the installed card.
- Visible mechanical cues modeled include clipped angular shroud, three thin swept fans, raised fan guard rings, 12 guard screws, side fin stack, backplate slots and screws, half-height rear bracket, three port shells and auxiliary power socket.
- All interpretation choices are documented in [gpu_real_astra.py](../../scripts/gpu_real_astra.py).
