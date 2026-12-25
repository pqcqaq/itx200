# FLEX-ATX detailed specification and review checklist

## CAD envelope

- Shell length along the assembly Y direction: 150 mm.
- Shell width along X: 81.5 mm.
- Shell height along Z: 40.5 mm.
- Rear fan guard: 40 mm class, modeled guard outer diameter 36.8 mm with 33.6 mm clear area.
- IEC C14 recessed bezel: modeled 26.2 × 32.0 mm outer feature and 21.2 × 26.4 mm opening.
- Three M3 mounting bosses, modeled diameter 6.0 mm.
- Two front output strain relief collars, modeled diameter 12.0 mm.

## Cable topology

- PSU output collar 1 to motherboard ATX 24-pin.
- PSU output collar 2 to CPU EPS 8-pin.
- PSU output branch to GPU PCIe 8-pin.
- Front-panel power button lead is a separate F_PANEL route.
- The geometry check in [VALIDATION.md](VALIDATION.md) reports zero route intersections.

## What still needs physical confirmation

- Exact FLEX model and OEM shell stamping.
- Internal PCB and fan offset.
- Connector keying, wire gauge and pinout.
- Mounting boss center-to-center distances on the selected PSU.

The current model is dimensionally useful for case fit and cable routing. It should not be used as an electrical pinout drawing.
