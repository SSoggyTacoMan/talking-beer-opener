# Talking Beer Opener V2

This is a cleaner assembly-ready redesign for the DFPlayer talking bottle opener.

## What changed from V1

- The body is now a proper tray and cover instead of pockets mashed into one plate.
- The front cover has a locating lip that drops into the back shell.
- The top metal opener screws are load-bearing and tie into large back-shell bosses.
- The LiPo, DFPlayer, speaker and microswitch each have their own tray or shelf.
- The 28 mm speaker sits on a raised ring close to the grille.
- The battery bay is flat and compact for a 502030 LiPo, not AA or AAA cells.
- The microswitch is positioned under the opener area with a real lever slot.
- The shape has a narrower waist and bigger top, so it should feel more like a handheld opener.

## Main files

- `talking_beer_opener_v2_back_shell.stl`
- `talking_beer_opener_v2_front_cover.stl`
- `talking_beer_opener_v2_preview_assembly.glb`
- `talking_beer_opener_v2_preview_combined.stl`
- `talking_beer_opener_v2_layout.svg`
- `make_talking_beer_opener_v2.py`

## Assumed parts

- DFPlayer Mini: 20 x 20 mm board, model pocket uses 23.5 x 23.5 mm.
- Battery: 502030 3.7 V LiPo, pocket uses 22.5 x 34.5 x 6 mm.
- Speaker: 28 mm round speaker, ring uses 30 mm clearance.
- Switch: KW12 style lever microswitch, pocket uses 21.5 x 11 x 7 mm.
- Metal opener insert: placeholder uses 42.5 mm diameter and 30 mm screw spacing.

## Print notes

- Material: PETG recommended.
- Back shell: print flat on its outside back, open tray facing up.
- Front cover: print with the outside/front face on the bed if your slicer supports the lip, or rotate for the cleanest face.
- Use 0.2 mm layer height, 4 walls, 30 to 40 percent infill.
- Print only the back shell first for the fit test.

## Fit warning

AliExpress parts vary. This version is designed with clearance, but it still needs caliper checking when the real parts arrive. The metal insert is the most likely part to need adjustment.

## Battery warning

Do not charge a 250 mAh LiPo with a normal 1 A TP4056 board unless the charge current is modified. Use a small 1S LiPo charger with about 100 to 250 mA charge current or make the battery removable.
