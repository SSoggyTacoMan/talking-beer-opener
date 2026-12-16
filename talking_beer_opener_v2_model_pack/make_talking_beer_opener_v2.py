from pathlib import Path
import math
import zipfile
import numpy as np
import shapely.geometry as sg
import shapely.affinity as sa
from shapely.ops import unary_union
import trimesh
from trimesh.creation import extrude_polygon

OUT = Path('/mnt/data')
PREFIX = 'talking_beer_opener_v2'

# -----------------------------
# Core dimensions, millimetres
# -----------------------------
L = 150.0
BACK_DEPTH = 15.5
FLOOR = 2.2
COVER_THICK = 3.2
COVER_LIP = 1.2
WALL = 3.0
FIT_CLEARANCE = 0.5

# Component envelopes based on the BOM choices and extra clearance
DFPLAYER = dict(w=23.5, l=23.5, h=5.0, x=0.0, y=66.0)
BATTERY  = dict(w=22.5, l=34.5, h=6.0, x=0.0, y=32.5)    # 502030 pouch plus leads
SPEAKER  = dict(d=30.0, h=5.5, x=0.0, y=94.0)              # 28 mm speaker plus clearance
SWITCH   = dict(w=21.5, l=11.0, h=7.0, x=0.0, y=117.0)     # KW12 style switch body
INSERT   = dict(d=42.5, h=1.6, x=0.0, y=127.5, screw_spacing=30.0, screw_hole=3.3)

# Case screws: top pair also clamp metal opener insert into the back shell
BOTTOM_SCREWS = [(-17.0, 18.5), (17.0, 18.5)]
TOP_SCREWS = [(-INSERT['screw_spacing']/2, INSERT['y']), (INSERT['screw_spacing']/2, INSERT['y'])]
CASE_SCREWS = BOTTOM_SCREWS + TOP_SCREWS
CASE_SCREW_D = 2.4     # pilot for M2.5 or M3 self-tapper/insert drilling
CASE_CLEAR_D = 3.1     # clearance through cover
COUNTERBORE_D = 6.0
BOSS_D = 8.4
LOAD_BOSS_D = 9.6

# -----------------------------
# Shapely helper geometry
# -----------------------------
def circle(x, y, d, res=48):
    return sg.Point(x, y).buffer(d/2, resolution=res)


def ellipse(x, y, rx, ry, res=64):
    return sa.scale(sg.Point(x, y).buffer(1.0, resolution=res), rx, ry)


def rounded_rect(x, y, w, h, r=2.0, res=16):
    r = max(0.0, min(r, w/2-0.01, h/2-0.01))
    return sg.box(x-w/2+r, y-h/2, x+w/2-r, y+h/2).union(
        sg.box(x-w/2, y-h/2+r, x+w/2, y+h/2-r)
    ).union(circle(x-w/2+r, y-h/2+r, 2*r, res)).union(
        circle(x+w/2-r, y-h/2+r, 2*r, res)
    ).union(circle(x-w/2+r, y+h/2-r, 2*r, res)).union(
        circle(x+w/2-r, y+h/2-r, 2*r, res)
    ).buffer(0)


def body_half_width(y):
    # Comfortable handle: thick top for the opener, slim waist for grip, rounded bottom.
    base = 19.8
    top_bulge = 8.2 * math.exp(-((y - 126.0) / 25.0) ** 2)
    bottom_bulge = 4.5 * math.exp(-((y - 25.0) / 21.0) ** 2)
    waist_cut = -3.5 * math.exp(-((y - 75.0) / 30.0) ** 2)
    end_soften = -2.8 * math.exp(-((y - 3.0) / 12.0) ** 2) - 1.8 * math.exp(-((y - 149.0) / 10.0) ** 2)
    return max(14.0, base + top_bulge + bottom_bulge + waist_cut + end_soften)


def body_outline(n=140):
    ys = np.linspace(0.0, L, n)
    right = [(body_half_width(float(y)), float(y)) for y in ys]
    left = [(-body_half_width(float(y)), float(y)) for y in ys[::-1]]
    poly = sg.Polygon(right + left).buffer(0)
    # Slight smoothing. Positive then negative buffer removes polygon harshness.
    poly = poly.buffer(1.0, resolution=24).buffer(-1.0, resolution=24).buffer(0)
    return poly

