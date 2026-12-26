# IEC C14 fused panel inlet without wire leads

## Reference selection

The clean component omits all rear wire leads. It uses reference-02 as the primary dimensional drawing. It is a
single coherent drawing for the 44.20 mm flange width, 33.00 mm flange height,
36.00 mm ear-hole center spacing, 2 × Ø3.50 mm mounting clearance holes,
27.00 × 31.50 mm rear body, 20.50 mm body depth, 4.80 ±0.10 mm blade width,
and 0.80 mm blade thickness. Its title block identifies the same two-in-one
fused inlet and states a nominal 28 × 32 mm panel cutout.

Reference-01 shows a related variant. Its flange is approximately 44 × 34 mm,
hole pitch 36 mm, and its mounting apertures are dimensioned as a Ø3.6 mm
through hole with a Ø5.5 mm counterbore. It also gives a 20.8 mm depth and
4.8 mm blade width. These differences are retained as variant evidence and
are not mixed into the reference-02 geometry. In particular, Ø5.5 mm is the
counterbore and not the clearance hole. Reference-02 explicitly calls out
2 × Ø3.50 mm and is internally consistent with the other selected dimensions.

## Modeled dimensions and precision

| Feature | Model value | Basis |
| --- | ---: | --- |
| Flange envelope | 44.20 × 33.00 mm | Reference-02 drawing |
| Hole centers | 36.00 mm | Reference-02, symmetric about flange center |
| Mounting holes | 2 × Ø3.50 mm | Reference-02 |
| Panel cutout | 28 × 32 mm nominal | Reference-02 title block; rounded corners R2 shown |
| Rear housing | 27.00 × 31.50 × 20.50 mm | Reference-02 side and rear views |
| Blade width | 4.80 ±0.10 mm | Reference-02 |
| Blade thickness / projection | 0.80 / 10.00 mm | Reference-02 side view |
| Front pin pattern | 14 mm lower-pair spacing; ~6.2 mm vertical offset | 14 mm is dimensioned; offset scaled from reference-02 front view |
| Keyed cavity height | 16.00 ±0.50 mm | Reference-02 face view; this callout spans the cavity profile |

Drawing values are retained to their printed precision. The 16 mm vertical callout is the keyed cavity height rather than contact pitch. The lower contacts are dimensioned 14 mm apart, while the vertical offset is visually scaled to about 6.2 mm from the front drawing and checked against reference-03. The front has three separate recessed female contact mouths with photo-estimated metal spring rails in the triangular pattern. The rear quick-connect male blades are modeled separately at 4.8 × 0.8 × 10 mm, with no leads. The large center obstruction from the earlier model has been removed. Unspecified molded transitions and contact depth are reconstructed from the supplied reference-03 appearance photo. The 28 × 32 panel opening is nominal and shown in the drawing as a rear-body fit profile, with R2 corner radii.

## Files

- reference-01.jpg and reference-02.jpg are the supplied dimension images.
- reference-03.jpg is the supplied wired appearance photo. Its rear leads are omitted from the clean CAD.
- scripts/iec_c14_dual_astra.py builds the standalone editable FreeCAD model.
- cad/components/rebuilt/IEC_C14_DUAL_NO_WIRE_ASTRA.FCStd is the output. See [reopen validation](no_wire_validation.json) and [front](../../../previews/psu/oem_fan_c14_v3/front.png), [front contacts close-up](../../../previews/psu/oem_fan_c14_v3/front_contacts_closeup.png), [rear](../../../previews/psu/oem_fan_c14_v3/rear.png), [rear blades close-up](../../../previews/psu/oem_fan_c14_v3/rear_blades_closeup.png) and [isometric](../../../previews/psu/oem_fan_c14_v3/c14_front_45deg.png) previews.

The model is mechanical only. Electrical ratings are descriptive drawing
context and are not a functional or safety representation.



