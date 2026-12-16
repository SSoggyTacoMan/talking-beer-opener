from pathlib import Path
import math, zipfile, csv, shutil
import numpy as np
import shapely.geometry as sg
import shapely.affinity as sa
from shapely.ops import unary_union
import trimesh

OUT = Path('/mnt/data')
PREFIX = 'talking_beer_opener_v3'
REF_STL_DIR = OUT / f'{PREFIX}_reference_part_stls'
REF_STL_DIR.mkdir(exist_ok=True)

# -----------------------------
# Dimensions, mm
# -----------------------------
L = 172.0
TRAY_H = 18.5
FLOOR = 2.4
WALL = 3.2
COVER_T = 3.2
COVER_RECESS = 1.95     # blind underside recess depth for metal insert
COVER_LIP = 1.2

# Actual STEP-derived bboxes after orientation:
# DFPlayer 20.8 x 23.46 x 11.2, speaker 28 x 28 x 5.5, switch 22.47 x 22.80 x 6.34, TP4056 29.3 x 17.4 x 4.14
PARTS = {
    'tp4056':  dict(x=0.0, y=19.5, w=29.3, l=17.4, h=4.14, z=FLOOR+0.35, pocket_w=31.2, pocket_l=19.2),
    'battery': dict(x=0.0, y=48.5, w=20.5, l=31.5, h=5.4, z=FLOOR+0.35, pocket_w=22.4, pocket_l=33.5),
    'df':      dict(x=0.0, y=80.8, w=20.8, l=23.46, h=11.2, z=FLOOR+0.35, pocket_w=23.0, pocket_l=25.8),
    'speaker': dict(x=0.0, y=112.0, w=28.0, l=28.0, h=5.5, z=12.3, pocket_d=30.2),
    'switch':  dict(x=0.0, y=145.0, w=22.47, l=22.80, h=6.34, z=10.4, pocket_w=24.7, pocket_l=25.2),
}

# Full opener upload was SLDPRT, not STEP. This is the trimmed usable top insert shape.
OPENER = dict(
    x=0.0, y=151.0,
    outer_d=39.0,
    thickness=1.6,
    tang_w=20.0,
    tang_l=38.0,
    tang_center_y=128.0,
    cut_line_y=111.5,
    clamp_screws=[(-8.5, 128.5), (8.5, 128.5)],
)
CASE_SCREWS = [(-16.5, 18.0), (16.5, 18.0), (-18.0, 155.0), (18.0, 155.0)]
CLAMP_SCREWS = OPENER['clamp_screws']

# -----------------------------
# 2D helpers
# -----------------------------
def circle(x,y,d,res=48):
    return sg.Point(x,y).buffer(d/2, resolution=res)

def ellipse(x,y,rx,ry,res=64):
    return sa.scale(sg.Point(x,y).buffer(1.0, resolution=res), rx, ry)

def rounded_rect(x,y,w,h,r=2.0,res=16):
    r=max(0.0, min(r,w/2-0.01,h/2-0.01))
    return sg.box(x-w/2+r,y-h/2,x+w/2-r,y+h/2).union(
        sg.box(x-w/2,y-h/2+r,x+w/2,y+h/2-r)
    ).union(circle(x-w/2+r,y-h/2+r,2*r,res)).union(
        circle(x+w/2-r,y-h/2+r,2*r,res)
    ).union(circle(x-w/2+r,y+h/2-r,2*r,res)).union(
        circle(x+w/2-r,y+h/2-r,2*r,res)
    ).buffer(0)

def safe_union(items):
    items=[g for g in items if g is not None and not g.is_empty]
    return unary_union(items).buffer(0) if items else sg.GeometryCollection()

def safe_diff(poly,cuts):
    cuts=[g for g in cuts if g is not None and not g.is_empty]
    if not cuts:
        return poly.buffer(0)
    return poly.difference(safe_union(cuts)).buffer(0)

