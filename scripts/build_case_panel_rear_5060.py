# -*- coding: utf-8 -*-
"""
Single source-of-truth parametric builder for AC_DC rear panel variant:
  cad/components/Case_Panel_Rear_5060.FCStd

Pure analytic CSG - NO copying of original body, NO hole-filler plugs, NO feature-shaped cut patches.
Edit PARAMS below and run this single file for future changes.

Outer profile (world Y-Z cross-section, extruded along world X, then expressed in component local):
- Outer flat plane at world Y = 200.0, flat from world Z = 10.0 to Z = 190.0.
- Exact coaxial R10 rolled outer rims matching chassis Case_Panel_Top / Case_Panel_Bottom R10 cylinders:
    Top R10 arc center (world Y=190.0, world Z=190.0), R=10.0, from (Y=200, Z=190) to (Y=197.141414, Z=197.0)
    Bottom R10 arc center (world Y=190.0, world Z=10.0), R=10.0, from (Y=197.141414, Z=3.0) to (Y=200, Z=10.0)
  Square inner corners (no bevel): inner plate face at world Y = 195.2 runs the full Z 3.0..197.0,
  so the rear panel butts flush onto the Case_Panel_Top / Case_Panel_Bottom inner faces (Z=197 / Z=3).
- IO inner thinned counterbore pocket on inner side leaving 1.0 mm IO side ledges (floor at world Y=199.0).
- Clean GPU tail inner relief pocket (floor at world Y=197.05, outer skin 2.95 mm, clears GPU tail Y<=196.9).
- 2 clean rounded-rectangle through windows:
    1) Motherboard rear I/O window: X 5.10..49.90, Z 23.37..182.12, r=1.0
    2) GPU full bracket/ports/slot window: X 59.00..96.30, Z 22.30..143.70, r=1.5
       (encloses GPU bracket X 59.5..95.8 Z 23.3..143.2, bottom foot Z 22.6 and bracket screws)
- PSU IEC C14 (DB-14-F1) rear inlet opening at world center (X=75.30, Z=166.50):
  27.50 x 31.50 R2.00 through cutout + 2 x Ø3.50 through holes at 36.00 mm spacing (X=57.30, 93.30; Z=166.50).
  Outer plane has 1 face with 6 wires (1 outer perimeter + 2 windows + 1 C14 cutout + 2 C14 holes).
- 7 hidden inner mounting bosses (corner + midplate-rear) with r2.1 M3x5.7 heat-set insert pilot bores:
  INS02 (X-rail @Z191), INS03 (X-rail @Z15), INS10 (Y190.45/Z175), INS11 (Y190.45/Z162),
  INS17 (X19.5/Z189), INS20 (X19.5/Z11.5), INS23 (X94.4/Z177).
- 2 inner C14 fixing bosses flush at mouth Y=185.70 (merged with INS10/INS11/INS23), r2.10 pilot bores
  6.30 mm deep (Y 185.70..192.00) + Ø3.50 screw clearance through panel, avoiding MidplateRear (X<=55.0).

Component local convention: local x = worldZ - 200, local y = -worldX, local z = 200 - worldY (identity local placement).
Run inside FreeCAD via exec/MCP or freecadcmd; updates the linked component body in place to preserve master links.
"""

import os
import sys
import json
import math
import time
import FreeCAD as App
import Part

V = App.Vector

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")) if "__file__" in globals() else r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
if not os.path.isdir(os.path.join(BASE, "cad")):
    BASE = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"

NEW_FCSTD = os.path.join(BASE, "cad", "components", "Case_Panel_Rear_5060.FCStd")
MASTER_FCSTD = os.path.join(BASE, "cad", "final", "AC_DC_Full_Hight_GPU.FCStd")
VALIDATION_JSON = os.path.join(BASE, "references", "normal_assembly", "ac_dc_rear_panel_5060_validation.json")

