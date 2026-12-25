# Project reference archive manifest

| Section | Status | Files |
|---|---|---|
| `board` | complete | `board/board_sources.md`, `board/board_key_dimensions.csv`, `board/board_interface_map.md`, `board/board_user_image_index.md`, `board/board_validation.md`, `board/retrieval_log.md` |
| `cooler` | complete | `cooler/cooler_sources.md`, `cooler/cooler_key_dimensions.csv`, `cooler/cooler_reference_images.md`, `cooler/VALIDATION.md`, `cooler/retrieval_log.md` |
| `gpu` | detailed | `gpu/SOURCES.md`, `gpu/KEY_DIMENSIONS.md`, `gpu/REFERENCE_IMAGE_NOTE.md`, `gpu/USER_IMAGE_EVIDENCE.md`, `gpu/DETAILED_SPEC.md`, `gpu/VALIDATION.md`, local GIGABYTE source snapshots |
| `lop200` | complete | `lop200/lop200_sources.md`, `lop200/lop200_key_dimensions.csv`, `lop200/lop200_reference_images.md`, `lop200/USER_IMAGE_EVIDENCE.md`, `lop200/DETAILED_SPEC.md`, `lop200/VALIDATION.md`, `lop200/retrieval_log.md` |
| `psu` | detailed | `psu/flex_atx_sources.md`, `psu/flex_atx_key_dimensions.csv`, `psu/flex_atx_reference_images.md`, `psu/USER_IMAGE_EVIDENCE.md`, `psu/DETAILED_SPEC.md`, `psu/VALIDATION.md`, `psu/retrieval_log.md` |
| `riser` | detailed | `riser/SOURCES.md`, `riser/USER_IMAGE_EVIDENCE.md`, `riser/DETAILED_SPEC.md` |
| `user_images` | complete | all 37 image files, `IMAGE_CATALOG.md`, `IMAGE_CATALOG.csv`, `MANIFEST.csv`, `contact_sheet_labeled.jpg`, `selected_materials_list.txt` |

## CAD outputs

- `../cad/final/ITX200_Fit_AORUS_REAL_ASTRA_FINAL.FCStd` unified assembly
- `../cad/components/ITX200_Fit_AORUS_GPU_REAL_ASTRA.FCStd` independent GPU copy
- `../cad/components/ITX200_Fit_AORUS_PSU_Wiring_ASTRA.FCStd` independent PSU and wiring copy
- `../cad/components/ITX200_Fit_AORUS_COOLER_REAL_ASTRA.FCStd` independent cooler copy
- `../cad/components/MeanWell_LOP200_24_ASTRA_Refined.FCStd` independent LOP shell copy

## Preview outputs

- `../previews/final_assembly_overview.png`
- `../previews/final_gpu_closeup.png`
- `../previews/final_psu_wiring_closeup.png`
- `../previews/final_cooler_assembly.png`
- `../previews/final_cooler_exploded.png`
- `../previews/final_front_panel.png`
- `../previews/psu_wiring_overall.png`
- `../previews/psu_wiring_closeup.png`
- `../previews/lop200_24_shell_assembly.png`
- `../previews/lop200_24_shell_exploded.png`

The reference image files record public URLs, user image interpretation, local snapshots where available, and proxy retrieval limitations. They do not claim downloaded manufacturer binaries when a network request was blocked.

## User supplied and local reference images

- `user_images/` contains the 25 unique images identifiable as chat attachments available in the workspace, four additional project reference images and eight duplicate image files. Unrelated personal media is excluded.
- `user_images/MANIFEST.csv` records byte size and SHA-256 for each of the 37 image files.

Additional evidence files

- `gpu/USER_IMAGE_EVIDENCE.md`, `gpu/DETAILED_SPEC.md`
- `psu/USER_IMAGE_EVIDENCE.md`, `psu/DETAILED_SPEC.md`
- `COMPONENT_CROSS_INDEX.md` links component evidence to images and CAD.
- `final_assembly_validation.md` records final geometry and visible model checks.
- `user_images/IMAGE_CATALOG.md` and `IMAGE_CATALOG.csv` provide per-image classification and metadata.
- `user_images/contact_sheet_labeled.jpg` provides a visual index of the 37 archived image files.

The image archive contains four additional images copied from the related project workspace and eight repeated image files, for 29 distinct image contents. Manufacturer pages were queried during research, but vendor image retrieval was blocked for some pages. Such files are explicitly identified as local captures, not vendor originals.
