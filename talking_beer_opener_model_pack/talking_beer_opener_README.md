# DIY Talking Beer Opener 3D Model v0.1

This is a first-fit printable CAD model for the DFPlayer + flat LiPo talking bottle opener build.

## Files

- `talking_beer_opener_back_shell.stl`: print this as the rear tray.
- `talking_beer_opener_front_cover.stl`: print this as the front cover.
- `talking_beer_opener_back_shell.step`: editable CAD version.
- `talking_beer_opener_front_cover.step`: editable CAD version.
- `talking_beer_opener_preview_assembly.step`: preview assembly with simplified placeholders.
- `talking_beer_opener_preview_combined.stl`: simple combined preview mesh.
- `make_talking_beer_opener_model.py`: source script for changing dimensions.

## Assumed part sizes

| Part | Assumed envelope | Notes |
|---|---:|---|
| DFPlayer Mini | 22.5 x 22.5 x 4.5 mm | includes clearance around 20 x 20 mm board |
| 502030 LiPo | 22.5 x 33 x 6 mm | includes clearance for pouch and leads |
| Speaker | 29.4 mm diameter x 5 mm | for a 28 mm speaker |
| Microswitch | 22.5 x 12.5 x 7.5 mm | for KW12-3/roller lever style |
| Metal insert | 42 mm diameter placeholder | measure your actual insert before final print |

## Important

This is not a final “perfect fit” until the real AliExpress parts arrive and are measured with calipers. AliExpress part dimensions vary by seller. Print a cheap draft first.

## Suggested print settings

- Material: PETG
- Layer height: 0.2 mm
- Walls: 4
- Infill: 30-40%
- Orientation: flat back/front on build plate

## First test steps

1. Print only the back shell first.
2. Drop in the DFPlayer, battery, speaker and switch.
3. Check if the metal insert screw holes line up.
4. If any part is tight, edit the matching values at the top of `make_talking_beer_opener_model.py`.
5. Re-run the script and re-export.

## Safety note

Do not charge a 250 mAh LiPo with a normal 1 A TP4056 board unless the charge current is modified. Use an external low-current 1S LiPo charger or a board set around 100-250 mA.
