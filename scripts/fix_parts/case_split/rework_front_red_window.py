# -*- coding: utf-8 -*-
"""Rebuild Case_Panel_Front with one large rounded-rectangle honeycomb window in the
user-marked red rectangle, deleting all bosses inside it (the 3 blue-highlighted ones).

Exact user-marked region mapped from annotated screenshots (local root coords):
  X in [24.5, 146.0], Y in [-85.5, -12.0] -> rounded-rect window X in [25.0, 146.0], Y in [-85.5, -12.0], R8.

Front bosses after rework (all outside the window):
- 3 midplate shelf bosses along local Y[-49.8,-41.8] strip: kept at local X center 18 (world Z=182),
  and 2 positioned at local X centers 154 and 170 (world Z=46 and Z=30) on the RIGHT margin outside
  the red window (X_min 148.8 vs window X_max 146 -> 2.8 mm clear). Their bores land exactly on
  original midplate holes at Z=46 and Z=30; kept boss matches original midplate hole at Z=182.
- 4 USB bosses at their current shifted positions (USB centers world Z=29.5 and 17.5).
- Other 12 non-shelf non-USB bosses unchanged.

Midplate Case_Midplate_Front rebuilt from clean original BREP:
- Keeps original holes at Z=30, 46, 182 (used by the 3 remaining shelf screws);
- Plugs unused original holes at Z=14, 150, 166 with exact analytic hole void (no new holes drilled).

Hardware: 3 M3x10 pairs (at world Z=30, 46, 182) + all 24 M3x8 pairs -> 27 screws / 27 inserts.
"""
import json
import math
from collections import Counter
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[3]
COMP_DIR = ROOT / "cad/components/verified_parts"
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
SPLIT_REPORT_PATH = ROOT / "references/normal_assembly/fix_case_split_report.json"
REPORT_PATH = ROOT / "references/normal_assembly/rework_front_red_window_report.json"
FRONT_BREP = ROOT / "references/cad_snapshots/Case_Panel_Front_original_source.brep"
MP_BREP = ROOT / "references/cad_snapshots/Case_Midplate_Front_original_source.brep"

DZ_U = 3.5
DZ_L = 4.5

WIN_LOCAL = (25.0, -85.5, 146.0, -12.0)   # (xmin, ymin, xmax, ymax) inside user red rect
WIN_R = 8.0
HEX_S = 3.4
LATTICE_W_WEB = 1.2
MIN_PIECE_AREA = 2.5
LABEL_ROOT = "机箱前面板（大圆角蜂窝窗 / 前置 USB / 电源按键）"

V = App.Vector


def rr_wire(x0, y0, x1, y1, r, z):
    s2 = math.sqrt(2.0)
    pts = [(V(x0+r, y0, z), V(x1-r, y0, z)), (V(x1, y0+r, z), V(x1, y1-r, z)), (V(x1-r, y1, z), V(x0+r, y1, z)), (V(x0, y1-r, z), V(x0, y0+r, z))]
    edges = [
        Part.makeLine(*pts[0]),
        Part.Arc(V(x1-r, y0, z), V(x1-r+r/s2, y0+r-r/s2, z), V(x1, y0+r, z)).toShape(),
        Part.makeLine(*pts[1]),
        Part.Arc(V(x1, y1-r, z), V(x1-r+r/s2, y1-r+r/s2, z), V(x1-r, y1, z)).toShape(),
        Part.makeLine(*pts[2]),
        Part.Arc(V(x0+r, y1, z), V(x0+r-r/s2, y1-r+r/s2, z), V(x0, y1-r, z)).toShape(),
        Part.makeLine(*pts[3]),
        Part.Arc(V(x0, y0+r, z), V(x0+r-r/s2, y0+r-r/s2, z), V(x0+r, y0, z)).toShape(),
    ]
    return Part.Wire(edges)


def rr_face(x0, y0, x1, y1, r, z=0.0):
    return Part.Face(rr_wire(x0, y0, x1, y1, r, z))


def hex_face(cx, cy, s, z=0.0):
    pts = [V(cx + s * math.cos(math.radians(60 * i)), cy + s * math.sin(math.radians(60 * i)), z) for i in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]]))


