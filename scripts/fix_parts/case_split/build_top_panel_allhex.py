# -*- coding: utf-8 -*-
"""Create Case_Panel_Top_AllHex.FCStd (new copy of Case_Panel_Top, original untouched).

Compared with Case_Panel_Top:
- Everything outside the two fan cutouts is identical: outer profile + R10 curved end lips,
  twin decorative ring grooves (R38.8..40.3, 0.75 mm deep on outer face), all screw holes,
  all mounting ears / lugs / bosses, dark gray BaseColor, and identical LinkPlacement fit.
- The two R37.7 mm fan cutouts (local centers (59.5, 55) and (140.5, 55)) become two circular
  honeycomb grille fields instead of open circles:
  * Grille web thickness = 2.0 mm (normal plate thickness = 3.0 mm -> thinner).
  * Grille is flush with the OUTER top surface (local z=0, world Z=200.0); the inner side is
    recessed 1.0 mm (grille occupies local z=0..2.0 = world Z=198..200).
  * Complete (unclipped) regular hexagons, smaller & denser revision: HEX_RADIUS=3.2 mm
    (across corners 6.4 mm, across flats 5.54 mm), lattice web 1.2 mm, lattice centered at
    each fan center (symmetric in X and Y).
  * Only hexes with all 6 vertices within 36.5 mm of fan center -> 85 complete hexes per window
    (170 total), >=1.2 mm inner annular rim inside R37.7 and >=2.3 mm solid land before groove R38.8.

Run geometry build + preview rendering headless (freecadcmd):
    freecadcmd.exe build_top_panel_allhex.py
Master assembly linking & GUI tab opening must be done in GUI via RPC (not here, to preserve GuiDocument.xml).
"""
import json
import math
import os
import zlib
import struct
from pathlib import Path

import numpy as np
import FreeCAD as App
import Part
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
SRC_PATH = ROOT / "cad" / "components" / "Case_Panel_Top.FCStd"
OUT_PATH = ROOT / "cad" / "components" / "Case_Panel_Top_AllHex.FCStd"
REPORT_PATH = ROOT / "references" / "normal_assembly" / "top_panel_allhex_report.json"
PREVIEW_DIR = ROOT / "previews" / "fix_checks"

NEW_KEY = "Case_Panel_Top_AllHex"
NEW_ROOT_LABEL = "机箱顶板（全蜂窝薄壁对比版 / 2.0mm）"
NEW_BODY_LABEL = "机箱顶板全蜂窝版"

FAN_CENTERS_LOCAL = [(59.5, 55.0), (140.5, 55.0)]
ORIG_HOLE_R = 37.7
PLUG_R = 37.75            # 0.05 mm radial overlap into R37.7 cut wall; < 38.8 groove inner radius
NORMAL_T = 3.0            # local z=0 (outer top surface, world Z=200) .. z=3.0 (inner, world Z=197)
HEX_THICKNESS = 2.0       # thinner than normal 3.0 mm plate; flush with outer face local z=0
HEX_RADIUS = 3.2          # smaller holes (user requested smaller & denser vs initial 4.9)
LATTICE_W_WEB = 1.2       # narrower 1.2 mm ribs (~3 perimeters at 0.4 mm nozzle) for tighter packing
HEX_FIELD_VERTEX_R = 36.5 # max distance of hex vertices from fan center

V = App.Vector


def hex_face(cx, cy, s, z=0.0):
    pts = [V(cx + s * math.cos(math.radians(60 * i)), cy + s * math.sin(math.radians(60 * i)), z) for i in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]]))


