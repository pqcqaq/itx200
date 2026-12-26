import json, struct
from pathlib import Path
from collections import defaultdict
import numpy as np
from PIL import Image, ImageDraw, ImageFont

base = Path('references/pcie_riser')
tmp = base / '_fc_tmp'
FONT = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 15)

def fix_enc(s):
    try:
        b = s.encode('latin1')
        for enc in ['gbk', 'utf-8']:
            try:
                return b.decode(enc)
            except Exception:
                pass
    except Exception:
        pass
    return s

def load_mesh(path):
    raw = Path(path).read_bytes()
    pos = 0
    nobj = struct.unpack_from('<I', raw, pos)[0]; pos += 4
    objs = []
    for _ in range(nobj):
        llen = struct.unpack_from('<I', raw, pos)[0]; pos += 4
        lbl = raw[pos:pos+llen].decode('utf-8', errors='replace'); pos += llen
        nv, nt = struct.unpack_from('<II', raw, pos); pos += 8
        V = np.frombuffer(raw, dtype='<f4', count=nv*3, offset=pos).reshape(nv, 3).astype(np.float64); pos += nv*12
        T = np.frombuffer(raw, dtype='<u4', count=nt*3, offset=pos).reshape(nt, 3).astype(np.int32); pos += nt*12
        objs.append((lbl, V, T))
    return objs

def classify(lbl, dims):
    if lbl.startswith(('XY-plane', 'XZ-plane', 'YZ-plane')) or max(dims) > 1e50:
        return 'datum'
    if 'Lotes' in lbl or 'LOTES' in lbl or 'AAA-PCI' in lbl:
        if dims[0] > 50:
            return 'LOTE_SLOT_BODY'
        return 'LOTE_PINS'
    if 'PAD' in lbl.upper():
        return 'PAD_BAR'
    if 'R3H' in lbl:
        return 'FINGER_PCB'
    if 'Board' in lbl or lbl == 'PCB':
        return 'PCB_PART'
    if 'Open CASCADE' in lbl:
        if dims[0] > 100:
            return 'MAIN_PCB'
        return 'OTHER_CAD'
    if 'JST' in lbl:
        return 'JST_PART'
    if 'M33JK-' in lbl:
        if sorted(dims)[0] < 4 and sorted(dims)[1] > 20:
            return 'RIBBON_STRIPS'
        return 'SOLDER_OR_CONN_DETAIL'
    return 'OTHER_PART'

palette = {
    'MAIN_PCB': (50, 110, 215),
    'PCB_PART': (40, 180, 90),
    'FINGER_PCB': (20, 150, 70),
    'LOTE_SLOT_BODY': (35, 35, 42),
    'LOTE_PINS': (230, 190, 70),
    'PAD_BAR': (225, 75, 45),
    'JST_PART': (250, 210, 40),
    'SOLDER_OR_CONN_DETAIL': (170, 100, 200),
    'OTHER_PART': (120, 120, 180),
    'RIBBON_STRIPS': (205, 205, 210),
    'OTHER_CAD': (150, 160, 170),
}