def build_front(orig_root, pl_f):
    planes = [f for f in orig_root.Faces if abs(f.normalAt(0, 0).z) > 0.999 and f.BoundBox.ZLength < 1e-3]
    outer_face = next(f for f in planes if abs(f.BoundBox.ZMin) < 1e-3 and f.Area > 5000)
    inner_face = next(f for f in planes if abs(f.BoundBox.ZMin - 3.0) < 1e-3 and f.Area > 5000)
    w0 = outer_face.OuterWire.copy(); w0.translate(V(0, 0, -w0.BoundBox.ZMin))
    w3 = inner_face.OuterWire.copy(); w3.translate(V(0, 0, 3.0 - w3.BoundBox.ZMin))
    base_slab = Part.makeLoft([w0, w3], True, True)

    bosses_above = orig_root.common(Part.makeBox(300, 300, 20, V(-50, -150, 3.0)))
    shelf_template = None
    usb_u = []
    usb_l = []
    plain_other = []
    for s in bosses_above.Solids:
        z_bores = []
        for f in s.Faces:
            if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 2.1) < 0.02 and abs(f.Surface.Axis.z) > 0.99:
                z_bores.append(pl_f.multVec(f.CenterOfMass).z)
        b = s.BoundBox
        is_shelf_row = abs(b.YMin + 49.8) < 0.05 and abs(b.YMax + 41.8) < 0.05
        xc = (b.XMin + b.XMax) / 2.0
        if is_shelf_row:
            if abs(xc - 18.0) < 1.0:
                shelf_template = s  # keep this one (world Z=182); drop other 5 original shelf bosses
            continue
        if len(z_bores) == 1 and abs(z_bores[0] - 26.0) < 0.5 and b.XMin > 165:
            usb_u.append(s)
        elif len(z_bores) == 1 and abs(z_bores[0] - 13.0) < 0.5 and b.XMin > 165:
            usb_l.append(s)
        else:
            plain_other.append(s)

    if shelf_template is None or len(usb_u) != 2 or len(usb_l) != 2:
        raise RuntimeError("Boss classification failed for shelf template / USB bosses")

    def move_boss_world_dz(b, dz):
        c = b.copy()
        c.translate(pl_f.Rotation.inverted().multVec(V(0, 0, dz)))
        return c

    # Template bore world Z = 182 -> targets at world Z = 46 and Z = 30
    b_s46 = move_boss_world_dz(shelf_template, 46.0 - 182.0)   # local center X -> 154
    b_s30 = move_boss_world_dz(shelf_template, 30.0 - 182.0)   # local center X -> 170

    kept_bosses = (
        [shelf_template, b_s46, b_s30]
        + [move_boss_world_dz(b, DZ_U) for b in usb_u]
        + [move_boss_world_dz(b, DZ_L) for b in usb_l]
        + list(plain_other)
    )
    if len(kept_bosses) != 19:
        raise RuntimeError(f"Expected 19 bosses, got {len(kept_bosses)}")
    for i in range(len(kept_bosses)):
        for j in range(i + 1, len(kept_bosses)):
            if kept_bosses[i].BoundBox.intersect(kept_bosses[j].BoundBox) and kept_bosses[i].common(kept_bosses[j]).Volume > 1e-4:
                raise RuntimeError(f"Boss {i} overlaps boss {j}")

    # Window face in local coords
    lx0, ly0, lx1, ly1 = WIN_LOCAL
    win_face = rr_face(lx0, ly0, lx1, ly1, WIN_R, 0.0)

    # Ensure ZERO overlap of every boss footprint with window and report min clearance
    min_win_boss = 1e9
    for b in kept_bosses:
        sw = b.slice(V(0, 0, 1), 3.2)
        xs = [w.BoundBox.XMin for w in sw] + [w.BoundBox.XMax for w in sw]
        ys = [w.BoundBox.YMin for w in sw] + [w.BoundBox.YMax for w in sw]
        bf = Part.Face(Part.makePolygon([V(min(xs), min(ys), 0), V(max(xs), min(ys), 0), V(max(xs), max(ys), 0), V(min(xs), max(ys), 0), V(min(xs), min(ys), 0)]))
        if bf.common(win_face).Area > 1e-5:
            raise RuntimeError(f"Boss footprint overlaps honeycomb window: {b.BoundBox}")
        min_win_boss = min(min_win_boss, bf.distToShape(win_face)[0])

    # Plate cutters: power button + 2 shifted USB cutouts + counterbore ring + window hexes (NO border groove ring)
    cut_plate_cutters = []
    sec = orig_root.slice(V(0, 0, 1), 1.5)
    fm = Part.makeFace(sec, "Part::FaceMakerBullseye")
    plate_sec = max(fm.Faces if fm.ShapeType == "Compound" else [fm], key=lambda f: f.Area)
    n_usb = 0; n_btn = 0
    for w in plate_sec.Wires:
        is_hex = len(w.Edges) == 6 and all(type(e.Curve).__name__ == "Line" for e in w.Edges) and 4 < w.BoundBox.XLength < 20 and 4 < w.BoundBox.YLength < 20
        is_outer = w.BoundBox.XLength > 150 and w.BoundBox.YLength > 80
        if is_hex or is_outer:
            continue
        wb = w.BoundBox
        wcx = (wb.XMin + wb.XMax) / 2.0
        of = Part.Face(w)
        of.translate(V(0, 0, -wb.ZMin))
        if abs(wcx - 156.0) < 3.0:
            n_btn += 1
            fc = of.copy(); fc.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(fc.extrude(V(0, 0, 4.0)))
        elif 168 < wcx < 180:
            n_usb += 1
            c = of.copy(); c.translate(pl_f.Rotation.inverted().multVec(V(0, 0, DZ_U)))
            c.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(c.extrude(V(0, 0, 4.0)))
        elif wcx >= 180:
            n_usb += 1
            c = of.copy(); c.translate(pl_f.Rotation.inverted().multVec(V(0, 0, DZ_L)))
            c.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(c.extrude(V(0, 0, 4.0)))
        else:
            raise RuntimeError(f"Unexpected opening at {wcx}")
    if n_usb != 2 or n_btn != 1:
        raise RuntimeError("Opening counts wrong")

    for gf in planes:
        zf = gf.BoundBox.ZMin
        if 0.05 < zf < 0.65 and gf.Area < 500:
            gcut = gf.copy(); gcut.translate(V(0, 0, -0.2 - zf))
            cut_plate_cutters.append(gcut.extrude(V(0, 0, zf + 0.2)))

    # Dense small hexes clipped cleanly to rounded-rect window
    s = HEX_S
    h_touch = math.sqrt(3.0) * s
    k = 1.0 + LATTICE_W_WEB / h_touch
    dx = k * 1.5 * s; dy = k * h_touch; st = dy / 2.0
    hex_prisms = []
    for i in range(-40, 41):
        cx = 85.0 + i * dx
        if cx < lx0 - s or cx > lx1 + s:
            continue
        for j in range(-30, 31):
            cy = -48.0 + (i % 2) * st + j * dy
            if cy < ly0 - h_touch or cy > ly1 + h_touch:
                continue
            inter = hex_face(cx, cy, s, 0.0).common(win_face)
            if inter.isNull():
                continue
            for cf in inter.Faces:
                if cf.Area < MIN_PIECE_AREA:
                    continue
                c = cf.copy(); c.translate(V(0, 0, -0.2 - c.BoundBox.ZMin))
                hex_prisms.append(c.extrude(V(0, 0, 3.4)))

    plate_cut = base_slab.cut(Part.makeCompound(cut_plate_cutters + hex_prisms)).removeSplitter()
    new_front = plate_cut.fuse(Part.makeCompound(kept_bosses)).removeSplitter()
    if not new_front.isValid() or len(new_front.Solids) != 1:
        raise RuntimeError("New front panel not one valid solid")
    return new_front, len(hex_prisms), min_win_boss


