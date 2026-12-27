# -*- coding: utf-8 -*-
"""Create Case_Panel_Top_FullHex.FCStd: top cover WITHOUT fan mounting positions, one big honeycomb field.

User's red-box region measured from screenshot (pixel-calibrated to Case_Panel_Top local axes):
    red centerlines: local x in [17.81, 180.45], local y in [13.22, 89.06]
Implemented window outer boundary (cleaned within ~0.4 mm, avoiding perimeter lugs/slots):
    x in [18.0, 180.0], y in [13.2, 89.0], corner R = 3.0 mm
    (inner hex-clipping boundary inset by 1.2 mm solid frame -> x [19.2,178.8], y [14.4,87.8], R 1.8)

Compared with original Case_Panel_Top (original file untouched):
- Removed all fan-position features on top:
  * 8 fan mounting through-holes (R2.1 at x=23.75/95.25/104.75/176.25, y=19.25/90.75) filled solid;
  * 2 circular decorative ring grooves (R38.8..40.3, depth 0.75 mm on outer face) filled flush to Z=200;
  * original two R37.7 open circles filled, replaced by ONE continuous honeycomb window in the red box.
- All chassis mounting lugs / bosses / horizontal bores / tabs / slots outside window 100% untouched.
- Grille thickness = 2.0 mm (normal plate = 3.0 mm), flush with outer face (world Z=200), inner recess at Z=198.
- Small dense hexes (same as revised Top_AllHex): HEX_RADIUS=3.2 mm (5.54 across flats), web 1.2 mm,
  clipped cleanly to inner border of the 1.2 mm solid frame; tiny crumbs < 3.0 mm^2 dropped.

Run headless for component + previews (never save master here); link in GUI via RPC.
"""
import json
import math
import zlib
import struct
from pathlib import Path

import numpy as np
import FreeCAD as App
import Part
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
SRC_PATH = ROOT / "cad" / "components" / "Case_Panel_Top.FCStd"
OUT_PATH = ROOT / "cad" / "components" / "Case_Panel_Top_FullHex.FCStd"
REPORT_PATH = ROOT / "references" / "normal_assembly" / "top_panel_fullhex_report.json"
PREVIEW_DIR = ROOT / "previews" / "fix_checks"

NEW_KEY = "Case_Panel_Top_FullHex"
NEW_ROOT_LABEL = "机箱顶板（无风扇位 / 整片蜂窝 2.0mm）"
NEW_BODY_LABEL = "机箱顶板无风扇位整片蜂窝版"

NORMAL_T = 3.0
HEX_THICKNESS = 2.0

# Red-box outer window and inner clipping frame
WIN_X0, WIN_Y0, WIN_X1, WIN_Y1 = 18.0, 13.2, 180.0, 89.0
WIN_R = 3.0
RIM_W = 1.2
IN_X0, IN_Y0, IN_X1, IN_Y1 = WIN_X0 + RIM_W, WIN_Y0 + RIM_W, WIN_X1 - RIM_W, WIN_Y1 - RIM_W
IN_R = WIN_R - RIM_W

HEX_RADIUS = 3.2
LATTICE_W_WEB = 1.2
MIN_PIECE_AREA = 3.0

FAN_CENTERS = [(59.5, 55.0), (140.5, 55.0)]
FAN_HOLE_XS = [23.75, 95.25, 104.75, 176.25]
FAN_HOLE_YS = [19.25, 90.75]

V = App.Vector