def body_half_width(y):
    base=20.5
    top=9.2*math.exp(-((y-146.0)/31.0)**2)
    lower=4.3*math.exp(-((y-26.0)/22.0)**2)
    waist=-3.9*math.exp(-((y-82.0)/34.0)**2)
    end=-1.4*math.exp(-((y-170.0)/11.0)**2)-1.8*math.exp(-((y-2.0)/10.0)**2)
    return max(15.8, base+top+lower+waist+end)

def body_outline(n=200):
    ys=np.linspace(0,L,n)
    right=[(body_half_width(float(y)),float(y)) for y in ys]
    left=[(-body_half_width(float(y)),float(y)) for y in ys[::-1]]
    return sg.Polygon(right+left).buffer(1.0,resolution=24).buffer(-1.0,resolution=24).buffer(0)

OUTER=body_outline()
INNER=OUTER.buffer(-WALL,resolution=24)
LIP_OUTER=OUTER.buffer(-(WALL+0.35),resolution=24)
LIP_INNER=OUTER.buffer(-(WALL+1.95),resolution=24)

# Top metal insert and actual through-access gap.
metal_outer = safe_union([
    circle(OPENER['x'], OPENER['y'], OPENER['outer_d'],72),
    rounded_rect(OPENER['x'], OPENER['tang_center_y'], OPENER['tang_w'], OPENER['tang_l'],2.8,20)
]).intersection(OUTER.buffer(-2.0))
working_gap = safe_union([
    ellipse(0,152.5,14.2,10.5,64),       # bottle cap mouth access
    rounded_rect(0,140.0,17.5,10.4,2.3), # cap path
    rounded_rect(0,132.6,14.0,6.8,2.0),  # switch lever trigger gap
])
metal_mouth_and_holes = safe_union([
    ellipse(0,153.2,13.0,9.2,64),
    rounded_rect(0,144.0,16.0,8.2,2.0),
    *[circle(x,y,3.3,24) for x,y in CLAMP_SCREWS]
])
metal_poly = metal_outer.difference(metal_mouth_and_holes).buffer(0)

# Common holes/cuts.
screw_holes = [circle(x,y,2.8,24) for x,y in CASE_SCREWS+CLAMP_SCREWS]
cover_screw_holes = [circle(x,y,3.25,24) for x,y in CASE_SCREWS+CLAMP_SCREWS]
counterbores = [circle(x,y,6.4,24) for x,y in CASE_SCREWS+CLAMP_SCREWS]
lanyard = circle(0,7.5,6.5,32)
usb_bottom_notch = rounded_rect(0,1.9,12.0,6.5,1.0)

# -----------------------------
# Mesh helpers
# -----------------------------
def extrude_poly(poly,h,z=0,name='poly'):
    if poly.is_empty:
        return None
    meshes=[]
    geoms=list(poly.geoms) if poly.geom_type=='MultiPolygon' else [poly]
    for p in geoms:
        if p.area<0.01: continue
        m=trimesh.creation.extrude_polygon(p,h)
        m.apply_translation((0,0,z))
        meshes.append(m)
    if not meshes:
        return None
    m=trimesh.util.concatenate(meshes)
    m.metadata['name']=name
    return m

def box_mesh(w,l,h,x,y,z,name='box'):
    m=trimesh.creation.box(extents=(w,l,h))
    m.apply_translation((x,y,z+h/2))
    m.metadata['name']=name
    return m

def cyl_mesh(d,h,x,y,z,sections=64,name='cyl'):
    m=trimesh.creation.cylinder(radius=d/2,height=h,sections=sections)
    m.apply_translation((x,y,z+h/2))
    m.metadata['name']=name
    return m

def concat(meshes,name='part'):
    meshes=[m for m in meshes if m is not None]
    m=trimesh.util.concatenate(meshes)
    m.metadata['name']=name
    return m

def try_union(meshes,name='union'):
    meshes=[m for m in meshes if m is not None]
    try:
        u=trimesh.boolean.union(meshes, engine='manifold')
        if isinstance(u,list): u=trimesh.util.concatenate(u)
        u.metadata['name']=name
        return u
    except Exception:
        return concat(meshes,name)

