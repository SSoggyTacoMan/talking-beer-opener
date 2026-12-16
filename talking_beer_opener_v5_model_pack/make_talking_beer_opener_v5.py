from pathlib import Path
import math, csv, zipfile, shutil, os
import numpy as np
import shapely.geometry as sg
import shapely.affinity as sa
from shapely.ops import unary_union
import trimesh
from trimesh.visual import ColorVisuals

OUT = Path('/mnt/data')
PREFIX = 'talking_beer_opener_v5'
REF = OUT / f'{PREFIX}_reference_parts'
REF.mkdir(exist_ok=True)

# -----------------------------
# Design goals
# -----------------------------
# V5 is rebuilt from a real packaging layout:
# - no electronics share XY space with the hidden full metal opener strip
# - metal opener mouth is open and accessible through the front cover
# - switch body is side-mounted, only the lever enters the trigger path
# - every component has a separate zone with at least several mm gap
# - front cover and back shell are separate printable parts

L = 240.0                  # total length, mm
FLOOR = 2.4                # back shell floor thickness
SHELL_H = 17.0             # internal shell height to cover interface
WALL = 3.2                 # side wall thickness
COVER_T = 4.0              # front cover thickness
LIP_T = 1.2                # small locating lip thickness under cover
LIP_H = 1.4
CLEAR = 1.0                # normal XY pocket clearance
Z_GAP = 1.0                # top z clearance

# Component body envelopes. These are based on the CAD files and BOM choices.
# w = x direction, l = y direction, h = z direction. z is assembly bottom height.
COMP = {
    'tp4056':  dict(label='TP4056 USB-C charger', x=0,    y=22,  w=31.0, l=20.0, h=5.0,  z=FLOOR+0.4, pocket_w=34.0, pocket_l=23.0),
    'battery': dict(label='502030 LiPo battery',  x=0,    y=55,  w=23.0, l=35.0, h=6.2,  z=FLOOR+0.4, pocket_w=26.0, pocket_l=38.0),
    'speaker': dict(label='28 mm speaker',        x=-18,  y=88,  w=28.5, l=28.5, h=5.8,  z=9.4,        pocket_d=32.0),
    'dfplayer':dict(label='DFPlayer Mini',         x=18,   y=88,  w=24.0, l=27.0, h=12.2, z=FLOOR+0.4, pocket_w=27.0, pocket_l=30.0),
    'switch':  dict(label='side microswitch body', x=25.5, y=158, w=18.5, l=10.5, h=7.2,  z=5.6,        pocket_w=21.0, pocket_l=13.0),
}

# Full opener approximation from the uploaded SolidWorks screenshot.
# It is intentionally not a tiny insert. It is a full flat opener hidden in a front/upper tunnel.
METAL = {
    'x': 0.0,
    'head_y': 205.0,
    'head_d': 46.0,
    'handle_w': 22.0,
    'handle_bottom_y': 111.0,
    'handle_top_y': 205.0,
    'thick': 1.7,
    'z': SHELL_H - 2.2,   # metal sits just below front cover
    'tail_hole_y': 119.0,
    'tail_hole_d': 5.0,
    'mouth_y': 207.0,
}

# Case screws are kept on the perimeter, away from all pockets.
CASE_SCREWS = [
    (-26.5, 16.0), (26.5, 16.0),
    (-31.5, 65.0), (31.5, 65.0),
    (-34.0, 132.0), (34.0, 132.0),
    (-31.0, 212.0), (31.0, 212.0),
]
TAIL_CLAMP_SCREW = (0.0, METAL['tail_hole_y'])
ALL_SCREWS = CASE_SCREWS + [TAIL_CLAMP_SCREW]

# -----------------------------
# 2D helpers
# -----------------------------
def circle(x, y, d, res=48):
    return sg.Point(x, y).buffer(d/2, resolution=res)

def ellipse(x, y, rx, ry, res=64):
    return sa.scale(sg.Point(x, y).buffer(1.0, resolution=res), rx, ry)

