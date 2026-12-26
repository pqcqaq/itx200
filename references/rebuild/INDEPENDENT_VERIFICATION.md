# ITX200 independent component verification

**Audit basis**  A separate verification subagent inspected the candidate models, source notes and preview views. The parent then reopened each saved FCStd in FreeCAD and rechecked shape validity and combined bounds. This report records the measured results from that pass. The report does not treat a valid CAD solid as proof that a product is an exact physical match.

## Results

| Component | Saved candidate | Reopened shape check | Source and dimensional result | Verdict |
| --- | --- | --- | --- | --- |
| Mainboard | `ITX200_REBUILT_MAINBOARD.FCStd` | 36 valid shape objects, 170 × 174 × 16.6 mm | X570 I AORUS PRO WIFI family photos and project board dimensions. Two DIMM slots each have 288 contact solids. No standoff or screw objects. Board dimensions and some port details are from the project reference, so exact commercial board identity is not proved from available drawings. | Incomplete for exact identity, usable for fit review |
| CPU | `ITX200_REBUILT_CPU_RYZEN7_5800X.FCStd` | 6 valid shape objects, 40 × 40 × 4.38 mm package | Ryzen 7 5800X package family data. 1331 PGA pins, sharp square substrate, lid text and golden triangle are present. Pin geometry and some package heights are reconstructed. | Dimension and feature check passed at package level, exact pin and marking fidelity not fully provable |
| Kingston memory | `ITX200_REBUILT_DDR4_MEMORY.FCStd` | 19 valid shape objects, combined bounds 20.4 × 133.35 × 34 mm | Exact `KF432C16BB/8` drawing 4809940B gives 133.35 × 34 × 7.2 mm per module and 288 pins. The 7.2 mm thickness is a subcomponent dimension. The model's 20.4 mm combined bound includes two separate modules. | Exact envelope passed for each module, package and logo details are reconstructed |
| Samsung SSD | `ITX200_REBUILT_M2_2280.FCStd` | 15 valid shape objects, 22.15 × 80.15 × 2.38 mm | Exact `MZVL21T0HCLR-00B00` PM9A1 1 TB envelope, M-key 2280, single-sided reference. Model includes label face, controller, DRAM, two V-NAND packages and representative passives. User photos support the visual layout, but do not prove the photographed board is this exact 1 TB SKU. | Envelope passed, visual package layout supported by family photo, exact package placement not fully provable |
| GIGABYTE GPU | `ITX200_GPU_ASTRA_V2.FCStd` | 21 valid shape objects, 69 × 182 × 40 mm | `GV-N4060OC-8GL` official envelope and same-SKU port specification used. Model includes three fans, 27 blades, fins, PCB, 64 contact pads, 8-pin socket, low profile bracket, 2 DP and 2 HDMI shells. Fan/fin placements are photo-scaled estimates because no complete dimensioned mechanical drawing was available. | Official envelope passed, exact visual identity not fully provable |
| Colorful GPU | `COLORFUL_GTX1650_SUPER_LINGDONGSHA_LE_4G_ASTRA.FCStd` | 161 valid shape objects, 121 × 180.65 × 43.58 mm overall. Official card length 180 mm, official fan 90 mm. | Exact Colorful product page and five same-SKU official gallery images used. Model has one 90 mm fan with nine blades, angular Lingdongsha shroud, heatsink, PCB, DVI-D/HDMI/DP arrangement and 6-pin socket. Width, height, fin pitch and small component positions are photo-scaled estimates because the page has no dimensioned mechanical drawing. | Exact SKU visual layout passed, envelope beyond 180 mm includes edge and bracket overhang, full mechanical dimensions not provable |
| FLEX PSU | `ITX200_PSU_ASTRA_V2.FCStd` | 25 valid shape objects. Shell is 81.5 × 150 × 40.5 mm. Total model bounds are 81.5 × 152.55 × 40.5 mm. | Project Flex-ATX envelope and reference photos. Visible C14, 40 mm fan with seven blades, ATX24 2×12, EPS8 and PCIe8 2×4 connector shells and 24/8/8 contact grids are present. Internal placement and connector keying are photo estimates. No PSU power cord or internal harness conductors are modeled. | Shell fit passed, connector shell/contact grids present, electrical pinout and exact internal identity are not proved |
| PCIe riser | `ITX200_RISER_ASTRA_V2.FCStd` | 16 valid shape objects, −66..66 × −8..200 × 0..13 mm. Mounting holes 108 mm center pitch. | GIGA-MEGA user image. Three separate flat ribbon groups, reversed male card, female x16 slot and contacts are present. The image labels hole pitch 10.8 cm, but gives no value for L. Script retains L = 200 mm as an explicit adjustable estimate. | Hole pitch and connector arrangement passed, cable length and detailed contact geometry remain unconfirmed |
| IEC C14 inlet | `IEC_C14_DUAL_NO_WIRE_ASTRA.FCStd` | 26 valid shape objects, 44.2 × 36 × 33 mm | User dimension drawing reference-02 selected. Flange 44.20 × 33 mm, 36 mm hole pitch, 2 × Ø3.50 mm holes, 27 × 31.5 × 20.5 mm rear body, 4.8 × 0.8 × 10 mm blades. All three rear leads shown in the photo are omitted from the clean model. | Drawing dimensions passed, rear leads intentionally omitted |
| MORNSUN PSU | `MORNSUN_LOF450_20B12.FCStd` | 131 valid shape objects, 127 × 76.2 × 38.5 mm. Earlier part audit also found 10 groups, 120 features and 847 solids with no tested overlaps over threshold. | MORNSUN LOF450-20Bxx B/9 page 5 and exact LOF450-20B12 selection data. Board, mounting hole pitch and envelope follow the vendor drawing. Magnetic, heatsink and obscured component details are photo/drawing reconstructions. | Vendor envelope passed, detailed hidden geometry remains estimated |
| Case/front I/O/fans | `ITX200_Case_FrontIO_Fans_REBUILT.FCStd` | 24 valid shape objects, 200 × 200 × 100 mm | Project case references and issue images. Front I/O and fan objects are grouped, but this candidate still has no independent exact vendor drawing for the whole case. | Requires visual and interference review in the new assembly |
| CPU cooler | `ID_COOLING_IS_53_XT_BLACK.FCStd` | 141 valid shape objects. Full document includes accessories with bounds −47..128 × −72..123.6787 × −3..53 mm. | Official dimensions 94 × 94 × 53 mm, 92 × 92 × 17 mm fan and four Ø6 mm heatpipes. The main `CoolerAssembly` group is the fit candidate. Accessories and fasteners extend the full document bounds. | Main cooler envelope passed, assembly must use `CoolerAssembly` only |

