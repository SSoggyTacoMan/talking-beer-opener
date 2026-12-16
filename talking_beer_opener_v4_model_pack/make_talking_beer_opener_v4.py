from pathlib import Path
import math, zipfile, csv
import numpy as np
import shapely.geometry as sg
import shapely.affinity as sa
from shapely.ops import unary_union, triangulate
import trimesh

OUT = Path('/mnt/data')
PREFIX = 'talking_beer_opener_v4'
SRC_PACK = OUT / 'v3pack'
if not SRC_PACK.exists():
    SRC_PACK.mkdir(exist_ok=True)
    z = OUT / 'talking_beer_opener_v3_model_pack.zip'
    if z.exists():
        import zipfile as _zipfile
        with _zipfile.ZipFile(z) as zz:
            zz.extractall(SRC_PACK)

# -----------------------------
# V4 design targets
# -----------------------------
# This version is intentionally larger and cleaner than V2/V3.
# Parts are in separate zones. No electronic part pockets overlap in XY.
L = 235.0
TRAY_H = 22.0
FLOOR = 2.8
WALL = 3.6
COVER_T = 4.0
COVER_LOWER = 2.15     # support layer under metal insert recess
METAL_T = 1.6
LIP_H = 1.4
LIP_W = 1.65

# Actual reference part envelopes after centering the STEP-derived meshes.
PARTS = {
    'tp4056': dict(x=0.0, y=22.0, w=29.3, l=17.4, h=4.14, z=FLOOR+0.45, pocket_w=36.0, pocket_l=24.0, rail_h=4.8),
    'battery': dict(x=0.0, y=62.0, w=20.5, l=31.5, h=5.4, z=FLOOR+0.45, pocket_w=30.0, pocket_l=40.0, rail_h=5.2),
    'dfplayer': dict(x=0.0, y=105.0, w=20.8, l=23.46, h=11.2, z=FLOOR+0.45, pocket_w=32.0, pocket_l=34.0, rail_h=6.0),
    'speaker': dict(x=0.0, y=148.0, w=28.0, l=28.0, h=5.5, z=13.4, pocket_d=31.2, shelf_outer_d=43.0),
    'switch': dict(x=0.0, y=190.0, w=22.47, l=22.80, h=6.34, z=FLOOR+0.45, pocket_w=34.0, pocket_l=32.0, rail_h=6.3),
}
# Metal opener insert.  This is the trimmed TOP of the uploaded full opener.
OPENER = dict(
    x=0.0, y=212.0,
    outer_w=50.0, outer_l=43.5, head_r=9.5,
    tang_w=22.0, tang_l=31.0, tang_center_y=188.8,
    mouth_y=213.0,
    cut_line_y=173.0,
    screw_holes=[(-10.0, 186.0), (10.0, 186.0)],
)
CASE_SCREWS = [(-22.0, 16.0), (22.0, 16.0), (-24.0, 119.0), (24.0, 119.0), (-27.0, 216.0), (27.0, 216.0)]
METAL_SCREWS = OPENER['screw_holes']

# -----------------------------
# 2D geometry helpers
# -----------------------------
def circle(x, y, d, res=48):
    return sg.Point(x, y).buffer(d/2, resolution=res)

def ellipse(x, y, rx, ry, res=64):
    return sa.scale(sg.Point(x, y).buffer(1.0, resolution=res), rx, ry)

def rounded_rect(x, y, w, h, r=2.0, res=16):
    r=max(0.0, min(r, w/2-0.01, h/2-0.01))
    return sg.box(x-w/2+r, y-h/2, x+w/2-r, y+h/2).union(
        sg.box(x-w/2, y-h/2+r, x+w/2, y+h/2-r)
    ).union(circle(x-w/2+r, y-h/2+r, 2*r, res)).union(
        circle(x+w/2-r, y-h/2+r, 2*r, res)
    ).union(circle(x-w/2+r, y+h/2-r, 2*r, res)).union(
        circle(x+w/2-r, y+h/2-r, 2*r, res)
    ).buffer(0)

