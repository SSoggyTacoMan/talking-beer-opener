# Talking Beer Opener V3

This version was rebuilt around the uploaded CAD files and fixes the opener area.

## What V3 fixes

- The bottle opener mouth is now a real open hole/window.
- The printed cover no longer covers the working metal opener gap.
- The trigger has its own gap below the opener mouth.
- The microswitch sits under that trigger gap, not randomly inside other parts.
- The electronics are separated in a real tray layout.
- The assembled and exploded previews use the uploaded STEP-derived models for DFPlayer, speaker, switch, and TP4056.

## Uploaded files used

- DFPlayer Mini STEP: used in previews and fit check.
- 28 mm speaker STEP: used in previews and fit check.
- KW12 switch STEP: used in previews and fit check.
- TP4056 USB-C STEP: used in previews and fit check.
- 502030 battery SLDPRT: not directly readable here, so V3 uses a 20.5 x 31.5 x 5.4 mm placeholder.
- Bottle opener SLDPRT: not directly readable here, so V3 uses a trimmed top-insert placeholder based on the uploaded screenshot.

## About the full bottle opener

The uploaded opener is a full handheld metal opener. This shell is made for a trimmed top insert: opener head plus short tang.

Use `talking_beer_opener_v3_metal_cut_line_guide.stl` to mark the cut. The tang has two clamp screw holes in the CAD placeholder. In the real metal, drill those holes after trimming, or send exact dimensions and I can make a no-drill clamp version.

## Print files

- `talking_beer_opener_v3_back_shell.stl`
- `talking_beer_opener_v3_front_cover.stl`
- `talking_beer_opener_v3_trimmed_metal_opener_placeholder.stl`
- `talking_beer_opener_v3_metal_cut_line_guide.stl`

## Preview files

- `talking_beer_opener_v3_assembled_preview.glb`
- `talking_beer_opener_v3_exploded_preview.glb`
- `talking_beer_opener_v3_unassembled_fit_preview.glb`

## Fit checks

- `talking_beer_opener_v3_fit_report.csv`
- `talking_beer_opener_v3_overlap_check.csv`

The overlap check is for the separate components. The shell itself contains normal same-material internal rails and bosses.

## Battery warning

Do not charge a 250 mAh LiPo with an unmodified 1 A TP4056 board. Use a charger around 100 to 250 mA or modify the charge resistor.