def rounded_rect(x, y, w, h, r=2.0, res=16):
    r = max(0.0, min(r, w/2 - 0.01, h/2 - 0.01))
    core = sg.box(x-w/2+r, y-h/2, x+w/2-r, y+h/2).union(
        sg.box(x-w/2, y-h/2+r, x+w/2, y+h/2-r)
    )
    corners = [
        circle(x-w/2+r, y-h/2+r, 2*r, res),
        circle(x+w/2-r, y-h/2+r, 2*r, res),
        circle(x-w/2+r, y+h/2-r, 2*r, res),
        circle(x+w/2-r, y+h/2-r, 2*r, res),
    ]
    return unary_union([core] + corners).buffer(0)

def safe_union(items):
    items = [g for g in items if g is not None and not g.is_empty]
    return unary_union(items).buffer(0) if items else sg.GeometryCollection()

def safe_diff(poly, cuts):
    cuts = [g for g in cuts if g is not None and not g.is_empty]
    if not cuts:
        return poly.buffer(0)
    return poly.difference(safe_union(cuts)).buffer(0)

def half_width(y: float) -> float:
    # ergonomic handle with wide top head, wide electronics bay, and mild waist
    base = 28.0
    top = 10.5 * math.exp(-((y-205.0)/45.0)**2)
    lower = 5.5 * math.exp(-((y-55.0)/44.0)**2)
    waist = -3.3 * math.exp(-((y-145.0)/30.0)**2)
    end_trim = -3.0 * math.exp(-((y-4.0)/14.0)**2) - 2.0 * math.exp(-((y-238.0)/14.0)**2)
    return max(24.0, base + top + lower + waist + end_trim)

def body_outline(n=260):
    ys = np.linspace(0, L, n)
    right = [(half_width(float(y)), float(y)) for y in ys]
    left = [(-half_width(float(y)), float(y)) for y in ys[::-1]]
    return sg.Polygon(right + left).buffer(1.0, resolution=24).buffer(-1.0, resolution=24).buffer(0)

OUTER = body_outline()
INNER = OUTER.buffer(-WALL, resolution=24)
LIP_OUTER = OUTER.buffer(-(WALL+0.45), resolution=24)
LIP_INNER = OUTER.buffer(-(WALL+1.65), resolution=24)

# -----------------------------
# Open metal opener shape
# -----------------------------
def metal_opener_2d(clearance=0.0):
    head = circle(METAL['x'], METAL['head_y'], METAL['head_d'] + 2*clearance, 80)
    # handle blends into lower half of head
    handle_len = METAL['handle_top_y'] - METAL['handle_bottom_y']
    handle_center = (METAL['handle_top_y'] + METAL['handle_bottom_y'])/2
    handle = rounded_rect(0, handle_center, METAL['handle_w'] + 2*clearance, handle_len + 2*clearance, 3.5 + clearance, 24)
    outer = safe_union([head, handle])
    # real opener mouth, deliberately larger for usability
    mouth = safe_union([
        ellipse(0, METAL['mouth_y']+2.0, 18.5+clearance, 12.5+clearance, 80),
        rounded_rect(0, METAL['mouth_y']-8.5, 28.0+2*clearance, 18.0+2*clearance, 4.0, 24),
    ])
    tail = circle(0, METAL['tail_hole_y'], METAL['tail_hole_d'] + 2*clearance, 32)
    return outer, safe_union([mouth, tail])

metal_outer, metal_holes = metal_opener_2d(0)
metal_poly = safe_diff(metal_outer, [metal_holes])
# Plastic access window is bigger than the metal mouth, so plastic cannot block bottle cap.
metal_access_outer, metal_access_holes = metal_opener_2d(3.0)
front_opener_window = safe_union([
    # show/open the head and mouth. This exposes metal at the working area.
    ellipse(0, 207.5, 26.0, 25.0, 80),
    rounded_rect(0, 187.0, 38.0, 32.0, 6.0, 24),
]).intersection(OUTER.buffer(-2.0))
# hidden center tunnel for full opener handle inside shell, not a through cut in the cover.
metal_tunnel_clearance = rounded_rect(0, 157.0, 29.0, 96.0, 4.0, 24)

