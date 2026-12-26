# ITX200 AORUS Project

A FreeCAD ITX case assembly project with a GIGABYTE X570 I AORUS PRO WIFI reference board, low profile GIGABYTE style GPU, FLEX ATX power supply and wiring, AM4 cooler, Ryzen 7 5800X reference package, PCIe riser and front panel hardware.

## Start here

- Main FreeCAD assembly (PET-CF split case, 27 external `App::Link` components): `cad/final/ITX200_MASTER_ASSEMBLY.FCStd`
- Earlier assembled snapshot: `cad/final/ITX200_Fit_AORUS_REAL_ASTRA_FINAL.FCStd`
- Final validation record: `references/final_assembly_validation.md`
- Reference index: `references/COMPONENT_CROSS_INDEX.md`
- Image catalog: `references/user_images/IMAGE_CATALOG.md`
- Preview gallery: `previews/`

## Repository layout

- `cad/final/` contains the reviewable final assembly.
- `cad/components/` contains independent component copies.
- `cad/source/` contains earlier source and comparison FreeCAD files.
- `scripts/` contains the FreeCAD build and refinement scripts.
- `references/` contains source URLs, user image evidence, dimensions, retrieval logs and validation notes.
- `previews/` contains generated FreeCAD views.
- `archive/legacy/` contains earlier FreeCAD models and derived mesh files retained for traceability.
- `docs/` contains project level notes.

There are no Blender projects in this repository. User supplied technical references and project-related local images are stored under `references/`. Unrelated personal media is excluded.

## Evidence policy

Official dimensions, user supplied image observations and CAD interpretation values are kept separate in the reference files. A value without an official source is labeled as an interpretation or a fit value. Images blocked by the network proxy are represented by the recorded URL and retrieval log. User supplied images are kept unchanged under `references/user_images/`.

## FreeCAD notes

The final assembly is an independent copy. The source and component files are retained so future changes can be compared without overwriting the earlier work.