PARAMS = {
    # Outer profile in component local coords (local x = worldZ - 200, local z = 200 - worldY)
    "local_x_min": -197.0,          # world Z = 3.0
    "local_x_max": -3.0,            # world Z = 197.0
    "local_y_min": -97.35,          # world X = 97.35
    "local_y_max": -3.15,           # world X = 3.15
    "rim_radius": 10.0,             # R10 coaxial with case top/bottom outer rolls (centers world Y=190, Z=10/190)
    "inner_plate_local_z": 4.8,     # inner flat face local z = 4.8 (world Y = 195.2); outer flat face local z = 0 (world Y = 200)
    "windows": [                    # (world_x0, world_x1, world_z0, world_z1, corner_radius)
        (5.10, 49.90, 23.37, 182.12, 0.0),     # Motherboard I/O window (sharp rectangular like original, clears shield corners)
        (59.00, 96.30, 22.30, 143.70, 1.5),    # GPU full bracket / ports / vent window
    ],
    # Inner-side rectangular blind pockets (world X bounds, world Z bounds, floor world Y). Only remove inner material.
    "io_inner_pocket": (3.05, 52.20, 23.20, 182.30, 199.00),   # leaves 1.0 mm IO ledge skin (world Y 199.0..200.0)
    "gpu_inner_pocket": (55.30, 96.40, 4.20, 129.00, 197.05),  # outer skin Y 197.05..200.0 (2.95 mm), clears GPU tail Y<=196.9
    # DB-14-F1 C14 inlet in AC_DC_Full_Hight_GPU: link Placement Pos=(75.3, 200, 150), local X -> -X, Y -> -Y, Z -> +Z
    "c14_cutout": (61.55, 89.05, 150.75, 182.25, 2.0),   # 27.50 x 31.50 R2.00, world X/Z bounds, cut Y 182..202
    "c14_holes_xz": [(57.30, 166.50), (93.30, 166.50)],  # 36.00 mm spacing on Z=166.50
    "c14_hole_r": 1.75,                                # Ø3.50 panel through hole
    # (box_x0, box_x1, box_y0, box_y1, box_z0, box_z1, bore_x, bore_z) in world coords
    "c14_bosses": [
        (55.40, 62.50, 185.70, 195.20, 161.00, 171.00, 57.30, 166.50),  # left: clears MidplateRear X<=55.0, merges INS10/11
        (88.00, 97.30, 185.70, 195.20, 161.00, 172.00, 93.30, 166.50),  # right: merges INS23, clears right panel X>=97.5
    ],
    "c14_insert_bore_r": 2.10,                         # Ø4.20 pilot for M3x5.7 heat-set insert
    "c14_insert_bore_top_y": 192.00,                   # 192.00 - 185.70 = 6.30 mm blind pocket depth
    # GPU bracket retainer block on OUTER rear face (block back Y=200.0): M3x8 countersunk screws from INSIDE (+Y)
    # Inner pocket floor Y=197.05, 90deg countersink Ø6.90 -> Ø3.50 depth 1.70 (Y 197.05..198.75), Ø3.50 through to Y=200.0
    "gpu_retainer_holes_xz": [(63.30, 16.40), (90.50, 16.40)],
    # Rear-panel hidden corner / midplate mounting bosses: boss boxes in world coords, bore axis/position.
    # (box_x0, box_x1, box_y0, box_y1, box_z0, box_z1, bore_axis, bore_cross, bore_z, bore_r, bore_s0, bore_s1)
    # bore_axis "X": bore_cross = world Y; "Y": bore_cross = world X.
    # Restores the 7 bosses that hold the 7 rear-corner / midplate inserts (INS02/03/10/11/17/20/23).
    "corner_bosses": [
        (3.20, 11.50, 187.70, 195.20, 185.50, 196.50, "X", 191.45, 191.0, 2.10, 3.00, 9.50),     # INS02 lid/left rail
        (3.20, 11.50, 187.70, 195.20, 9.50, 20.50, "X", 191.45, 15.0, 2.10, 3.00, 9.50),        # INS03 lid/left rail
        (55.20, 63.60, 185.70, 195.20, 170.00, 180.00, "X", 190.45, 175.0, 2.10, 55.00, 61.50),  # INS10 midplate-rear above boss
        (55.20, 63.60, 185.70, 195.20, 157.00, 167.00, "X", 190.45, 162.0, 2.10, 55.00, 61.50),  # INS11 midplate-rear above boss
        (12.00, 27.00, 186.20, 195.20, 184.00, 194.00, "Y", 19.50, 189.0, 2.10, 186.00, 192.50),  # INS17 corner BL top
        (12.00, 27.00, 186.20, 195.20, 6.50, 16.50, "Y", 19.50, 11.5, 2.10, 186.00, 192.50),     # INS20 corner BL bottom
        (89.00, 97.30, 185.70, 195.20, 171.50, 182.50, "X", 190.45, 177.0, 2.10, 91.00, 97.40),  # INS23 corner BR
    ],
}