OUTER = body_outline()
INNER = OUTER.buffer(-WALL, resolution=24)
LIP_OUTER = OUTER.buffer(-(WALL + 0.35), resolution=24)
LIP_INNER = OUTER.buffer(-(WALL + 2.0), resolution=24)


def annulus(x, y, d_outer, d_inner):
    return circle(x, y, d_outer).difference(circle(x, y, d_inner))


def safe_union(items):
    items = [g for g in items if not g.is_empty]
    if not items:
        return sg.GeometryCollection()
    return unary_union(items).buffer(0)


def safe_difference(poly, cuts):
    cuts = [g for g in cuts if not g.is_empty]
    if not cuts:
        return poly.buffer(0)
    return poly.difference(safe_union(cuts)).buffer(0)


def extrude_at(poly, height, z=0.0, name='part'):
    meshes = []
    if poly.is_empty:
        return None
    geoms = list(poly.geoms) if poly.geom_type == 'MultiPolygon' else [poly]
    for p in geoms:
        if p.area < 0.01:
            continue
        m = extrude_polygon(p, height)
        m.apply_translation((0, 0, z))
        meshes.append(m)
    if not meshes:
        return None
    mesh = trimesh.util.concatenate(meshes)
    mesh.metadata['name'] = name
    return mesh


def boolean_union_or_concat(meshes):
    meshes = [m for m in meshes if m is not None]
    if not meshes:
        return None
    try:
        u = trimesh.boolean.union(meshes, engine='manifold')
        if isinstance(u, list):
            u = trimesh.util.concatenate(u)
        u.process(validate=True)
        return u
    except Exception:
        c = trimesh.util.concatenate(meshes)
        c.process(validate=True)
        return c


def box_mesh(w, l, h, x, y, z):
    m = trimesh.creation.box(extents=(w, l, h))
    m.apply_translation((x, y, z + h/2))
    return m


def cyl_mesh(d, h, x, y, z, sections=64):
    m = trimesh.creation.cylinder(radius=d/2, height=h, sections=sections)
    # cylinder is centered on origin with height along z
    m.apply_translation((x, y, z + h/2))
    return m


def rounded_box_mesh(w, l, h, x, y, z, r=2.0):
    return extrude_at(rounded_rect(x, y, w, l, r), h, z)

# -----------------------------
# Back shell V2
# -----------------------------
# Layer 1: continuous structural back floor.
floor_mesh = extrude_at(OUTER, FLOOR, 0, 'solid_floor')

# Perimeter wall above floor. This makes the back a proper tray, not solid mashed cavities.
wall_ring = OUTER.difference(INNER).buffer(0)
wall_mesh = extrude_at(wall_ring, BACK_DEPTH - FLOOR, FLOOR, 'perimeter_wall')

# Internal assembly features. These are deliberately rails and bosses, not random pockets.
# Battery: U-shaped tray with end stop, side rails, small wire exit notch.
bat = BATTERY
battery_rails = safe_union([
    rounded_rect(bat['x'] - bat['w']/2 - 1.5, bat['y'], 2.4, bat['l'] + 4.0, 0.8),
    rounded_rect(bat['x'] + bat['w']/2 + 1.5, bat['y'], 2.4, bat['l'] + 4.0, 0.8),
    rounded_rect(bat['x'], bat['y'] - bat['l']/2 - 1.5, bat['w'] + 5.5, 2.4, 0.8),
])
battery_rails = battery_rails.difference(rounded_rect(0, bat['y'] + bat['l']/2 + 1.0, 8.0, 4.0, 1.0))
battery_mesh = extrude_at(battery_rails, 4.1, FLOOR, 'battery_tray_rails')

# DFPlayer: side rails with front notch for SD card and solder/wire exit channel.
df = DFPLAYER
df_rails = safe_union([
    rounded_rect(df['x'] - df['w']/2 - 1.4, df['y'], 2.2, df['l'] + 4.0, 0.7),
    rounded_rect(df['x'] + df['w']/2 + 1.4, df['y'], 2.2, df['l'] + 4.0, 0.7),
    rounded_rect(df['x'], df['y'] - df['l']/2 - 1.4, df['w'] + 4.5, 2.2, 0.7),
])
# keep the top side open for sliding the board in
df_mesh = extrude_at(df_rails, 4.8, FLOOR, 'dfplayer_tray_rails')

