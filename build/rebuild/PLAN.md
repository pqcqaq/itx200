# ITX200 rebuild plan

## Goal
Replace the inaccurate modular component copies with clean, independently editable component files, then build one verified modular assembly.

## Workstreams

1. GPU, PSU and PCIe riser
   - Rebuild the triple-fan low-profile GPU with correct slot bracket, ports, fan geometry, shroud, heatsink and backplate.
   - Rebuild the Flex PSU with IEC C14, 40 mm fan, venting, rating plate and visible ATX 24-pin, CPU EPS 8-pin and PCIe 8-pin wiring.
   - Rebuild the dual-reverse PCIe riser with female and male connectors and three flat ribbon groups.

2. Motherboard, CPU and memory storage
   - Fix DDR4 slot contact count and geometry.
   - Move standoffs and screws out of the motherboard component file into the assembly module.
   - Rebuild CPU package with sharp PCB corners, markings, golden triangle and pin array.
   - Add DDR4 memory modules and 2280 M.2 drive as independent groups.

3. Case, front I/O and fans
   - Remove case overlaps and rebuild the affected frame/side features.
   - Rebuild front I/O bosses as two printable groups with rounded transitions.
   - Add independent case fans and clean up the front I/O module.

4. Integration and validation
   - Rebuild the modular assembly from the new component files.
   - Run shape validation, bounding-box checks and pairwise component interference checks.
   - Capture full and internal review views before any replacement of the previous assembly.

## Rules

- Do not overwrite the preserved final snapshot or the current modular assembly while component work is in progress.
- Each workstream writes its own source script, standalone FCStd files and notes under `build/rebuild/` or `cad/components/rebuilt/`.
- Record official-source dimensions separately from photo-derived assumptions.
- Keep the new files reviewable before integration.