def rr_wire(x0, y0, x1, y1, r, z):
    # Reuse exact verified rounded-rectangle wire implementation from refine_120mm_fan_side_panel.py
    p00 = V(x0 + r, y0, z)
    p10 = V(x1 - r, y0, z)
    p11s = V(x1, y0 + r, z)
    p11e = V(x1, y1 - r, z)
    p01s = V(x1 - r, y1, z)
    p01e = V(x0 + r, y1, z)
    p00e = V(x0, y1 - r, z)
    p00s = V(x0, y0 + r, z)
    s2 = math.sqrt(2.0)
    edges = [
        Part.makeLine(p00, p10),
        Part.Arc(V(x1 - r, y0, z), V(x1 - r + r / s2, y0 + r - r / s2, z), V(x1, y0 + r, z)).toShape(),
        Part.makeLine(p11s, p11e),
        Part.Arc(V(x1, y1 - r, z), V(x1 - r + r / s2, y1 - r + r / s2, z), V(x1 - r, y1, z)).toShape(),
        Part.makeLine(p01s, p01e),
        Part.Arc(V(x0 + r, y1, z), V(x0 + r - r / s2, y1 - r + r / s2, z), V(x0, y1 - r, z)).toShape(),
        Part.makeLine(V(x0, y1 - r, z), V(x0, y0 + r, z)),
        Part.Arc(V(x0, y0 + r, z), V(x0 + r - r / s2, y0 + r - r / s2, z), V(x0 + r, y0, z)).toShape(),
    ]
    w = Part.Wire(edges)
    assert w.isClosed() and w.isValid(), "rr_wire invalid"
    return w


def rr_prism(x0, y0, x1, y1, r, z0, z1):
    return Part.Face(rr_wire(x0, y0, x1, y1, r, z0)).extrude(V(0, 0, z1 - z0))


def rr_face(x0, y0, x1, y1, r, z=0.0):
    return Part.Face(rr_wire(x0, y0, x1, y1, r, z))


def hex_face(cx, cy, s, z=0.0):
    pts = [V(cx + s * math.cos(math.radians(60 * i)), cy + s * math.sin(math.radians(60 * i)), z) for i in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]]))


def ring_prism(cx, cy, r_in, r_out, z0, z1):
    outer = Part.makeCylinder(r_out, z1 - z0, V(cx, cy, z0), V(0, 0, 1))
    inner = Part.makeCylinder(r_in, z1 - z0 + 0.2, V(cx, cy, z0 - 0.1), V(0, 0, 1))
    return outer.cut(inner)


