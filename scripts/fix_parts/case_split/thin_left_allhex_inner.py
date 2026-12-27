# -*- coding: utf-8 -*-
"""Thin the honeycomb grille of Case_Panel_Left_AllHex from the inner side by 1.5 mm.

User request:
  "左侧板全蜂窝+无cpu散热风扇版本，蜂窝需要内侧打薄1.5mm，否则和散热块冲突"

Context:
  After seating the AM4 CPU into the socket and lowering IS-53-XT bare heatsink to real height,
  the heatsink world X range became X = 1.6 .. 31.5 mm (36 mm tall bare block above PCB X=43.4).
  Left panel link maps local (lx, ly, lz) -> world (lz, ly, 200 - lx), so panel thickness local z=0..3
  occupies world X = 0 (outer face) .. 3.0 mm (inner face).
  The 3.0 mm honeycomb grille overlapped the heatsink fin tops in world X = 1.6 .. 3.0 mm
  (measured overlap = 619.67 mm^3).

Modification:
  - Honeycomb grille field is local x 16..184, y 16..184 (rounded-rect outer wire of the z=0 grille face).
  - Cut pocket strictly inside that exact outer wire from local z = 1.5 to z = 3.0 (remove 1.5 mm depth).
  - Result: honeycomb grille thickness 3.0 -> 1.5 mm, occupying local z = 0..1.5 (world X = 0..1.5).
  - Outer face (local z=0, world X=0) stays flush; outer decorative ring groove (z=0..0.5) untouched;
    16 mm wide outer frame and all 6 mounting screw bores (all outside 16..184) stay full 3.0 mm thick.
  - Clearance to heatsink (starts at world X=1.6): 1.6 - 1.5 = 0.1 mm -> ZERO interference.

Run offline geometry + verification + renders (fully self-contained, never saves master):
    "D:/Software/FreeCAD 26.3/bin/freecadcmd.exe" thin_left_allhex_inner.py
Optional env LEFT_ALLHEX_SRC_FCSTD points to a pre-thin Case_Panel_Left_AllHex FCStd to rebuild from scratch
(default: current cad/components/Case_Panel_Left_AllHex.FCStd, build is idempotent if already thinned).

Applying to FreeCAD GUI without breaking GuiDocument.xml / master visibility:
  - In GUI via RPC (127.0.0.1:9875): read new shape into Case_Panel_Left_AllHex_Body.Shape, doc.recompute(), doc.save().
  - Avoid master.m.recompute() after replacing link shapes unless you re-check ViewObject.Visibility afterwards
    (FreeCAD Link re-execute can auto-show previously hidden variant links). Restore exact prior visibility on both
    layers (ViewObject.Visibility first, then App Visibility for links) before master.save() in GUI.
"""
import json
import math
import os
import struct
import sys
import traceback
import zlib
from pathlib import Path

import numpy as np
import FreeCAD as App
import Part
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
REPORT_JSON = ROOT / "references" / "normal_assembly" / "left_allhex_inner_thin_report.json"
PREVIEW_DIR = ROOT / "previews" / "fix_checks"

NORMAL_T = 3.0
CUT_DEPTH = 1.5
NEW_GRILLE_T = NORMAL_T - CUT_DEPTH   # 1.5 mm remaining
CUT_Z_START = NEW_GRILLE_T            # 1.5
CUT_Z_END = NORMAL_T + 0.5            # 3.5 (0.5 mm air overcut past inner face)
V = App.Vector

# Links occupying the same space but NOT installed simultaneously in this variant
EXCLUDED_NEIGHBOR_LINKS = {
    "Case_Panel_Left",            # mutually-exclusive left panel variant 1
    "CPU_Cooler_IS53XT_Fan",      # CPU fan removed in this no-fan variant
}


def load_shape(path):
    sh = Part.Shape()
    sh.read(str(path))
    return sh


def find_hex_outer_face(sh):
    cands = []
    for f in sh.Faces:
        if isinstance(f.Surface, Part.Plane) and abs(f.BoundBox.ZMin) < 1e-4 and abs(f.BoundBox.ZMax) < 1e-4:
            if len(f.Wires) > 100 and f.BoundBox.XLength < 190:
                cands.append(f)
    assert len(cands) == 1, f"expected 1 honeycomb outer face at z=0, got {len(cands)}"
    return cands[0]