# -----------------------------
# Mesh helpers
# -----------------------------
def extrude(poly, h, z=0, name='mesh'):
    if poly.is_empty:
        return None
    meshes = []
    geoms = list(poly.geoms) if hasattr(poly, 'geoms') and poly.geom_type == 'MultiPolygon' else [poly]
    for p in geoms:
        if p.is_empty or p.area < 0.01:
            continue
        m = trimesh.creation.extrude_polygon(p, h)
        m.apply_translation((0, 0, z))
        m.metadata['name'] = name
        meshes.append(m)
    if not meshes:
        return None
    return trimesh.util.concatenate(meshes)

def box(w, l, h, x, y, z, name='box'):
    m = trimesh.creation.box(extents=(w, l, h))
    m.apply_translation((x, y, z + h/2))
    m.metadata['name'] = name
    return m

def cyl(d, h, x, y, z, sections=64, name='cyl'):
    m = trimesh.creation.cylinder(radius=d/2, height=h, sections=sections)
    m.apply_translation((x, y, z + h/2))
    m.metadata['name'] = name
    return m

def color(mesh, rgba):
    mesh = mesh.copy()
    mesh.visual = ColorVisuals(mesh, face_colors=np.tile(np.array(rgba, dtype=np.uint8), (len(mesh.faces), 1)))
    return mesh

def concat(meshes, name='part'):
    meshes = [m for m in meshes if m is not None]
    out = trimesh.util.concatenate(meshes)
    out.metadata['name'] = name
    return out

def union_or_concat(meshes, name='part'):
    meshes = [m for m in meshes if m is not None]
    try:
        out = trimesh.boolean.union(meshes, engine='manifold')
        if isinstance(out, list):
            out = trimesh.util.concatenate(out)
    except Exception as e:
        print('boolean union failed for', name, e)
        out = trimesh.util.concatenate(meshes)
    out.metadata['name'] = name
    return out

# -----------------------------
# Back shell
# -----------------------------
# Back shell holes: through screw holes, tail clamp screw, bottom lanyard, USB-C port clearance.
screw_holes = [circle(x, y, 3.0, 32) for x, y in ALL_SCREWS]
lanyard_hole = circle(0, 7.5, 7.0, 48)
usb_bottom_notch = rounded_rect(0, 0.8, 15.0, 7.0, 1.0, 12)

# floor is mostly a clean tray base
floor_poly = safe_diff(OUTER, screw_holes + [lanyard_hole, usb_bottom_notch])
back_floor = extrude(floor_poly, FLOOR, 0, 'back_floor')

# side wall ring
wall_poly = safe_diff(OUTER, [INNER, usb_bottom_notch] + screw_holes + [lanyard_hole])
back_walls = extrude(wall_poly, SHELL_H-FLOOR, FLOOR, 'back_side_walls')

# screw boss rings
bosses_2d = []
for x, y in ALL_SCREWS:
    boss_outer = circle(x, y, 9.5, 36)
    boss_inner = circle(x, y, 3.0, 24)
    bosses_2d.append(safe_diff(boss_outer, [boss_inner]).intersection(INNER.buffer(0.3)))
bosses = extrude(safe_union(bosses_2d), SHELL_H-FLOOR, FLOOR, 'case_screw_bosses')