# Speaker: raised annular shelf so the speaker sits close to the front grille.
# 28 mm speaker has about 30 mm clearance, sits on this ring, cover lightly traps it.
sp = SPEAKER
speaker_ring_poly = annulus(sp['x'], sp['y'], 35.0, 25.5)
speaker_ring_mesh = extrude_at(speaker_ring_poly, 7.2, FLOOR, 'speaker_raised_ring')
# Add two tiny stops so the speaker cannot rotate/walk into wires.
speaker_stops = safe_union([
    rounded_rect(-18.0, sp['y'], 2.2, 14.0, 0.8),
    rounded_rect(18.0, sp['y'], 2.2, 14.0, 0.8),
])
speaker_stops_mesh = extrude_at(speaker_stops, 4.0, FLOOR, 'speaker_side_stops')

# Microswitch shelf and backstop.
sw = SWITCH
switch_features = safe_union([
    rounded_rect(sw['x'], sw['y'], sw['w'] + 4.0, sw['l'] + 3.0, 1.5),
    rounded_rect(sw['x'], sw['y'] + 8.0, sw['w'] + 6.0, 2.6, 0.8),
])
switch_mesh = extrude_at(switch_features, 5.2, BACK_DEPTH - 7.2, 'microswitch_shelf')

# Screw bosses. Bottom holds case screws, top load bosses also take metal insert screws.
boss_geoms_low = []
for x, y in BOTTOM_SCREWS:
    boss_geoms_low.append(circle(x, y, BOSS_D))
for x, y in TOP_SCREWS:
    boss_geoms_low.append(circle(x, y, LOAD_BOSS_D))
# webbing from top load bosses into side walls to spread opener force
boss_geoms_low += [
    rounded_rect(-22.5, INSERT['y'] - 2.5, 12.0, 7.0, 2.0),
    rounded_rect(22.5, INSERT['y'] - 2.5, 12.0, 7.0, 2.0),
]
boss_poly = safe_union(boss_geoms_low)
boss_mesh = extrude_at(boss_poly, BACK_DEPTH - FLOOR, FLOOR, 'screw_and_load_bosses')

# Wire guide ribs, placed off centre so components can still drop in.
wire_guides = safe_union([
    rounded_rect(-7.2, 50.0, 2.0, 16.0, 0.6),
    rounded_rect(7.2, 50.0, 2.0, 16.0, 0.6),
    rounded_rect(-7.2, 80.0, 2.0, 18.0, 0.6),
    rounded_rect(7.2, 80.0, 2.0, 18.0, 0.6),
])
wire_mesh = extrude_at(wire_guides, 2.6, FLOOR, 'wire_guide_ribs')

back_raw = boolean_union_or_concat([
    floor_mesh, wall_mesh, battery_mesh, df_mesh, speaker_ring_mesh,
    speaker_stops_mesh, switch_mesh, boss_mesh, wire_mesh
])

# Drill vertical holes through screw bosses and bottom lanyard hole.
hole_meshes = []
for x, y in BOTTOM_SCREWS:
    hole_meshes.append(cyl_mesh(CASE_SCREW_D, BACK_DEPTH + 1.0, x, y, -0.5, sections=32))
for x, y in TOP_SCREWS:
    hole_meshes.append(cyl_mesh(2.8, BACK_DEPTH + 1.0, x, y, -0.5, sections=32))
hole_meshes.append(cyl_mesh(6.0, BACK_DEPTH + 1.0, 0.0, 8.5, -0.5, sections=48))
try:
    back_shell = trimesh.boolean.difference([back_raw, *hole_meshes], engine='manifold')
    if isinstance(back_shell, list):
        back_shell = trimesh.util.concatenate(back_shell)
except Exception:
    # fallback without holes is worse, but still export something usable
    back_shell = back_raw
back_shell.metadata['name'] = 'V2 back shell with real tray, rails, bosses and locating wall'
back_shell.process(validate=True)