def build_midplate_world():
    orig_mp = Part.Shape()
    orig_mp.read(str(MP_BREP))
    # Plug unused original holes at Z = 14, 150, 166 (keep Z=30, 46, 182 open)
    plugs = []
    for z in (14.0, 150.0, 166.0):
        cyl = Part.makeCylinder(1.75, 3.3, V(50.0, 9.5, z), V(1, 0, 0))
        # Compute exact outer radius of countersink cone from original midplate cone face near this hole
        r_mouth = 3.45
        for f in orig_mp.Faces:
            if type(f.Surface).__name__ == "Cone":
                fb = f.BoundBox
                if fb.XMin >= 53.2 and fb.XMax <= 55.05 and abs((fb.ZMin + fb.ZMax) / 2.0 - z) < 1.0:
                    # r at X=55.0 via cone surface: r(X) = 1.75 + (55.0 - 53.3)*tan(SemiAngle)
                    r_mouth = 1.75 + (55.0 - 53.3) * math.tan(f.Surface.SemiAngle)
                    break
        cone = Part.makeCone(1.75, r_mouth, 1.7, V(53.3, 9.5, z), V(1, 0, 0))
        plugs.append(cyl.fuse(cone))
    mp_new = orig_mp.fuse(Part.makeCompound(plugs)).removeSplitter()
    # Verify plugged holes are solid inside along hole axis
    for z in (14.0, 150.0, 166.0):
        for xx in (50.4, 51.5, 52.8, 54.2):
            if not mp_new.isInside(V(xx, 9.5, z), 1e-5, True):
                raise RuntimeError(f"Hole at Z={z} not fully plugged at X={xx}")
    # Verify used holes at Z=30, 46, 182 remain open through cylinder throat
    for z in (30.0, 46.0, 182.0):
        if mp_new.isInside(V(51.0, 9.5, z), 1e-5, True):
            raise RuntimeError(f"Used hole at Z={z} got blocked!")
    if not mp_new.isValid() or len(mp_new.Solids) != 1:
        raise RuntimeError("Midplate after plugging not one valid solid")
    return mp_new