# -----------------------------
# Back shell V3 as layers/features
# -----------------------------
back_meshes=[]
# bottom floor with holes and bottom USB port notch
floor_poly = safe_diff(OUTER, screw_holes+[lanyard, usb_bottom_notch])
back_meshes.append(extrude_poly(floor_poly,FLOOR,0,'floor'))
# side wall ring, also notched at USB port and screw holes
wall_ring = safe_diff(OUTER, [INNER, usb_bottom_notch]+screw_holes+[lanyard])
back_meshes.append(extrude_poly(wall_ring, TRAY_H-FLOOR, FLOOR, 'perimeter_wall'))

# Component rails and stops.
tp=PARTS['tp4056']; bat=PARTS['battery']; df=PARTS['df']; sp=PARTS['speaker']; sw=PARTS['switch']
# TP4056 rails: side rails and backstop, bottom side open for USB-C.
back_meshes += [
    extrude_poly(rounded_rect(-tp['pocket_w']/2-1.2,tp['y'],2.2,tp['pocket_l']+2.0,0.6),3.4,FLOOR,'tp_rail_L'),
    extrude_poly(rounded_rect( tp['pocket_w']/2+1.2,tp['y'],2.2,tp['pocket_l']+2.0,0.6),3.4,FLOOR,'tp_rail_R'),
    extrude_poly(rounded_rect(0,tp['y']+tp['pocket_l']/2+1.2,tp['pocket_w']+3.2,2.2,0.6),3.4,FLOOR,'tp_back_stop'),
]
# Battery rails.
back_meshes += [
    extrude_poly(rounded_rect(-bat['pocket_w']/2-1.35,bat['y'],2.4,bat['pocket_l']+4.0,0.7),4.2,FLOOR,'battery_rail_L'),
    extrude_poly(rounded_rect( bat['pocket_w']/2+1.35,bat['y'],2.4,bat['pocket_l']+4.0,0.7),4.2,FLOOR,'battery_rail_R'),
    extrude_poly(rounded_rect(0,bat['y']-bat['pocket_l']/2-1.2,bat['pocket_w']+5.0,2.3,0.7),4.2,FLOOR,'battery_stop'),
]
# DFPlayer rails.
back_meshes += [
    extrude_poly(rounded_rect(-df['pocket_w']/2-1.35,df['y'],2.4,df['pocket_l']+3.4,0.7),5.0,FLOOR,'df_rail_L'),
    extrude_poly(rounded_rect( df['pocket_w']/2+1.35,df['y'],2.4,df['pocket_l']+3.4,0.7),5.0,FLOOR,'df_rail_R'),
    extrude_poly(rounded_rect(0,df['y']-df['pocket_l']/2-1.2,df['pocket_w']+5.0,2.4,0.7),5.0,FLOOR,'df_stop'),
]
# Speaker high support ring and anti-rattle stops.
speaker_ring_poly = circle(sp['x'],sp['y'],34.5).difference(circle(sp['x'],sp['y'],23.0)).buffer(0)
back_meshes.append(extrude_poly(speaker_ring_poly, sp['z']-FLOOR, FLOOR, 'speaker_ring'))
back_meshes.append(extrude_poly(rounded_rect(-18.2,sp['y'],2.2,12.0,0.7),3.2,sp['z']-2.8,'speaker_stop_L'))
back_meshes.append(extrude_poly(rounded_rect( 18.2,sp['y'],2.2,12.0,0.7),3.2,sp['z']-2.8,'speaker_stop_R'))
# Microswitch shelf, with central cut left open for lever travel.
switch_shelf = rounded_rect(sw['x'],sw['y'],sw['pocket_w']+3.5,sw['pocket_l']+2.0,1.2).difference(rounded_rect(0,133.5,16.0,18.0,1.5)).buffer(0)
back_meshes.append(extrude_poly(switch_shelf,2.8,sw['z']-0.25,'switch_shelf'))
back_meshes.append(extrude_poly(rounded_rect(sw['x'],sw['y']+sw['pocket_l']/2+1.2,sw['pocket_w']+5.5,2.6,0.8),5.0,sw['z']-0.25,'switch_backstop'))
# Load bosses and webbing.  Holes are modeled as annular 2D shapes.
for x,y in CASE_SCREWS[:2]:
    back_meshes.append(extrude_poly(circle(x,y,8.5).difference(circle(x,y,2.7)).buffer(0), TRAY_H-FLOOR, FLOOR, 'case_boss'))