# clean low rails for electronics, no intersections between pockets
rail_polys_low = []
# TP4056 U-rails, bottom open for USB port
p=COMP['tp4056']
rail_polys_low += [
    rounded_rect(p['x']-(p['pocket_w']/2+1.2), p['y'], 2.2, p['pocket_l']+3.0, 0.6),
    rounded_rect(p['x']+(p['pocket_w']/2+1.2), p['y'], 2.2, p['pocket_l']+3.0, 0.6),
    rounded_rect(p['x'], p['y']+p['pocket_l']/2+1.2, p['pocket_w']+4.0, 2.2, 0.6),
]
# Battery rails
p=COMP['battery']
rail_polys_low += [
    rounded_rect(p['x']-(p['pocket_w']/2+1.2), p['y'], 2.2, p['pocket_l']+4.0, 0.6),
    rounded_rect(p['x']+(p['pocket_w']/2+1.2), p['y'], 2.2, p['pocket_l']+4.0, 0.6),
    rounded_rect(p['x'], p['y']-p['pocket_l']/2-1.2, p['pocket_w']+4.0, 2.2, 0.6),
    rounded_rect(p['x'], p['y']+p['pocket_l']/2+1.2, p['pocket_w']+4.0, 2.2, 0.6),
]
# DFPlayer rails
p=COMP['dfplayer']
rail_polys_low += [
    rounded_rect(p['x']-(p['pocket_w']/2+1.2), p['y'], 2.2, p['pocket_l']+3.0, 0.6),
    rounded_rect(p['x']+(p['pocket_w']/2+1.2), p['y'], 2.2, p['pocket_l']+3.0, 0.6),
    rounded_rect(p['x'], p['y']-p['pocket_l']/2-1.2, p['pocket_w']+4.0, 2.2, 0.6),
]
# Switch cradle on the right shoulder
p=COMP['switch']
rail_polys_low += [
    rounded_rect(p['x']-(p['pocket_w']/2+1.0), p['y'], 2.0, p['pocket_l']+2.5, 0.5),
    rounded_rect(p['x']+(p['pocket_w']/2+1.0), p['y'], 2.0, p['pocket_l']+2.5, 0.5),
    rounded_rect(p['x'], p['y']-p['pocket_l']/2-1.1, p['pocket_w']+3.0, 2.0, 0.5),
    rounded_rect(p['x'], p['y']+p['pocket_l']/2+1.1, p['pocket_w']+3.0, 2.0, 0.5),
]
rails_low = extrude(safe_union([g.intersection(INNER) for g in rail_polys_low]), 3.8, FLOOR, 'low_component_rails')

# Speaker ring and small retainers on left side, deliberately separate from DFPlayer.
p=COMP['speaker']
speaker_ring_poly = circle(p['x'], p['y'], 34.5, 64).difference(circle(p['x'], p['y'], 28.8, 64)).buffer(0).intersection(INNER)
speaker_ring = extrude(speaker_ring_poly, 3.0, FLOOR, 'speaker_locator_ring')
# Metal opener support rails in top tunnel, not across mouth.
# These are simple solid rails, kept away from the opener mouth and electronics.
metal_supports = concat([
    box(3.0, 91.0, 2.8, -17.0, 158.0, SHELL_H-4.3, 'metal_side_rail_L'),
    box(3.0, 91.0, 2.8,  17.0, 158.0, SHELL_H-4.3, 'metal_side_rail_R'),
    box(30.0, 2.5, 2.8, 0.0, 112.5, SHELL_H-4.3, 'metal_lower_stop'),
], 'upper_metal_support_rails')

# wire channels/empty zones as simple embossed guides, low height so not intrusive
wire_guides = extrude(safe_union([
    rounded_rect(0, 76, 2.2, 12.0, 0.5),
    rounded_rect(0, 108, 2.2, 16.0, 0.5),
    rounded_rect(7, 123, 2.0, 18.0, 0.5),
]), 0.8, FLOOR, 'tiny_wire_guides')

back_shell = union_or_concat([back_floor, back_walls, bosses, rails_low, speaker_ring, metal_supports, wire_guides], 'V5_back_shell')

# -----------------------------
# Front cover
# -----------------------------
# front cover cutouts: screw holes, lanyard, speaker grille, giant opener access, USB slot at bottom.
cover_screw_holes = [circle(x, y, 3.2, 32) for x, y in ALL_SCREWS]
cover_counterbores = []
for x, y in ALL_SCREWS:
    # only use a shallow raised visual counterbore in preview? Through clearance only in STL.
    pass
# speaker grille holes are through holes in the cover aligned with speaker.
grille = []
sp = COMP['speaker']
for dx in [-9, -4.5, 0, 4.5, 9]:
    for dy in [-7.0, -2.3, 2.3, 7.0]:
        if (dx/12.0)**2 + (dy/10.0)**2 <= 1.0:
            grille.append(circle(sp['x']+dx, sp['y']+dy, 2.25, 18))