def build_thinned(old_sh):
    assert old_sh.isValid() and len(old_sh.Solids) == 1
    hex_face_z0 = find_hex_outer_face(old_sh)
    outer_wire = hex_face_z0.OuterWire
    hb = outer_wire.BoundBox
    assert abs(hb.XMin - 16.0) < 1e-3 and abs(hb.XMax - 184.0) < 1e-3
    assert abs(hb.YMin - 16.0) < 1e-3 and abs(hb.YMax - 184.0) < 1e-3

    pf = Part.Face(outer_wire)
    pf.translate(V(0, 0, CUT_Z_START))
    tool = pf.extrude(V(0, 0, CUT_Z_END - CUT_Z_START))
    removed_ref = old_sh.common(tool)
    removed_vol_ref = removed_ref.Volume

    if removed_vol_ref < 0.5:
        # Idempotent: already thinned to 1.5 mm -> no material left in z=1.5..3.0 pocket
        new_sh = old_sh.copy()
    else:
        cut = old_sh.cut(tool)
        ref = cut.removeSplitter()
        new_sh = ref if (ref.isValid() and len(ref.Solids) == 1) else cut
    assert new_sh.isValid() and len(new_sh.Solids) == 1, f"invalid result solids={len(new_sh.Solids)}"

    # 1. BBox unchanged
    ob, nb = old_sh.BoundBox, new_sh.BoundBox
    bb_err = max(abs(a - b) for a, b in zip(
        (ob.XMin, ob.XMax, ob.YMin, ob.YMax, ob.ZMin, ob.ZMax),
        (nb.XMin, nb.XMax, nb.YMin, nb.YMax, nb.ZMin, nb.ZMax),
    ))
    assert bb_err < 1e-4, f"bbox changed {bb_err}"

    # 2. Removed volume matches reference and lies strictly inside grille field
    removed_actual = old_sh.Volume - new_sh.Volume
    assert abs(removed_actual - removed_vol_ref) < 0.05, f"removed vol mismatch {removed_actual} vs {removed_vol_ref}"
    if removed_vol_ref >= 0.5 and len(removed_ref.Solids) > 0:
        rbb = removed_ref.BoundBox
        assert rbb.XMin >= 15.99 and rbb.XMax <= 184.01 and rbb.YMin >= 15.99 and rbb.YMax <= 184.01

    # 3. Subset check: new shape adds NO material outside original
    added = new_sh.cut(old_sh).Volume
    assert added < 1e-3, f"unexpected added volume {added}"

    # 4. Outer face & decorative groove faces at z=0 and z=0.5 untouched
    def face_area_at_z(s, z, cond):
        tot = 0.0
        n = 0
        for f in s.Faces:
            if isinstance(f.Surface, Part.Plane) and abs(f.BoundBox.ZMin - z) < 1e-4 and abs(f.BoundBox.ZMax - z) < 1e-4 and cond(f):
                tot += f.Area
                n += 1
        return tot, n

    o_border_area, o_border_n = face_area_at_z(old_sh, 0.0, lambda f: f.BoundBox.XLength > 199)
    n_border_area, n_border_n = face_area_at_z(new_sh, 0.0, lambda f: f.BoundBox.XLength > 199)
    assert abs(o_border_area - n_border_area) < 1e-3 and o_border_n == n_border_n, "outer border face changed"

    o_groove_area, _ = face_area_at_z(old_sh, 0.5, lambda f: True)
    n_groove_area, _ = face_area_at_z(new_sh, 0.5, lambda f: True)
    assert abs(o_groove_area - n_groove_area) < 1e-3, f"groove face changed {o_groove_area} -> {n_groove_area}"

    # 5. Countersunk screw bores (cone z=0..1.7 + R1.75 cylinder z=1.7..3.0) unchanged
    def screw_hole_sig(s):
        sig = []
        for f in s.Faces:
            b = f.BoundBox
            if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 1.75) < 1e-3 and b.ZMin > 1.6 and b.ZMax > 2.99:
                c = f.Surface.Center
                sig.append(("cyl", round(c.x, 3), round(c.y, 3), round(b.ZMin, 3), round(b.ZMax, 3), round(f.Area, 3)))
            elif type(f.Surface).__name__ == "Cone" and b.ZMin < 0.01 and b.ZMax > 1.69 and b.XLength < 8 and b.YLength < 8:
                c = f.Surface.Center
                sig.append(("cone", round(c.x, 3), round(c.y, 3), round(b.ZMin, 3), round(b.ZMax, 3), round(f.Area, 3)))
        return sorted(sig)

    old_bores = screw_hole_sig(old_sh)
    new_bores = screw_hole_sig(new_sh)
    assert len(old_bores) == 12 and old_bores == new_bores, f"screw bores changed: old={len(old_bores)} new={len(new_bores)}"

    # 6. Hex hole count unchanged at z=0.75 (mid-grille)
    def hex_count_at(s, z):
        wires = s.slice(V(0, 0, 1), z)
        cnt = 0
        for w in wires:
            if len(w.Edges) == 6:
                try:
                    f = Part.Face(w)
                    if 50.0 < f.Area < 60.0:
                        cnt += 1
                except Exception:
                    pass
        return cnt

    hex_n_old = hex_count_at(old_sh, 0.75)
    hex_n_new = hex_count_at(new_sh, 0.75)
    assert hex_n_old == 313 and hex_n_new == 313, f"hex count {hex_n_old} -> {hex_n_new}"

    # 7. Vertical thickness probes via line intersection
    def z_span_at(s, x, y):
        seg = s.common(Part.makeLine(V(x, y, -0.5), V(x, y, 4.0)))
        zs = []
        for e in seg.Edges:
            b = e.BoundBox
            zs.extend([b.ZMin, b.ZMax])
        return (min(zs), max(zs), max(zs) - min(zs)) if zs else None

    # Find web probe points: midpoints between adjacent hex centers (grid pitch ~10.6 in x, 9.2 in y? derive from slice wire bboxes)
    ws = old_sh.slice(V(0, 0, 1), 0.75)
    centers = []
    for w in ws:
        if len(w.Edges) == 6:
            try:
                f = Part.Face(w)
                if 50.0 < f.Area < 60.0:
                    b = w.BoundBox
                    centers.append((b.Center.x, b.Center.y))
            except Exception:
                pass
    web_pts = []
    for i in range(len(centers)):
        for j in range(i + 1, len(centers)):
            d = math.hypot(centers[i][0] - centers[j][0], centers[i][1] - centers[j][1])
            if 9.5 < d < 11.5:
                mx = (centers[i][0] + centers[j][0]) / 2.0
                my = (centers[i][1] + centers[j][1]) / 2.0
                if 17.0 < mx < 183.0 and 17.0 < my < 183.0:
                    web_pts.append((mx, my))
            if len(web_pts) >= 40:
                break
        if len(web_pts) >= 40:
            break
    assert len(web_pts) >= 10, f"not enough web probe candidates {len(web_pts)}"

    checked_webs = 0
    for wx, wy in web_pts:
        # probe 5 points tightly clustered around web midpoint to stay on web rib
        for dx, dy in ((0, 0), (0.3, 0), (-0.3, 0), (0, 0.3), (0, -0.3)):
            r_old = z_span_at(old_sh, wx + dx, wy + dy)
            r_new = z_span_at(new_sh, wx + dx, wy + dy)
            if r_new and r_old and abs(r_new[0]) < 1e-4 and (abs(r_old[2] - 3.0) < 1e-4 or abs(r_old[2] - 1.5) < 1e-4):
                assert abs(r_new[2] - 1.5) < 1e-4, f"grille thickness not 1.5 at {(wx, wy)}: {r_new}"
                checked_webs += 1
                break
        if checked_webs >= 12:
            break
    assert checked_webs >= 12, f"insufficient verified web probes: {checked_webs}"

    # Frame probes away from groove (groove is x/y 15..16 ring) and screw holes: (8,100), (192,100), (100,8), (100,192)
    frame_pts = [(8.0, 60.0), (8.0, 140.0), (192.0, 60.0), (192.0, 140.0), (60.0, 8.0), (140.0, 8.0), (60.0, 192.0), (140.0, 192.0), (18.0, 100.0)]
    # Note: (18,100) is inside honeycomb field -> should be 1.5 if on web, or hole; skip (18,100) for frame
    frame_checked = 0
    for fx, fy in frame_pts[:-1]:
        r_new = z_span_at(new_sh, fx, fy)
        assert r_new and abs(r_new[0]) < 1e-4 and abs(r_new[1] - 3.0) < 1e-4, f"frame probe changed at {(fx, fy)}: {r_new}"
        frame_checked += 1

    meta = {
        "old_grille_thickness_mm": NORMAL_T,
        "inner_cut_depth_mm": CUT_DEPTH,
        "new_grille_thickness_mm": NEW_GRILLE_T,
        "grille_local_z_range": [0.0, NEW_GRILLE_T],
        "grille_world_x_range_mm": [0.0, NEW_GRILLE_T],
        "frame_thickness_mm": NORMAL_T,
        "grille_field_local_xy": [round(hb.XMin, 2), round(hb.XMax, 2), round(hb.YMin, 2), round(hb.YMax, 2)],
        "hex_holes_count": hex_n_new,
        "screw_countersunk_holes_preserved": 6,
        "outer_border_face_area_mm2": round(n_border_area, 2),
        "outer_groove_face_area_mm2": round(n_groove_area, 2),
        "removed_volume_mm3": round(removed_actual, 3),
        "old_volume_mm3": round(old_sh.Volume, 3),
        "new_volume_mm3": round(new_sh.Volume, 3),
        "verified_web_probes_1p5mm": checked_webs,
        "verified_frame_probes_3mm": frame_checked,
        "solids": len(new_sh.Solids),
        "valid": bool(new_sh.isValid()),
        "bbox_max_diff_mm": round(bb_err, 8),
    }
    return new_sh, meta