for x,y in CASE_SCREWS[2:]:
    back_meshes.append(extrude_poly(circle(x,y,10.0).difference(circle(x,y,2.7)).buffer(0), TRAY_H-FLOOR, FLOOR, 'top_case_boss'))
for x,y in CLAMP_SCREWS:
    back_meshes.append(extrude_poly(circle(x,y,9.0).difference(circle(x,y,2.7)).buffer(0), TRAY_H-FLOOR, FLOOR, 'metal_clamp_boss'))
webs = safe_union([rounded_rect(0,128.5,30.0,8.0,2.0), rounded_rect(0,137.0,36.0,5.0,2.0)])
webs = safe_diff(webs, screw_holes)
back_meshes.append(extrude_poly(webs, TRAY_H-FLOOR, FLOOR, 'opener_load_webs'))
# Wire guide ribs.
for x,y,l in [(-9,64,20),(9,64,20),(-9,96,18),(9,96,18)]:
    back_meshes.append(extrude_poly(rounded_rect(x,y,1.8,l,0.5),2.4,FLOOR,'wire_rib'))
back_shell = try_union(back_meshes,'v3_back_shell')
back_shell.process(validate=True)

# -----------------------------
# Front cover V3 as layers: underside recess + top skin + lip
# -----------------------------
# Through holes through all cover layers.
# This is the important opener correction: working_gap cuts all the way through.
speaker_holes = []
for dx,dy,d in [(0,0,4.2),(-7,0,3.2),(7,0,3.2),(0,-7,3.2),(0,7,3.2),(-5,-5,2.8),(5,-5,2.8),(-5,5,2.8),(5,5,2.8),(-10,-5,2.4),(10,-5,2.4),(-10,5,2.4),(10,5,2.4)]:
    speaker_holes.append(circle(sp['x']+dx,sp['y']+dy,d,16))
through_cuts = [working_gap, lanyard] + speaker_holes + cover_screw_holes
# Lower underside layer has blind metal recess cut out.
cover_lower_poly = safe_diff(OUTER, through_cuts + [metal_outer.buffer(0.45, resolution=12)])
cover_top_poly = safe_diff(OUTER, through_cuts + counterbores) # counterbores only in top skin layer
# Better screw holes: top skin removes counterbore, but bottom of top layer still has through hole via through_cuts already.
cover_meshes = [
    extrude_poly(cover_lower_poly, COVER_RECESS, 0, 'cover_lower_with_blind_metal_recess'),
    extrude_poly(cover_top_poly, COVER_T-COVER_RECESS, COVER_RECESS, 'cover_top_skin'),
]
# locating lip underneath, with boss clearances and holes.
lip_ring = LIP_OUTER.difference(LIP_INNER).buffer(0)
lip_poly = safe_diff(lip_ring, cover_screw_holes+[lanyard, working_gap])
cover_meshes.append(extrude_poly(lip_poly, COVER_LIP, -COVER_LIP, 'cover_lip'))
# tiny low clamp pads, but not over components.
cover_meshes.append(extrude_poly(rounded_rect(0,bat['y']+11.0,12.0,2.0,0.5),0.55,-0.55,'battery_foam_pad'))
cover_meshes.append(extrude_poly(rounded_rect(0,df['y']+9.5,12.0,2.0,0.5),0.55,-0.55,'df_foam_pad'))
front_cover = try_union(cover_meshes,'v3_front_cover')
front_cover.process(validate=True)