def build_top_allhex(orig):
    # 1. Fill/bridge the two fan circles with 2.0 mm thick disks flush with outer face (local z=0..2.0),
    # overlapping 0.05 mm into the existing R37.7 hole wall so fuse yields one continuous solid.
    plugs = [Part.makeCylinder(PLUG_R, HEX_THICKNESS, V(cx, cy, 0.0), V(0, 0, 1)) for (cx, cy) in FAN_CENTERS_LOCAL]
    bridged = orig.fuse(plugs)
    assert bridged.isValid() and len(bridged.Solids) == 1, f"bridged invalid/solids={len(bridged.Solids)}"
    bref = bridged.removeSplitter()
    if bref.isValid() and len(bref.Solids) == 1:
        bridged = bref

    # 2. Complete regular hex lattice per window, centered at fan center
    s = HEX_RADIUS
    k = 1.0 + LATTICE_W_WEB / (math.sqrt(3.0) * s)
    dx = k * 1.5 * s
    dy = k * math.sqrt(3.0) * s
    cutters = []
    hex_centers = []
    for cx0, cy0 in FAN_CENTERS_LOCAL:
        for i in range(-20, 21):
            x = i * dx
            for j in range(-20, 21):
                y = (i % 2) * (dy / 2.0) + j * dy
                if math.hypot(x, y) + s > HEX_FIELD_VERTEX_R + 1e-6:
                    continue
                hf = hex_face(cx0 + x, cy0 + y, s, -0.2)
                cutters.append(hf.extrude(V(0, 0, HEX_THICKNESS + 0.4)))  # local z=-0.2..2.2
                hex_centers.append((cx0 + x, cy0 + y, i, j, dx, dy))

    cut_done = bridged.cut(Part.makeCompound(cutters))
    assert cut_done.isValid() and len(cut_done.Solids) == 1, f"after hex cut solids={len(cut_done.Solids)}"
    refined = cut_done.removeSplitter()
    new_sh = refined if (refined.isValid() and len(refined.Solids) == 1) else cut_done
    assert new_sh.isValid() and len(new_sh.Solids) == 1

    # ---- Verification ----
    # Bounding box unchanged
    ob, nb = orig.BoundBox, new_sh.BoundBox
    bb_err = max(abs(a - b) for a, b in zip(
        (ob.XMin, ob.YMin, ob.ZMin, ob.XMax, ob.YMax, ob.ZMax),
        (nb.XMin, nb.YMin, nb.ZMin, nb.XMax, nb.YMax, nb.ZMax),
    ))
    assert bb_err < 1e-4, f"bbox changed by {bb_err}"

    # Decorative ring grooves (r=38.8 and r=40.3 cylinders, z=0..0.75) and 8 fan screw holes (r=2.1, z=0..3) preserved
    def cyl_keys(sh, r, zmax):
        out = set()
        for f in sh.Faces:
            if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - r) < 1e-3:
                b = f.BoundBox
                if abs(b.ZMin - 0.0) < 1e-3 and abs(b.ZMax - zmax) < 1e-2:
                    c = f.Surface.Center
                    out.add((round(c.x, 2), round(c.y, 2)))
        return out

    fan_screw_axes_old = cyl_keys(orig, 2.1, 3.0)
    fan_screw_axes_new = cyl_keys(new_sh, 2.1, 3.0)
    # original has 8 vertical R2.1 through holes in z=0..3 (plus boss bores higher up excluded by zmax=3)
    assert len(fan_screw_axes_old) == 8, f"expected 8 fan screw bores, got {len(fan_screw_axes_old)}"
    assert fan_screw_axes_old == fan_screw_axes_new, "fan screw bores changed!"
    g_inner = cyl_keys(new_sh, 38.8, 0.75)
    g_outer = cyl_keys(new_sh, 40.3, 0.75)
    assert len(g_inner) == 2 and len(g_outer) == 2, "decorative ring grooves changed!"

    # Count complete hex holes at mid-web slice z=1.0
    sec = new_sh.slice(V(0, 0, 1), 1.0)
    fm = Part.makeFace(sec, "Part::FaceMakerBullseye")
    faces = fm.Faces if fm.ShapeType == "Compound" else [fm]
    plate_sec = max(faces, key=lambda f: f.Area)
    hex_wires = [
        w for w in plate_sec.Wires
        if not w.isSame(plate_sec.OuterWire) and len(w.Edges) == 6
        and all(type(e.Curve).__name__ == "Line" for e in w.Edges)
    ]
    expected_hex = len(hex_centers)
    assert len(hex_wires) == expected_hex, f"hex wires at z=1.0: {len(hex_wires)} != {expected_hex}"

    # Through-hole check: every hex center is empty at z=0.1, 1.0, 1.9 (open from outer face to inner recess)
    for hx, hy, *_ in hex_centers:
        for z in (0.1, 1.0, 1.9):
            assert not new_sh.isInside(V(hx, hy, z), 1e-5, True), f"hex hole blocked at {(hx, hy, z)}"

    # Thickness check: pick midpoint between two adjacent lattice columns in same window -> guaranteed web centerline
    cx0, cy0 = FAN_CENTERS_LOCAL[0]
    # find two adjacent kept hexes (i=0,j=0) and (i=1,j=0 or i=0,j=1): find nearest pair of kept hex centers
    pts = [(p[0], p[1]) for p in hex_centers if abs(p[0] - cx0) < 30]
    best_d = 1e9
    web_pt = None
    for a in range(len(pts)):
        for b in range(a + 1, len(pts)):
            d = math.hypot(pts[a][0] - pts[b][0], pts[a][1] - pts[b][1])
            if d < best_d:
                best_d = d
                web_pt = ((pts[a][0] + pts[b][0]) / 2.0, (pts[a][1] + pts[b][1]) / 2.0)
    assert web_pt is not None
    assert new_sh.isInside(V(web_pt[0], web_pt[1], 0.2), 1e-5, True), "web missing near outer face"
    assert new_sh.isInside(V(web_pt[0], web_pt[1], HEX_THICKNESS - 0.2), 1e-5, True), "web missing near inner face of web"
    assert not new_sh.isInside(V(web_pt[0], web_pt[1], HEX_THICKNESS + 0.2), 1e-5, True), "web extends past HEX_THICKNESS!"
    assert not new_sh.isInside(V(web_pt[0], web_pt[1], NORMAL_T - 0.2), 1e-5, True), "web reaches normal 3mm inner face!"

    # Normal plate outside grille is still full 3.0 mm thick (land between R37.7 hole and R38.8 groove is 37.8, and outside 40.3)
    assert new_sh.isInside(V(cx0 + 38.4, cy0, 2.8), 1e-5, True), "3mm plate land near groove missing"
    assert new_sh.isInside(V(20.0, 10.0, 2.8), 1e-5, True), "outer plate 3mm thickness missing"

    meta = {
        "normal_plate_thickness_mm": NORMAL_T,
        "grille_thickness_mm": HEX_THICKNESS,
        "grille_local_z_range": [0.0, HEX_THICKNESS],
        "grille_world_z_range_mm": [200.0 - HEX_THICKNESS, 200.0],
        "grille_flush_with": "outer top surface (world Z=200.0); recessed 1.0 mm on inner face",
        "hex_count_per_window": expected_hex // 2,
        "hex_count_total": expected_hex,
        "hex_radius_mm": HEX_RADIUS,
        "lattice_web_mm": LATTICE_W_WEB,
        "min_measured_hex_web_mm": round(min(
            math.hypot(hex_centers[a][0] - hex_centers[b][0], hex_centers[a][1] - hex_centers[b][1]) - math.sqrt(3.0) * HEX_RADIUS
            for a in range(len(hex_centers)) for b in range(a + 1, len(hex_centers))
            if math.hypot(hex_centers[a][0] - hex_centers[b][0], hex_centers[a][1] - hex_centers[b][1]) < 12.0
        ), 3),
        "hex_field_max_vertex_radius_mm": HEX_FIELD_VERTEX_R,
        "open_area_per_window_mm2": round((expected_hex // 2) * (3 * math.sqrt(3) / 2) * HEX_RADIUS ** 2, 1),
        "fan_screw_bores_preserved": len(fan_screw_axes_new),
        "decorative_ring_grooves_preserved": True,
        "bbox_max_diff_mm": round(bb_err, 6),
        "volume_mm3": round(new_sh.Volume, 3),
        "orig_volume_mm3": round(orig.Volume, 3),
        "solids": len(new_sh.Solids),
        "valid": new_sh.isValid(),
        "web_sample_point_local": [round(web_pt[0], 3), round(web_pt[1], 3)],
    }
    return new_sh, meta


# ---------------- Offscreen software renderer ----------------
def write_png(path, rgb):
    h, w, _ = rgb.shape
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw.extend(rgb[y].tobytes())

    def ch(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + ch(b"IDAT", zlib.compress(bytes(raw), 6))
        + ch(b"IEND", b"")
    )


def render_scene(items, cam_pos, target, up_hint, W, H, path, span_w=None, bg=(238, 240, 244)):
    cam_pos = np.array(cam_pos, dtype=np.float64)
    target = np.array(target, dtype=np.float64)
    fwd = target - cam_pos
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, np.array(up_hint, dtype=np.float64))
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    zbuf = np.full((H, W), 1e18, dtype=np.float64)
    img = np.empty((H, W, 3), dtype=np.float64)
    img[:] = bg
    key = (-right * 0.45 + up * 0.65 - fwd * 0.65)
    key /= np.linalg.norm(key)
    fill = (right * 0.6 - up * 0.25 - fwd * 0.5)
    fill /= np.linalg.norm(fill)
    tris = []
    us, vs = [], []
    for sh, col in items:
        verts, facs = sh.tessellate(0.06)
        if not verts or not facs:
            continue
        v = np.array([[p.x, p.y, p.z] for p in verts], dtype=np.float64)
        f = np.array(facs, dtype=np.int32)
        rel = v - cam_pos
        u = rel @ right
        vv = rel @ up
        dd = rel @ fwd
        us.append(u)
        vs.append(vv)
        e1 = v[f[:, 1]] - v[f[:, 0]]
        e2 = v[f[:, 2]] - v[f[:, 0]]
        n = np.cross(e1, e2)
        nl = np.linalg.norm(n, axis=1, keepdims=True)
        nl[nl < 1e-12] = 1
        n /= nl
        nd = np.einsum('ij,j->i', n, -fwd)
        n[nd < 0] *= -1
        shade = 0.38 + 0.52 * np.clip(n @ key, 0, 1) + 0.14 * np.clip(n @ fill, 0, 1)
        cols = np.clip(np.array(col)[None, :] * shade[:, None], 0, 1) * 255
        tris.append((u, vv, dd, f, cols))
    t_rel = target - cam_pos
    uc = float(t_rel @ right)
    vc = float(t_rel @ up)
    if span_w is None:
        uu = np.concatenate(us)
        vv_ = np.concatenate(vs)
        uc = (uu.max() + uu.min()) / 2
        vc = (vv_.max() + vv_.min()) / 2
        sc = min(W / ((uu.max() - uu.min()) * 1.10), H / ((vv_.max() - vv_.min()) * 1.10))
    else:
        sc = W / span_w
    for u, vv, dd, f, cols in tris:
        px = (u - uc) * sc + W / 2
        py = H / 2 - (vv - vc) * sc
        for ti in range(len(f)):
            i0, i1, i2 = f[ti]
            x0, x1, x2 = px[i0], px[i1], px[i2]
            y0, y1, y2 = py[i0], py[i1], py[i2]
            a2 = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(a2) < 1e-6:
                continue
            xmin_i = max(0, int(min(x0, x1, x2)))
            xmax_i = min(W - 1, int(max(x0, x1, x2)) + 1)
            ymin_i = max(0, int(min(y0, y1, y2)))
            ymax_i = min(H - 1, int(max(y0, y1, y2)) + 1)
            if xmin_i > xmax_i or ymin_i > ymax_i:
                continue
            XX, YY = np.meshgrid(np.arange(xmin_i, xmax_i + 1) + 0.5, np.arange(ymin_i, ymax_i + 1) + 0.5)
            w0 = ((x1 - XX) * (y2 - YY) - (x2 - XX) * (y1 - YY)) / a2
            w1 = ((x2 - XX) * (y0 - YY) - (x0 - XX) * (y2 - YY)) / a2
            w2 = 1 - w0 - w1
            ins = (w0 >= -1e-5) & (w1 >= -1e-5) & (w2 >= -1e-5)
            if not ins.any():
                continue
            zz = w0 * dd[i0] + w1 * dd[i1] + w2 * dd[i2]
            sz = zbuf[ymin_i:ymax_i + 1, xmin_i:xmax_i + 1]
            upd = ins & (zz < sz)
            if upd.any():
                sz[upd] = zz[upd]
                img[ymin_i:ymax_i + 1, xmin_i:xmax_i + 1][upd] = cols[ti]
    write_png(path, np.clip(img, 0, 255).astype(np.uint8))
    print("Saved render:", path, flush=True)


def draw_section_diagram(path, meta, new_local, orig_local=None):
    from PIL import ImageFont
    if orig_local is None:
        sdoc0 = App.openDocument(str(SRC_PATH))
        orig_local = sdoc0.getObject("Case_Panel_Top_Body").Shape.copy()
    font_path = "C:/Windows/Fonts/msyh.ttc"
    def F(sz):
        return ImageFont.truetype(font_path, sz) if Path(font_path).exists() else ImageFont.load_default()
    W, H = 1800, 1140
    im = Image.new("RGB", (W, H), (247, 249, 252))
    BG = (247, 249, 252)
    d = ImageDraw.Draw(im)
    d.text((50, 22), "顶板过风扇中心剖面对比（沿风扇中心横剖，垂直方向放大显示以看清厚度台阶）", font=F(32), fill=(25, 30, 38))
    xmin, xmax = 12.0, 107.0
    scale_x = 14.0

    def draw_panel(sh, y_title, z_top, title, is_new):
        ox = 230
        z_scale = 95.0
        def px(lx):
            return ox + (lx - xmin) * scale_x
        def py(lz):
            return z_top + lz * z_scale
        d.text((ox - 60, y_title), title, font=F(27), fill=(20, 26, 34))
        sec = sh.slice(V(0, 1, 0), 55.0)
        fsec = Part.makeFace(sec, "Part::FaceMakerBullseye")
        faces = fsec.Faces if fsec.ShapeType == "Compound" else [fsec]
        col_fill = (48, 132, 170) if is_new else (84, 94, 112)
        def wpts(w):
            return [(px(p.x), py(p.z)) for p in w.discretize(Number=200)]
        for f in faces:
            op = wpts(f.OuterWire)
            d.polygon(op, fill=col_fill)
            for w in f.Wires:
                if not w.isSame(f.OuterWire):
                    d.polygon(wpts(w), fill=BG)
        for f in faces:
            op = wpts(f.OuterWire)
            d.line(op + [op[0]], fill=(22, 28, 36), width=3)
            for w in f.Wires:
                if not w.isSame(f.OuterWire):
                    ip = wpts(w)
                    d.line(ip + [ip[0]], fill=(22, 28, 36), width=2)
        d.line([(ox - 20, py(0.0)), (px(xmax) + 40, py(0.0))], fill=(200, 70, 50), width=2)
        d.text((px(77.0), py(0.0) - 38), "机箱外表面 Z=200.0（平齐）", font=F(22), fill=(190, 55, 40))
        for xx in range(int(ox - 20), int(px(xmax) + 40), 18):
            d.line([(xx, py(3.0)), (xx + 9, py(3.0))], fill=(160, 115, 45), width=2)
        ax = ox - 50
        d.line([(ax, py(0.0)), (ax, py(3.0))], fill=(50, 60, 75), width=3)
        d.line([(ax - 8, py(0.0)), (ax + 8, py(0.0))], fill=(50, 60, 75), width=3)
        d.line([(ax - 8, py(3.0)), (ax + 8, py(3.0))], fill=(50, 60, 75), width=3)
        d.text((ax - 100, py(1.5) - 14), "3.0 mm", font=F(22), fill=(50, 60, 75))
        if not is_new:
            d.text((px(48.0), py(1.15)), "Ø75.4 大通孔（R37.7 全空）", font=F(25), fill=(170, 55, 45))
            d.text((px(60.0), py(3.0) + 12), "原板内表面 Z=197.0（板厚 3.0 mm）", font=F(22), fill=(130, 92, 35))
        else:
            xlead = px(59.5 - 37.1)
            d.line([(xlead, py(HEX_THICKNESS)), (xlead, py(3.0) + 8), (xlead + 40, py(3.0) + 8)], fill=(20, 90, 125), width=3)
            d.text((xlead + 50, py(3.0) + 8), f"蜂窝格栅底面 Z={200.0 - HEX_THICKNESS:.1f}（格栅厚 {HEX_THICKNESS} mm，内表面比原板凹进 1.0 mm）", font=F(22), fill=(20, 90, 125))

    draw_panel(orig_local, 85, 175, "原版 Case_Panel_Top：两个 R37.7 圆形大空口，板厚 3.0 mm", False)
    draw_panel(new_local, 565, 655, f"新版 Case_Panel_Top_AllHex：小密蜂窝（{meta['hex_count_total']} 孔），格栅厚 {HEX_THICKNESS} mm", True)
    im.save(str(path))
    print("Saved section diagram:", path, flush=True)


def render_previews(new_local, plc):
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    col_top = (0.176, 0.180, 0.196)
    # Brighten dark PET-CF color slightly in render lighting so hex detail is crisp (render col multiplier)
    col_render = (0.36, 0.38, 0.43)

    # World shape of new panel
    w_new = new_local.copy()
    w_new.Placement = plc.multiply(w_new.Placement)

    # 1. Outside 3/4 view matching user's screenshot angle (curved R10 lips left/right, lugs at front-bottom)
    # world X = local y (3.15..97.35), world Y = local x (3..197), world Z = 200 - local z
    render_scene(
        [(w_new, col_render)],
        cam_pos=(-190.0, 98.0, 355.0), target=(50.0, 100.0, 193.0), up_hint=(0, 0, 1),
        W=1600, H=1000, path=str(PREVIEW_DIR / "top_allhex_outside_iso.png"),
    )
    # 2. Top-down exterior view
    render_scene(
        [(w_new, col_render)],
        cam_pos=(50.0, 100.0, 420.0), target=(50.0, 100.0, 200.0), up_hint=(0, 1, 0),
        W=1200, H=1900, path=str(PREVIEW_DIR / "top_allhex_outside_topdown.png"),
    )
    # 3. Inside 3/4 view (from below, showing recessed grille ceilings and untouched bosses/lugs)
    render_scene(
        [(w_new, col_render)],
        cam_pos=(-175.0, 70.0, 60.0), target=(50.0, 100.0, 196.0), up_hint=(0, 0, 1),
        W=1600, H=1000, path=str(PREVIEW_DIR / "top_allhex_inside_iso.png"),
    )

    # 4. 3D cutaway through window 1 (cut half away along world Y = local x = 59.5) showing 3mm rim vs 2mm grille step
    cut_box = Part.makeBox(200, 200, 200, V(-50, -100 + 0, 0))  # local cut box in world coords: remove world Y < 59.5 half of window1 region
    cut_half = Part.makeBox(60, 80, 30, V(-5, 59.5, 185.0))  # world X -5..55 (local y), world Y 59.5..139.5? window 1 center world Y = 59.5!
    # Window 1 local (59.5, 55.0) -> world X = 55.0, world Y = 59.5! Let's cut quadrant: world X > 55, world Y > 59.5 within local panel -> box world X 55..120, world Y 59.5..130
    cut_q = Part.makeBox(70, 80, 30, V(55.0, 59.5, 182.0))
    w_cut = w_new.cut(cut_q)
    render_scene(
        [(w_cut, col_render)],
        cam_pos=(125.0, 130.0, 275.0), target=(55.0, 59.5, 198.0), up_hint=(0, 0, 1),
        W=1400, H=1000, path=str(PREVIEW_DIR / "top_allhex_cutaway_thickness.png"),
    )


def main():
    for name in (NEW_KEY, "Case_Panel_Top"):
        if name in App.listDocuments():
            App.closeDocument(name)
    sdoc = App.openDocument(str(SRC_PATH))
    body = sdoc.getObject("Case_Panel_Top_Body") or next(
        o for o in sdoc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"
    )
    orig = body.Shape.copy()
    base_color = tuple(body.BaseColor)[:3] if hasattr(body, "BaseColor") else (0.176, 0.18, 0.196)

    new_sh, meta = build_top_allhex(orig)
    comp_hidden = True
    meta["comparison_links_hidden_by_default_in_master"] = comp_hidden

    # Create standalone component doc (mirroring structure of Case_Panel_Top.FCStd)
    ndoc = App.newDocument(NEW_KEY)
    ndoc.Label = NEW_ROOT_LABEL
    root = ndoc.addObject("App::Part", "ComponentRoot")
    root.Label = NEW_ROOT_LABEL
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = NEW_KEY
    feat = ndoc.addObject("Part::Feature", f"{NEW_KEY}_Body")
    feat.Label = NEW_BODY_LABEL
    feat.Shape = new_sh
    feat.Placement = App.Placement()
    if "BaseColor" not in feat.PropertiesList:
        feat.addProperty("App::PropertyColor", "BaseColor", "Style")
    feat.BaseColor = base_color
    root.addObject(feat)
    ndoc.recompute()
    assert feat.Shape.isValid() and len(feat.Shape.Solids) == 1
    if OUT_PATH.exists():
        OUT_PATH.unlink()
    ndoc.saveAs(str(OUT_PATH))
    App.closeDocument(ndoc.Name)
    # Close any stale linked docs for NEW_KEY then reopen master so master resolves fresh file on disk
    for dn, d in list(App.listDocuments().items()):
        if dn.startswith(NEW_KEY) or (d.FileName or "").lower() == str(OUT_PATH).lower():
            App.closeDocument(dn)

    # Interference check vs visible links (excluding original Case_Panel_Top which occupies the same envelope)
    mdoc2 = App.openDocument(str(ROOT / "cad" / "final" / "ITX200_MASTER_ASSEMBLY.FCStd"))
    plc = App.Placement(mdoc2.getObject("Case_Panel_Top").LinkPlacement)
    overlaps = {}
    w_new = new_sh.copy()
    w_new.Placement = plc.multiply(w_new.Placement)
    for lk in mdoc2.Objects:
        if lk.TypeId != "App::Link" or lk.Name in ("Case_Panel_Top", NEW_KEY) or not lk.Visibility:
            continue
        croot = lk.LinkedObject
        if croot is None or not hasattr(croot, "Group"):
            continue
        tot = 0.0
        for f in croot.Group:
            if not hasattr(f, "Shape") or f.Shape.isNull() or not f.Shape.Solids:
                continue
            for s0 in f.Shape.Solids:
                cs = s0.copy()
                cs.Placement = lk.LinkPlacement.multiply(cs.Placement)
                if not w_new.BoundBox.intersect(cs.BoundBox):
                    continue
                v = w_new.common(cs).Volume
                if v > 1e-4:
                    tot += v
        if tot > 1e-3:
            overlaps[lk.Name] = round(tot, 4)
    App.closeDocument(mdoc2.Name)
    meta["overlaps_visible_links_excluding_original_top_mm3"] = overlaps
    meta["interference_free"] = not overlaps
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("META:", json.dumps(meta, ensure_ascii=False), flush=True)
    assert not overlaps, f"Interference with other links: {overlaps}"

    render_previews(new_sh, plc)
    draw_section_diagram(PREVIEW_DIR / "top_allhex_section_thickness.png", meta, new_sh, orig)
    print("BUILD_TOP_ALLHEX_OK", flush=True)


main()