def safe_union(items):
    items=[g for g in items if g is not None and not g.is_empty]
    return unary_union(items).buffer(0) if items else sg.GeometryCollection()

def safe_diff(poly, cuts):
    cuts=[g for g in cuts if g is not None and not g.is_empty]
    if not cuts:
        return poly.buffer(0)
    return poly.difference(safe_union(cuts)).buffer(0)

def body_half_width(y):
    # Wider than previous versions. It is a comfy hand shape, but not forced to tiny original size.
    base = 25.5
    top = 8.5 * math.exp(-((y-208.0)/35.0)**2)
    lower = 4.5 * math.exp(-((y-48.0)/38.0)**2)
    waist = -2.2 * math.exp(-((y-105.0)/36.0)**2)
    ends = -3.0 * math.exp(-((y-1.0)/14.0)**2) - 1.5 * math.exp(-((y-L+2.0)/12.0)**2)
    return max(22.0, base + top + lower + waist + ends)

def body_outline(n=260):
    ys=np.linspace(0, L, n)
    right=[(body_half_width(float(y)), float(y)) for y in ys]
    left=[(-body_half_width(float(y)), float(y)) for y in ys[::-1]]
    poly=sg.Polygon(right+left).buffer(1.1, resolution=24).buffer(-1.1, resolution=24).buffer(0)
    return poly

OUTER = body_outline()
INNER = OUTER.buffer(-WALL, resolution=24)
LIP_OUTER = OUTER.buffer(-(WALL+0.55), resolution=24)
LIP_INNER = OUTER.buffer(-(WALL+0.55+LIP_W), resolution=24)

# Trimmed metal opener shape: flat head + tang.  It sits in a cover recess.
metal_head = rounded_rect(OPENER['x'], OPENER['y'], OPENER['outer_w'], OPENER['outer_l'], OPENER['head_r'], 32)
metal_tang = rounded_rect(OPENER['x'], OPENER['tang_center_y'], OPENER['tang_w'], OPENER['tang_l'], 2.5, 16)
metal_outer = safe_union([metal_head, metal_tang]).intersection(OUTER.buffer(-1.4))

# Working gap is cut through plastic cover.  This is the real opener access area.
working_gap = safe_union([
    ellipse(0, OPENER['mouth_y']+0.8, 15.0, 9.8, 64),
    rounded_rect(0, OPENER['mouth_y']-8.5, 20.0, 15.0, 2.8, 20),
    rounded_rect(0, OPENER['mouth_y']-20.0, 14.5, 12.0, 2.2, 16), # switch trigger finger gap
])
# Metal mouth holes are the opener cutout and its screw holes.
metal_cutouts = safe_union([
    ellipse(0, OPENER['mouth_y']+0.7, 13.7, 8.8, 64),
    rounded_rect(0, OPENER['mouth_y']-7.9, 17.8, 12.6, 2.5, 20),
    rounded_rect(0, OPENER['mouth_y']-20.0, 11.0, 8.5, 2.0, 16),
    *[circle(x, y, 3.4, 24) for x, y in METAL_SCREWS]
])
metal_poly = metal_outer.difference(metal_cutouts).buffer(0)

# Common holes/cuts
case_screw_holes = [circle(x, y, 2.85, 24) for x, y in CASE_SCREWS]
metal_screw_holes = [circle(x, y, 2.85, 24) for x, y in METAL_SCREWS]
through_screw_holes = case_screw_holes + metal_screw_holes
cover_screw_holes = [circle(x, y, 3.1, 24) for x, y in CASE_SCREWS + METAL_SCREWS]
counterbores = [circle(x, y, 6.6, 24) for x, y in CASE_SCREWS + METAL_SCREWS]
lanyard = circle(0, 8.5, 7.4, 32)
usb_notch = rounded_rect(0, 1.8, 16.0, 7.0, 1.2, 12)