# Metal placeholder and cut guide.
metal_mesh = extrude_poly(metal_poly, OPENER['thickness'], 0, 'trimmed_metal_insert')
cut_guide_poly = safe_union([
    rounded_rect(0, OPENER['cut_line_y'], 31.0, 2.0, 0.5),
    rounded_rect(-15.0, OPENER['cut_line_y']+4.0, 2.0, 9.0, 0.5),
    rounded_rect(15.0, OPENER['cut_line_y']+4.0, 2.0, 9.0, 0.5),
])
cut_guide_mesh = extrude_poly(cut_guide_poly,1.6,0,'metal_cut_line_guide')

# Export print parts.
back_shell.export(str(OUT / f'{PREFIX}_back_shell.stl'))
front_cover.export(str(OUT / f'{PREFIX}_front_cover.stl'))
metal_mesh.export(str(OUT / f'{PREFIX}_trimmed_metal_opener_placeholder.stl'))
cut_guide_mesh.export(str(OUT / f'{PREFIX}_metal_cut_line_guide.stl'))

# -----------------------------
# Reference part STLs from uploaded STEP files
# -----------------------------
# Pre-exported from uploaded STEP files if present.  If not, we leave the script's README note.
pre = OUT / 'v3_parts_tmp'
copy_map = {'df.stl':'dfplayer_actual.stl','speaker.stl':'speaker_actual.stl','switch.stl':'switch_actual.stl','tp4056.stl':'tp4056_actual.stl'}
for src,dst in copy_map.items():
    if (pre/src).exists(): shutil.copy(pre/src, REF_STL_DIR/dst)

def load_mesh(filename):
    return trimesh.load(str(REF_STL_DIR/filename), force='mesh')

def orient_mesh(mesh, kind):
    v=mesh.vertices.copy()
    if kind=='df':
        nv=np.column_stack([v[:,0], v[:,2], v[:,1]])
    elif kind=='speaker':
        nv=np.column_stack([v[:,1], v[:,2], v[:,0]])
    else:
        nv=v
    m=mesh.copy(); m.vertices=nv
    b=m.bounds; center_xy=(b[0,:2]+b[1,:2])/2
    m.apply_translation((-center_xy[0], -center_xy[1], -b[0,2]))
    return m

def place(m,x,y,z):
    mm=m.copy(); mm.apply_translation((x,y,z)); return mm

mesh_df = orient_mesh(load_mesh('dfplayer_actual.stl'),'df')
mesh_speaker = orient_mesh(load_mesh('speaker_actual.stl'),'speaker')
mesh_switch = orient_mesh(load_mesh('switch_actual.stl'),'switch')
mesh_tp = orient_mesh(load_mesh('tp4056_actual.stl'),'tp')
mesh_battery = box_mesh(PARTS['battery']['w'], PARTS['battery']['l'], PARTS['battery']['h'], 0,0,0, '502030_battery_placeholder')

placed = {
    'TP4056 actual STEP': place(mesh_tp,tp['x'],tp['y'],tp['z']),
    '502030 battery placeholder': place(mesh_battery,bat['x'],bat['y'],bat['z']),
    'DFPlayer actual STEP': place(mesh_df,df['x'],df['y'],df['z']),
    '28mm speaker actual STEP': place(mesh_speaker,sp['x'],sp['y'],sp['z']),
    'KW12 switch actual STEP': place(mesh_switch,sw['x'],sw['y'],sw['z']),
}
metal_asm = metal_mesh.copy(); metal_asm.apply_translation((0,0,TRAY_H+0.18))
placed['trimmed metal opener placeholder'] = metal_asm

for label,mesh in placed.items():
    safe = label.lower().replace(' ','_').replace('/','_')
    mesh.export(str(OUT / f'{PREFIX}_{safe}.stl'))

# Component AABB overlap check.
def aabb_intersection_volume(a,b):
    lo=np.maximum(a[0],b[0]); hi=np.minimum(a[1],b[1]); ext=np.maximum(0,hi-lo); return float(np.prod(ext))