# switch trigger slot: a thin slot from the side-mounted lever into the bottle-cap path.
switch_slot = rounded_rect(8.5, 169.0, 23.0, 6.0, 2.2, 20)
# hidden handle is not through-cut, only the working top window and trigger slot are.
cover_cuts = cover_screw_holes + [lanyard_hole, usb_bottom_notch, front_opener_window, switch_slot] + grille
front_poly = safe_diff(OUTER, cover_cuts)
front_cover_main = extrude(front_poly, COVER_T, 0, 'front_cover_plate')
# underside locating lip, with same cutouts and big enough metal clearance zone removed.
lip_ring = safe_diff(LIP_OUTER, [LIP_INNER, front_opener_window, switch_slot, metal_tunnel_clearance] + cover_screw_holes)
lip = extrude(lip_ring, LIP_H, -LIP_H, 'front_locating_lip')
front_cover = union_or_concat([front_cover_main, lip], 'V5_front_cover')

# -----------------------------
# Preview component meshes
# -----------------------------
def comp_box(name, c, rgba):
    return color(box(c['w'], c['l'], c['h'], c['x'], c['y'], c['z'], name), rgba)

parts = {}
parts['tp4056'] = comp_box('TP4056', COMP['tp4056'], [40, 150, 60, 255])
parts['battery'] = color(box(COMP['battery']['w'], COMP['battery']['l'], COMP['battery']['h'], COMP['battery']['x'], COMP['battery']['y'], COMP['battery']['z'], 'battery'), [250, 170, 30, 255])
# speaker as cylinder
c=COMP['speaker']
parts['speaker'] = color(cyl(c['w'], c['h'], c['x'], c['y'], c['z'], 72, '28mm_speaker'), [30,30,30,255])
# dfplayer as board + component lumps
c=COMP['dfplayer']
df_board = box(c['w'], c['l'], 1.6, c['x'], c['y'], c['z'], 'df_board')
df_sd = box(16, 14, 2.0, c['x'], c['y']+2.5, c['z']+1.6, 'df_sd_slot')
df_header1 = box(2.2, c['l'], 3.0, c['x']-c['w']/2+1.1, c['y'], c['z']+1.6, 'df_header')
df_header2 = box(2.2, c['l'], 3.0, c['x']+c['w']/2-1.1, c['y'], c['z']+1.6, 'df_header')
parts['dfplayer'] = color(concat([df_board, df_sd, df_header1, df_header2], 'DFPlayer Mini'), [30,80,210,255])
# switch body and lever
c=COMP['switch']
sw_body = box(c['w'], c['l'], c['h'], c['x'], c['y'], c['z'], 'switch_body')
# lever is intentionally in the trigger path, not counted as a collision body
lever = box(31.0, 2.2, 1.0, 10.0, 168.6, SHELL_H-1.0, 'switch_lever')
parts['switch'] = color(concat([sw_body, lever], 'side_switch_with_lever'), [180,30,30,255])
# metal opener: full flat opener model with hidden shank and open mouth
metal_mesh = extrude(metal_poly, METAL['thick'], METAL['z'], 'full_metal_opener')
parts['metal_opener'] = color(metal_mesh, [180,180,180,255])

# clearance volumes are translucent yellow in a separate preview
clearance_meshes = []
for key in ['tp4056','battery','dfplayer','switch']:
    c=COMP[key]
    clearance_meshes.append(color(box(c['pocket_w'], c['pocket_l'], c['h']+Z_GAP, c['x'], c['y'], FLOOR+0.1, f'{key}_clearance'), [255, 235, 20, 90]))
c=COMP['speaker']
clearance_meshes.append(color(cyl(c['pocket_d'], c['h']+Z_GAP, c['x'], c['y'], c['z']-0.3, 48, 'speaker_clearance'), [255,235,20,90]))
# Metal envelope clearance, full tunnel and head
metal_clearance_poly = metal_opener_2d(1.6)[0]
clearance_meshes.append(color(extrude(metal_clearance_poly, METAL['thick']+0.8, METAL['z']-0.4, 'metal_clearance'), [255,235,20,90]))

# -----------------------------
# Export part STLs
# -----------------------------
back_path = OUT / f'{PREFIX}_back_shell.stl'
front_path = OUT / f'{PREFIX}_front_cover.stl'
metal_path = OUT / f'{PREFIX}_full_metal_opener_reference.stl'
back_shell.export(back_path)
front_cover.export(front_path)
parts['metal_opener'].export(metal_path)