# -----------------------------
# Mesh helpers
# -----------------------------
def extrude_poly(poly, h, z=0.0, name='poly'):
    if poly.is_empty or h <= 0:
        return None
    meshes=[]
    geoms=list(poly.geoms) if poly.geom_type=='MultiPolygon' else [poly]
    for p in geoms:
        if p.area < 0.05:
            continue
        m=trimesh.creation.extrude_polygon(p, h)
        m.apply_translation((0,0,z))
        meshes.append(m)
    if not meshes:
        return None
    m=trimesh.util.concatenate(meshes)
    m.metadata['name']=name
    m.process(validate=True)
    return m

def box_mesh(w, l, h, x, y, z, name='box'):
    m=trimesh.creation.box(extents=(w, l, h))
    m.apply_translation((x, y, z+h/2))
    m.metadata['name']=name
    return m

def cyl_mesh(d, h, x, y, z, sections=64, name='cyl'):
    m=trimesh.creation.cylinder(radius=d/2, height=h, sections=sections)
    m.apply_translation((x, y, z+h/2))
    m.metadata['name']=name
    return m

def mesh_union(meshes, name='union'):
    meshes=[m for m in meshes if m is not None and len(m.faces)>0]
    if not meshes:
        return trimesh.Trimesh()
    if len(meshes)==1:
        m=meshes[0]
    else:
        try:
            m=trimesh.boolean.union(meshes, engine='manifold')
            if isinstance(m, list):
                m=trimesh.util.concatenate(m)
        except Exception as e:
            print('boolean union failed, using concatenate:', e)
            m=trimesh.util.concatenate(meshes)
    m.metadata['name']=name
    m.process(validate=True)
    return m

def build_layered(features, through_cuts=None, name='layered'):
    # features: list of (poly, z0, z1). Creates non-overlapping vertical slices.
    through_cuts = through_cuts or []
    zs=sorted(set([round(z,4) for _, z0, z1 in features for z in (z0,z1)]))
    meshes=[]
    for a,b in zip(zs[:-1], zs[1:]):
        if b <= a: continue
        active=[poly for poly,z0,z1 in features if z0 < b-1e-5 and z1 > a+1e-5]
        if not active: continue
        poly=safe_union(active)
        poly=safe_diff(poly, through_cuts)
        if poly.is_empty: continue
        meshes.append(extrude_poly(poly, b-a, a, f'{name}_{a}_{b}'))
    m=mesh_union(meshes, name=name)
    return m

def tabs_around_rect(cx, cy, pw, pl, rail=2.6, tab=11.0):
    # Locator tabs outside a clear rectangular pocket.
    return [
        rounded_rect(cx-pw/2-rail/2, cy, rail, max(12.0, pl-6.0), 0.7),
        rounded_rect(cx+pw/2+rail/2, cy, rail, max(12.0, pl-6.0), 0.7),
        rounded_rect(cx, cy-pl/2-rail/2, min(pw-5.0, tab+9.0), rail, 0.7),
        rounded_rect(cx, cy+pl/2+rail/2, min(pw-5.0, tab+9.0), rail, 0.7),
    ]

# -----------------------------
# Back shell V4
# -----------------------------
features=[]
# Floor and walls
features.append((OUTER, 0.0, FLOOR))
features.append((OUTER.difference(INNER).buffer(0), FLOOR, TRAY_H))
# Screw bosses: big integrated cylinders, holes cut through globally.
for x,y in CASE_SCREWS:
    d = 12.0 if y < 30 else 13.0
    features.append((circle(x,y,d,32), FLOOR, TRAY_H))
for x,y in METAL_SCREWS:
    features.append((circle(x,y,12.0,32), FLOOR, TRAY_H))
# Cross load plate behind the trimmed metal insert, but with the trigger gap removed.
load_plate = rounded_rect(0, 188.8, 42.0, 19.0, 3.2).difference(working_gap.buffer(1.2)).buffer(0)
features.append((load_plate, FLOOR, 11.5))

# Component locator tabs.  These are outside the stated pocket, so they don't overlap the parts.
for key in ['tp4056', 'battery', 'dfplayer', 'switch']:
    p=PARTS[key]
    for t in tabs_around_rect(p['x'], p['y'], p['pocket_w'], p['pocket_l'], rail=2.4, tab=14):
        features.append((t, FLOOR, FLOOR+p['rail_h']))