report=[]
labels=list(placed.keys())
for label,mesh in placed.items():
    b=mesh.bounds; e=b[1]-b[0]
    report.append({'type':'component_bbox','name':label,'xmin':b[0,0],'xmax':b[1,0],'ymin':b[0,1],'ymax':b[1,1],'zmin':b[0,2],'zmax':b[1,2],'xlen':e[0],'ylen':e[1],'zlen':e[2]})
checks=[]
for i in range(len(labels)):
    for j in range(i+1,len(labels)):
        vol=aabb_intersection_volume(placed[labels[i]].bounds, placed[labels[j]].bounds)
        checks.append({'pair':labels[i]+' / '+labels[j], 'aabb_overlap_mm3':round(vol,5), 'status':'OK' if vol<0.001 else 'CHECK'})
with open(OUT/f'{PREFIX}_fit_report.csv','w',newline='') as f:
    writer=csv.DictWriter(f, fieldnames=list(report[0].keys())); writer.writeheader(); writer.writerows(report)
with open(OUT/f'{PREFIX}_overlap_check.csv','w',newline='') as f:
    writer=csv.DictWriter(f, fieldnames=['pair','aabb_overlap_mm3','status']); writer.writeheader(); writer.writerows(checks)

# Previews
mesh_cover_asm = front_cover.copy(); mesh_cover_asm.apply_translation((0,0,TRAY_H))
colors={
    'TP4056 actual STEP':[30,130,60,255],
    '502030 battery placeholder':[255,205,40,255],
    'DFPlayer actual STEP':[0,45,210,255],
    '28mm speaker actual STEP':[20,20,20,255],
    'KW12 switch actual STEP':[40,40,40,255],
    'trimmed metal opener placeholder':[175,175,175,255],
}
def add(scene,mesh,name,color):
    m=mesh.copy(); m.visual.face_colors=color; scene.add_geometry(m, node_name=name, geom_name=name)

assembled=trimesh.Scene(); add(assembled,back_shell,'back_shell_red',[185,0,0,255]); add(assembled,mesh_cover_asm,'front_cover_red_with_real_opener_window',[230,20,20,225])
for label,mesh in placed.items(): add(assembled,mesh,label,colors[label])
assembled.export(str(OUT/f'{PREFIX}_assembled_preview.glb'))

exploded=trimesh.Scene(); add(exploded,back_shell,'back_shell_red',[185,0,0,255])
cover_exp=front_cover.copy(); cover_exp.apply_translation((0,0,36.0)); add(exploded,cover_exp,'front_cover_above',[230,20,20,225])
metal_exp=metal_mesh.copy(); metal_exp.apply_translation((0,0,44.0)); add(exploded,metal_exp,'trimmed_metal_insert_above',[175,175,175,255])
offsets={'TP4056 actual STEP':(-44,-4,6),'502030 battery placeholder':(44,-2,7),'DFPlayer actual STEP':(-44,0,10),'28mm speaker actual STEP':(44,0,13),'KW12 switch actual STEP':(-44,4,15)}
for label,mesh in placed.items():
    if label=='trimmed metal opener placeholder': continue
    mm=mesh.copy(); mm.apply_translation(offsets[label]); add(exploded,mm,label,colors[label])
exploded.export(str(OUT/f'{PREFIX}_exploded_preview.glb'))

unassembled=trimesh.Scene(); add(unassembled,back_shell,'open_back_shell_fit_tray',[185,0,0,255])
for label,mesh in placed.items():
    if label=='trimmed metal opener placeholder': continue
    mm=mesh.copy(); mm.apply_translation((0,0,3.2)); add(unassembled,mm,label+'_hovering_above_pocket',colors[label])
metal_hover=metal_mesh.copy(); metal_hover.apply_translation((0,0,TRAY_H+9.0)); add(unassembled,metal_hover,'trimmed_metal_opener_for_cover_recess',colors['trimmed metal opener placeholder'])
unassembled.export(str(OUT/f'{PREFIX}_unassembled_fit_preview.glb'))

