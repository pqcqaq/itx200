# Assembly V3 prebuild plan

This note records the read-only V2 review and the checks required before the V3 generator is finalized. It does not establish a V3 placement or validation result.

## V2 failures observed

The V2 generator uses fixed translations from the earlier rough fit, then reports only bounding-box overlap candidates. It does not calculate solid intersection volumes.

Using the existing V2 placement table and local component bounds:

- The board x16 slot is at X=40.5–52.5, Y=51.9–154.9, Z=35.1–47.1 mm.
- The riser female housing is at X=-26–106, Y=-10–5, Z=48–58 mm. Its end is separated from the board slot in both Y and Z.
- GPU gold fingers are at X=45.2–52.2, Y=64.3–145.9, Z=57.88–59.72 mm. The riser male card is at Y=190–198, Z=48–50.8 mm. These ends do not mate.
- The GPU bracket is near Y=193.8–195.8 mm while the case rear panel occupies Y=0–3 mm.
- GPU bounds are X=43.1–112.1, Y=13.8–195.8, Z=56–96 mm. Cooler bounds are X=39–133, Y=26–120, Z=43.9–96.9 mm, so their broad-phase overlap is extensive.
- CPU and cooler XY centers are both (86,73) mm. Their contact surfaces are close in the V2 datum scheme, but all surrounding component positions still require intersection checks.

The saved V2 top and isometric views show GPU, cooler and PSU occupying intersecting regions. The GPU/riser review view shows an unattached presentation pose and hardware detached from the case.

## V3 placement sequence

1. Freeze inputs only after the GPU and PSU/C14 builders confirm their canonical FCStd writes are complete.
2. Read the case, board and component datum coordinates from those frozen files. Derive the board transform from its actual mounting holes and rear I/O alignment with the case. Keep the established case frame at the case's own origin.
3. Place CPU from the AM4 socket center and lid top, then seat the cooler contact face on the CPU IHS. Place both memory modules from the DIMM slot centerlines and M.2 from its key edge and retention hole.
4. Place the riser female connector at the actual board x16 slot. Transform the GPU from its reported edge-connector datum, then align the GPU bracket to the case slot cutout. Route each of the three ribbon groups independently using curved paths, with the 108 mm riser mounting pitch retained and any unspecified cable span labelled as an estimate.
5. Place PSU from its bay mounting holes and orient its inlet/rear, fan intake and output side to the case openings. Align the front C14 socket face with the shell cutout and verify the female contacts face outward.
6. Check GPU, cooler and both case fans for clearance. For all broad-phase candidate pairs, compute `Shape.common()` volume between actual solids. Record intended electrical/mechanical contacts separately from unintended intersections.
7. Capture component and assembled views, save the new V3 file, close it, reopen it from disk, then repeat the placement, visibility and intersection checks on the reopened document.

## Existing datum references

The V2 source geometry locates the AM4 socket center at local (86,73) mm and socket lid top at Z=6.4 mm. The board PCIe slot spans local X=19.5–32 mm and Y=28–131 mm. The V2 CPU source uses a 40×40 mm package with IHS top at local Z=3.7 mm. These values are useful for diagnosing V2. V3 placement must use the final frozen source datums and the measured case mating features.

## Remaining before V3 generation

The GPU builder has completed the canonical V3 fan revision and reported a 69×182×40 mm envelope. Its edge connector lies along local X=2 mm, Y=50.5–132.1 mm, with its key on that edge. The final local bracket coordinates and full connector seating frame still need to be checked from the frozen file.

The PSU/C14 builder has completed its 40×40×10 mm OEM fan and front-contact revision, with no leads. The PSU mounting datum and fan orientation, C14 front-face alignment, and final case/board transforms still need to be confirmed against frozen component files. Do not reuse V2 translations for these placements.