# Speaker raised support ring, separate from speaker body.
sp=PARTS['speaker']
speaker_support = circle(sp['x'], sp['y'], sp['shelf_outer_d'], 64).difference(circle(sp['x'], sp['y'], sp['pocket_d'], 64)).buffer(0)
features.append((speaker_support, FLOOR, sp['z']))
# Speaker anti-rotation tabs outside the 31.2 mm clear diameter.
for a in [0, 90, 180, 270]:
    rad=math.radians(a)
    x=math.cos(rad)*(sp['pocket_d']/2+2.2)
    y=sp['y'] + math.sin(rad)*(sp['pocket_d']/2+2.2)
    if a in [0,180]:
        t=rounded_rect(x,y,2.2,8.0,0.7)
    else:
        t=rounded_rect(x,y,8.0,2.2,0.7)
    features.append((t, sp['z'], sp['z']+3.0))
# Keep-outs are NOT modeled as material. The clear pockets are shown in fit report and layout.
back_shell = build_layered(features, through_cuts=through_screw_holes+[lanyard, usb_notch], name='v4_back_shell')
back_shell.export(str(OUT/f'{PREFIX}_back_shell.stl'))

# -----------------------------
# Front cover V4
# -----------------------------
# Speaker grill holes: through the cover.
speaker_holes=[]
for dx,dy,d in [(0,0,4.2), (-7,0,3.2), (7,0,3.2), (0,-7,3.2), (0,7,3.2),
                (-5,-5,2.8), (5,-5,2.8), (-5,5,2.8), (5,5,2.8),
                (-10,0,2.5), (10,0,2.5), (0,-10,2.5), (0,10,2.5)]:
    speaker_holes.append(circle(sp['x']+dx, sp['y']+dy, d, 16))
through_cover_cuts = cover_screw_holes + [lanyard, usb_notch, working_gap] + speaker_holes
cover_features=[]
# Lower layer supports the metal insert, except where the working gap is cut through.
cover_features.append((OUTER, 0.0, COVER_LOWER))
# Top layer removes the metal outline, forming a flush recess for the metal piece.
cover_features.append((OUTER.difference(metal_outer.buffer(0.55)).buffer(0), COVER_LOWER, COVER_T))
# Locating lip on underside, only around perimeter.
lip = LIP_OUTER.difference(LIP_INNER).buffer(0)
cover_features.append((lip, -LIP_H, 0.0))
# Top counterbore cuts should only remove the top layer. We add them as separate through cuts for top only by building two covers.
# Rebuild cover in explicit intervals to include counterbores only from z=COVER_LOWER to COVER_T.
cover_meshes=[]
cover_meshes.append(build_layered([(OUTER, 0.0, COVER_LOWER)], through_cuts=through_cover_cuts, name='cover_lower'))
cover_top_poly = OUTER.difference(metal_outer.buffer(0.55)).buffer(0)
cover_meshes.append(build_layered([(cover_top_poly, COVER_LOWER, COVER_T)], through_cuts=through_cover_cuts+counterbores, name='cover_top'))
cover_meshes.append(build_layered([(lip, -LIP_H, 0.0)], through_cuts=through_cover_cuts, name='cover_lip'))
front_cover = mesh_union([m for m in cover_meshes if m is not None], name='v4_front_cover')
front_cover.export(str(OUT/f'{PREFIX}_front_cover.stl'))

# -----------------------------
# Metal insert/cut guide
# -----------------------------
metal_mesh = extrude_poly(metal_poly, METAL_T, 0.0, 'trimmed_metal_opener_insert')
metal_mesh.export(str(OUT/f'{PREFIX}_trimmed_metal_opener_placeholder.stl'))
cut_guide_poly = safe_union([
    rounded_rect(0, OPENER['cut_line_y'], 36.0, 2.0, 0.6),
    rounded_rect(-17.0, OPENER['cut_line_y']+6.0, 2.0, 13.0, 0.6),
    rounded_rect(17.0, OPENER['cut_line_y']+6.0, 2.0, 13.0, 0.6),
])
cut_guide = extrude_poly(cut_guide_poly, 1.6, 0, 'metal_cut_line_guide')
cut_guide.export(str(OUT/f'{PREFIX}_metal_cut_line_guide.stl'))

