# ITX200 verified assembly V2

Built in FreeCAD 6.3 Astra from the canonical rebuilt component files listed in `verified_assembly_v2_validation.json`.

The preserved final and modular files were left untouched. The primary build includes the case/front I/O/fans, rebuilt mainboard, Ryzen CPU, two DDR4 modules, M.2, GIGABYTE Astra V2 GPU, Astra V2 FLEX PSU, Astra V2 riser, IEC C14 inlet and the `CoolerAssembly` group from the ID-COOLING file.

Colorful GTX1650 SUPER and MORNSUN LOF450-20B12 remain external optional components and are excluded from the primary build. Standoffs and screws remain in `AssemblyHardware` as assembly-only hardware.

The validation report lists bounding-box overlap candidates and unresolved riser, C14 opening and estimated board datum issues. These candidates require focused solid-level review. Review images are under `previews/assembly_v2/`.

PSU power leads, ATX/EPS/PCIe harness conductors, the C14 rear leads, USB wiring and power-switch jumpers are omitted. PSU-side connector shells and contact grids remain visible.
