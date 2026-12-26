# Assembly V3 status

`cad/final/ITX200_VERIFIED_ASSEMBLY_V3.FCStd` is retained as a diagnostic artifact. Its last solid audit found unintended component intersections, including case-to-GPU, case-to-PSU, board-to-GPU, memory-to-PSU, memory-to-C14 and cooler-to-PSU pairs. The full volumes are in `assembly_v3_validation.json`.

The file was not accepted as a finished assembly. The canonical component files in `cad/components/rebuilt/` and `cad/components/ID_COOLING_IS_53_XT_BLACK.FCStd` were independently reopened and validated. The case thin-fan file is a derived 80 × 80 × 15 mm visual variant based on Noctua NF-A8 public CAD, because official NF-A8 is 25 mm thick. The original Noctua public STEP remains in `references/fans/noctua/public_cad/`.