# -----------------------------
# Reference parts from uploaded STEP-derived STLs
# -----------------------------
def load_stepderived(name):
    path = SRC_PACK / name
    if not path.exists():
        raise FileNotFoundError(path)
    m=trimesh.load(str(path), force='mesh')
    return m

def center_to_origin(m):
    mm=m.copy()
    b=mm.bounds
    center_xy=(b[0,:2]+b[1,:2])/2
    mm.apply_translation((-center_xy[0], -center_xy[1], -b[0,2]))
    return mm

def place(mesh, x, y, z):
    mm=mesh.copy(); mm.apply_translation((x,y,z)); return mm

mesh_df = center_to_origin(load_stepderived('talking_beer_opener_v3_dfplayer_actual_step.stl'))
mesh_speaker = center_to_origin(load_stepderived('talking_beer_opener_v3_28mm_speaker_actual_step.stl'))
mesh_switch = center_to_origin(load_stepderived('talking_beer_opener_v3_kw12_switch_actual_step.stl'))
mesh_tp = center_to_origin(load_stepderived('talking_beer_opener_v3_tp4056_actual_step.stl'))
mesh_battery = box_mesh(PARTS['battery']['w'], PARTS['battery']['l'], PARTS['battery']['h'], 0,0,0,'battery_502030_placeholder')

# Confirm actual bboxes after centering.
actual_meshes = {
    'TP4056 STEP-derived': (mesh_tp, 'tp4056'),
    '502030 battery placeholder': (mesh_battery, 'battery'),
    'DFPlayer STEP-derived': (mesh_df, 'dfplayer'),
    '28mm speaker STEP-derived': (mesh_speaker, 'speaker'),
    'KW12 switch STEP-derived': (mesh_switch, 'switch'),
}
placed={}
for label,(mesh,key) in actual_meshes.items():
    p=PARTS[key]
    placed[label] = place(mesh, p['x'], p['y'], p['z'])
# Metal placed into the front cover flush recess.
metal_asm = metal_mesh.copy(); metal_asm.apply_translation((0,0,TRAY_H + COVER_LOWER + 0.08))
placed['trimmed metal opener placeholder'] = metal_asm

# Export reference parts in fitted positions
for label,mesh in placed.items():
    safe=label.lower().replace(' ','_').replace('/','_').replace('-','_')
    mesh.export(str(OUT/f'{PREFIX}_{safe}.stl'))

# Fit report with cavity clearances.
fit_rows=[]
for label,(mesh,key) in actual_meshes.items():
    p=PARTS[key]
    b=mesh.bounds; e=b[1]-b[0]
    if key == 'speaker':
        clearance_x = p['pocket_d'] - max(e[0], e[1])
        clearance_y = clearance_x
        cavity_w = p['pocket_d']
        cavity_l = p['pocket_d']
    else:
        clearance_x = p['pocket_w'] - e[0]
        clearance_y = p['pocket_l'] - e[1]
        cavity_w = p['pocket_w']
        cavity_l = p['pocket_l']
    fit_rows.append({
        'part': label,
        'actual_x_mm': round(float(e[0]),3), 'actual_y_mm': round(float(e[1]),3), 'actual_z_mm': round(float(e[2]),3),
        'cavity_x_mm': round(float(cavity_w),3), 'cavity_y_mm': round(float(cavity_l),3), 'available_z_mm': round(float(TRAY_H-p['z']),3),
        'clearance_x_total_mm': round(float(clearance_x),3), 'clearance_y_total_mm': round(float(clearance_y),3),
        'z_margin_to_cover_mm': round(float(TRAY_H - (p['z'] + e[2])),3),
        'status': 'OK' if clearance_x > 1.5 and clearance_y > 1.5 and (TRAY_H - (p['z'] + e[2])) > 1.5 else 'CHECK'
    })