def _placed(sh, pl):
    s = sh.copy()
    s.Placement = pl.multiply(s.Placement)
    return s


def _save(doc):
    import sys
    sdir = os.path.dirname(os.path.abspath(__file__))
    if sdir not in sys.path:
        sys.path.insert(0, sdir)
    import assembly_visibility as av
    av.save_preserving_view(doc)


def build_profile_slab_local(p):
    lx0, lx1 = p["local_x_min"], p["local_x_max"]
    ly0, ly1 = p["local_y_min"], p["local_y_max"]
    r = p["rim_radius"]
    lz_out = 0.0
    lz_in = p["inner_plate_local_z"]

    # Exact coaxial R10 arc centers at (local x = lx0 + (r - offset_x), local z = r):
    # Original coaxial geometry: arc centers local x = lx0 + 7.0? No: centers must map to world (Y=190, Z=10/190):
    # world Z = 10 -> local x = 10 - 200 = -190 = lx0 + 7; world Z = 190 -> local x = 190 - 200 = -10 = lx1 - 7.
    # World Y = 190 -> local z = 10. Arc tangent to outer face local z=0 at local x = center_x (bottom of circle), radius r.
    # 45-ish inner bevel end on circle at local x = center_x ± 7 (since sqrt(100 - 7^2) = sqrt(51)), end local z = 10 - sqrt(r^2 - 49) for r=10.
    dx = 0.7 * r  # 7.0 for r=10 -> exact original coaxial endpoints (world Z 10 / 190 flat face endpoints)
    c_r = lx1 - dx   # -10 -> world Z = 190.0
    c_l = lx0 + dx   # -190 -> world Z = 10.0
    cz = lz_out + r  # local z = 10 -> world Y = 190.0
    a0 = -math.pi / 2.0
    # End point on circle with x = c_r + dx, z = cz - sqrt(r^2 - dx^2)
    dz = math.sqrt(r * r - dx * dx)
    a1 = math.atan2(-dz, dx)

    def P(lx, lz):
        return V(lx, ly0, lz)

    pa0 = P(c_r + r * math.cos(a0), cz + r * math.sin(a0))
    pam = P(c_r + r * math.cos(0.5 * (a0 + a1)), cz + r * math.sin(0.5 * (a0 + a1)))
    pa1 = P(c_r + r * math.cos(a1), cz + r * math.sin(a1))
    assert abs(pa0.x - (lx1 - dx)) < 1e-6 and abs(pa0.z - lz_out) < 1e-6

    b2 = math.atan2(-dz, -dx)  # left arc end angle around center (c_l, cz): vector (-dx, -dz)
    b3 = -math.pi / 2.0
    # traverse left arc from angle b2 (~ -2.353 rad) to b3 (-pi/2): midpoint angle average works since b2 < b3? b2 = atan2(-7.14, -7) ≈ -2.353 (> -pi = -3.14, < -pi/2 = -1.57) -> yes b2 < b3
    am2 = 0.5 * (b2 + b3)
    pb0 = P(c_l + r * math.cos(b2), cz + r * math.sin(b2))
    pbm = P(c_l + r * math.cos(am2), cz + r * math.sin(am2))
    pb1 = P(c_l + r * math.cos(b3), cz + r * math.sin(b3))

    # Square inner corners: straight walls from the arc ends down to inner plane lz_in
    # (local x = pa1.x -> world Z 197.0, local x = pb0.x -> world Z 3.0; removes the old 45-deg bevels)
    ix_r = pa1.x
    ix_l = pb0.x

    edges = [
        Part.makeLine(P(c_l, lz_out), pa0),
        Part.Arc(pa0, pam, pa1).toShape(),
        Part.makeLine(pa1, P(ix_r, lz_in)),
        Part.makeLine(P(ix_r, lz_in), P(ix_l, lz_in)),
        Part.makeLine(P(ix_l, lz_in), pb0),
        Part.Arc(pb0, pbm, pb1).toShape(),
    ]
    # Connect pb1 (local x = c_l = lx0 + dx = -190) back to P(c_l, lz_out) via outer flat line P(c_l) -> P(c_r):
    wire = Part.Wire(edges)
    assert wire.isClosed() and Part.Face(wire).isValid(), "outer profile wire not closed/valid"
    return Part.Face(wire).extrude(V(0, ly1 - ly0, 0))