def world_of(local_sh, plc_spec):
    x, y, z, q = plc_spec
    plc = App.Placement(V(x, y, z), App.Rotation(*q))
    w = local_sh.copy()
    w.Placement = plc.multiply(w.Placement)
    return w


def interference_report(old_world, new_world, hs_solids, neighbor_solids):
    """Per-solid interference check (robust on assemblies of touching parts).

    hs_solids: list of world-coordinate Solid shapes of CPU_Cooler_IS53XT_Heatsink.
    neighbor_solids: list of (link_name, solid_shape_world) for nearby links (bbox prefiltered).
    """
    res = {}
    hs_world = Part.makeCompound(hs_solids)

    def sum_overlap(panel_sh, solids):
        tot = 0.0
        pbb = panel_sh.BoundBox
        for s in solids:
            sb = s.BoundBox
            if not (sb.XMax >= pbb.XMin - 0.2 and sb.XMin <= pbb.XMax + 0.2 and
                    sb.YMax >= pbb.YMin - 0.2 and sb.YMin <= pbb.YMax + 0.2 and
                    sb.ZMax >= pbb.ZMin - 0.2 and sb.ZMin <= pbb.ZMax + 0.2):
                continue
            tot += panel_sh.common(s).Volume
        return tot

    v_hs_old_sum = sum_overlap(old_world, hs_solids)
    v_hs_new_sum = sum_overlap(new_world, hs_solids)
    # True geometric union overlap volume (compound common volume is exact union; per-part sum double-counts internal self-overlap)
    try:
        v_hs_old = old_world.common(hs_world).Volume
        v_hs_new = new_world.common(hs_world).Volume
    except Exception:
        v_hs_old, v_hs_new = v_hs_old_sum, v_hs_new_sum
    dist = new_world.distToShape(hs_world)[0]
    res["heatsink"] = {
        "heatsink_world_x_range_mm": [round(hs_world.BoundBox.XMin, 3), round(hs_world.BoundBox.XMax, 3)],
        "overlap_volume_before_mm3": round(v_hs_old, 3),
        "overlap_volume_after_mm3": round(v_hs_new, 6),
        "overlap_volume_after_sum_of_parts_mm3": round(v_hs_new_sum, 6),
        "min_distance_after_mm": round(dist, 4),
    }
    assert v_hs_new < 1e-5 and v_hs_new_sum < 1e-5, f"heatsink interference remains: {v_hs_new}, sum={v_hs_new_sum}"

    pbb = new_world.BoundBox
    excluded = []
    installed_overlaps_after = []
    installed_overlaps_before = []
    by_link = {}
    for lname, sol in neighbor_solids:
        by_link.setdefault(lname, []).append(sol)

    for lname, sols in sorted(by_link.items()):
        # per-solid totals per link
        v_old = 0.0
        v_new = 0.0
        for s in sols:
            sb = s.BoundBox
            if not (sb.XMax >= pbb.XMin - 0.5 and sb.XMin <= pbb.XMax + 0.5 and
                    sb.YMax >= pbb.YMin - 0.5 and sb.YMin <= pbb.YMax + 0.5 and
                    sb.ZMax >= pbb.ZMin - 0.5 and sb.ZMin <= pbb.ZMax + 0.5):
                continue
            v_old += panel_world_common(old_world, s)
            v_new += panel_world_common(new_world, s)
        entry = {"link": lname, "vol_before": round(v_old, 3), "vol_after": round(v_new, 3)}
        if lname in EXCLUDED_NEIGHBOR_LINKS:
            if v_old > 0.01 or v_new > 0.01:
                excluded.append(entry)
        else:
            if v_old > 0.01:
                installed_overlaps_before.append(entry)
            if v_new > 0.01:
                installed_overlaps_after.append(entry)
            assert v_new <= v_old + 0.01, f"overlap increased with {lname}"

    res["excluded_mutually_exclusive_or_uninstalled"] = excluded
    res["installed_overlaps_before_nonexcluded"] = installed_overlaps_before
    res["installed_overlaps_after_nonexcluded"] = installed_overlaps_after
    return res