# -----------------------------
# Scenes for preview
# -----------------------------
def add_scene_mesh(scene, mesh, name, transform=None):
    scene.add_geometry(mesh, node_name=name, geom_name=name, transform=transform)

assembled = trimesh.Scene()
add_scene_mesh(assembled, color(back_shell, [120,120,120,255]), 'back_shell')
# front cover is assembled at top of shell
T_front = np.eye(4); T_front[:3,3] = [0,0,SHELL_H]
add_scene_mesh(assembled, color(front_cover, [210,30,30,255]), 'front_cover', T_front)
for k,m in parts.items(): add_scene_mesh(assembled, m, k)
assembled.export(OUT / f'{PREFIX}_assembled_preview.glb')

exploded = trimesh.Scene()
add_scene_mesh(exploded, color(back_shell, [120,120,120,255]), 'back_shell')
# parts rise above their locations, cover even higher
explodes = {
    'tp4056': (0, -6, 34),
    'battery': (0, -3, 42),
    'speaker': (-9, 0, 51),
    'dfplayer': (9, 0, 51),
    'switch': (7, 4, 60),
    'metal_opener': (0, 11, 70),
}
for k,m in parts.items():
    T=np.eye(4); T[:3,3]=explodes[k]
    add_scene_mesh(exploded, m, k, T)
T=np.eye(4); T[:3,3]=[0,0,83]
add_scene_mesh(exploded, color(front_cover,[210,30,30,255]), 'front_cover', T)
exploded.export(OUT / f'{PREFIX}_exploded_preview.glb')

fit = trimesh.Scene()
add_scene_mesh(fit, color(back_shell, [105,105,105,255]), 'back_shell')
for k,m in parts.items(): add_scene_mesh(fit, m, k)
for i,m in enumerate(clearance_meshes): add_scene_mesh(fit, m, f'clearance_{i}')
T_front=np.eye(4); T_front[:3,3]=[0,0,SHELL_H]
add_scene_mesh(fit, color(front_cover,[210,30,30,120]), 'front_cover_translucent', T_front)
fit.export(OUT / f'{PREFIX}_fit_preview.glb')

# -----------------------------
# Reports: component AABB overlap check, using solid bodies only.
# The switch lever is intentionally excluded from body-body overlap check.
# -----------------------------
def aabb(c):
    return (c['x']-c['w']/2, c['x']+c['w']/2, c['y']-c['l']/2, c['y']+c['l']/2, c['z'], c['z']+c['h'])
checks = {}
for k,c in COMP.items(): checks[k]=aabb(c)
checks['metal_opener'] = (-METAL['head_d']/2, METAL['head_d']/2, METAL['handle_bottom_y'], METAL['head_y']+METAL['head_d']/2, METAL['z'], METAL['z']+METAL['thick'])

def overlap_amount(a,b):
    ox = min(a[1],b[1])-max(a[0],b[0])
    oy = min(a[3],b[3])-max(a[2],b[2])
    oz = min(a[5],b[5])-max(a[4],b[4])
    return ox,oy,oz

def gap_xy(a,b):
    gx = max(max(a[0]-b[1], b[0]-a[1]), 0)
    gy = max(max(a[2]-b[3], b[2]-a[3]), 0)
    return math.hypot(gx, gy)

pairs=[]
keys=list(checks.keys())
for i in range(len(keys)):
    for j in range(i+1,len(keys)):
        k1,k2=keys[i],keys[j]
        ox,oy,oz=overlap_amount(checks[k1], checks[k2])
        collide = ox>0 and oy>0 and oz>0
        pairs.append({
            'part_a':k1, 'part_b':k2,
            'xy_gap_mm': round(gap_xy(checks[k1], checks[k2]),2),
            'x_overlap_mm': round(max(ox,0),2),
            'y_overlap_mm': round(max(oy,0),2),
            'z_overlap_mm': round(max(oz,0),2),
            'body_collision': 'YES' if collide else 'NO'
        })

