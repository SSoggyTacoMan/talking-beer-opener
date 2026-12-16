# Talking Beer Opener (Homer Simpson beer opener recreation)

**Status: WIP — early model dumps, not a finished or tested design yet.**

This repo is a from-scratch recreation of the old **Homer Simpson talking beer opener** — the novelty bottle opener that plays a Homer Simpson clip when you crack open a beer. The aim is a printable, repairable DIY version with the same basic trick: you open a bottle with a real metal opener insert, a microswitch detects the lever/opener movement, and a tiny DFPlayer triggers a Homer sound bite through a speaker built into the body.

This is a personal fan/WIP project, not a product. Nothing here is final: the models in this repo are the different iterations (v1–v6) as they were worked on, including zip snapshots and preview renders.

## How the final thing is supposed to work

- The body is a two-part 3D-printed shell (back tray + front cover) roughly shaped to fit in a hand like the original novelty opener.
- A **full metal bottle opener insert** is bolted into the top of the shell (the printed part only holds it; plastic must never be the bit that lifts a cap).
- Opening a bottle moves the metal opener / a trigger, which presses a **lever microswitch**.
- The switch wakes a **DFPlayer Mini** module, which plays a Homer Simpson clip from a microSD card through a small **28 mm speaker**.
- Power comes from a small flat **LiPo battery** with a **USB-C TP4056 charger** board.
- Target parts (see the BOM in `talking_beer_opener_model_pack/`): DFPlayer Mini (MP3-TF-16P), 28 mm 8 Ω 1 W speaker, 502030 3.7 V 250 mAh LiPo, TP4056 USB-C charger, KW12-3/lever microswitch, M2/M3 screws, PETG shell.
- microSD card: put the sound clips on it as `0001.mp3` etc. (FAT32, 4–32 GB known-good card).

## Repo contents

| Folder / file | What it is |
|---|---|
| `talking_beer_opener_model_pack/` | v0.1 first-fit printable shell (STL/STEP + Python generator), BOM and early notes |
| `talking_beer_opener_v2_model_pack/` | v2 rebuild: proper tray + cover, part trays, larger screw bosses |
| `talking_beer_opener_v3_model_pack/` | v3: rebuilt around uploaded reference CAD; real opener mouth window and trigger gap |
| `talking_beer_opener_v4_model_pack/` | v4: bigger rebuild (235 mm), separated part zones, no overlap checks, trimmed metal insert |
| `talking_beer_opener_v5_model_pack/` | v5: from-scratch rebuild; metal opener as a real metal part with exposed mouth, tidy internal layout |
| `talking_beer_opener_v6_model_pack.zip` | v6 snapshot (STLs, previews, fit/overlap reports, script, reference parts) — not extracted here yet |
| `*_preview.glb`, `*_model_pack.zip` | preview renders and downloads of the same iterations |

The `README.md` inside each version folder describes what changed in that version. `talking_beer_opener_model_pack/DIY_Talking_Beer_Opener_BOM.md` has the parts list with links.

## Important WIP caveats

- **Not fit-tested yet.** Dimensions for the LiPo and metal bottle opener insert are fitted placeholders based on listed/uploaded sizes; measure your real parts with calipers before printing anything final.
- Print a cheap draft first (PETG, 0.2 mm layers, 4 walls, 30–40% infill, flat on the build plate), starting with the back shell.
- Reference CAD for the speaker, DFPlayer, switch, TP4056 and some other parts is bundled in `reference_parts/` inside the version folders/snapshots.
- Battery safety: the default 1 A TP4056 charge current is too high for a 250 mAh LiPo unless the board is modified — use a low-current charger or adjust it.
- Sound clips, final electronics wiring, trigger tuning and a final printable "release" model are still to do.

## Roadmap / TODO

- [ ] Finish and test v6+ geometry (extract/iterate from the v6 snapshot)
- [ ] Get the real metal opener insert, LiPo, speaker and switch, measure them and update the `METAL`/part dimensions in the generator scripts
- [ ] Print fit prototypes and iterate until the trigger reliably fires on bottle opening
- [ ] Wire up DFPlayer + microswitch + speaker + charger and load Homer clips
- [ ] Final assembly guide, wiring diagram and printable release files