# -----------------------------
# Front cover V2
# -----------------------------
# Holes through cover
speaker_holes = []
# ring of speaker grille holes plus center
for dx, dy, d in [
    (0, 0, 4.3), (-7.5, 0, 3.5), (7.5, 0, 3.5), (0, -7.5, 3.5), (0, 7.5, 3.5),
    (-5.4, -5.4, 3.0), (5.4, -5.4, 3.0), (-5.4, 5.4, 3.0), (5.4, 5.4, 3.0),
    (-10.5, -5.5, 2.6), (10.5, -5.5, 2.6), (-10.5, 5.5, 2.6), (10.5, 5.5, 2.6),
]:
    speaker_holes.append(circle(sp['x'] + dx, sp['y'] + dy, d, 16))

cover_through_cuts = speaker_holes + [
    rounded_rect(0.0, 112.5, 13.0, 4.5, 1.2),  # microswitch lever slot
    circle(0.0, 8.5, 6.0, 32),                  # lanyard hole
]
# all case screws through cover
for x, y in BOTTOM_SCREWS:
    cover_through_cuts.append(circle(x, y, CASE_CLEAR_D, 24))
for x, y in TOP_SCREWS:
    cover_through_cuts.append(circle(x, y, INSERT['screw_hole'], 24))

# Cover plate lower/middle: normal clearance holes.
cover_lower_poly = safe_difference(OUTER, cover_through_cuts)
cover_lower_mesh = extrude_at(cover_lower_poly, 2.1, COVER_LIP, 'front_cover_lower')

# Cover outer face layer: counterbores on the two bottom case screws only.
cover_top_cuts = speaker_holes + [
    rounded_rect(0.0, 112.5, 13.0, 4.5, 1.2),
    circle(0.0, 8.5, 6.0, 32),
]
for x, y in BOTTOM_SCREWS:
    cover_top_cuts.append(circle(x, y, COUNTERBORE_D, 24))
for x, y in TOP_SCREWS:
    cover_top_cuts.append(circle(x, y, INSERT['screw_hole'], 24))
cover_top_poly = safe_difference(OUTER, cover_top_cuts)
cover_top_mesh = extrude_at(cover_top_poly, COVER_THICK - 2.1, COVER_LIP + 2.1, 'front_cover_counterbore_layer')

# Underside locating lip that drops into the back tray.
lip_ring = LIP_OUTER.difference(LIP_INNER).buffer(0)
# Keep holes clear where bosses pass.
lip_hole_cuts = [circle(x, y, 4.0, 16) for x, y in CASE_SCREWS]
lip_poly = safe_difference(lip_ring, lip_hole_cuts)
lip_mesh = extrude_at(lip_poly, COVER_LIP, 0.0, 'front_cover_underside_lip')

# Small inner pads on the underside of the cover to lightly trap the DFPlayer/battery without crushing.
# They sit inside the cover and contact foam/tape, not bare electronics.
clamp_pads = safe_union([
    rounded_rect(0, BATTERY['y'] + 10.0, 11.0, 2.2, 0.6),
    rounded_rect(0, DFPLAYER['y'] + 10.0, 10.0, 2.2, 0.6),
    annulus(sp['x'], sp['y'], 32.0, 29.5),
])
clamp_pad_mesh = extrude_at(clamp_pads, 0.8, COVER_LIP, 'soft_clamp_pad_features')

front_cover = boolean_union_or_concat([cover_lower_mesh, cover_top_mesh, lip_mesh, clamp_pad_mesh])
front_cover.metadata['name'] = 'V2 front cover with locating lip, grille, screw holes and clamp pads'
front_cover.process(validate=True)

# -----------------------------
# Component placeholders for preview assembly
# -----------------------------
# Component z positions in final assembly. Back shell is z 0..15.5, cover translated so lip is z 14.3..15.5.
cover_assembly = front_cover.copy()
cover_assembly.apply_translation((0, 0, BACK_DEPTH - COVER_LIP))

# metal insert placeholder on the outside/front surface
metal_outer = circle(INSERT['x'], INSERT['y'], INSERT['d'], 64)
# approximated bottle-opener bite shape: oval plus rectangular throat
opener_bite = safe_union([
    ellipse(0, INSERT['y'] - 1.5, 13.0, 8.0, 48),
    rounded_rect(0, INSERT['y'] + 7.0, 11.0, 7.0, 1.5)
])
metal_holes = [opener_bite] + [circle(x, y, 3.4, 24) for x, y in TOP_SCREWS]
metal_poly = safe_difference(metal_outer, metal_holes)
metal_mesh = extrude_at(metal_poly, INSERT['h'], BACK_DEPTH + COVER_THICK + 0.15, 'metal_opener_placeholder')

