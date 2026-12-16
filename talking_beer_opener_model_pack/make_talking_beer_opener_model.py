import math
from pathlib import Path
import cadquery as cq
from cadquery import exporters

OUT = Path('/mnt/data')

# -------------------------
# PARAMS, mm
# -------------------------
L = 138.0
BACK_DEPTH = 16.0
COVER_THICK = 3.2
WALL = 2.4
CLEAR = 1.0

# Part assumptions based on BOM and common modules
DFPLAYER = dict(w=22.5, l=22.5, h=4.5, x=0, y=67)
BATTERY = dict(w=22.5, l=33.0, h=6.0, x=0, y=36)  # 502030 + JST/wire clearance
SPEAKER = dict(d=29.4, h=5.0, x=0, y=94)          # 28 mm speaker + clearance
SWITCH = dict(w=22.5, l=12.5, h=7.5, x=0, y=119)  # KW12-3 + clearance

# Metal insert assumptions, adjust after measuring actual insert.
INSERT = dict(d=42.0, h=1.6, x=0, y=120, screw_spacing=30.0, screw_hole=4.0)

# Case screw bosses
BOSSES = [(-16, 25), (16, 25), (-17, 124), (17, 124)]
BOSS_R = 3.6
CASE_SCREW_HOLE = 2.2  # M2/M2.5 pilot, adjust for your screws

# -------------------------
# helpers
# -------------------------
def half_width(y: float) -> float:
    """Ergonomic half-width. Top is wider for opener, middle is slimmer for fingers."""
    # Width envelope. Ends taper down to make rounded-ish ends.
    s = max(0.0, math.sin(math.pi * y / L)) ** 0.22
    base = 17.5
    bottom_bulge = 4.0 * math.exp(-((y - 26) / 25) ** 2)
    top_bulge = 8.0 * math.exp(-((y - 116) / 27) ** 2)
    waist = -2.0 * math.exp(-((y - 72) / 38) ** 2)
    return (base + bottom_bulge + top_bulge + waist) * s


def body_outline_points(n=64):
    ys = [i * L / (n - 1) for i in range(n)]
    right = [(half_width(y), y) for y in ys]
    left = [(-half_width(y), y) for y in reversed(ys)]
    return right + left


def outline_solid(thickness: float):
    pts = body_outline_points()
    wp = cq.Workplane('XY').polyline(pts).close().extrude(thickness)
    # comfy outside rounding
    try:
        wp = wp.edges('|Z').fillet(4.0)
    except Exception:
        pass
    try:
        wp = wp.edges('>Z').fillet(1.1).edges('<Z').fillet(1.1)
    except Exception:
        pass
    return wp


def rounded_box(w, l, h, x, y, z, r=2.0):
    wp = (cq.Workplane('XY')
          .center(x, y)
          .rect(w, l)
          .extrude(h))
    try:
        wp = wp.edges('|Z').fillet(min(r, w/2-0.1, l/2-0.1))
    except Exception:
        pass
    return wp.translate((0, 0, z))


def cyl_cut(d, h, x, y, z):
    return cq.Workplane('XY').center(x, y).circle(d/2).extrude(h).translate((0, 0, z))

# -------------------------
# printable back shell
# -------------------------
back = outline_solid(BACK_DEPTH)

# internal pockets open from front side, leaving a back floor
# Battery pocket
back = back.cut(rounded_box(BATTERY['w'], BATTERY['l'], BACK_DEPTH, BATTERY['x'], BATTERY['y'], WALL, 3.0))
# DFPlayer pocket
back = back.cut(rounded_box(DFPLAYER['w'], DFPLAYER['l'], BACK_DEPTH, DFPLAYER['x'], DFPLAYER['y'], WALL, 2.5))
# Speaker recess, shallow so speaker sits behind front grille
back = back.cut(cyl_cut(SPEAKER['d'], BACK_DEPTH, SPEAKER['x'], SPEAKER['y'], BACK_DEPTH - (SPEAKER['h'] + 1.2)))
# Microswitch pocket
back = back.cut(rounded_box(SWITCH['w'], SWITCH['l'], BACK_DEPTH, SWITCH['x'], SWITCH['y'], BACK_DEPTH - (SWITCH['h'] + 1.0), 1.5))
# wire channels
back = back.cut(rounded_box(4.2, 22, BACK_DEPTH, 0, 52, WALL, 1.0))
back = back.cut(rounded_box(4.2, 15, BACK_DEPTH, 0, 81, WALL, 1.0))
back = back.cut(rounded_box(4.2, 15, BACK_DEPTH, 0, 108, BACK_DEPTH - 4.0, 1.0))

