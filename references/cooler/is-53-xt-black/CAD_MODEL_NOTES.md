# IS-53-XT BLACK standalone CAD model

The saved model is `cad/components/ID_COOLING_IS_53_XT_BLACK.FCStd`. The reproducible source is `scripts/build_is_53_xt_black.py`. It creates a blank document and never opens or edits the ITX200 final assembly.

## Geometry and review state

The nominal assembly occupies 94 × 94 × 53 mm, centred on XY with the contact plane at Z = 0. The original ID-COOLING fan occupies Z = 36 to 53 mm. Optional accessories and the transparent reference envelope are hidden when the file opens.

The editable tree has a main CoolerAssembly containing Fan, FinStack, Heatpipes, CopperBase and Hardware. Mount_AMD, Mount_Intel and ReferenceEnvelope are separate groups. All physical parts are separate native Part features. Their solids can be transformed, replaced or edited through FreeCAD. The build script is the source for regeneration and dimensional changes. This model has no sketch-based feature history.

Included details are 55 individual vertical stamped fins, seven lofted swept and pitched fan blades, triangular corner pads, recessed Phillips screws, stepped fan flanges, folded wrap panels, fin alignment strips, four continuous Ø6 U heatpipes with sealed tips, a copper base and silver contact face, two dog-leg retention brackets and two helical compression springs.

## Dimensional evidence

The 94 × 94 × 53 mm overall size, 92 × 92 × 17 mm fan envelope and four Ø6 mm heatpipes follow the product specification provided for this task. The material description, 120 W rating and 380 g mass are recorded as specification metadata. No thermal or mass simulation has been performed.

These dimensions are reconstructed from the photographs or assumed because no dimensioned engineering drawing was supplied.

- 55 fins, 0.28 mm thickness and 1.64 mm pitch
- Fin lower steps, screw access cutouts and pipe bore positions
- 50 × 36 mm copper/contact plate with four corner screws
- R10 heatpipe bends and alternating U routing
- 83 mm fan screw pitch, Ø30 mm hub and blade pitch/profile for the original ID-COOLING fan
- 0.7 mm wrap gauge, fastener sizes and spring wire dimensions
- AMD/Intel accessory rail dimensions, backplate outline and hole coordinates

The accessory groups are exploded display layouts. They do not claim platform-specific installed coordinates. The Intel backplate is a visual reconstruction. The AMD group contains the photographed rails, standoffs and thumb nuts, and relies on the platform backplate.

## Validation

`geometry_validation.json` records 132 valid positive-volume shapes and 119 main-assembly solids. The main bounds are X/Y = −47 to +47 mm and Z = 0 to 53 mm within numerical tolerance. Seven blades have zero measured volume overlap with the fan frame and zero overlap with their adjacent blade. A close-and-reopen validation passed for all 132 shapes.

The checks establish valid geometry and the nominal exterior envelope. They do not establish a complete mechanical interference analysis, manufacturing accuracy or mounting compatibility.

## Sources

- [Official global product page](https://idcooling.com/product/detail?id=553)
- [Official Chinese product page](https://idcooling.com.cn/product/detail?id=355&name=IS-53-XT%20BLACK)
- User images in `user_images/reference_01.jpg` through `reference_10.png`

The FreeCAD API documentation lookup through Context7 failed with a network fetch error. The script was executed and validated using the installed FreeCAD application and the project's existing Part API conventions.