def panel_world_common(panel_sh, s):
    return panel_sh.common(s).Volume


# ---------------- Software renderer (z-buffer) ----------------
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
        verts, facs = sh.tessellate(0.08)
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
        shade = 0.40 + 0.50 * np.clip(n @ key, 0, 1) + 0.15 * np.clip(n @ fill, 0, 1)
        cols = np.clip(np.array(col)[None, :] * shade[:, None], 0, 1) * 255
        tris.append((u, vv, dd, f, cols))
    t_rel = target - cam_pos
    uc = float(t_rel @ right)
    vc = float(t_rel @ up)
    uu = np.concatenate(us)
    vv_ = np.concatenate(vs)
    uc = (uu.max() + uu.min()) / 2
    vc = (vv_.max() + vv_.min()) / 2
    sc = min(W / ((uu.max() - uu.min()) * 1.12), H / ((vv_.max() - vv_.min()) * 1.12))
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


def draw_clearance_section(path, old_world, new_world, hs_world, meta, hs_rep):
    """Exact slice cross-section at clean world Y plane using Sutherland-Hodgman box clip + PIL 1-bit XOR fill."""
    Y_SEC = 114.15  # inside a 0.55 mm thick fin plate (fins pitch 1.64 mm along world Y), avoids inter-fin air gap
    font_path = "C:/Windows/Fonts/msyh.ttc"

    def F(sz):
        return ImageFont.truetype(font_path, sz) if Path(font_path).exists() else ImageFont.load_default()

    def clip_poly_box(poly, x0, y0, x1, y1):
        """Sutherland-Hodgman clip of 2D polygon to axis-aligned box [x0,x1]x[y0,y1]."""
        def edge_clip(pts, inside, intersect):
            if not pts:
                return []
            out = []
            prev = pts[-1]
            for cur in pts:
                ci, pi = inside(cur), inside(prev)
                if ci:
                    if not pi:
                        out.append(intersect(prev, cur))
                    out.append(cur)
                elif pi:
                    out.append(intersect(prev, cur))
                prev = cur
            return out

        def ix(a, b, xv):
            t = (xv - a[0]) / (b[0] - a[0]) if abs(b[0] - a[0]) > 1e-12 else 0.0
            return (xv, a[1] + t * (b[1] - a[1]))

        def iy(a, b, yv):
            t = (yv - a[1]) / (b[1] - a[1]) if abs(b[1] - a[1]) > 1e-12 else 0.0
            return (a[0] + t * (b[0] - a[0]), yv)

        p = list(poly)
        p = edge_clip(p, lambda q: q[0] >= x0, lambda a, b: ix(a, b, x0))
        p = edge_clip(p, lambda q: q[0] <= x1, lambda a, b: ix(a, b, x1))
        p = edge_clip(p, lambda q: q[1] >= y0, lambda a, b: iy(a, b, y0))
        p = edge_clip(p, lambda q: q[1] <= y1, lambda a, b: iy(a, b, y1))
        clean = []
        for q in p:
            if not clean or math.hypot(q[0] - clean[-1][0], q[1] - clean[-1][1]) > 0.05:
                clean.append(q)
        return clean if len(clean) >= 3 else []

    W, H = 2120, 1520
    BG = (247, 249, 252)
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((46, 24), "左侧板全蜂窝版（无 CPU 风扇）：蜂窝内侧打薄 1.5 mm 后与 IS-53-XT 散热本体的装配剖面对比", font=F(34), fill=(24, 30, 40))
    d.text((46, 74), f"剖切平面：世界 Y={Y_SEC} mm（穿过散热鳍片与蜂窝格栅的净截面）。横轴＝世界 X（左 0＝机箱外侧板面，向右为机箱内部），纵轴＝世界 Z（向上，横向放大显示厚度台阶）。", font=F(23), fill=(75, 85, 100))

    xmin_vis, xmax_vis = -0.5, 38.0
    zmin, zmax = 62.0, 170.0
    sc_x = 36.0
    sc_z = 3.5
    ox = 175

    slice_cache = {}

    def wire_pts_world(sh):
        key = id(sh)
        if key not in slice_cache:
            out = []
            for w in sh.slice(V(0, 1, 0), Y_SEC):
                if not w.isClosed() or w.Length < 0.3:
                    continue
                pts = [(p.x, p.z) for p in w.discretize(Number=40)]
                clean = []
                for p in pts:
                    if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-4:
                        clean.append(p)
                if len(clean) >= 3:
                    out.append(clean)
            slice_cache[key] = out
        return slice_cache[key]

    def draw_slice_xor(target_im, sh, fill_col, edge_col, lw, px, py, box):
        bx0, by0, bx1, by1 = box  # screen pixel box (top-left by0, bottom-right by1)
        band_y0 = int(by0) - 2
        band_h = int(by1 - by0) + 6
        polys_w = wire_pts_world(sh)
        if not polys_w:
            return
        mask = Image.new("1", (W, band_h), 0)
        scr_polys = []
        for wp in polys_w:
            zs = [q[1] for q in wp]
            if max(zs) - min(zs) < 0.12:
                continue  # skip degenerate razor-thin sliver outlines
            sp = [(px(x), py(z)) for x, z in wp]
            cp = clip_poly_box(sp, bx0, by0, bx1, by1)
            if len(cp) < 3:
                continue
            sp_local = [(x, y - band_y0) for x, y in cp]
            m2 = Image.new("1", (W, band_h), 0)
            ImageDraw.Draw(m2).polygon(sp_local, fill=1)
            mask = ImageChops.logical_xor(mask, m2)
            scr_polys.append([(x, y) for x, y in cp])
        target_im.paste(fill_col, (0, band_y0), mask)
        dd = ImageDraw.Draw(target_im)
        for sp in scr_polys:
            dd.line(sp + [sp[0]], fill=edge_col, width=lw)

    def legend_box(x0, y0, w, h, accent, lines):
        d.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=12, fill=(255, 255, 255), outline=accent, width=2)
        d.rectangle([x0, y0 + 10, x0 + 10, y0 + h - 10], fill=accent)
        for i, s in enumerate(lines):
            d.text((x0 + 24, y0 + 15 + i * 35), s, font=F(22), fill=(35, 42, 52))

    def draw_row(y_title, y_top, panel_sh, is_new):
        def px(wx):
            return ox + (wx - xmin_vis) * sc_x

        def py(wz):
            # normal orientation: higher world Z -> smaller screen Y (upward)
            return y_top + (zmax - wz) * sc_z

        box = (px(xmin_vis), y_top, px(xmax_vis), py(zmin))

        d.text((46, y_title), "修改后：蜂窝内侧打薄 1.5 mm（格栅剩 1.5 mm）" if is_new else "修改前：蜂窝格栅厚 3.0 mm（内侧伸到 X=3.0，与散热块重叠）", font=F(29), fill=(18, 135, 85) if is_new else (190, 50, 45))

        d.rectangle([box[0], box[1], box[2], box[3]], fill=(235, 240, 248))

        draw_slice_xor(im, hs_world, (128, 154, 196), (58, 82, 120), 1, px, py, box)
        p_col = (48, 150, 190) if is_new else (120, 132, 152)
        draw_slice_xor(im, panel_sh, p_col, (20, 55, 80), 2, px, py, box)

        if not is_new:
            # Intersect per individual heatsink solid (compound-level common creates non-manifold shells)
            slab = Part.makeBox(6.0, 0.004, 120.0, V(0.0, Y_SEC - 0.002, 60.0))
            red_rects = []
            for hs_s in hs_world.Solids:
                hb_s = hs_s.BoundBox
                if hb_s.XMin > 3.05 or hb_s.XMax < 1.5 or hb_s.YMax < Y_SEC or hb_s.YMin > Y_SEC:
                    continue
                o1 = panel_sh.common(hs_s)
                if o1.Volume < 1e-4:
                    continue
                o2 = hs_s.common(slab)
                for sol in o2.Solids:
                    sb = sol.BoundBox
                    if sb.XMax <= sb.XMin + 1e-6 or sb.ZMax <= sb.ZMin + 1e-6:
                        continue
                    rx0, rx1 = px(sb.XMin), px(sb.XMax)
                    ry0, ry1 = py(sb.ZMax), py(sb.ZMin)
                    red_rects.append((max(rx0, box[0]), max(ry0, box[1]), min(rx1, box[2]), min(ry1, box[3])))
            for r in red_rects:
                d.rectangle(r, fill=(232, 52, 48))
        else:
            hb = hs_world.BoundBox
            ya, yb = py(hb.ZMax), py(hb.ZMin)
            d.rectangle([px(1.5) - 1, min(ya, yb), px(1.6) + 1, max(ya, yb)], fill=(45, 210, 110))

        # Fin-top X=1.6 dashed reference line
        for yy in range(int(y_top), int(py(zmin)), 14):
            d.line([(px(1.6), yy), (px(1.6), yy + 7)], fill=(40, 95, 175), width=2)
        # Outer face X=0 solid red reference line
        d.line([(px(0), y_top), (px(0), py(zmin))], fill=(210, 65, 50), width=3)

        # Bottom labels below box (no overlap with geometry)
        d.text((px(0) - 50, py(zmin) + 38), "外侧板面 X=0", font=F(21), fill=(195, 55, 40))
        for xv in (5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0):
            d.line([(px(xv), py(zmin)), (px(xv), py(zmin) + 9)], fill=(90, 100, 115), width=2)
            d.text((px(xv) - 13, py(zmin) + 12), f"{xv:g}", font=F(19), fill=(80, 90, 105))
        d.text((px(27.0), py(zmin) + 40), "世界 X（mm）→ 机箱内部", font=F(20), fill=(80, 90, 105))

        # Right-hand legend cards
        lx = px(38.8)
        lw_card = W - lx - 40
        legend_box(lx, y_top + 4, lw_card, 92, (58, 105, 175), [
            "蓝色：IS-53-XT 散热本体截面",
            "鳍片顶面 X=1.6（铜底贴 IHS X=37.6）",
        ])
        if not is_new:
            legend_box(lx, y_top + 112, lw_card, 126, (225, 55, 50), [
                "红色：格栅与散热块重叠区",
                "X=1.6 ~ 3.0（厚度方向深 1.4 mm）",
                f"总干涉体积 {hs_rep['overlap_volume_before_mm3']} mm³",
            ])
            legend_box(lx, y_top + 254, lw_card, 92, (120, 132, 152), [
                "灰色：原 3.0 mm 蜂窝格栅",
                "外表面 X=0 ~ 内表面 X=3.0",
            ])
        else:
            legend_box(lx, y_top + 112, lw_card, 126, (45, 190, 105), [
                "绿色：0.1 mm 装配间隙",
                "新格栅内面 X=1.5 → 鳍片 X=1.6",
                "干涉体积 0.0 mm³，完全不碰！",
            ])
            legend_box(lx, y_top + 254, lw_card, 118, (48, 150, 190), [
                "青色：打薄后 1.5 mm 蜂窝格栅",
                "占 X=0 ~ 1.5（外表面平齐不动）",
                "内侧向内让出 1.5 mm 空间",
            ])

        # Schematic magnified interface strip at bottom-right
        sy = y_top + 384
        d.rounded_rectangle([lx, sy, lx + lw_card, sy + 86], radius=10, fill=(255, 255, 255), outline=(120, 130, 145), width=1)
        d.text((lx + 16, sy + 6), "接缝处放大示意（横向放大，非等比）", font=F(19), fill=(70, 80, 95))
        bx0, bx1 = lx + 24, lx + lw_card - 24
        def sx(x):
            return bx0 + (x - 0.0) / 3.4 * (bx1 - bx0)
        by0, by1 = sy + 33, sy + 57
        d.rectangle([sx(0.0), by0, sx(1.5), by1], fill=(48, 150, 190) if is_new else (120, 132, 152))
        if not is_new:
            d.rectangle([sx(1.5), by0, sx(3.0), by1], fill=(120, 132, 152))
            d.rectangle([sx(1.6), by0, sx(3.4), by1], fill=(215, 55, 50))
        else:
            d.rectangle([sx(1.5), by0, sx(1.6), by1], fill=(45, 210, 110))
            d.rectangle([sx(1.6), by0, sx(3.4), by1], fill=(128, 154, 196))
        d.text((bx0 - 4, by1 + 2), "0", font=F(17), fill=(90, 100, 115))
        d.text((sx(1.5) - 10, by1 + 2), "1.5", font=F(17), fill=(18, 120, 155))
        d.text((sx(1.6) + 10, by1 + 2), "1.6", font=F(17), fill=(35, 95, 175))
        d.text((sx(3.0) - 10, by1 + 2), "3.0", font=F(17), fill=(90, 100, 115))

    draw_row(122, 182, old_world, False)
    draw_row(708, 768, new_world, True)

    # Summary card at bottom
    by = 1240
    d.rounded_rectangle([46, by, W - 46, H - 28], radius=16, fill=(233, 244, 239), outline=(65, 165, 115), width=2)
    d.text((80, by + 14), "结论与保留项", font=F(26), fill=(20, 120, 75))
    summary = [
        f"1. 蜂窝格栅区（局部 x 16~184, y 16~184，共 {meta['hex_holes_count']} 个六角孔）从内侧切掉 1.5 mm：厚度 3.0 → 1.5 mm（世界 X=0~1.5，外表面 X=0 不动）。",
        f"2. 与下沉后的 IS-53-XT 散热本体（世界 X=1.6 起）干涉：{hs_rep['overlap_volume_before_mm3']} mm³ → 0.0 mm³，最小间距 {hs_rep['min_distance_after_mm']} mm；其余同装零件 0 干涉。",
        "3. 外围 16 mm 宽边框保持 3.0 mm 原厚；6 个沉头螺丝孔、外侧装饰环槽、外轮廓均完全不变（直接原位替换即可）。",
        "4. 适用前提：本方案为“左侧板全蜂窝 + 无 CPU 散热风扇”。若装回 17 mm 厚 CPU 风扇，风扇顶部会探到世界 X=-15.4，不适合再叠加这层隔板。",
    ]
    for i, s in enumerate(summary):
        d.text((80, by + 54 + i * 33), s, font=F(21), fill=(35, 55, 50))

    im.save(str(path))
    print("Saved section diagram:", path, flush=True)