def build_fullhex(orig):
    # Keep track of all bosses/lugs above plate top surface z>=3.0 to prove 100% preserved
    box_above3 = Part.makeBox(400, 400, 30, V(-100, -100, 3.0))
    bosses_above = orig.common(box_above3)

    # 1. Fill fan features to restore clean 3.0 mm plate with zero fan-position holes/grooves/circles
    fills = []
    # Fill 2 circular ring grooves (R38.8..40.3, depth 0..0.75): overlap 0.1 mm into side/floor walls
    for cx, cy in FAN_CENTERS:
        fills.append(ring_prism(cx, cy, 38.7, 40.4, 0.0, 0.85))
        # Fill R37.7 through-hole: 0.05 mm radial overlap into wall
        fills.append(Part.makeCylinder(37.75, 3.0, V(cx, cy, 0.0), V(0, 0, 1)))
    # Fill 8 fan mounting holes R2.1: 0.05 mm radial overlap, full 3 mm height
    for hx in FAN_HOLE_XS:
        for hy in FAN_HOLE_YS:
            fills.append(Part.makeCylinder(2.15, 3.0, V(hx, hy, 0.0), V(0, 0, 1)))

    filled = orig.fuse(fills)
    assert filled.isValid() and len(filled.Solids) == 1, f"filled solids={len(filled.Solids)} valid={filled.isValid()}"
    fref = filled.removeSplitter()
    if fref.isValid() and len(fref.Solids) == 1:
        filled = fref

    # 2. Mill inner side of the red-box window down to z=HEX_THICKNESS (2.0 mm) so region is 2.0 mm thick, flush at z=0
    pocket = rr_prism(WIN_X0, WIN_Y0, WIN_X1, WIN_Y1, WIN_R, HEX_THICKNESS, NORMAL_T + 0.5)
    thinned = filled.cut(pocket)
    assert thinned.isValid() and len(thinned.Solids) == 1

    # 3. Honeycomb holes inside inner clipping rounded-rect
    clip_face = rr_face(IN_X0, IN_Y0, IN_X1, IN_Y1, IN_R, 0.0)
    s = HEX_RADIUS
    k = 1.0 + LATTICE_W_WEB / (math.sqrt(3.0) * s)
    dx = k * 1.5 * s
    dy = k * math.sqrt(3.0) * s
    x_mid = 0.5 * (IN_X0 + IN_X1)
    y_mid = 0.5 * (IN_Y0 + IN_Y1)

    prisms = []
    for i in range(-40, 41):
        cx = x_mid + i * dx
        if cx < IN_X0 - s or cx > IN_X1 + s:
            continue
        for j in range(-40, 41):
            cy = y_mid + (i % 2) * (dy / 2.0) + j * dy
            if cy < IN_Y0 - s or cy > IN_Y1 + s:
                continue
            # Both clip_face and hex_face MUST lie in the same plane (z=0.0) for 2D boolean common!
            inter = hex_face(cx, cy, s, 0.0).common(clip_face)
            if inter.isNull() or not inter.Faces:
                continue
            for cf in inter.Faces:
                if cf.Area < MIN_PIECE_AREA:
                    continue
                c = cf.copy()
                c.translate(V(0, 0, -0.2 - c.BoundBox.ZMin))
                prisms.append(c.extrude(V(0, 0, HEX_THICKNESS + 0.4)))  # z=-0.2..2.2

    cut_done = thinned.cut(Part.makeCompound(prisms))
    assert cut_done.isValid() and len(cut_done.Solids) == 1, f"final solids={len(cut_done.Solids)} valid={cut_done.isValid()}"
    refined = cut_done.removeSplitter()
    new_sh = refined if (refined.isValid() and len(refined.Solids) == 1) else cut_done
    assert new_sh.isValid() and len(new_sh.Solids) == 1

    # ---- Verification ----
    ob, nb = orig.BoundBox, new_sh.BoundBox
    bb_err = max(abs(a - b) for a, b in zip(
        (ob.XMin, ob.YMin, ob.ZMin, ob.XMax, ob.YMax, ob.ZMax),
        (nb.XMin, nb.YMin, nb.ZMin, nb.XMax, nb.YMax, nb.ZMax),
    ))
    assert bb_err < 1e-4, f"bbox changed {bb_err}"

    # All bosses/lugs above z=3.0 100% intact
    boss_lost = bosses_above.cut(new_sh).Volume
    assert boss_lost < 1e-3, f"bosses lost volume {boss_lost}"

    # Original fan ring grooves on outer top margin (y=94.5, radius 39.5 from fan center) are now solid at z=0.3
    for cx, cy in FAN_CENTERS:
        assert new_sh.isInside(V(cx, cy + 39.5, 0.3), 1e-5, True), "ring groove not filled on top margin"

    # 4 fan holes outside window (y=90.75) are completely filled through full 3 mm plate
    for hx in FAN_HOLE_XS:
        for z in (0.2, 1.5, 2.8):
            assert new_sh.isInside(V(hx, 90.75, z), 1e-5, True), f"fan hole not filled at {hx}, {z}"

    # Count open hole faces in cross-section at mid-web z=1.0 inside window
    sec = new_sh.slice(V(0, 0, 1), 1.0)
    fm = Part.makeFace(sec, "Part::FaceMakerBullseye")
    faces = fm.Faces if fm.ShapeType == "Compound" else [fm]
    plate_sec = max(faces, key=lambda f: f.Area)
    inner_holes = [w for w in plate_sec.Wires if not w.isSame(plate_sec.OuterWire)]
    # Filter holes belonging to our window bbox
    win_holes = [w for w in inner_holes if w.BoundBox.XMin >= IN_X0 - 0.01 and w.BoundBox.XMax <= IN_X1 + 0.01
                 and w.BoundBox.YMin >= IN_Y0 - 0.01 and w.BoundBox.YMax <= IN_Y1 + 0.01]
    assert 150 <= len(win_holes) <= 600, f"unexpected window hole count {len(win_holes)}"

    # Thickness check on a web inside window: find point solid at z=1.0 with nearby hole at +-1mm? Use isInside on grid
    web_pt = None
    for xi in range(20, 179):
        for yi in range(16, 88, 1):
            if new_sh.isInside(V(xi, yi, 0.3), 1e-5, True) and new_sh.isInside(V(xi, yi, 1.8), 1e-5, True):
                # confirm it is thin (2mm) region: empty at z=2.5 AND inside window frame interior (away from 1.2mm rim)
                if IN_X0 + 1.5 < xi < IN_X1 - 1.5 and IN_Y0 + 1.5 < yi < IN_Y1 - 1.5:
                    if not new_sh.isInside(V(xi, yi, 2.5), 1e-5, True):
                        # confirm it is a hex web not big solid island: some point within 3mm is a through hole
                        has_nearby_hole = False
                        for dxh in (-2.5, 2.5):
                            for dyh in (-2.5, 2.5):
                                if not new_sh.isInside(V(xi + dxh, yi + dyh, 1.0), 1e-5, True):
                                    has_nearby_hole = True
                        if has_nearby_hole:
                            web_pt = (xi, yi)
                            break
        if web_pt:
            break
    assert web_pt is not None, "Could not find a valid 2.0 mm honeycomb web sample point"

    meta = {
        "design": "no fan mounting positions; single continuous rounded-rectangle honeycomb field in user's red box",
        "red_box_measured_local_xy_mm": [17.81, 13.22, 180.45, 89.06],
        "window_outer_rect_local_xy_mm": [WIN_X0, WIN_Y0, WIN_X1, WIN_Y1],
        "window_outer_corner_r_mm": WIN_R,
        "solid_frame_rim_width_mm": RIM_W,
        "normal_plate_thickness_mm": NORMAL_T,
        "grille_thickness_mm": HEX_THICKNESS,
        "grille_world_z_range_mm": [200.0 - HEX_THICKNESS, 200.0],
        "hex_radius_mm": HEX_RADIUS,
        "hex_across_flats_mm": round(math.sqrt(3.0) * HEX_RADIUS, 3),
        "lattice_web_mm": LATTICE_W_WEB,
        "min_piece_area_mm2": MIN_PIECE_AREA,
        "hex_hole_count_at_midplane": len(win_holes),
        "prism_pieces_cut": len(prisms),
        "fan_holes_removed_count": 8,
        "decorative_ring_grooves_removed_count": 2,
        "bosses_lost_volume_mm3": round(boss_lost, 6),
        "bbox_max_diff_mm": round(bb_err, 6),
        "volume_mm3": round(new_sh.Volume, 3),
        "orig_volume_mm3": round(orig.Volume, 3),
        "solids": len(new_sh.Solids),
        "valid": new_sh.isValid(),
        "web_sample_point_local": list(web_pt),
    }
    return new_sh, meta