def _local_box_from_world(x0, x1, y0w, y1w, z0, z1, r, inv_pl):
    pts = [inv_pl.multVec(V(x, y, z)) for x in (x0, x1) for y in (y0w, y1w) for z in (z0, z1)]
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    bx = Part.makeBox(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), V(min(xs), min(ys), min(zs)))
    if r > 0:
        ze = [e for e in bx.Edges if e.BoundBox.ZLength > 0.2 and e.BoundBox.XLength < 1e-3 and e.BoundBox.YLength < 1e-3]
        assert len(ze) == 4
        return bx.makeFillet(r, ze)
    return bx


def build_shape_local(p, inv_pl):
    work = build_profile_slab_local(p)

    for (x0, x1, z0, z1, fy) in (p["io_inner_pocket"], p["gpu_inner_pocket"]):
        # Cut inner material from local z of floor (200 - fy) upward to above inner face -> leaves skin at local z in [0, 200-fy]
        lz_floor = 200.0 - fy
        lxs = [inv_pl.multVec(V(x, 195.0, z)).x for x in (x0, x1) for z in (z0, z1)]
        lys = [inv_pl.multVec(V(x, 195.0, z)).y for x in (x0, x1) for z in (z0, z1)]
        pocket = Part.makeBox(max(lxs) - min(lxs), max(lys) - min(lys), 20.0, V(min(lxs), min(lys), lz_floor))
        work = work.cut(pocket)

    for (x0, x1, z0, z1, r) in p["windows"]:
        work = work.cut(_local_box_from_world(x0, x1, 190.0, 202.0, z0, z1, r, inv_pl))

    # Fuse the hidden corner / midplate mounting bosses (world-coord boxes with r2.1 insert pilot bores),
    # then cut the bores so inserts sit inside with 0 overlap.
    bosses = []
    for (bx0, bx1, by0, by1, bz0, bz1, axis, bc0, bz, br, bs0, bs1) in p.get("corner_bosses", []):
        bosses.append(_local_box_from_world(bx0, bx1, by0, by1, bz0, bz1, 0.0, inv_pl))
    for (bx0, bx1, by0, by1, bz0, bz1, bcx, bcz) in p.get("c14_bosses", []):
        bosses.append(_local_box_from_world(bx0, bx1, by0, by1, bz0, bz1, 0.0, inv_pl))
    if bosses:
        work = work.fuse(Part.makeCompound(bosses))
    for (bx0, bx1, by0, by1, bz0, bz1, axis, bc0, bz, br, bs0, bs1) in p.get("corner_bosses", []):
        if axis == "X":
            p0 = inv_pl.multVec(V(bs0, bc0, bz))
            p1 = inv_pl.multVec(V(bs1, bc0, bz))
        else:
            p0 = inv_pl.multVec(V(bc0, bs0, bz))
            p1 = inv_pl.multVec(V(bc0, bs1, bz))
        dvec = p1 - p0
        bore = Part.makeCylinder(br, dvec.Length, p0, dvec)
        work = work.cut(bore)

    if p.get("c14_cutout") is not None:
        cx0, cx1, cz0, cz1, cr = p["c14_cutout"]
        work = work.cut(_local_box_from_world(cx0, cx1, 182.0, 202.0, cz0, cz1, cr, inv_pl))
        hr = p.get("c14_hole_r", 1.75)
        br = p.get("c14_insert_bore_r", 2.10)
        btop = p.get("c14_insert_bore_top_y", 192.0)
        for (hx, hz) in p["c14_holes_xz"]:
            p0, p1 = inv_pl.multVec(V(hx, 185.40, hz)), inv_pl.multVec(V(hx, btop, hz))
            dvec = p1 - p0
            work = work.cut(Part.makeCylinder(br, dvec.Length, p0, dvec))
            q0, q1 = inv_pl.multVec(V(hx, btop - 0.5, hz)), inv_pl.multVec(V(hx, 201.0, hz))
            qvec = q1 - q0
            work = work.cut(Part.makeCylinder(hr, qvec.Length, q0, qvec))

    for (hx, hz) in p.get("gpu_retainer_holes_xz", []):
        dir_y = inv_pl.Rotation.multVec(V(0, 1, 0))
        q0, q1 = inv_pl.multVec(V(hx, 196.5, hz)), inv_pl.multVec(V(hx, 201.0, hz))
        qvec = q1 - q0
        work = work.cut(Part.makeCylinder(1.75, qvec.Length, q0, qvec))
        c0 = inv_pl.multVec(V(hx, 197.0, hz))
        work = work.cut(Part.makeCone(3.50, 1.75, 1.75, c0, dir_y))

    work = work.removeSplitter()
    sols = [s for s in work.Solids if s.Volume > 1e-3]
    assert len(sols) == 1 and sols[0].isValid(), ("parametric rear solids", len(sols))
    return sols[0]


