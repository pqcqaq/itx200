# ITX200 AORUS Project

A FreeCAD ITX case assembly project with a GIGABYTE X570 I AORUS PRO WIFI reference board, low profile GIGABYTE style GPU, FLEX ATX power supply and wiring, AM4 cooler, Ryzen 7 5800X reference package, PCIe riser and front panel hardware.

## Start here

- Final FreeCAD assembly (PET-CF split case, 33 relative `App::Link` instances referencing 32 component files; top cover organized into 3 switchable preset groups, CPU cooler split into separate heatsink body and fan links with two batch-toggle groups): `cad/final/ITX200_MASTER_ASSEMBLY.FCStd`
- Standalone GPU model (RTX 5060 Ti Mini W OC, latest dual-slot / thin-frame fan / PCIe edge revision): `cad/components/Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB.FCStd`
- Final validation record: `references/final_assembly_validation.md`
- Reference index: `references/COMPONENT_CROSS_INDEX.md`
- Image catalog: `references/user_images/IMAGE_CATALOG.md`
- Preview gallery: `previews/`

## Repository layout

- `cad/final/` contains only the final master assembly.
- `cad/components/` contains the latest component `.FCStd` files referenced by the master assembly (32 files), plus the standalone RTX 5060 Ti model (`Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB.FCStd`). Superseded combined `CPU_Cooler_IS53XT.FCStd` is archived at `archive/CPU_Cooler_IS53XT_combined_backup.FCStd`.
- `scripts/` contains the FreeCAD build and refinement scripts.
- `references/` contains source URLs, user image evidence, dimensions, retrieval logs and validation notes.
- `previews/` contains generated FreeCAD views and per-part history renders.
- `archive/legacy/` contains legacy archive material.
- `docs/` contains project level notes.

There are no Blender projects in this repository. User supplied technical references and project-related local images are stored under `references/`. Unrelated personal media is excluded.

## Evidence policy

Official dimensions, user supplied image observations and CAD interpretation values are kept separate in the reference files. A value without an official source is labeled as an interpretation or a fit value. Images blocked by the network proxy are represented by the recorded URL and retrieval log. User supplied images are kept unchanged under `references/user_images/`.

## FreeCAD notes

The final assembly is an independent copy. The source and component files are retained so future changes can be compared without overwriting the earlier work.

Rebuild scripts must preserve the component `Visibility` state chosen in the GUI and must not force-hide or force-show other links on save. Current user visibility snapshot: `references/normal_assembly/assembly_visibility_state.json` (helpers in `scripts/assembly_visibility.py`, whose `save_preserving_view` keeps both App `Visibility` and `GuiDocument.xml` ViewObject visibility intact during headless saves).
