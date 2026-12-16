# Talking Beer Opener V4

V4 is a rebuild, not a small edit of V3.

## Main changes

- Body length increased to 235 mm and max width to about 68 mm.
- Parts are separated into clear zones: TP4056, battery, DFPlayer, speaker, switch, then opener.
- No electronic pockets overlap in XY.
- No assembled components overlap in 3D AABB checks.
- The metal opener is a visible trimmed insert in a cover recess.
- The opener mouth is a real through-hole, not plastic covering the metal.
- Speaker sits on a raised circular shelf near the cover grill.
- The STEP-derived DFPlayer, 28 mm speaker, KW12 switch, and TP4056 meshes are used in the previews.

## Important limitation

The uploaded battery and bottle opener were SolidWorks SLDPRT files, which I cannot import directly here. V4 uses:

- a 20.5 x 31.5 x 5.4 mm placeholder for the 502030 LiPo
- a trimmed top opener placeholder based on the full-opener idea

The actual AliExpress parts can still vary, so print the back shell first as a fit test before printing the final cover.

## Files

- `talking_beer_opener_v4_back_shell.stl`
- `talking_beer_opener_v4_front_cover.stl`
- `talking_beer_opener_v4_trimmed_metal_opener_placeholder.stl`
- `talking_beer_opener_v4_metal_cut_line_guide.stl`
- `talking_beer_opener_v4_assembled_preview.glb`
- `talking_beer_opener_v4_exploded_preview.glb`
- `talking_beer_opener_v4_unassembled_fit_preview.glb`
- `talking_beer_opener_v4_clearance_preview.glb`
- `talking_beer_opener_v4_fit_report.csv`
- `talking_beer_opener_v4_overlap_check.csv`
- `talking_beer_opener_v4_pocket_overlap_check.csv`

## Assembly order

1. Trim the metal bottle opener to the top insert shape.
2. Test-fit the metal insert in the front cover recess.
3. Fit TP4056, LiPo, DFPlayer, speaker, and switch into the back shell.
4. Wire and test sound before closing.
5. Screw the cover down.

## Battery note

A normal 1 A TP4056 board is too aggressive for a 250 mAh LiPo. Use a lower charge-current module or modify the charge resistor.