# Add case screw bosses and holes
for x, y in BOSSES:
    boss = cq.Workplane('XY').center(x, y).circle(BOSS_R).extrude(BACK_DEPTH - WALL).translate((0, 0, WALL))
    back = back.union(boss)
    back = back.cut(cyl_cut(CASE_SCREW_HOLE, BACK_DEPTH + 1, x, y, -0.5))

# Small rear lanyard hole optional
back = back.cut(cyl_cut(5.0, BACK_DEPTH + 1, 0, 13, -0.5))

# -------------------------
# printable front cover
# -------------------------
cover = outline_solid(COVER_THICK)
# speaker grille holes through cover, centered over speaker
for dx, dy, dia in [
    (0, 0, 4.2), (-7, 0, 3.4), (7, 0, 3.4),
    (0, -7, 3.4), (0, 7, 3.4), (-5, -5, 2.8), (5, 5, 2.8), (-5, 5, 2.8), (5, -5, 2.8)
]:
    cover = cover.cut(cyl_cut(dia, COVER_THICK + 1, SPEAKER['x'] + dx, SPEAKER['y'] + dy, -0.5))
# case screw holes
for x, y in BOSSES:
    cover = cover.cut(cyl_cut(CASE_SCREW_HOLE + 0.4, COVER_THICK + 1, x, y, -0.5))
    # shallow countersink-like recess for screw heads
    cover = cover.cut(cyl_cut(5.0, 1.2, x, y, COVER_THICK - 1.1))
# metal insert screw clearance holes in cover
for sx in [-INSERT['screw_spacing']/2, INSERT['screw_spacing']/2]:
    cover = cover.cut(cyl_cut(INSERT['screw_hole'], COVER_THICK + 1, INSERT['x'] + sx, INSERT['y'], -0.5))
# microswitch lever slot under the insert
cover = cover.cut(rounded_box(13, 4, COVER_THICK + 1, 0, 110.0, -0.5, 1.2))

# shallow recess outline for the metal insert, mostly a visual placement guide
# Do not make it too deep, because real insert thickness can vary.
cover = cover.cut(cyl_cut(INSERT['d'] + 0.8, 0.7, INSERT['x'], INSERT['y'], COVER_THICK - 0.65))
# restore center as not important? This recess is full disk, okay as a shallow seating surface.

# -------------------------
# component placeholders for preview assembly
# -------------------------
def make_box(name, w, l, h, x, y, z, color):
    obj = cq.Workplane('XY').box(w, l, h).translate((x, y, z))
    return name, obj, color

# Back shell sits z=0..16, cover sits z=16..19.2 in assembly.
cover_asm = cover.translate((0, 0, BACK_DEPTH))

# DFPlayer placeholder: blue board with black SD socket block
_, df_board, _ = make_box('DFPlayer Mini placeholder', 21, 21, 1.6, DFPLAYER['x'], DFPLAYER['y'], WALL + 1.0, cq.Color(0.0, 0.15, 0.8, 1))
sd = cq.Workplane('XY').box(15, 11, 1.2).translate((DFPLAYER['x'], DFPLAYER['y'] + 3, WALL + 2.4))
df_model = df_board.union(sd)

# battery placeholder
battery = rounded_box(20.5, 31.5, 5.2, BATTERY['x'], BATTERY['y'], WALL + 0.2, 1.5)
# speaker placeholder
speaker = cq.Workplane('XY').circle(14).extrude(4.0).translate((SPEAKER['x'], SPEAKER['y'], BACK_DEPTH - 5.0))
# microswitch placeholder with lever
switch_body = rounded_box(20, 10.5, 6.5, SWITCH['x'], SWITCH['y'], BACK_DEPTH - 7.5, 1.0)
lever = cq.Workplane('XY').box(2.0, 25, 0.9).translate((SWITCH['x'], SWITCH['y']-10, BACK_DEPTH - 1.3))
switch_model = switch_body.union(lever)
# metal insert placeholder: disk plate with center opener hole and screw holes
insert = cq.Workplane('XY').center(INSERT['x'], INSERT['y']).circle(INSERT['d']/2).extrude(INSERT['h']).translate((0, 0, BACK_DEPTH + COVER_THICK + 0.1))
insert = insert.cut(cq.Workplane('XY').center(INSERT['x'], INSERT['y']-1.5).ellipse(13, 8).extrude(INSERT['h']+0.4).translate((0, 0, BACK_DEPTH + COVER_THICK)))
for sx in [-INSERT['screw_spacing']/2, INSERT['screw_spacing']/2]:
    insert = insert.cut(cyl_cut(3.6, INSERT['h'] + 0.6, INSERT['x'] + sx, INSERT['y'], BACK_DEPTH + COVER_THICK - 0.2))