def main():
    master = App.openDocument(str(MASTER_PATH))
    master.recompute()
    links = {o.ComponentKey: o for o in master.Objects if o.TypeId == "App::Link" and "ComponentKey" in o.PropertiesList}

    lk_f = links["Case_Panel_Front"]
    orig_front_w = Part.Shape(); orig_front_w.read(str(FRONT_BREP))
    orig_root = orig_front_w.copy(); orig_root.transformShape(lk_f.LinkPlacement.inverse().toMatrix(), True)
    new_front_root, n_hex, min_wb = build_front(orig_root, lk_f.LinkPlacement)

    lk_mp = links["Case_Midplate_Front"]
    mp_world_new = build_midplate_world()
    mp_local_new = mp_world_new.copy()
    mp_local_new.transformShape(lk_mp.LinkPlacement.inverse().toMatrix(), True)

    # Hardware: current 28 screws/inserts -> 27 screws/inserts (3 M3x10 at Z=30, 46, 182)
    lk_scr = links["Case_Fasteners_Screws"]
    lk_ins = links["Case_Fasteners_Inserts"]
    scr_feat = [o for o in lk_scr.LinkedObject.Document.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
    ins_feat = [o for o in lk_ins.LinkedObject.Document.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
    scr_local = list(scr_feat.Shape.Solids)
    ins_local = list(ins_feat.Shape.Solids)
    scr_world = []
    for s in scr_local:
        w = s.copy(); w.Placement = lk_scr.LinkPlacement.multiply(w.Placement); scr_world.append(w)
    ins_world = []
    for s in ins_local:
        w = s.copy(); w.Placement = lk_ins.LinkPlacement.multiply(w.Placement); ins_world.append(w)

    def bbox_dist(b1, b2):
        dx = max(0.0, max(b1.XMin - b2.XMax, b2.XMin - b1.XMax))
        dy = max(0.0, max(b1.YMin - b2.YMax, b2.YMin - b1.YMax))
        dz = max(0.0, max(b1.ZMin - b2.ZMax, b2.ZMin - b1.ZMax))
        return (dx*dx + dy*dy + dz*dz) ** 0.5

    ins_for_scr = {}
    for si, sw in enumerate(scr_world):
        cands = [ii for ii, iw in enumerate(ins_world) if bbox_dist(sw.BoundBox, iw.BoundBox) < 3.0]
        dlist = sorted((sw.distToShape(ins_world[ii])[0], ii) for ii in cands)
        if not dlist or dlist[0][0] > 0.5:
            raise RuntimeError(f"Screw {si} insert match failed")
        ins_for_scr[si] = dlist[0][1]
    if len(set(ins_for_scr.values())) != len(ins_for_scr):
        raise RuntimeError("Screw-insert pairing not bijective")

    # Current M3x10 screws at Z = 128, 150, 166, 182 -> keep 182, move 150->30 (dz=-120), 166->46 (dz=-120), drop 128
    scr_delta_world = {}
    drop_scr = set()
    for si, sw in enumerate(scr_world):
        b = sw.BoundBox
        if max(b.XLength, b.YLength, b.ZLength) > 8.5:
            yc, zc = (b.YMin + b.YMax) / 2.0, (b.ZMin + b.ZMax) / 2.0
            if abs(yc - 9.5) < 1.0:
                if abs(zc - 182.0) < 1.0:
                    scr_delta_world[si] = 0.0
                elif abs(zc - 150.0) < 1.0 or abs(zc - 166.0) < 1.0:
                    scr_delta_world[si] = -120.0
                elif abs(zc - 128.0) < 1.0:
                    drop_scr.add(si)
                else:
                    raise RuntimeError(f"Unexpected M3x10 screw at Z={zc}")
    ins_delta_world = {}
    for si, ii in ins_for_scr.items():
        if si in drop_scr:
            ins_delta_world[ii] = None
        elif si in scr_delta_world:
            ins_delta_world[ii] = scr_delta_world[si]
        else:
            ins_delta_world[ii] = 0.0

    local_z_axis = lk_scr.LinkPlacement.Rotation.inverted().multVec(V(0, 0, 1))
    local_z_axis.normalize()
    # Use exact rotation vector for shift magnitude instead of unit approximations
    new_scr_local = []
    for i, s in enumerate(scr_local):
        if i in drop_scr:
            continue
        c = s.copy()
        dz = scr_delta_world.get(i, 0.0)
        if abs(dz) > 1e-9:
            c.translate(lk_scr.LinkPlacement.Rotation.inverted().multVec(V(0, 0, dz)))
        new_scr_local.append(c)
    new_ins_local = []
    for i, s in enumerate(ins_local):
        dz = ins_delta_world.get(i, 0.0)
        if dz is None:
            continue
        c = s.copy()
        if abs(dz) > 1e-9:
            c.translate(lk_ins.LinkPlacement.Rotation.inverted().multVec(V(0, 0, dz)))
        new_ins_local.append(c)

    if len(new_scr_local) != 27 or len(new_ins_local) != 27:
        raise RuntimeError(f"Expected 27/27 hardware solids, got {len(new_scr_local)}/{len(new_ins_local)}")

    new_scr_comp = Part.makeCompound(new_scr_local)
    new_ins_comp = Part.makeCompound(new_ins_local)

    def to_world(lk, local_sh):
        w = local_sh.copy()
        w.Placement = lk.LinkPlacement.multiply(w.Placement)
        return w

    new_world_map = {
        "Case_Panel_Front": to_world(lk_f, new_front_root),
        "Case_Midplate_Front": to_world(lk_mp, mp_local_new),
        "Case_Fasteners_Screws": to_world(lk_scr, new_scr_comp),
        "Case_Fasteners_Inserts": to_world(lk_ins, new_ins_comp),
    }
    # Extra ground-truth check on midplate world shape volume
    assert abs(new_world_map["Case_Midplate_Front"].Volume - mp_world_new.Volume) < 0.5, "Midplate world transform mismatch"

    mod_keys = set(new_world_map.keys())
    pool = []
    for o in master.Objects:
        if o.TypeId != "App::Link":
            continue
        k = getattr(o, "ComponentKey", o.Name)
        ws = new_world_map[k] if k in new_world_map else o.Shape
        for s in ws.Solids:
            pool.append((k, s.BoundBox, s))

    overlaps = []
    for mk in mod_keys:
        for s in new_world_map[mk].Solids:
            sb = s.BoundBox
            for ok, ob, os in pool:
                if ok == mk:
                    continue
                if sb.XMax <= ob.XMin + 1e-5 or ob.XMax <= sb.XMin + 1e-5 or sb.YMax <= ob.YMin + 1e-5 or ob.YMax <= sb.YMin + 1e-5 or sb.ZMax <= ob.ZMin + 1e-5 or ob.ZMax <= sb.ZMin + 1e-5:
                    continue
                v = s.common(os).Volume
                if v > 1e-4:
                    overlaps.append((mk, ok, round(v, 4)))

    bom = Counter("M3x10 ISO 10642" if max(s.BoundBox.XLength, s.BoundBox.YLength, s.BoundBox.ZLength) > 8.5 else "M3x8 ISO 10642" for s in new_world_map["Case_Fasteners_Screws"].Solids)
    print("overlaps:", len(overlaps), overlaps[:8], "BOM:", dict(bom), "min window-boss mm:", round(min_wb, 3), "hex pieces:", n_hex)
    if overlaps or dict(bom) != {"M3x8 ISO 10642": 24, "M3x10 ISO 10642": 3}:
        raise RuntimeError("Checks failed; nothing written")

    # Write 4 components
    for key, nl in [
        ("Case_Panel_Front", new_front_root),
        ("Case_Midplate_Front", mp_local_new),
        ("Case_Fasteners_Screws", new_scr_comp),
        ("Case_Fasteners_Inserts", new_ins_comp),
    ]:
        doc = links[key].LinkedObject.Document
        body = [o for o in doc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
        body.Shape = nl
        if key == "Case_Panel_Front":
            doc.getObject("ComponentRoot").Label = LABEL_ROOT
        elif key == "Case_Fasteners_Screws":
            body.Label = "机箱沉头螺丝组"
        elif key == "Case_Fasteners_Inserts":
            body.Label = "机箱黄铜热熔螺母组"
        doc.recompute()
        doc.save()

    # Update split report BOM & midplate_shelf joints
    rep = json.loads(SPLIT_REPORT_PATH.read_text(encoding="utf-8"))
    template_j = next(j for j in rep["joints"] if j["kind"] == "midplate_shelf")
    new_joints = []
    for j in rep["joints"]:
        if j["kind"] != "midplate_shelf":
            new_joints.append(j)
    for wz in (30.0, 46.0, 182.0):
        j = dict(template_j)
        px, py, pz = j["p0_world"]
        j["p0_world"] = [round(200.0 - wz, 4), py, pz]
        new_joints.append(j)
    rep["joints"] = new_joints
    rep["bom_new_screws"] = dict(Counter(j["screw"] for j in new_joints))
    rep["bom_new_inserts"] = len(new_joints)
    rep["joint_counts"]["total"] = len(new_joints)
    rep["joint_counts"]["by_kind"] = dict(Counter(j["kind"] for j in new_joints))
    rep["front_red_window_rework"] = {
        "window_local_rect_mm": list(WIN_LOCAL),
        "window_corner_r_mm": WIN_R,
        "deleted_boss_local_x_centers_mm": [34.0, 50.0, 72.0],
        "shelf_screw_world_z_mm": [30.0, 46.0, 182.0],
    }
    SPLIT_REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    lk_f.Label = LABEL_ROOT
    master.recompute()
    master.save()

    out_report = {
        "passed": True,
        "window_local_rect_mm": list(WIN_LOCAL),
        "window_size_mm": [round(WIN_LOCAL[2] - WIN_LOCAL[0], 2), round(WIN_LOCAL[3] - WIN_LOCAL[1], 2)],
        "window_corner_r_mm": WIN_R,
        "hex_piece_count": n_hex,
        "bosses_inside_window": 0,
        "front_bosses_total": 19,
        "min_window_to_boss_mm": round(min_wb, 3),
        "front_shelf_boss_world_z_mm": [30.0, 46.0, 182.0],
        "bom_new_screws": rep["bom_new_screws"],
        "bom_new_inserts": rep["bom_new_inserts"],
        "cross_link_overlaps_gt_1e-4_mm3": overlaps,
    }
    REPORT_PATH.write_text(json.dumps(out_report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("RED_WINDOW_REPORT " + json.dumps(out_report, ensure_ascii=False))


main()