for tag in ['TS', 'SF', 'TD', 'TU']:
    jp = tmp / f'{tag}_named.json'
    mp = tmp / f'{tag}_named.mesh'
    if not jp.exists() or not mp.exists():
        print(tag, 'not ready yet')
        continue
    info = json.loads(jp.read_text(encoding='utf-8'))
    meshes = load_mesh(mp)
    print(f'\n=== {tag}: info {len(info)} meshes {len(meshes)} ===')
    assert sum(1 for a, b in zip(info, meshes) if a['label'] != b[0]) == 0

    groups = defaultdict(list)
    struct_tris = []
    struct_cols = []
    all_tris = []
    all_cols = []
    for i, (o, m) in enumerate(zip(info, meshes)):
        lbl, V, T = m
        g = classify(lbl, o['dims'])
        groups[g].append((o, lbl))
        if g == 'datum':
            continue
        tri_v = V[T]
        areas = 0.5*np.linalg.norm(np.cross(tri_v[:,1]-tri_v[:,0], tri_v[:,2]-tri_v[:,0]), axis=1)
        amin = 0.25 if g in ('RIBBON_STRIPS', 'LOTE_PINS') else 0.02
        keep = areas > amin
        if not keep.any():
            continue
        tv = tri_v[keep]
        col = np.tile(np.array(palette.get(g, (150,150,150)), dtype=int), (len(tv), 1))
        all_tris.append(tv); all_cols.append(col)
        if g != 'RIBBON_STRIPS':
            struct_tris.append(tv); struct_cols.append(col)

    for g, lst in sorted(groups.items()):
        if g == 'datum': continue
        maxs = max(max(o['dims']) for o, _ in lst)
        # print representative largest object and overall count
        rep = max(lst, key=lambda x: np.prod(np.minimum(x[0]['dims'], 1000)))[0]
        print(f"  [{g}] count={len(lst)}, example '{fix_enc(rep['label'])}': dims={rep['dims']} min={rep['min']} max={rep['max']} center={rep['center']} rot={rep['rot']}")

    def render(Vt, Ct, outname, views):
        W, H = 700, 700
        canvas = Image.new('RGB', (W*2, H*2), 'white')
        n = np.cross(Vt[:,1]-Vt[:,0], Vt[:,2]-Vt[:,0])
        nl = np.linalg.norm(n, axis=1) + 1e-12
        n = n / nl[:,None]
        for vi, (vname, fwd, uph) in enumerate(views):
            fwd = fwd / np.linalg.norm(fwd)
            right = np.cross(uph, fwd); right /= np.linalg.norm(right)
            up = np.cross(fwd, right)
            u = Vt @ right; v = Vt @ up; dep = Vt @ fwd
            umin, umax = float(u.min()), float(u.max())
            vmin, vmax = float(v.min()), float(v.max())
            scale = min((W-70)/(umax-umin), (H-70)/(vmax-vmin))
            px = (u - (umin+umax)/2)*scale + W/2
            py = H/2 - (v - (vmin+vmax)/2)*scale
            zmean = dep.mean(axis=1)
            order = np.argsort(zmean)
            im = Image.new('RGB', (W, H), (248, 249, 252))
            dr = ImageDraw.Draw(im)
            nd = np.abs(n @ fwd)
            for idx in order:
                sh = 0.45 + 0.55*float(nd[idx])
                c = tuple(int(min(255, int(ch)*sh)) for ch in Ct[idx])
                dr.polygon([(float(px[idx,0]),float(py[idx,0])),(float(px[idx,1]),float(py[idx,1])),(float(px[idx,2]),float(py[idx,2]))], fill=c)
            dr.text((10,10), vname, fill='black', font=FONT)
            dr.line([(25, H-25), (25+20*scale, H-25)], fill=(220,0,0), width=3)
            dr.text((25, H-45), '20 mm', fill=(220,0,0), font=FONT)
            canvas.paste(im, ((vi%2)*W, (vi//2)*H))
        canvas.save(base / outname)
        print('Rendered', outname, 'tris', len(Vt))

    views = [
        ('XY (top view, up +Y)', np.array([0.,0.,1.]), np.array([0.,1.,0.])),
        ('XZ (front view, up +Z)', np.array([0.,-1.,0.]), np.array([0.,0.,1.])),
        ('YZ (side view, up +Z)', np.array([1.,0.,0.]), np.array([0.,0.,1.])),
        ('Iso', np.array([1.0,-1.3,1.0])/np.linalg.norm([1.0,-1.3,1.0]), np.array([0.,0.,1.])),
    ]
    render(np.vstack(struct_tris), np.vstack(struct_cols), f'_render_{tag}_struct.png', views)
    render(np.vstack(all_tris), np.vstack(all_cols), f'_render_{tag}_full.png', views)