# Components, with simple but recognizable geometry
# Board and SD socket
board = rounded_box_mesh(21.0, 21.0, 1.6, DFPLAYER['x'], DFPLAYER['y'], FLOOR + 0.2, 0.6)
sd_socket = box_mesh(14.5, 10.0, 1.5, DFPLAYER['x'], DFPLAYER['y'] + 3.5, FLOOR + 1.8)
df_placeholder = boolean_union_or_concat([board, sd_socket])

battery_placeholder = rounded_box_mesh(20.5, 31.5, 5.2, BATTERY['x'], BATTERY['y'], FLOOR + 0.2, 1.5)
speaker_placeholder = cyl_mesh(28.0, 5.0, SPEAKER['x'], SPEAKER['y'], FLOOR + 7.2, sections=64)
switch_body = rounded_box_mesh(19.5, 10.0, 6.0, SWITCH['x'], SWITCH['y'], BACK_DEPTH - 6.8, 1.0)
lever = box_mesh(2.0, 22.0, 0.8, SWITCH['x'], SWITCH['y'] - 10.0, BACK_DEPTH - 1.7)
switch_placeholder = boolean_union_or_concat([switch_body, lever])

# Combined preview uncoloured STL
combined_preview = boolean_union_or_concat([back_shell, cover_assembly, metal_mesh, df_placeholder, battery_placeholder, speaker_placeholder, switch_placeholder])

# -----------------------------
# Export files
# -----------------------------
def export_stl(mesh, filename):
    mesh.export(str(OUT / filename))

export_stl(back_shell, f'{PREFIX}_back_shell.stl')
export_stl(front_cover, f'{PREFIX}_front_cover.stl')
export_stl(metal_mesh, f'{PREFIX}_metal_insert_placeholder.stl')
export_stl(combined_preview, f'{PREFIX}_preview_combined.stl')
export_stl(df_placeholder, f'{PREFIX}_dfplayer_placeholder.stl')
export_stl(battery_placeholder, f'{PREFIX}_battery_placeholder.stl')
export_stl(speaker_placeholder, f'{PREFIX}_speaker_placeholder.stl')
export_stl(switch_placeholder, f'{PREFIX}_switch_placeholder.stl')

# GLB scene with colours
scene = trimesh.Scene()

def add_scene(mesh, name, rgba):
    m = mesh.copy()
    m.visual.face_colors = rgba
    scene.add_geometry(m, node_name=name, geom_name=name)

add_scene(back_shell, 'printed_back_shell_red', [210, 0, 0, 255])
add_scene(cover_assembly, 'printed_front_cover_red', [235, 10, 10, 255])
add_scene(metal_mesh, 'metal_opener_insert_placeholder', [170, 170, 170, 255])
add_scene(df_placeholder, 'DFPlayer_Mini_placeholder', [10, 55, 230, 255])
add_scene(battery_placeholder, '502030_LiPo_placeholder', [245, 200, 30, 255])
add_scene(speaker_placeholder, '28mm_speaker_placeholder', [20, 20, 20, 255])
add_scene(switch_placeholder, 'KW12_microswitch_placeholder', [45, 45, 45, 255])
scene.export(str(OUT / f'{PREFIX}_preview_assembly.glb'))

