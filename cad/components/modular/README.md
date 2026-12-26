# ITX200 modular components

Each FreeCAD file in this directory contains one component module copied from the preserved final snapshot.

- `ITX200_Module_Case.FCStd` contains the case and frame.
- `ITX200_Module_Mainboard.FCStd` contains the PCB, rear board parts, VRM/PCH armor, PCH fan and rear I/O.
- `ITX200_Module_GPU.FCStd` contains the real Astra GPU.
- `ITX200_Module_PSU.FCStd` contains the FLEX housing, wiring and route checks.
- `ITX200_Module_Riser.FCStd` contains the PCIe riser refinement.
- `ITX200_Module_CPU.FCStd` contains the Ryzen reference package.
- `ITX200_Module_FrontIO.FCStd` contains the front power key and USB hardware.

The cooler used by the new modular assembly is the standalone official-spec reconstruction at [ID_COOLING_IS_53_XT_BLACK.FCStd](../ID_COOLING_IS_53_XT_BLACK.FCStd). It is kept separate because it has its own source script and review cycle.

The unified review assembly is [ITX200_MODULAR_ASSEMBLY.FCStd](../../final/ITX200_MODULAR_ASSEMBLY.FCStd). Each assembly module records its source file and source groups in the FreeCAD property editor.