## Files already removed

These were explicitly rejected first-round files and each has a V2 replacement. They were deleted with their matching FreeCAD backup from `cad/components/rebuilt/`.

- `ITX200_GPU_REBUILT.FCStd` → `ITX200_GPU_ASTRA_V2.FCStd`
- `ITX200_PSU_REBUILT.FCStd` → `ITX200_PSU_ASTRA_V2.FCStd`
- `ITX200_RISER_REBUILT.FCStd` → `ITX200_RISER_ASTRA_V2.FCStd`
- `IEC_C14_DUAL_WITH_WIRE_ASTRA.FCStd` → `IEC_C14_DUAL_NO_WIRE_ASTRA.FCStd`
- `ITX200_PSU_ASTRA_V2_backup_before_refine_20261225.FCStd` → `ITX200_PSU_ASTRA_V2.FCStd`

The old `cad/components/modular/` copies and the old `cad/final/ITX200_MODULAR_ASSEMBLY.FCStd` are retained until a new assembly is built and opened successfully. Deleting them before migration would leave the existing assembly without its copied source modules.

## Limits that still need user supplied evidence

A complete proof of “identical to the real object” is unavailable for components whose manufacturer does not publish a dimensioned drawing for the exact revision. The next assembly gate must use the measured mounting holes, connector faces, CPU IHS, DIMM slot key, M.2 mounting hole, GPU bracket and cooler contact face as fit datums. Visual similarity alone must not be used to accept interference-prone parts.

## Reopen validation record

The parent reopened all candidate FCStd files in the FreeCAD GUI after the builders completed and closed them again. The combined shape checks found no invalid solids in the saved candidates. Headless `freecadcmd` was unavailable in the environment, so this validation used the live FreeCAD GUI and the builder reopen reports.