# Assembly with colors for CAD viewers
assy = cq.Assembly(name='DIY Talking Beer Opener preview')
assy.add(back, name='back_shell_printed_red', color=cq.Color(0.85, 0.02, 0.02, 1))
assy.add(cover_asm, name='front_cover_printed_red', color=cq.Color(0.95, 0.04, 0.04, 1))
assy.add(insert, name='metal_bottle_opener_placeholder', color=cq.Color(0.65, 0.65, 0.65, 1))
assy.add(df_model, name='DFPlayer_Mini_placeholder', color=cq.Color(0.0, 0.2, 0.9, 1))
assy.add(battery, name='502030_LiPo_placeholder', color=cq.Color(0.9, 0.75, 0.15, 1))
assy.add(speaker, name='28mm_speaker_placeholder', color=cq.Color(0.05, 0.05, 0.05, 1))
assy.add(switch_model, name='KW12-3_microswitch_placeholder', color=cq.Color(0.05, 0.05, 0.05, 1))

# Export printable files
exporters.export(back, str(OUT / 'talking_beer_opener_back_shell.stl'))
exporters.export(cover, str(OUT / 'talking_beer_opener_front_cover.stl'))
exporters.export(back, str(OUT / 'talking_beer_opener_back_shell.step'))
exporters.export(cover, str(OUT / 'talking_beer_opener_front_cover.step'))
assy.save(str(OUT / 'talking_beer_opener_preview_assembly.step'))

# Also export a combined STL preview without colors
combined = back.union(cover_asm)
combined = combined.union(insert).union(df_model).union(battery).union(speaker).union(switch_model)
exporters.export(combined, str(OUT / 'talking_beer_opener_preview_combined.stl'))

# Write docs
readme = f"""# DIY Talking Beer Opener 3D Model v0.1\n\nThis is a first-fit printable CAD model for the DFPlayer + flat LiPo talking bottle opener build.\n\n## Files\n\n- `talking_beer_opener_back_shell.stl`: print this as the rear tray.\n- `talking_beer_opener_front_cover.stl`: print this as the front cover.\n- `talking_beer_opener_back_shell.step`: editable CAD version.\n- `talking_beer_opener_front_cover.step`: editable CAD version.\n- `talking_beer_opener_preview_assembly.step`: preview assembly with simplified placeholders.\n- `talking_beer_opener_preview_combined.stl`: simple combined preview mesh.\n- `make_talking_beer_opener_model.py`: source script for changing dimensions.\n\n## Assumed part sizes\n\n| Part | Assumed envelope | Notes |\n|---|---:|---|\n| DFPlayer Mini | 22.5 x 22.5 x 4.5 mm | includes clearance around 20 x 20 mm board |\n| 502030 LiPo | 22.5 x 33 x 6 mm | includes clearance for pouch and leads |\n| Speaker | 29.4 mm diameter x 5 mm | for a 28 mm speaker |\n| Microswitch | 22.5 x 12.5 x 7.5 mm | for KW12-3/roller lever style |\n| Metal insert | 42 mm diameter placeholder | measure your actual insert before final print |\n\n## Important\n\nThis is not a final “perfect fit” until the real AliExpress parts arrive and are measured with calipers. AliExpress part dimensions vary by seller. Print a cheap draft first.\n\n## Suggested print settings\n\n- Material: PETG\n- Layer height: 0.2 mm\n- Walls: 4\n- Infill: 30-40%\n- Orientation: flat back/front on build plate\n\n## First test steps\n\n1. Print only the back shell first.\n2. Drop in the DFPlayer, battery, speaker and switch.\n3. Check if the metal insert screw holes line up.\n4. If any part is tight, edit the matching values at the top of `make_talking_beer_opener_model.py`.\n5. Re-run the script and re-export.\n\n## Safety note\n\nDo not charge a 250 mAh LiPo with a normal 1 A TP4056 board unless the charge current is modified. Use an external low-current 1S LiPo charger or a board set around 100-250 mA.\n"""
(OUT / 'talking_beer_opener_README.md').write_text(readme, encoding='utf-8')
print('done')
