"""MioLab PCB geometry viewer. Coordinates are mil until scene assembly."""
import argparse
import json
import math
import runpy
from collections import defaultdict
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely import affinity, get_parts, union_all
from shapely.geometry import LineString, Point, box
from shapely.ops import polygonize

MIL = 0.0254
source = runpy.run_path(str(Path(__file__).with_name('miolab')))['source']


def documents(text):
    boards, footprints = [], {}
    current = None
    for line in text.splitlines():
        if not line.strip():
            continue
        head, _, body = line.partition('||')
        h = json.loads(head)
        kind = h['type']
        body = body.removesuffix('|')
        if kind == 'DOCHEAD':
            doc = json.loads(body)
            current = defaultdict(dict)
            if doc['docType'] == 'PCB':
                boards.append(current)
            elif doc['docType'] == 'FOOTPRINT':
                footprints[doc['uuid']] = current
        elif current is not None and kind in ('PAD','POLY','LINE','ARC','VIA','COMPONENT','ATTR'):
            if body:
                current[kind][h['id']] = json.loads(body)
            else:
                current[kind].pop(h['id'], None)
    if len(boards) != 1:
        raise ValueError('Select exactly one PCB')
    return boards[0], footprints


def segment(a, b, angle=0):
    if not angle:
        return LineString([(a.real,a.imag),(b.real,b.imag)])
    phi = math.radians(angle)
    mid = (a+b)/2 + 0.5j*(b-a)/math.tan(phi/2)
    points = mid + (a-mid)*np.exp(1j*np.linspace(0,phi,2+int(abs(angle)/4)))
    xy = list(zip(points.real,points.imag))
    xy[0], xy[-1] = (a.real,a.imag), (b.real,b.imag)
    return LineString(xy)


def path_edges(p):
    start = complex(*p[:2])
    i = 2
    while i < len(p):
        sweep = 0
        if p[i] == 'ARC':
            sweep = p[i+1]
            i += 2
        elif p[i] == 'L':
            i += 1
        end = complex(*p[i:i+2])
        yield segment(start,end,sweep)
        start = end
        i += 2


def edges(doc, layer):
    for p in doc['POLY'].values():
        if p['layerId'] == layer:
            yield from path_edges(p['path'])
    for k in ('LINE','ARC'):
        for r in doc[k].values():
            if r['layerId'] == layer:
                yield segment(complex(r['startX'],r['startY']),complex(r['endX'],r['endY']),r.get('angle',0))


def outline(doc):
    paths = list(edges(doc,11))
    shapes = list(polygonize(paths))
    if not shapes:
        raise ValueError('No closed layer-11 board outline. Use an exported OBJ instead.')
    outer = max(shapes,key=lambda p:p.area)
    if any(not outer.envelope.covers(p) for p in shapes):
        raise ValueError('Multiple boards not supported')
    return outer


def oval(w,h,shape):
    if shape == 'RECT':
        return box(-w/2,-h/2,w/2,h/2)
    return affinity.scale(Point(0,0).buffer(1,quad_segs=8),w/2,h/2)


def board_scene(text, thickness):
    board, footprints = documents(text)
    panel = outline(board)
    holes, lands, traces = [], defaultdict(list), defaultdict(list)
    for v in board['VIA'].values():
        pt = Point(v['centerX'],v['centerY'])
        holes.append(pt.buffer(v['holeDiameter']/2,quad_segs=5))
        for side in (1,2):
            lands[side].append(pt.buffer(v['viaDiameter']/2,quad_segs=5))
    for kind in ('LINE','ARC'):
        for r in board[kind].values():
            if r['layerId'] in (1,2) and r['width'] > 0:
                curve = segment(complex(r['startX'],r['startY']),complex(r['endX'],r['endY']),r.get('angle',0))
                traces[r['layerId']].append(curve.buffer(r['width']/2,quad_segs=4))
    attrs = defaultdict(dict)
    for a in board['ATTR'].values():
        attrs[a['parentId']][a['key']] = a.get('value')
    missing = []
    def place(pad, comp):
        def transform(desc, key):
            shape = oval(desc['width'],desc['height'],desc[key])
            shape = affinity.rotate(shape,pad.get('padAngle') or 0,origin=(0,0))
            shape = affinity.translate(shape,pad['centerX'],pad['centerY'])
            if comp.get('layerId') == 2:
                shape = affinity.scale(shape,-1,1,origin=(0,0))
            shape = affinity.rotate(shape,comp.get('angle') or 0,origin=(0,0))
            return affinity.translate(shape,comp.get('x',0),comp.get('y',0))
        if pad.get('hole'):
            holes.append(transform(pad['hole'],'holeType'))
        shape = transform(pad['defaultPad'],'padType')
        sides = (1,2) if pad['layerId']==12 else (comp.get('layerId',pad['layerId']),)
        for side in sides:
            lands[side].append(shape)
    for pad in board['PAD'].values():
        place(pad,{})
    for uid,c in board['COMPONENT'].items():
        fp = footprints.get(attrs[uid].get('Footprint'))
        if fp is None:
            missing.append(attrs[uid].get('Designator',uid))
            continue
        for pad in fp['PAD'].values():
            place(pad,c)
    if missing:
        print('No embedded footprint:',', '.join(missing))
    panel = panel.difference(union_all(holes))
    scene = tm.Scene()
    def add(name,geom,z,height,color):
        meshes = []
        for g in get_parts(geom):
            if g.area < .01:
                continue
            mesh = tm.creation.extrude_polygon(g,height/MIL,engine='earcut')
            meshes.append(mesh)
        if meshes:
            mesh = tm.util.concatenate(meshes)
            mesh.apply_scale(MIL)
            mesh.apply_translation([0,0,z])
            mesh.visual.face_colors = color
            scene.add_geometry(mesh,geom_name=name,node_name=name)
    add('PCB',panel,-thickness/2,thickness,[12,85,69,255])
    for side, sign in [(1,1),(2,-1)]:
        pads = union_all(lands[side]).intersection(panel)
        tracks = union_all(traces[side]).intersection(panel).difference(pads)
        z = sign*thickness/2
        add(f'Tracks-{side}',tracks,z if sign>0 else z-.018,.018,[41,151,114,255])
        add(f'Pads-{side}',pads,z if sign>0 else z-.035,.035,[231,179,72,255])
    scene.apply_translation(-scene.bounds.mean(axis=0))
    scene.units = 'mm'
    print('PCB mm:',scene.extents.round(3),'holes:',len(holes),'vias:',len(board['VIA']))
    return scene


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('--thickness',type=float,default=1.6,help='PCB substrate thickness (mm)')
    p.add_argument('--glb',type=Path)
    p.add_argument('--png',type=Path)
    p.add_argument('--back',action='store_true')
    args = p.parse_args()
    if not 0 < args.thickness < 100:
        p.error('Invalid board thickness')
    if args.input.suffix.lower() in ('.glb','.obj'):
        scene = tm.load_scene(args.input)
    else:
        scene = board_scene(source(args.input),args.thickness)
    if args.glb:
        scene.convert_units('m').export(args.glb)
    if args.back:
        scene.apply_transform(tm.transformations.rotation_matrix(math.pi,[0,1,0]))
    scene.set_camera(angles=[-.48,.18,-.2],resolution=[1280,840])
    options = dict(background=[18,24,38,255],smooth=False)
    if args.png:
        args.png.write_bytes(scene.save_image(resolution=(1280,840),visible=False,**options))
    elif not args.glb:
        scene.show(**options)


if __name__ == '__main__':
    main()