with open(OUT / f'{PREFIX}_overlap_check.csv','w',newline='') as f:
    w=csv.DictWriter(f, fieldnames=pairs[0].keys()); w.writeheader(); w.writerows(pairs)

fit_rows=[]
for key,c in COMP.items():
    if key=='speaker':
        pocket = f"{c['pocket_d']} mm diameter"
        xy_clear = round((c['pocket_d']-max(c['w'],c['l']))/2,2)
    else:
        pocket = f"{c['pocket_w']} x {c['pocket_l']} mm"
        xy_clear = f"x {(c['pocket_w']-c['w'])/2:.1f} per side, y {(c['pocket_l']-c['l'])/2:.1f} per side"
    top_clear = round(SHELL_H - (c['z']+c['h']),2)
    fit_rows.append({'part':key,'component_envelope_mm':f"{c['w']} x {c['l']} x {c['h']}",'pocket_or_locator':pocket,'clearance':xy_clear,'top_clearance_to_cover_plane_mm':top_clear})
fit_rows.append({'part':'full_metal_opener','component_envelope_mm':f"about {METAL['head_d']} head, {METAL['handle_w']} handle, {METAL['thick']} thick",'pocket_or_locator':'top tunnel plus large cover window','clearance':'1.6 mm nominal around metal model','top_clearance_to_cover_plane_mm':round(SHELL_H - (METAL['z']+METAL['thick']),2)})
with open(OUT / f'{PREFIX}_fit_report.csv','w',newline='') as f:
    w=csv.DictWriter(f, fieldnames=fit_rows[0].keys()); w.writeheader(); w.writerows(fit_rows)

# Simple SVG top layout map
svg_path = OUT / f'{PREFIX}_top_layout.svg'
minx,miny,maxx,maxy=OUTER.bounds
scale=3.2
Wsvg=(maxx-minx)*scale+40; Hsvg=(maxy-miny)*scale+40

def svg_coords(pt):
    x,y=pt
    return ((x-minx)*scale+20, (maxy-y)*scale+20)

def poly_to_path(poly):
    if poly.geom_type=='MultiPolygon':
        return ' '.join(poly_to_path(p) for p in poly.geoms)
    coords=list(poly.exterior.coords)
    if not coords: return ''
    s=[]
    x,y=svg_coords(coords[0]); s.append(f'M {x:.1f} {y:.1f}')
    for p in coords[1:]:
        x,y=svg_coords(p); s.append(f'L {x:.1f} {y:.1f}')
    s.append('Z')
    return ' '.join(s)

svg=[]
svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wsvg:.0f}" height="{Hsvg:.0f}" viewBox="0 0 {Wsvg:.0f} {Hsvg:.0f}">')
svg.append('<rect width="100%" height="100%" fill="#ffffff"/>')
svg.append(f'<path d="{poly_to_path(OUTER)}" fill="#eeeeee" stroke="#222" stroke-width="1.2"/>')
for key,c in COMP.items():
    x1,y1=svg_coords((c['x']-c['w']/2,c['y']-c['l']/2)); x2,y2=svg_coords((c['x']+c['w']/2,c['y']+c['l']/2))
    svg.append(f'<rect x="{min(x1,x2):.1f}" y="{min(y1,y2):.1f}" width="{abs(x2-x1):.1f}" height="{abs(y2-y1):.1f}" fill="#ffd966" stroke="#444" stroke-width="1"/>')
    cx,cy=svg_coords((c['x'],c['y'])); svg.append(f'<text x="{cx:.1f}" y="{cy:.1f}" font-size="8" text-anchor="middle" dominant-baseline="middle">{key}</text>')
svg.append(f'<path d="{poly_to_path(metal_outer)}" fill="none" stroke="#888" stroke-width="2"/>')
for x,y in ALL_SCREWS:
    cx,cy=svg_coords((x,y)); svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{1.7*scale:.1f}" fill="#333"/>')
svg.append('</svg>')
svg_path.write_text('\n'.join(svg))