# 2D layout svg
svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="420" height="950" viewBox="-36 -5 72 182">
<style>.outer{{fill:#fafafa;stroke:#111;stroke-width:.45}}.p{{fill:none;stroke:#0066cc;stroke-width:.35}}.win{{fill:#ffdddd;stroke:#cc0000;stroke-width:.35}}.txt{{font:3px sans-serif;fill:#111}}</style>
<path class="outer" d="M {' '.join([f'{x:.2f},{L-y:.2f}' for x,y in list(OUTER.exterior.coords)])} Z"/>
<circle class="p" cx="0" cy="{L-OPENER['y']:.2f}" r="{OPENER['outer_d']/2:.2f}"/><text class="txt" x="-31" y="{L-OPENER['y']-23:.2f}">open metal mouth, no plastic over it</text>
<rect class="win" x="-8.75" y="{L-140.0-5.2:.2f}" width="17.5" height="10.4" rx="2"/><text class="txt" x="-31" y="{L-140.0+10:.2f}">trigger gap</text>
<circle class="p" cx="0" cy="{L-sp['y']:.2f}" r="14"/><text class="txt" x="-31" y="{L-sp['y']-17:.2f}">28 mm speaker</text>
<rect class="p" x="{-df['w']/2:.2f}" y="{L-df['y']-df['l']/2:.2f}" width="{df['w']:.2f}" height="{df['l']:.2f}" rx="1"/><text class="txt" x="-31" y="{L-df['y']-14:.2f}">DFPlayer</text>
<rect class="p" x="{-bat['w']/2:.2f}" y="{L-bat['y']-bat['l']/2:.2f}" width="{bat['w']:.2f}" height="{bat['l']:.2f}" rx="1"/><text class="txt" x="-31" y="{L-bat['y']-20:.2f}">502030 LiPo</text>
<rect class="p" x="{-tp['w']/2:.2f}" y="{L-tp['y']-tp['l']/2:.2f}" width="{tp['w']:.2f}" height="{tp['l']:.2f}" rx="1"/><text class="txt" x="-31" y="{L-tp['y']-14:.2f}">TP4056 USB-C</text>
</svg>'''
(OUT/f'{PREFIX}_layout.svg').write_text(svg,encoding='utf-8')

readme=f'''# Talking Beer Opener V3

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
'''
(OUT/f'{PREFIX}_README.md').write_text(readme,encoding='utf-8')

files=[
    f'{PREFIX}_back_shell.stl', f'{PREFIX}_front_cover.stl', f'{PREFIX}_trimmed_metal_opener_placeholder.stl', f'{PREFIX}_metal_cut_line_guide.stl',
    f'{PREFIX}_assembled_preview.glb', f'{PREFIX}_exploded_preview.glb', f'{PREFIX}_unassembled_fit_preview.glb',
    f'{PREFIX}_layout.svg', f'{PREFIX}_fit_report.csv', f'{PREFIX}_overlap_check.csv', f'{PREFIX}_README.md', 'make_talking_beer_opener_v3.py'
]
for p in sorted(OUT.glob(f'{PREFIX}_*_actual_step.stl')): files.append(p.name)
for p in sorted(REF_STL_DIR.glob('*.stl')): files.append(str(p.relative_to(OUT)))
zip_path=OUT/f'{PREFIX}_model_pack.zip'
with zipfile.ZipFile(zip_path,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for f in files:
        p=OUT/f
        if p.exists(): z.write(p,arcname=f)

print('Generated V3:')
for f in files+[zip_path.name]:
    p=OUT/f
    if p.exists(): print(f, f'{p.stat().st_size/1024:.1f} KB')
print('Overlap checks:')
for c in checks: print(c['status'], c['pair'], c['aabb_overlap_mm3'])
print('back watertight', back_shell.is_watertight, 'cover watertight', front_cover.is_watertight)