with open(OUT/f'{PREFIX}_fit_report.csv','w',newline='') as f:
    writer=csv.DictWriter(f, fieldnames=list(fit_rows[0].keys()))
    writer.writeheader(); writer.writerows(fit_rows)

# Component AABB overlap check in assembled positions.
def aabb_intersection_volume(a,b):
    lo=np.maximum(a[0],b[0]); hi=np.minimum(a[1],b[1]); ext=np.maximum(0,hi-lo); return float(np.prod(ext))
labels=list(placed.keys())
checks=[]
for i in range(len(labels)):
    for j in range(i+1,len(labels)):
        vol=aabb_intersection_volume(placed[labels[i]].bounds, placed[labels[j]].bounds)
        checks.append({'pair': labels[i]+' / '+labels[j], 'aabb_overlap_mm3': round(vol,5), 'status': 'OK' if vol < 0.001 else 'CHECK'})
with open(OUT/f'{PREFIX}_overlap_check.csv','w',newline='') as f:
    writer=csv.DictWriter(f, fieldnames=['pair','aabb_overlap_mm3','status'])
    writer.writeheader(); writer.writerows(checks)

# Pocket rectangle overlap check in XY. Metal allowed above cover, separate z.
pocket_rects=[]
for key,p in PARTS.items():
    if key == 'speaker':
        poly=circle(p['x'],p['y'],p['pocket_d'],48)
    else:
        poly=rounded_rect(p['x'],p['y'],p['pocket_w'],p['pocket_l'],1.0)
    pocket_rects.append((key,poly))
pocket_checks=[]
for i in range(len(pocket_rects)):
    for j in range(i+1,len(pocket_rects)):
        name1,poly1=pocket_rects[i]; name2,poly2=pocket_rects[j]
        area=poly1.intersection(poly2).area
        pocket_checks.append({'pair':name1+' / '+name2,'xy_overlap_area_mm2':round(area,4),'status':'OK' if area < 0.001 else 'CHECK'})
with open(OUT/f'{PREFIX}_pocket_overlap_check.csv','w',newline='') as f:
    writer=csv.DictWriter(f, fieldnames=['pair','xy_overlap_area_mm2','status'])
    writer.writeheader(); writer.writerows(pocket_checks)

# -----------------------------
# GLB previews
# -----------------------------
colors = {
    'back': [190, 0, 0, 255],
    'cover': [235, 20, 20, 225],
    'TP4056 STEP-derived': [20, 160, 60, 255],
    '502030 battery placeholder': [255, 210, 40, 255],
    'DFPlayer STEP-derived': [0, 50, 220, 255],
    '28mm speaker STEP-derived': [20, 20, 20, 255],
    'KW12 switch STEP-derived': [45, 45, 45, 255],
    'trimmed metal opener placeholder': [185,185,185,255],
}

def add(scene, mesh, name, color):
    mm=mesh.copy(); mm.visual.face_colors=color; scene.add_geometry(mm, node_name=name, geom_name=name)

cover_asm=front_cover.copy(); cover_asm.apply_translation((0,0,TRAY_H))
assembled=trimesh.Scene()
add(assembled, back_shell, 'back_shell_red', colors['back'])
add(assembled, cover_asm, 'front_cover_red_open_opener_window', colors['cover'])
for label,mesh in placed.items(): add(assembled, mesh, label, colors[label])
assembled.export(str(OUT/f'{PREFIX}_assembled_preview.glb'))

exploded=trimesh.Scene()
add(exploded, back_shell, 'back_shell', colors['back'])
cover_exp=front_cover.copy(); cover_exp.apply_translation((0,0,42.0)); add(exploded, cover_exp, 'front_cover_above', colors['cover'])
metal_exp=metal_mesh.copy(); metal_exp.apply_translation((0,0,51.0)); add(exploded, metal_exp, 'trimmed_metal_insert_above', colors['trimmed metal opener placeholder'])
explode_offsets={
    'TP4056 STEP-derived': (-52,-4, 8),
    '502030 battery placeholder': (52,-2, 9),
    'DFPlayer STEP-derived': (-52,0, 12),
    '28mm speaker STEP-derived': (52,0, 16),
    'KW12 switch STEP-derived': (-52,4, 18),
}
for label,mesh in placed.items():
    if label == 'trimmed metal opener placeholder': continue
    mm=mesh.copy(); mm.apply_translation(explode_offsets[label]); add(exploded, mm, label, colors[label])
