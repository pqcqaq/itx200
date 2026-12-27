# -*- coding: utf-8 -*-
"""Seat Ryzen 5800X CPU properly into the AM4 socket and lower IS-53-XT cooler to match real hardware.

Why (measured from user's real photo of X570 I AORUS PRO WIFI + IS-53-XT without fan):
- Official ID-COOLING IS-53-XT BLACK specs (idcooling.com / idcooling.com.cn):
  * Overall (with fan): 94 x 94 x 53 mm
  * Fan: 92 x 92 x 17 mm (17 mm thick!)
  * Bare heatsink (cold-plate bottom to fin top): 53 - 17 = 36 mm (matches our model's local z=0..36)
- In original model, CPU sat ON TOP of the socket housing:
  * PCB front (component) surface at world X = 43.4 mm (PCB slab X=43.4..45.0).
  * Socket base block P003 at X=39.1..43.4 (solid 4.3 mm slab, NO pin holes) + contact plate P004 at X=38.2..39.1 (1332 holes).
  * CPU pins were only 0.92 mm long (X=38.13..39.05) and substrate sat on P004 -> CPU IHS top at X=34.6 (h=8.8 mm above PCB).
  * Consequently bare heatsink top reached X=-1.4 (h=44.8 mm above PCB), protruding 4.5 mm past the I/O shield outer edge X=3.1.
- On user's real board (pixel-calibrated using PCB 1.6 mm thickness & 36 mm bare heatsink height -> ~20.6 px/mm):
  * IHS top is ~5.8 mm above PCB front surface (fin top ~41.8 mm above PCB -> bare heatsink 36.0 mm confirmed).
  * In photo 1 bare fin top is essentially flush with (only ~1.5 mm above) the I/O shield outer edge (~40.3 mm above PCB).

Applied fix (already applied & saved in GUI; this script documents/reproduces the geometry):
Component local coords (both Mainboard_X570 and CPU_Ryzen5800X have local +z pointing toward world +X / PCB):
1. Mainboard_X570 socket internals (in ComponentRoot local coords, z_local = world_x - 43.4):
   - P003 rebuilt as real socket housing: outer footprint x[37.2,81.2] y[62.7,104.9], rim height z_local -5.0..0.0 (h=5.0 mm above PCB),
     well cavity x[39.05,79.35] y[63.65,103.95] down to floor z_local=-1.3, floor with 1332 pin holes (R=0.322 aligned 1:1 with P004 holes)
     and a central window for the P005 capacitor array so capacitors rest directly on PCB (z_local -1.12..0.0).
   - P004 outer rectangle inset to x[39.15,79.25] y[63.75,103.85] (inside socket well, all 1332 original hole wires preserved),
     shifted to z_local -2.2..-1.3 (world X 41.2..42.1).
   - P005 (21 capacitors) shifted +3.0 in local z to rest on PCB inside P003 central window (no overlaps).
2. CPU_Ryzen5800X:
   - LinkPlacement.Base.x: 36.9 -> 39.9 (moves CPU +3.0 mm toward PCB; IHS local z=-2.3 lands at world X=37.6 -> h=5.8 mm above PCB).
   - Gold_Pins_PGA_1331 (1331 pins, R=0.30) extended in local z from 1.23..2.15 to 1.23..2.55 (world pin tips X=42.45 -> 0.95 mm above PCB,
     passing through P004 holes and into P003 base pin holes with 0.022 mm radial clearance).
3. Cooler links in master (geometry of Heatsink/Fan components unchanged):
   - CPU_Cooler_IS53XT_Heatsink LinkPlacement.Base.x: 34.6 -> 37.6 (cold plate bottom touches new IHS at X=37.6).
   - CPU_Cooler_IS53XT_Fan LinkPlacement.Base.x: 34.6 -> 37.6 (fan stays on heatsink top; fan top X=-15.4 when fan visible).

IMPORTANT:
- Never save ITX200_MASTER_ASSEMBLY.FCStd from headless freecadcmd (loses GuiDocument.xml ViewObject visibility).
  Update LinkPlacements and master.save() inside GUI via RPC (127.0.0.1:9875).
- Verified on saved disk files: all 1331 pins aligned in matching P003/P004 holes; 0 overlap between CPU, socket P003/P004/P005,
  cooler heatsink, fan, and all other assembly links (including with Case_Panel_Left installed).
"""
# See build/verification flow executed in session:
# - BREP geometry builder & verifier used exact parameters listed above (pure offsets on existing P004/P005 wires and CPU pins).
# - Report: references/normal_assembly/cpu_socket_real_seat_verification.json