# ---------------- Offscreen renderer ----------------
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


def render_scene(items, cam_pos, target, up_hint, W, H, path, bg=(238, 240, 244)):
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
    uu = np.concatenate(us)
    vv_ = np.concatenate(vs)
    uc = (uu.max() + uu.min()) / 2
    vc = (vv_.max() + vv_.min()) / 2
    sc = min(W / ((uu.max() - uu.min()) * 1.10), H / ((vv_.max() - vv_.min()) * 1.10))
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


def draw_section_diagram(path, new_local, orig_local):
    font_path = "C:/Windows/Fonts/msyh.ttc"
    def F(sz):
        return ImageFont.truetype(font_path, sz) if Path(font_path).exists() else ImageFont.load_default()
    W, H = 1800, 1140
    im = Image.new("RGB", (W, H), (247, 249, 252))
    BG = (247, 249, 252)
    d = ImageDraw.Draw(im)
    d.text((50, 22), "无风扇位整片蜂窝顶板剖面对比（沿 y=55 横剖，垂直方向放大显示）", font=F(32), fill=(25, 30, 38))
    xmin, xmax = 2.0, 198.0
    scale_x = 7.6

    def draw_panel(sh, y_title, z_top, title, is_new):
        ox = 150
        z_scale = 85.0
        def px(lx):
            return ox + (lx - xmin) * scale_x
        def py(lz):
            return z_top + lz * z_scale
        d.text((ox, y_title), title, font=F(26), fill=(20, 26, 34))
        sec = sh.slice(V(0, 1, 0), 55.0)
        fsec = Part.makeFace(sec, "Part::FaceMakerBullseye")
        faces = fsec.Faces if fsec.ShapeType == "Compound" else [fsec]
        col_fill = (48, 132, 170) if is_new else (84, 94, 112)
        def wpts(w):
            return [(px(p.x), py(p.z)) for p in w.discretize(Number=60)]
        for f in faces:
            d.polygon(wpts(f.OuterWire), fill=col_fill)
            for w in f.Wires:
                if not w.isSame(f.OuterWire):
                    d.polygon(wpts(w), fill=BG)
        for f in faces:
            op = wpts(f.OuterWire)
            d.line(op + [op[0]], fill=(22, 28, 36), width=2)
            for w in f.Wires:
                if not w.isSame(f.OuterWire):
                    ip = wpts(w)
                    d.line(ip + [ip[0]], fill=(22, 28, 36), width=2)
        d.line([(ox - 15, py(0.0)), (px(xmax) + 15, py(0.0))], fill=(200, 70, 50), width=2)
        d.text((px(150), py(0.0) - 34), "机箱外表面 Z=200.0（平齐）", font=F(21), fill=(190, 55, 40))
        for xx in range(int(ox - 15), int(px(xmax) + 15), 14):
            d.line([(xx, py(3.0)), (xx + 7, py(3.0))], fill=(160, 115, 45), width=2)
        ax = ox - 35
        d.line([(ax, py(0.0)), (ax, py(3.0))], fill=(50, 60, 75), width=3)
        d.text((ax - 92, py(1.5) - 14), "3.0 mm", font=F(21), fill=(50, 60, 75))
        if not is_new:
            d.text((px(62.0), py(1.15)), "原两个圆形风扇大孔 + 风扇孔位", font=F(24), fill=(170, 55, 45))
        else:
            d.text((px(14.0), py(3.25)), "四周安装框保持 3.0 mm；红框内整片蜂窝格栅厚 2.0 mm（底面 Z=198.0）", font=F(21), fill=(20, 90, 125))

    draw_panel(orig_local, 85, 175, "原版 Case_Panel_Top：有风扇位、两个大圆孔、板厚 3.0 mm", False)
    draw_panel(new_local, 565, 655, f"新版 {NEW_KEY}：无风扇孔/无圆环，红框区域一整片蜂窝（2.0 mm 厚）", True)
    im.save(str(path))
    print("Saved section diagram:", path, flush=True)