exploded.export(str(OUT/f'{PREFIX}_exploded_preview.glb'))

unassembled=trimesh.Scene()
add(unassembled, back_shell, 'open_back_shell_exact_fit_pockets', colors['back'])
for label,mesh in placed.items():
    if label == 'trimmed metal opener placeholder': continue
    mm=mesh.copy(); mm.apply_translation((0,0,28.0)); add(unassembled, mm, label+'_above_clear_pocket', colors[label])
cover_un=front_cover.copy(); cover_un.apply_translation((68,0,10)); add(unassembled, cover_un, 'front_cover_next_to_shell', colors['cover'])
metal_un=metal_mesh.copy(); metal_un.apply_translation((68,0,18)); add(unassembled, metal_un, 'trimmed_metal_goes_into_cover_recess', colors['trimmed metal opener placeholder'])
unassembled.export(str(OUT/f'{PREFIX}_unassembled_fit_preview.glb'))

# Optional clear pocket preview: add transparent pocket/envelope solids.
clearance_scene=trimesh.Scene()
add(clearance_scene, back_shell, 'back_shell', [190,0,0,170])
# transparent envelope boxes/cylinders just above the floor
for key,p in PARTS.items():
    if key == 'speaker':
        env=cyl_mesh(p['pocket_d'], p['h']+0.8, p['x'], p['y'], p['z']-0.4, 64, f'{key}_clearance_cylinder')
    else:
        env=box_mesh(p['pocket_w'], p['pocket_l'], p['h']+0.8, p['x'], p['y'], p['z']-0.4, f'{key}_clearance_box')
    add(clearance_scene, env, f'{key}_clearance_volume', [120,220,255,70])
for label,mesh in placed.items():
    if label!='trimmed metal opener placeholder': add(clearance_scene, mesh, label, colors[label])
clearance_scene.export(str(OUT/f'{PREFIX}_clearance_preview.glb'))

# 2D layout SVG
# Convert body path for top-down drawing.
outer_path=' '.join([f'{x:.2f},{L-y:.2f}' for x,y in list(OUTER.exterior.coords)])
svg_parts=[f'''<svg xmlns="http://www.w3.org/2000/svg" width="520" height="1200" viewBox="-42 -5 84 {L+10}">
<style>.outer{{fill:#f8f8f8;stroke:#111;stroke-width:.45}}.pocket{{fill:none;stroke:#0066cc;stroke-width:.45}}.metal{{fill:#dddddd;stroke:#666;stroke-width:.45}}.gap{{fill:#ffe0e0;stroke:#cc0000;stroke-width:.35}}.txt{{font:3.4px sans-serif;fill:#111}}.screw{{fill:none;stroke:#555;stroke-width:.25}}</style>
<path class="outer" d="M {outer_path} Z"/>''']
# draw pockets
for key,p in PARTS.items():
    ydraw=L-p['y']
    if key=='speaker':
        svg_parts.append(f'<circle class="pocket" cx="0" cy="{ydraw:.2f}" r="{p["pocket_d"]/2:.2f}"/>')
    else:
        svg_parts.append(f'<rect class="pocket" x="{-p["pocket_w"]/2:.2f}" y="{ydraw-p["pocket_l"]/2:.2f}" width="{p["pocket_w"]:.2f}" height="{p["pocket_l"]:.2f}" rx="2"/>')
    svg_parts.append(f'<text class="txt" x="-38" y="{ydraw:.2f}">{key}</text>')