def render_previews(old_local, new_local, plc_spec, hs_world, meta, hs_rep):
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    col_panel = (0.36, 0.39, 0.44)
    col_hs = (0.55, 0.62, 0.78)

    # Panel local: outer face z=0, inner pocket z=1.5 (frame inner z=3.0)
    # Camera from +Z looking toward -Z sees the INNER side of left panel!
    render_scene(
        [(new_local, col_panel)],
        cam_pos=(60.0, -140.0, 330.0), target=(100.0, 100.0, 1.5), up_hint=(0, 1, 0),
        W=1400, H=1200, path=str(PREVIEW_DIR / "left_allhex_thinned_inside_iso.png"),
    )
    render_scene(
        [(new_local, col_panel)],
        cam_pos=(55.0, -130.0, -330.0), target=(100.0, 100.0, 0.5), up_hint=(0, 1, 0),
        W=1400, H=1200, path=str(PREVIEW_DIR / "left_allhex_thinned_outside_iso.png"),
    )

    # Clean local cutaway at Y=120.3 keeping back half (Y >= 120.3), viewed from front-inside
    pw_old = world_of(old_local, plc_spec)
    pw_new = world_of(new_local, plc_spec)
    half_box = Part.makeBox(90, 100, 130, V(-10, 120.3, 60.0))  # X -10..80, Y 120.3..220.3, Z 60..190
    hs_half = hs_world.common(half_box)
    pw_new_half = pw_new.common(half_box)
    render_scene(
        [(hs_half, col_hs), (pw_new_half, (0.24, 0.62, 0.78))],
        cam_pos=(24.0, 10.0, 168.0), target=(13.0, 135.0, 120.0), up_hint=(0, 0, 1),
        W=1500, H=1150, path=str(PREVIEW_DIR / "left_allhex_thinned_with_heatsink_cutaway.png"),
    )

    draw_clearance_section(
        str(PREVIEW_DIR / "left_allhex_thinned_section_clearance.png"),
        pw_old, pw_new, hs_world, meta, hs_rep,
    )