def main():
    # Close stale docs with same key/path
    for dn, d in list(App.listDocuments().items()):
        if dn.startswith(NEW_KEY) or (d.FileName or "").lower() == str(OUT_PATH).lower() or d.Name == "Case_Panel_Top":
            App.closeDocument(dn)
    sdoc = App.openDocument(str(SRC_PATH))
    body = sdoc.getObject("Case_Panel_Top_Body") or next(
        o for o in sdoc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"
    )
    orig = body.Shape.copy()
    base_color = tuple(body.BaseColor)[:3] if hasattr(body, "BaseColor") else (0.176, 0.18, 0.196)

    new_sh, meta = build_fullhex(orig)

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
    for dn, d in list(App.listDocuments().items()):
        if dn.startswith(NEW_KEY) or (d.FileName or "").lower() == str(OUT_PATH).lower():
            App.closeDocument(dn)

    # Interference check vs visible links.
    # Excluded:
    # - Case_Panel_Top: replaced by this panel (same envelope)
    # - Case_Fans_Noctua_8015: this is a NO-top-fan-position top panel; top fans & their NF_A8_Mount_Screws
    #   (whose heads sit flush on Z=200 where the 8 fan holes used to be) are NOT installed with this panel.
    #   Verified: only NF_A8_Mount_Screws overlapped (115.93 mm^3); fan frames/impellers and all other parts have 0 overlap.
    mdoc = App.openDocument(str(ROOT / "cad" / "final" / "ITX200_MASTER_ASSEMBLY.FCStd"))
    plc = App.Placement(mdoc.getObject("Case_Panel_Top").LinkPlacement)
    overlaps = {}
    w_new = new_sh.copy()
    w_new.Placement = plc.multiply(w_new.Placement)
    for lk in mdoc.Objects:
        if lk.TypeId != "App::Link" or lk.Name in ("Case_Panel_Top", "Case_Fans_Noctua_8015", NEW_KEY) or not lk.Visibility:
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
    App.closeDocument(mdoc.Name)
    meta["overlaps_visible_links_excluding_original_top_and_top_fans_mm3"] = overlaps
    meta["top_8015_fans_should_be_uninstalled_for_this_variant"] = True
    meta["note"] = "无风扇位版本：装配本顶板时顶部两把 8015 风扇不装（原 8 个风扇螺丝孔位已填平改为蜂窝/实板）。排除原顶板与顶扇后，与其余全部可见配件干涉为 0。"
    meta["interference_free"] = not overlaps
    REPORT_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("META:", json.dumps(meta, ensure_ascii=False), flush=True)
    assert not overlaps, f"Interference found: {overlaps}"

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    col_render = (0.36, 0.38, 0.43)
    render_scene([(w_new, col_render)], cam_pos=(-190.0, -60.0, 385.0), target=(50.0, 100.0, 194.0), up_hint=(0, 0, 1),
                 W=1600, H=1050, path=str(PREVIEW_DIR / "top_fullhex_outside_iso.png"))
    render_scene([(w_new, col_render)], cam_pos=(50.0, 100.0, 420.0), target=(50.0, 100.0, 200.0), up_hint=(0, 1, 0),
                 W=1250, H=1950, path=str(PREVIEW_DIR / "top_fullhex_outside_topdown.png"))
    render_scene([(w_new, col_render)], cam_pos=(-175.0, -40.0, 70.0), target=(50.0, 100.0, 196.0), up_hint=(0, 0, 1),
                 W=1600, H=1050, path=str(PREVIEW_DIR / "top_fullhex_inside_iso.png"))

    # Installed on case exterior (shell panels only -> fast)
    shell_keys = ["Case_Panel_Front", "Case_Panel_Rear", "Case_Panel_Left", "Case_Panel_Right", "Case_Panel_Bottom"]
    mdoc2 = App.openDocument(str(ROOT / "cad" / "final" / "ITX200_MASTER_ASSEMBLY.FCStd"))
    links = {o.Name: o for o in mdoc2.Objects if o.TypeId == "App::Link"}
    items_ext = []
    for key in shell_keys:
        lk = links[key]
        for f in lk.LinkedObject.Group:
            if hasattr(f, "Shape") and not f.Shape.isNull() and f.Shape.Solids:
                for s0 in f.Shape.Solids:
                    c = s0.copy()
                    c.Placement = lk.LinkPlacement.multiply(c.Placement)
                    items_ext.append((c, (0.34, 0.36, 0.41)))
    App.closeDocument(mdoc2.Name)
    items_ext.append((w_new, col_render))
    render_scene(items_ext, cam_pos=(-135.0, -110.0, 330.0), target=(50.0, 100.0, 110.0), up_hint=(0, 0, 1),
                 W=1600, H=1300, path=str(PREVIEW_DIR / "top_fullhex_installed_case.png"))

    draw_section_diagram(PREVIEW_DIR / "top_fullhex_section_thickness.png", new_sh, orig)
    print("BUILD_TOP_FULLHEX_OK", flush=True)


try:
    main()
except Exception:
    import traceback
    tb = traceback.format_exc()
    print("FULLHEX_ERR:" + tb, flush=True)
    (ROOT / "references" / "normal_assembly" / "top_panel_fullhex_error.txt").write_text(tb, encoding="utf-8")
    raise