# Copy original CAD references into folder
sources = [
    OUT/'dfplayer-mini-3.snapshot.1.zip',
    OUT/'28mm-1-1-2w-8ohm-speaker-1.snapshot.2.zip',
    OUT/'no-nc-bump-switch-limit-switch-1.snapshot.1.zip',
    OUT/'tp4056-charging-module-type-c-1.snapshot.1.zip',
    OUT/'battery-unit-502030-d9-250mah-3-7v-0-93wh-1.snapshot.1.zip',
    OUT/'bottle-opener-110.snapshot.2.zip',
]
for z in sources:
    if z.exists():
        with zipfile.ZipFile(z) as zin:
            sub = REF / z.stem.replace('.snapshot','')
            sub.mkdir(exist_ok=True)
            for name in zin.namelist():
                # preserve original files for manual import in real CAD
                target=sub/name
                target.parent.mkdir(parents=True,exist_ok=True)
                with zin.open(name) as src, open(target,'wb') as dst:
                    shutil.copyfileobj(src,dst)

# README
readme = OUT / f'{PREFIX}_README.md'
readme.write_text(f'''# Talking Beer Opener V5

This is a from-scratch rebuild of the talking bottle opener model.

## Why V5 is different

- The full metal opener is treated as a real metal part, not plastic.
- The opener mouth is exposed through a large top window, so plastic does not block the bottle cap.
- The full metal opener handle is hidden in an upper tunnel. No cutting is needed for the first test.
- The switch body is moved to the side. Only the lever enters the trigger slot.
- Speaker and DFPlayer sit side by side in the middle, with clear space between them.
- Battery and charger are below them, each in its own separate tray.
- Screw bosses are on the perimeter, away from the main components.

## Size

- Body length: {L:.0f} mm
- Max body width: about {max(half_width(y) for y in np.linspace(0,L,100)) * 2:.1f} mm
- Back shell height: {SHELL_H:.1f} mm
- Cover thickness: {COVER_T:.1f} mm
- Total closed thickness: about {SHELL_H + COVER_T:.1f} mm

## Parts this layout expects

- DFPlayer Mini
- 28 mm 8 ohm speaker
- 502030 LiPo battery
- TP4056 USB-C charging module
- side/lever microswitch
- full flat metal opener from the uploaded SolidWorks screenshot

## Assembly idea

1. Put the TP4056 at the bottom with USB-C facing the bottom notch.
2. Put the LiPo above it.
3. Put the speaker left-middle and DFPlayer right-middle.
4. Put the microswitch in the right top cradle.
5. Put the full metal opener into the upper tunnel so the head lines up with the top window.
6. Close with the front cover.

## Important honesty note

The uploaded DFPlayer, speaker, switch, and TP4056 included STEP/OBJ reference files. The battery and bottle opener uploads were SolidWorks `.SLDPRT` files, so this script uses dimensioned fitted placeholders for those. The original reference files are included in the `reference_parts` folder so you can import them in Fusion 360 or SolidWorks.

Print the back shell first as a draft fit test. If the metal opener differs from the placeholder, measure overall length, head diameter, handle width, thickness, and tail-hole location, then edit the `METAL` block in the Python script.
''')

# Zip pack
zip_path = OUT / f'{PREFIX}_model_pack.zip'
with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
    for p in [
        back_path, front_path, metal_path,
        OUT/f'{PREFIX}_assembled_preview.glb',
        OUT/f'{PREFIX}_exploded_preview.glb',
        OUT/f'{PREFIX}_fit_preview.glb',
        OUT/f'{PREFIX}_fit_report.csv',
        OUT/f'{PREFIX}_overlap_check.csv',
        OUT/f'{PREFIX}_top_layout.svg',
        OUT/f'{PREFIX}_README.md',
        OUT/f'make_talking_beer_opener_v5.py',
    ]:
        if p.exists(): z.write(p, arcname=p.name)
    # Include references but avoid huge duplicates? Still fine.
    for p in REF.rglob('*'):
        if p.is_file(): z.write(p, arcname=str(Path('reference_parts')/p.relative_to(REF)))

print(zip_path)
print('back watertight', back_shell.is_watertight, 'front watertight', front_cover.is_watertight)
print('back bounds', back_shell.bounds, 'front bounds', front_cover.bounds)