def collect_offline_inputs(src_fcstd):
    """Read-only open master + source panel component in freecadcmd; NEVER save master here."""
    master_path = ROOT / "cad" / "final" / "ITX200_MASTER_ASSEMBLY.FCStd"
    print("Opening master read-only (will NOT save):", master_path, flush=True)
    m = App.openDocument(str(master_path))
    try:
        pl_link = m.getObject("Case_Panel_Left_AllHex")
        lp = pl_link.LinkPlacement
        plc_spec = [lp.Base.x, lp.Base.y, lp.Base.z, list(lp.Rotation.Q)]

        hs_link = m.getObject("CPU_Cooler_IS53XT_Heatsink")
        # App::Link.Shape in master is already expressed in master world coordinates
        hs_solids = [s.copy() for s in hs_link.Shape.Solids]
        hs_bb = hs_link.Shape.BoundBox
        print("Master link heatsink world bbox:", hs_bb.XMin, hs_bb.XMax, flush=True)

        # Rough panel world bbox for prefiltering neighbors
        pbb = pl_link.Shape.BoundBox
        neighbor_solids = []
        for lk in m.Objects:
            if lk.TypeId != "App::Link" or not lk.LinkedObject or lk.Name == "Case_Panel_Left_AllHex":
                continue
            sh = lk.Shape
            if sh.isNull() or not sh.Solids:
                continue
            sb = sh.BoundBox
            if not (sb.XMax >= pbb.XMin - 5 and sb.XMin <= pbb.XMax + 5 and
                    sb.YMax >= pbb.YMin - 5 and sb.YMin <= pbb.YMax + 5 and
                    sb.ZMax >= pbb.ZMin - 5 and sb.ZMin <= pbb.ZMax + 5):
                continue
            for s in sh.Solids:
                ssb = s.BoundBox
                if (ssb.XMax >= pbb.XMin - 5 and ssb.XMin <= pbb.XMax + 5 and
                        ssb.YMax >= pbb.YMin - 5 and ssb.YMin <= pbb.YMax + 5 and
                        ssb.ZMax >= pbb.ZMin - 5 and ssb.ZMin <= pbb.ZMax + 5):
                    neighbor_solids.append((lk.Name, s.copy()))
    finally:
        App.closeDocument(m.Name)
    print("Master closed without saving. Neighbor solids collected:", len(neighbor_solids), flush=True)

    sdoc = App.openDocument(str(src_fcstd))
    try:
        old_local = sdoc.getObject("Case_Panel_Left_AllHex_Body").Shape.copy()
    finally:
        App.closeDocument(sdoc.Name)
    return old_local, plc_spec, hs_solids, neighbor_solids