# metal outline approximate bbox and gap
svg_parts.append(f'<rect class="metal" x="{-OPENER["outer_w"]/2:.2f}" y="{L-OPENER["y"]-OPENER["outer_l"]/2:.2f}" width="{OPENER["outer_w"]:.2f}" height="{OPENER["outer_l"]:.2f}" rx="8"/>')
svg_parts.append(f'<rect class="metal" x="{-OPENER["tang_w"]/2:.2f}" y="{L-OPENER["tang_center_y"]-OPENER["tang_l"]/2:.2f}" width="{OPENER["tang_w"]:.2f}" height="{OPENER["tang_l"]:.2f}" rx="2"/>')
svg_parts.append(f'<ellipse class="gap" cx="0" cy="{L-OPENER["mouth_y"]-0.8:.2f}" rx="15" ry="10"/>')
for x,y in CASE_SCREWS+METAL_SCREWS:
    svg_parts.append(f'<circle class="screw" cx="{x:.2f}" cy="{L-y:.2f}" r="2.85"/>')
svg_parts.append('</svg>')
(OUT/f'{PREFIX}_layout.svg').write_text('\n'.join(svg_parts), encoding='utf-8')

# README
readme = f'''# Talking Beer Opener V4

V4 is a rebuild, not a small edit of V3.

## Main changes

- Body length increased to {L:.0f} mm and max width to about {max(body_half_width(y) for y in np.linspace(0,L,200))*2:.0f} mm.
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

- `{PREFIX}_back_shell.stl`
- `{PREFIX}_front_cover.stl`
- `{PREFIX}_trimmed_metal_opener_placeholder.stl`
- `{PREFIX}_metal_cut_line_guide.stl`
- `{PREFIX}_assembled_preview.glb`
- `{PREFIX}_exploded_preview.glb`
- `{PREFIX}_unassembled_fit_preview.glb`
- `{PREFIX}_clearance_preview.glb`
- `{PREFIX}_fit_report.csv`
- `{PREFIX}_overlap_check.csv`
- `{PREFIX}_pocket_overlap_check.csv`

## Assembly order

1. Trim the metal bottle opener to the top insert shape.
2. Test-fit the metal insert in the front cover recess.
3. Fit TP4056, LiPo, DFPlayer, speaker, and switch into the back shell.
4. Wire and test sound before closing.
5. Screw the cover down.

## Battery note

A normal 1 A TP4056 board is too aggressive for a 250 mAh LiPo. Use a lower charge-current module or modify the charge resistor.
'''
(OUT/f'{PREFIX}_README.md').write_text(readme, encoding='utf-8')

# Zip pack
files=[
    f'{PREFIX}_back_shell.stl', f'{PREFIX}_front_cover.stl', f'{PREFIX}_trimmed_metal_opener_placeholder.stl', f'{PREFIX}_metal_cut_line_guide.stl',
    f'{PREFIX}_assembled_preview.glb', f'{PREFIX}_exploded_preview.glb', f'{PREFIX}_unassembled_fit_preview.glb', f'{PREFIX}_clearance_preview.glb',
    f'{PREFIX}_layout.svg', f'{PREFIX}_fit_report.csv', f'{PREFIX}_overlap_check.csv', f'{PREFIX}_pocket_overlap_check.csv',
    f'{PREFIX}_README.md', f'make_talking_beer_opener_v4.py',
]
for label in placed:
    safe=label.lower().replace(' ','_').replace('/','_').replace('-','_')
    fname=f'{PREFIX}_{safe}.stl'
    if fname not in files:
        files.append(fname)
zip_path=OUT/f'{PREFIX}_model_pack.zip'
with zipfile.ZipFile(zip_path,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for f in files:
        p=OUT/f
        if p.exists():
            z.write(p, arcname=f)

print('Generated V4 files:')
for f in files + [zip_path.name]:
    p=OUT/f
    if p.exists(): print(f, f'{p.stat().st_size/1024:.1f} KB')
print('\nFit rows:')
for row in fit_rows: print(row)
print('\nComponent overlap checks:')
for c in checks: print(c)
print('\nPocket overlap checks:')
for c in pocket_checks: print(c)
print('Back watertight:', back_shell.is_watertight, 'Cover watertight:', front_cover.is_watertight)