# 2D plan drawing SVG to show why parts go where they go
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="420" height="900" viewBox="-35 -5 70 160">
<style>
.txt{{font:3px sans-serif;fill:#111}}
.outer{{fill:#f7f7f7;stroke:#111;stroke-width:.4}}
.part{{fill:none;stroke:#0070c0;stroke-width:.35}}
.rail{{fill:none;stroke:#d00000;stroke-width:.35;stroke-dasharray:1 1}}
.hole{{fill:#fff;stroke:#111;stroke-width:.25}}
</style>
<path class="outer" d="M {' '.join([f'{x:.2f},{L-y:.2f}' for x,y in list(OUTER.exterior.coords)])} Z"/>
<circle class="part" cx="0" cy="{L-INSERT['y']:.2f}" r="{INSERT['d']/2:.2f}"/>
<text class="txt" x="-23" y="{L-INSERT['y']-24:.2f}">metal insert</text>
<circle class="part" cx="0" cy="{L-SPEAKER['y']:.2f}" r="15"/>
<text class="txt" x="-23" y="{L-SPEAKER['y']-18:.2f}">28mm speaker</text>
<rect class="part" x="{-DFPLAYER['w']/2:.2f}" y="{L-DFPLAYER['y']-DFPLAYER['l']/2:.2f}" width="{DFPLAYER['w']:.2f}" height="{DFPLAYER['l']:.2f}" rx="2"/>
<text class="txt" x="-23" y="{L-DFPLAYER['y']-15:.2f}">DFPlayer</text>
<rect class="part" x="{-BATTERY['w']/2:.2f}" y="{L-BATTERY['y']-BATTERY['l']/2:.2f}" width="{BATTERY['w']:.2f}" height="{BATTERY['l']:.2f}" rx="2"/>
<text class="txt" x="-23" y="{L-BATTERY['y']-22:.2f}">502030 LiPo</text>
<rect class="part" x="{-SWITCH['w']/2:.2f}" y="{L-SWITCH['y']-SWITCH['l']/2:.2f}" width="{SWITCH['w']:.2f}" height="{SWITCH['l']:.2f}" rx="1"/>
<text class="txt" x="-23" y="{L-SWITCH['y']-12:.2f}">microswitch</text>
</svg>'''
(OUT / f'{PREFIX}_layout.svg').write_text(svg, encoding='utf-8')

# OpenSCAD-ish source for future editing. It is a simplified editable version, not a perfect CAD export.
scad = f'''// Talking Beer Opener V2 parametric reference, dimensions in mm
// Printable STLs were generated from make_talking_beer_opener_v2.py
// This file is mainly to make the design easy to inspect and re-model.

L = {L};
back_depth = {BACK_DEPTH};
floor = {FLOOR};
cover_thick = {COVER_THICK};
cover_lip = {COVER_LIP};
wall = {WALL};

dfplayer = [{DFPLAYER['w']}, {DFPLAYER['l']}, {DFPLAYER['h']}, {DFPLAYER['x']}, {DFPLAYER['y']}];
battery  = [{BATTERY['w']}, {BATTERY['l']}, {BATTERY['h']}, {BATTERY['x']}, {BATTERY['y']}];
speaker_d = {SPEAKER['d']};
speaker_y = {SPEAKER['y']};
insert_d = {INSERT['d']};
insert_y = {INSERT['y']};

// Use the generated STL files for actual printing.
// Recommended files:
// {PREFIX}_back_shell.stl
// {PREFIX}_front_cover.stl
// {PREFIX}_preview_assembly.glb
'''
(OUT / f'{PREFIX}_reference.scad').write_text(scad, encoding='utf-8')

readme = f'''# Talking Beer Opener V2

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

- `{PREFIX}_back_shell.stl`
- `{PREFIX}_front_cover.stl`
- `{PREFIX}_preview_assembly.glb`
- `{PREFIX}_preview_combined.stl`
- `{PREFIX}_layout.svg`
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
'''
(OUT / f'{PREFIX}_README.md').write_text(readme, encoding='utf-8')

# ZIP pack
zip_path = OUT / f'{PREFIX}_model_pack.zip'
files = [
    f'{PREFIX}_back_shell.stl',
    f'{PREFIX}_front_cover.stl',
    f'{PREFIX}_metal_insert_placeholder.stl',
    f'{PREFIX}_preview_combined.stl',
    f'{PREFIX}_preview_assembly.glb',
    f'{PREFIX}_dfplayer_placeholder.stl',
    f'{PREFIX}_battery_placeholder.stl',
    f'{PREFIX}_speaker_placeholder.stl',
    f'{PREFIX}_switch_placeholder.stl',
    f'{PREFIX}_layout.svg',
    f'{PREFIX}_reference.scad',
    f'{PREFIX}_README.md',
    'make_talking_beer_opener_v2.py',
]
with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as z:
    for f in files:
        z.write(OUT / f, arcname=f)

print('V2 generated:')
for f in files + [zip_path.name]:
    p = OUT / f
    print(f'{f}: {p.stat().st_size/1024:.1f} KB')
print('Back watertight:', back_shell.is_watertight, 'Cover watertight:', front_cover.is_watertight)