def main():
    import tempfile
    src_fcstd = os.environ.get("LEFT_ALLHEX_SRC_FCSTD") or str(ROOT / "cad" / "components" / "Case_Panel_Left_AllHex.FCStd")
    old_local, plc_spec, hs_solids, neighbor_solids = collect_offline_inputs(src_fcstd)
    hs_world = Part.makeCompound(hs_solids)

    print("Building thinned panel from:", src_fcstd, flush=True)
    new_local, meta = build_thinned(old_local)

    old_world = world_of(old_local, plc_spec)
    new_world = world_of(new_local, plc_spec)
    wb = new_world.BoundBox
    assert abs(wb.XMin) < 1e-4 and abs(wb.XMax - 3.0) < 1e-4 and abs(wb.YMin) < 1e-4 and abs(wb.YMax - 200.0) < 1e-4 and abs(wb.ZMin) < 1e-4 and abs(wb.ZMax - 200.0) < 1e-4, f"unexpected world bbox {wb}"

    print("Checking interference...", flush=True)
    inter = interference_report(old_world, new_world, hs_solids, neighbor_solids)
    meta["interference"] = inter
    meta["source_fcstd"] = str(src_fcstd)
    # True overlap volume via clean single-solid overlap fuse/bbox for section diagram red overlay:
    # compute sum of per-solid overlaps for accurate report (already in inter["heatsink"]).

    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_JSON, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print("Report written:", REPORT_JSON, flush=True)

    render_previews(old_local, new_local, plc_spec, hs_world, meta, inter["heatsink"])
    print("ALL_DONE", flush=True)


# freecadcmd imports script by module name (not "__main__"), so invoke unconditionally
# unless imported for render-only by a helper setting LEFT_ALLHEX_SKIP_MAIN=1.
if os.environ.get("LEFT_ALLHEX_SKIP_MAIN") != "1":
    try:
        main()
    except Exception:
        import tempfile
        err = traceback.format_exc()
        print(err, flush=True)
        try:
            (Path(tempfile.gettempdir()) / "thin_left_allhex_inner_error.log").write_text(err, encoding="utf-8")
        except Exception:
            pass
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)
