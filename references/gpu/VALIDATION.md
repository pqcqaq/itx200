# GPU REAL ASTRA validation record

- Source document: [ITX200_Fit_AORUS_ASTRA_Refined.FCStd](../../cad/source/ITX200_Fit_AORUS_ASTRA_Refined.FCStd)
- Output document: [ITX200_Fit_AORUS_GPU_REAL_ASTRA.FCStd](../../cad/components/ITX200_Fit_AORUS_GPU_REAL_ASTRA.FCStd)
- Script: [gpu_real_astra.py](../../scripts/gpu_real_astra.py)
- Group shown: `GPURealAstra`
- Old GPU groups hidden in copy: `GpuDetail`, `AstraGpuRefined`
- GPURealAstra objects: 25
- Whole document solids checked: 408
- Invalid shapes: none (`Shape.isValid()` true for all checked solids)
- New GPU group bounding box: X=43.10..110.00, Y=13.80..198.50, Z=56.45..99.25 mm
- Reference assembly envelope: X=42..111, Y=13..195, Z=56.7..97.3 mm
- Port screws extend to Y=198.5 by design to represent the rear connector face and remain inside the 200 mm case envelope.
- Preview files:
  - [gpu_real_astra_overview.png](../../previews/gpu_real_astra_overview.png)
  - [gpu_real_astra_iso.png](../../previews/gpu_real_astra_iso.png)
  - [gpu_real_astra_top.png](../../previews/gpu_real_astra_top.png)
  - [gpu_real_astra_front.png](../../previews/gpu_real_astra_front.png)
  - [gpu_real_astra_side.png](../../previews/gpu_real_astra_side.png)
  - [gpu_real_astra_close_iso.png](../../previews/gpu_real_astra_close_iso.png)
  - [gpu_real_astra_close_top.png](../../previews/gpu_real_astra_close_top.png)
  - [gpu_real_astra_close_front.png](../../previews/gpu_real_astra_close_front.png)
## Coordinate envelope cross-check

The source assembly defines the enclosure as 200 x 200 x 100 mm (`Outside` bbox X=0..200, Y=0..200, Z=0..100) and the motherboard envelope as `Mainboard` X=20.5..190.5, Y=23.5..193.9, Z=13.6..50.0. The GPU REAL group bbox X=43.1..110.0, Y=13.8..198.5, Z=56.45..99.25, so it is above the motherboard and inside the case. The only part past Y=195.2 is the rear bracket hardware and port screws, which stop at Y=198.5 inside the 200 mm case limit.
- Visibility recheck after final script run: `GPURealAstra=True`; old `GpuDetail=False` and `AstraGpuRefined=False`; generic case/CPU fan objects were not hidden by the final explicit-name filter.
- Final script syntax check: `python -m py_compile ../../scripts/gpu_real_astra.py` passed.