def main():
    t0 = time.time()
    if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import assembly_visibility as av
    m = App.getDocument("AC_DC_Full_Hight_GPU") if "AC_DC_Full_Hight_GPU" in App.listDocuments() else App.openDocument(MASTER_FCSTD)
    entry_vis = av.capture_visibility(m)
    rlk = m.getObject("Case_Panel_Rear")
    rpl = App.Placement(rlk.LinkPlacement) if rlk is not None else App.Placement(V(0, 200, 200), App.Rotation(0, -90, -270))
    inv_rpl = rpl.inverse()

    final_l = build_shape_local(PARAMS, inv_rpl)

    rd = rlk.LinkedObject.Document if rlk is not None else None
    if rd is None:
        for d in App.listDocuments().values():
            if os.path.normcase(getattr(d, "FileName", "") or "") == os.path.normcase(NEW_FCSTD):
                rd = d
                break
    body_obj = rd.getObject("Case_Panel_Rear_Body")
    body_obj.Placement = App.Placement()
    body_obj.Shape = final_l
    body_obj.Placement = App.Placement()
    body_obj.Label = "Case_Panel_Rear_Body（同轴 R10 外框 · I/O 打薄台阶 · 显卡窗 · C14 开口与热熔螺母固定块 · 挡板块沉头孔）"
    col = (0.447, 0.475, 0.502)
    if body_obj.ViewObject is not None:
        mat = body_obj.ViewObject.ShapeAppearance[0] if len(body_obj.ViewObject.ShapeAppearance) else App.Material()
        body_obj.ViewObject.ShapeColor = col
        body_obj.ViewObject.ShapeAppearance = [mat] * len(final_l.Faces)
        body_obj.ViewObject.DiffuseColor = [col] * len(final_l.Faces)
    rd.recompute()
    _save(rd)

    av.apply_visibility(m, entry_vis)
    m.recompute()
    _save(m)

    # Verification: strict >0.01 mm3 overlap across all non-variant links (including standard hidden panels)
    skip = {"Case_Panel_Rear", "Case_Panel_Left_AllHex", "Case_Panel_Right_AllHex", "Case_Panel_Top_AllHex", "Case_Panel_Top_FullHex", "Case_Fans_Noctua_8015_Alt", "CPU_Cooler_IS53XT_Fan"}
    rw_check = _placed(final_l, rpl)
    hits = []
    pairs = 0
    for lk in m.Objects:
        if lk.TypeId != "App::Link" or not lk.LinkedObject or lk.LinkedObject.Document is None or lk.Name in skip:
            continue
        lsh = lk.Shape
        if lsh.isNull():
            continue
        for s in lsh.Solids:
            b = s.BoundBox
            if b.YMax < 179.0 or b.YMin > 201.5:
                continue
            rb = rw_check.BoundBox
            if b.XMax < rb.XMin or b.XMin > rb.XMax or b.ZMax < rb.ZMin or b.ZMin > rb.ZMax:
                continue
            pairs += 1
            c = s.common(rw_check)
            if c.Volume > 0.01:
                hits.append((lk.Name, round(c.Volume, 4)))

    # Coaxial check: verify R10 outer cylindrical faces have world centers at Y=190, Z=190 and Y=190, Z=10 (same as Top/Bottom)
    rw = _placed(final_l, rpl)
    coax_r10 = []
    for f in rw.Faces:
        s = f.Surface
        if isinstance(s, Part.Cylinder) and abs(s.Radius - 10.0) < 1e-3 and abs(s.Axis.x) > 0.99:
            pc = f.Curve.Center if False else s.Center
            # s.Center is already world since rw has placement rpl applied? For TopoShape Face.Surface, use f.Surface.Center of placed face:
            ps = s.Center
            coax_r10.append((round(ps.y, 3), round(ps.z, 3)))
    coax_r10 = sorted(set(coax_r10))

    zf = [f for f in final_l.Faces if f.BoundBox.ZLength < 1e-3 and abs(f.BoundBox.ZMin) < 1e-3 and f.Area > 1000]

    def line_iv(wx, wz):
        p0 = inv_rpl.multVec(V(wx, 180.0, wz))
        p1 = inv_rpl.multVec(V(wx, 202.0, wz))
        sec = final_l.common(Part.makeLine(p0, p1))
        iv = sorted([(round(min(rpl.multVec(v.Point).y for v in e.Vertexes), 2), round(max(rpl.multVec(v.Point).y for v in e.Vertexes), 2)) for e in sec.Edges])
        mg = []
        for a, b in iv:
            if not mg or a > mg[-1][1] + 0.05:
                mg.append([a, b])
            else:
                mg[-1][1] = max(mg[-1][1], b)
        return mg

    probes = {
        "c14_cutout_center": line_iv(75.3, 166.5),
        "c14_left_hole_axis": line_iv(57.3, 166.5),
        "c14_right_hole_axis": line_iv(93.3, 166.5),
        "c14_left_bore_ring": line_iv(57.3 + 1.93, 166.5),
        "c14_right_bore_ring": line_iv(93.3 - 1.93, 166.5),
        "gpu_retainer_left_axis": line_iv(63.3, 16.4),
        "gpu_retainer_right_axis": line_iv(90.5, 16.4),
        "gpu_retainer_left_cone_ring": line_iv(63.3 + 3.0, 16.4),
        "mb_io_center_x25_z100": line_iv(25.0, 100.0),
        "gpu_win_center_x78_z80": line_iv(78.0, 80.0),
    }
    probes_ok = (
        probes["c14_cutout_center"] == []
        and probes["c14_left_hole_axis"] == []
        and probes["c14_right_hole_axis"] == []
        and probes["c14_left_bore_ring"] == [[192.0, 200.0]]
        and probes["c14_right_bore_ring"] == [[192.0, 200.0]]
        and probes["gpu_retainer_left_axis"] == []
        and probes["gpu_retainer_right_axis"] == []
        and probes["gpu_retainer_left_cone_ring"] == [[197.5, 200.0]]
        and probes["mb_io_center_x25_z100"] == []
        and probes["gpu_win_center_x78_z80"] == []
    )
    coax_ok = (190.0, 190.0) in coax_r10 and (190.0, 10.0) in coax_r10
    touched = sum(1 for o in m.Objects if o.State and "Touched" in o.State)
    passed = (
        len(zf) == 1 and len(zf[0].Wires) == 8 and probes_ok and coax_ok and not hits
        and final_l.isValid() and len(final_l.Solids) == 1 and touched == 0
    )

    rep = {
        "passed": bool(passed),
        "params": PARAMS,
        "outer_profile_rim_centers_world_YZ": coax_r10,
        "expected_chassis_top_bottom_r10_centers_YZ": [[190.0, 190.0], [190.0, 10.0]],
        "coaxial_with_chassis_r10": coax_ok,
        "outer_world_y_mm": round(rw.optimalBoundingBox().YMax, 3),
        "inner_flat_world_y_mm": 195.2,
        "outer_face_count": len(zf),
        "outer_face_wires": [len(f.Wires) for f in zf],
        "volume_mm3": round(final_l.Volume, 1),
        "solid_count": len(final_l.Solids),
        "is_valid": final_l.isValid(),
        "probes_solid_world_Y": probes,
        "strict_overlap_threshold_mm3": 0.01,
        "overlap_pairs_checked": pairs,
        "overlaps": hits,
        "touched_master": touched,
        "elapsed_s": round(time.time() - t0, 2),
    }
    with open(VALIDATION_JSON, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=2, ensure_ascii=False)
    print("COAXIAL_REAR_RESULT", json.dumps({"passed": passed, "coax_r10": coax_r10, "outer_wires": [len(f.Wires) for f in zf], "hits": hits, "probes": probes, "pairs": pairs, "touched": touched, "dt": rep["elapsed_s"]}), flush=True)

    if not App.GuiUp:
        return
    # Render clean previews in temp doc (no master visibility changes)
    import FreeCADGui as Gui
    outdir = os.path.join(BASE, "previews", "ac_dc_rear_5060")
    os.makedirs(outdir, exist_ok=True)
    td = App.newDocument("tmp_coax_rear_preview")
    ro = td.addObject("Part::Feature", "Rear")
    ro.Shape = rw
    ro.ViewObject.ShapeColor = col
    td.recompute()
    Gui.Selection.clearSelection()
    Gui.setActiveDocument(td.Name)
    v = Gui.activeDocument().activeView()
    v.viewRear()
    v.fitAll()
    v.saveImage(os.path.join(outdir, "final_coax_rear_outside.png"), 1200, 1000, "Current")
    v.viewFront()
    v.fitAll()
    v.saveImage(os.path.join(outdir, "final_coax_rear_inside.png"), 1200, 1000, "Current")
    v.viewIsometric()
    v.fitAll()
    v.saveImage(os.path.join(outdir, "final_coax_rear_iso.png"), 1200, 1000, "Current")
    App.closeDocument(td.Name)
    Gui.setActiveDocument(m.Name)
    Gui.Selection.clearSelection()
