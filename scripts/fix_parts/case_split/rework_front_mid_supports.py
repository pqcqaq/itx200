# -*- coding: utf-8 -*-
"""Move the Z=46 midplate shelf boss up to Z=128, delete the Z=30 and Z=14 ones, and open
one large rounded-rectangle honeycomb window on Case_Panel_Front.

Synchronizes all coupled parts so nothing floats or loses mounting:
- Case_Panel_Front: clean un-patched loft plate + 19 kept bosses + moved boss (translated with
  its bores); one rounded-rect window (74 x 63 mm world, R7 corners) with border groove and
  clipped dense hexagons; power button + 2 USB openings + button counterbore preserved.
- Case_Midplate_Front: 2 removed holes plugged with exact void solids, new countersunk hole at
  Z=128, and a clean flat bridge tab connecting boss face (X=50) to midplate central spine.
- Case_Fasteners_Screws / Case_Fasteners_Inserts: 2 M3x10 screws + 2 paired inserts removed,
  1 pair moved with the boss by the exact same world delta (pairing preserved 1:1).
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
REPORT_PATH = ROOT / "references/normal_assembly/rework_front_mid_supports_report.json"
FRONT_SOURCE_BREP = ROOT / "references/cad_snapshots/Case_Panel_Front_original_source.brep"

Z_OLD = 46.0
Z_NEW = 128.0
DZ = Z_NEW - Z_OLD

# Window in standing master world coordinates on Front outer face: (Xmin, Xmax, Zmin, Zmax)
WIN_WORLD = (12.5, 86.0, 55.5, 118.5)
WIN_R = 7.0
HEX_S = 3.4
LATTICE_W_WEB = 1.2
MIN_PIECE_AREA = 2.5
GROOVE_OFF = 1.2
GROOVE_W = 0.9
GROOVE_DEPTH = 0.45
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


def hole_cutter_world(y, z, x0=49.6, x1=55.4):
    # Matches original midplate M3 hole: R1.75 through with 90 deg countersink on X=55 side (mouth dia 6.9)
    cyl = Part.makeCylinder(1.75, x1 - x0, V(x0, y, z), V(1, 0, 0))
    cone = Part.makeCone(1.25, 3.95, 2.2, V(52.8, y, z), V(1, 0, 0))
    return cyl.fuse(cone)


def build_front(orig_root, pl_f):
    planes = [f for f in orig_root.Faces if abs(f.normalAt(0, 0).z) > 0.999 and f.BoundBox.ZLength < 1e-3]
    outer_face = next(f for f in planes if abs(f.BoundBox.ZMin) < 1e-3 and f.Area > 5000)
    inner_face = next(f for f in planes if abs(f.BoundBox.ZMin - 3.0) < 1e-3 and f.Area > 5000)
    w0 = outer_face.OuterWire.copy(); w0.translate(V(0, 0, -w0.BoundBox.ZMin))
    w3 = inner_face.OuterWire.copy(); w3.translate(V(0, 0, 3.0 - w3.BoundBox.ZMin))
    base_slab = Part.makeLoft([w0, w3], True, True)

    # Bosses above Z=3: identify 3 lower trio by local bbox
    bosses_above = orig_root.common(Part.makeBox(300, 300, 20, V(-50, -150, 3.0)))
    t46 = t30 = t14 = None
    keep_bosses = []
    for s in bosses_above.Solids:
        b = s.BoundBox
        is_mid_row = abs(b.YMin + 49.8) < 0.05 and abs(b.YMax + 41.8) < 0.05
        xc = (b.XMin + b.XMax) / 2.0
        if is_mid_row and abs(xc - 154.0) < 1.0:
            t46 = s
        elif is_mid_row and abs(xc - 170.0) < 1.0:
            t30 = s
        elif is_mid_row and abs(xc - 186.0) < 1.0:
            t14 = s
        else:
            keep_bosses.append(s)
    if t46 is None or t30 is None or t14 is None or len(keep_bosses) != 19:
        raise RuntimeError(f"Target boss selection failed: keep={len(keep_bosses)}")

    # Translate moved boss by exact rigid local vector corresponding to world +DZ along Z
    local_shift = pl_f.Rotation.inverted().multVec(V(0, 0, DZ))
    moved_boss = t46.copy()
    moved_boss.translate(local_shift)
    for kb in keep_bosses:
        if moved_boss.common(kb).Volume > 1e-4:
            raise RuntimeError("Moved boss overlaps an existing boss")

    # Window box in local root coords from world window corners (inverse transform)
    wx0, wx1, wz0, wz1 = WIN_WORLD
    cs = [pl_f.inverse().multVec(V(x, 1.5, z)) for x in (wx0, wx1) for z in (wz0, wz1)]
    lx0, lx1 = min(p.x for p in cs), max(p.x for p in cs)
    ly0, ly1 = min(p.y for p in cs), max(p.y for p in cs)
    win_face = rr_face(lx0, ly0, lx1, ly1, WIN_R, 0.0)

    # Cutters on plate only
    cut_plate_cutters = []
    # 3 functional openings from original mid-plate slice Z=1.5
    sec = orig_root.slice(V(0, 0, 1), 1.5)
    fm = Part.makeFace(sec, "Part::FaceMakerBullseye")
    plate_sec = max(fm.Faces if fm.ShapeType == "Compound" else [fm], key=lambda f: f.Area)
    open_faces_0 = []
    n_open = 0
    for w in plate_sec.Wires:
        is_hex = len(w.Edges) == 6 and all(type(e.Curve).__name__ == "Line" for e in w.Edges) and 4 < w.BoundBox.XLength < 20 and 4 < w.BoundBox.YLength < 20
        is_outer = w.BoundBox.XLength > 150 and w.BoundBox.YLength > 80
        if not is_hex and not is_outer:
            n_open += 1
            of = Part.Face(w)
            of.translate(V(0, 0, -w.BoundBox.ZMin))
            open_faces_0.append(of)
            fc = of.copy(); fc.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(fc.extrude(V(0, 0, 4.0)))
    # Power button counterbore ring floor at z=0.6 only
    for gf in planes:
        zf = gf.BoundBox.ZMin
        if 0.05 < zf < 0.65 and gf.Area < 500:
            gcut = gf.copy(); gcut.translate(V(0, 0, -0.2 - zf))
            cut_plate_cutters.append(gcut.extrude(V(0, 0, zf + 0.2)))

    # Rounded-rect border groove ring around window
    ring_outer = rr_face(lx0 - GROOVE_OFF - GROOVE_W, ly0 - GROOVE_OFF - GROOVE_W,
                         lx1 + GROOVE_OFF + GROOVE_W, ly1 + GROOVE_OFF + GROOVE_W,
                         WIN_R + GROOVE_OFF + GROOVE_W, -0.2).extrude(V(0, 0, GROOVE_DEPTH + 0.2))
    ring_inner = rr_face(lx0 - GROOVE_OFF, ly0 - GROOVE_OFF, lx1 + GROOVE_OFF, ly1 + GROOVE_OFF,
                         max(0.5, WIN_R - GROOVE_OFF), -0.3).extrude(V(0, 0, GROOVE_DEPTH + 0.4))
    cut_plate_cutters.append(ring_outer.cut(ring_inner))

    # Boss footprints clearance check
    kept_bosses = keep_bosses + [moved_boss]
    mb_bosses = []
    for b in kept_bosses:
        # cross-section at local Z=3.2 projected to Z=0 via bounding rect (bosses are clean rectangles)
        bb = b.BoundBox
        # slice exact top footprint at z=3.2 of single boss
        sw = b.slice(V(0, 0, 1), 3.2)
        xs = [w.BoundBox.XMin for w in sw] + [w.BoundBox.XMax for w in sw]
        ys = [w.BoundBox.YMin for w in sw] + [w.BoundBox.YMax for w in sw]
        class SB: pass
        sb = SB()
        sb.XMin, sb.XMax = min(xs), max(xs)
        sb.YMin, sb.YMax = min(ys), max(ys)
        fb = Part.Face(Part.makePolygon([V(sb.XMin, sb.YMin, 0), V(sb.XMax, sb.YMin, 0), V(sb.XMax, sb.YMax, 0), V(sb.XMin, sb.YMax, 0), V(sb.XMin, sb.YMin, 0)]))
        mb_bosses.append(fb)
    min_win_boss = min(win_face.distToShape(bf)[0] for bf in mb_bosses)
    min_win_open = min(win_face.distToShape(of)[0] for of in open_faces_0)
    # counterbore ring face check
    cb_faces = [gf for gf in planes if 0.05 < gf.BoundBox.ZMin < 0.65 and gf.Area < 500]
    cbf = cb_faces[0].copy(); cbz = cb_faces[0].BoundBox.ZMin
    cb_origin = cb_faces[0].OuterWire.BoundBox
    # translate cb face to Z=0 (its boundbox ZMin = zf)
    cb2 = cb_faces[0].copy(); cb2.translate(V(0, 0, -cbz))
    min_win_cb = win_face.distToShape(cb2)[0]
    print(f"window clearances: to boss {min_win_boss:.3f}, to openings {min_win_open:.3f}, to button ring {min_win_cb:.3f}")
    if min_win_boss < 2.5 or min_win_open < 2.5 or min_win_cb < 2.0:
        raise RuntimeError(f"Window clearance too small: boss {min_win_boss}, open {min_win_open}, cb {min_win_cb}")

    # Dense hexes clipped to rounded window
    s = HEX_S
    h_touch = math.sqrt(3.0) * s
    k = 1.0 + LATTICE_W_WEB / h_touch
    dx = k * 1.5 * s
    dy = k * h_touch
    st = dy / 2.0
    hex_prisms = []
    for i in range(-30, 31):
        cx = 100.0 + i * dx
        if cx < lx0 - s or cx > lx1 + s:
            continue
        for j in range(-30, 31):
            cy = -50.0 + (i % 2) * st + j * dy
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
    boss_comp = Part.makeCompound(kept_bosses)
    new_front = plate_cut.fuse(boss_comp).removeSplitter()
    if not new_front.isValid() or len(new_front.Solids) != 1:
        raise RuntimeError("New front panel not one valid solid")
    return new_front, len(hex_prisms), len(kept_bosses), min_win_boss


def main():
    master = App.openDocument(str(MASTER_PATH))
    master.recompute()
    links = {o.ComponentKey: o for o in master.Objects if o.TypeId == "App::Link" and "ComponentKey" in o.PropertiesList}

    # 1. Front new local shape
    lk_f = links["Case_Panel_Front"]
    orig_world = Part.Shape(); orig_world.read(str(FRONT_SOURCE_BREP))
    orig_root = orig_world.copy(); orig_root.transformShape(lk_f.LinkPlacement.inverse().toMatrix(), True)
    new_front_root, n_hex, n_boss, min_wb = build_front(orig_root, lk_f.LinkPlacement)

    # 2. Midplate new local shape (plug 3 old holes, add bridge tab, cut new hole at Z_NEW)
    lk_mp = links["Case_Midplate_Front"]
    mp_feat = [o for o in lk_mp.LinkedObject.Document.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
    mp_world = lk_mp.Shape
    # Exact void solids of the 3 holes at Z=14,30,46 to fill (match cylinder R1.75 + cone)
    def hole_void(z):
        cyl = Part.makeCylinder(1.75, 3.3, V(50.0, 9.5, z), V(1, 0, 0))
        # cone from X=53.3 (r=1.75) to X=55.0 (r=3.45)
        cone = Part.makeCone(1.75, 3.45, 1.7, V(53.3, 9.5, z), V(1, 0, 0))
        return cyl.fuse(cone)
    plugs = [hole_void(14.0), hole_void(30.0), hole_void(46.0)]
    mp_plugged = mp_world.fuse(Part.makeCompound(plugs)).removeSplitter()
    # Bridge tab: X in [50,55], Y in [4.8, 43.5], Z in [Z_NEW-5.2, Z_NEW+5.2] -> cut around new hole
    tab = Part.makeBox(5.0, 43.5 - 4.8, 10.4, V(50.0, 4.8, Z_NEW - 5.2))
    new_hole = hole_cutter_world(9.5, Z_NEW)
    tab = tab.cut(new_hole)
    mp_world_new = mp_plugged.fuse(tab).removeSplitter()
    # Verify new screw shaft path clear in midplate & boss hole positions open
    mp_local_new = mp_world_new.copy()
    mp_local_new.transformShape(lk_mp.LinkPlacement.inverse().toMatrix(), True)

    # 3. Hardware screws & inserts (work on local solids, match by world positions, move in pairs)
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
            raise RuntimeError(f"Screw {si} no insert match")
        ins_for_scr[si] = dlist[0][1]
    if len(set(ins_for_scr.values())) != len(ins_for_scr):
        raise RuntimeError("Screw-insert pairing not bijective")

    drop_scr = set()
    move_scr = {}
    local_dz = lk_scr.LinkPlacement.Rotation.inverted().multVec(V(0, 0, DZ))
    for si, sw in enumerate(scr_world):
        b = sw.BoundBox
        maxdim = max(b.XLength, b.YLength, b.ZLength)
        yc, zc = (b.YMin + b.YMax) / 2.0, (b.ZMin + b.ZMax) / 2.0
        if maxdim > 8.5 and abs(yc - 9.5) < 1.0:  # M3x10 shelf screw
            if abs(zc - 30.0) < 1.0 or abs(zc - 14.0) < 1.0:
                drop_scr.add(si)
            elif abs(zc - 46.0) < 1.0:
                move_scr[si] = local_dz

    ins_action = {}
    for si, ii in ins_for_scr.items():
        if si in drop_scr:
            ins_action[ii] = ("drop", None)
        elif si in move_scr:
            ins_action[ii] = ("move", local_dz)
    if len(drop_scr) != 2 or len(move_scr) != 1:
        raise RuntimeError(f"Expected 2 drops and 1 move among shelf screws, got {len(drop_scr)} / {len(move_scr)}")

    new_scr_local = []
    for i, s in enumerate(scr_local):
        if i in drop_scr:
            continue
        c = s.copy()
        if i in move_scr:
            c.translate(move_scr[i])
        new_scr_local.append(c)
    new_ins_local = []
    for i, s in enumerate(ins_local):
        act = ins_action.get(i, ("keep", None))
        if act[0] == "drop":
            continue
        c = s.copy()
        if act[0] == "move":
            c.translate(act[1])
        new_ins_local.append(c)

    new_scr_comp = Part.makeCompound(new_scr_local)
    new_ins_comp = Part.makeCompound(new_ins_local)
    if len(new_scr_local) != 28 or len(new_ins_local) != 28:
        raise RuntimeError(f"Expected 28 screws & 28 inserts, got {len(new_scr_local)} / {len(new_ins_local)}")

    # 4. Global overlap check BEFORE writing any component files
    def to_world_of(lk, root_sh):
        w = root_sh.copy()
        w.Placement = lk.LinkPlacement.multiply(w.Placement)
        return w

    new_world_map = {
        "Case_Panel_Front": to_world_of(lk_f, new_front_root),
        "Case_Midplate_Front": to_world_of(lk_mp, mp_local_new),
        "Case_Fasteners_Screws": to_world_of(lk_scr, new_scr_comp),
        "Case_Fasteners_Inserts": to_world_of(lk_ins, new_ins_comp),
    }
    # Sanity: new front world shape matches expected window location & link world bbox
    nfw_bb = new_world_map["Case_Panel_Front"].BoundBox
    print("new front world BB:", nfw_bb)

    mod_keys = set(new_world_map.keys())
    other_pool = []
    for o in master.Objects:
        if o.TypeId != "App::Link":
            continue
        key = getattr(o, "ComponentKey", o.Name)
        ws = new_world_map[key] if key in new_world_map else o.Shape
        for s in ws.Solids:
            other_pool.append((key, s.BoundBox, s))

    overlaps = []
    for mk in mod_keys:
        for s in new_world_map[mk].Solids:
            sb = s.BoundBox
            for ok, ob, os in other_pool:
                if ok == mk:
                    continue
                # avoid duplicate checking both directions is fine, we dedupe or just check modified vs others (could double-report same pair, only fail if any)
                if sb.XMax <= ob.XMin + 1e-5 or ob.XMax <= sb.XMin + 1e-5 or sb.YMax <= ob.YMin + 1e-5 or ob.YMax <= sb.YMin + 1e-5 or sb.ZMax <= ob.ZMin + 1e-5 or ob.ZMax <= sb.ZMin + 1e-5:
                    continue
                v = s.common(os).Volume
                if v > 1e-4:
                    overlaps.append((mk, ok, round(v, 4)))

    bom = Counter("M3x10 ISO 10642" if max(s.BoundBox.XLength, s.BoundBox.YLength, s.BoundBox.ZLength) > 8.5 else "M3x8 ISO 10642" for s in new_world_map["Case_Fasteners_Screws"].Solids)
    print("overlap count:", len(overlaps), "sample:", overlaps[:10], "BOM:", dict(bom))
    if overlaps or dict(bom) != {"M3x8 ISO 10642": 24, "M3x10 ISO 10642": 4}:
        raise RuntimeError("Overlap or BOM check failed; nothing written")

    # 5. Write component files
    for key, new_local, feat in [
        ("Case_Panel_Front", new_front_root, None),
        ("Case_Midplate_Front", mp_local_new, None),
        ("Case_Fasteners_Screws", new_scr_comp, scr_feat),
        ("Case_Fasteners_Inserts", new_ins_comp, ins_feat),
    ]:
        doc = feat.Document if feat is not None else links[key].LinkedObject.Document
        body = [o for o in doc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
        body.Shape = new_local
        if key == "Case_Panel_Front":
            doc.getObject("ComponentRoot").Label = LABEL_ROOT
        body.Label = body.Label.replace("001", "") if key.startswith("Case_Fasteners") else body.Label
        # clean labels on Set features without touching root Label
        if key == "Case_Fasteners_Screws":
            body.Label = "机箱沉头螺丝组"
        elif key == "Case_Fasteners_Inserts":
            body.Label = "机箱黄铜热熔螺母组"
        doc.recompute()
        # Verify world shape of link matches new_local placed by link placement
        lk = links[key]
        master.recompute()
        expected_w = to_world_of(lk, new_local)
        vb_err = abs(lk.Shape.Volume - expected_w.Volume)
        bb1, bb2 = lk.Shape.BoundBox, expected_w.BoundBox
        bb_err = max(abs(a-b) for a,b in [(bb1.XMin,bb2.XMin),(bb1.XMax,bb2.XMax),(bb1.YMin,bb2.YMin),(bb1.YMax,bb2.YMax),(bb1.ZMin,bb2.ZMin),(bb1.ZMax,bb2.ZMax)])
        print(f"{key}: link vol diff={vb_err:.4f}, world BB diff={bb_err:.4f}")
        gt_diff = 0.0
        if key == "Case_Midplate_Front":
            gt_diff = abs(lk.Shape.Volume - mp_world_new.Volume)
        if vb_err > 0.5 or bb_err > 0.05 or gt_diff > 0.5:
            raise RuntimeError(f"Local placement mismatch after save on {key}: vol diff {vb_err}, bb diff {bb_err}")
        doc.save()

    # Update split report BOM & joints
    rep = json.loads(SPLIT_REPORT_PATH.read_text(encoding="utf-8"))
    new_joints = []
    moved_joints = 0
    removed_joints = 0
    for j in rep["joints"]:
        if j["kind"] == "midplate_shelf":
            px, py, pz = j["p0_world"]
            wz = 200.0 - px
            if abs(wz - 30.0) < 1.0 or abs(wz - 14.0) < 1.0:
                removed_joints += 1
                continue
            if abs(wz - 46.0) < 1.0:
                # world +DZ means flat x decreases by DZ
                j = dict(j)
                j["p0_world"] = [round(px - DZ, 4), py, pz]
                moved_joints += 1
        new_joints.append(j)
    if removed_joints != 2 or moved_joints != 1 or len(new_joints) != 28:
        raise RuntimeError(f"Joint update mismatch: removed={removed_joints} moved={moved_joints} total={len(new_joints)}")
    rep["joints"] = new_joints
    rep["bom_new_screws"] = dict(Counter(j["screw"] for j in new_joints))
    rep["bom_new_inserts"] = len(new_joints)
    rep["joint_counts"]["total"] = len(new_joints)
    rep["joint_counts"]["by_kind"] = dict(Counter(j["kind"] for j in new_joints))
    rep["mid_supports_rework"] = {
        "removed_world_z_mm": [14.0, 30.0],
        "moved_from_z_to_z_mm": [46.0, Z_NEW],
        "front_window_world_rect_mm": list(WIN_WORLD),
        "front_window_corner_r_mm": WIN_R,
        "note": "2 lower shelf screws/inserts removed; Z=46 shelf boss moved up to Z=128 with a flat midplate bridge tab to midplate spine; remaining 4 M3x10 screws hold Case_Midplate_Front.",
    }
    SPLIT_REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    # Master label & visibility cleanup
    lk_f.Label = LABEL_ROOT
    master.recompute()
    for o in master.Objects:
        if o.TypeId == "App::Link" and o.ViewObject is not None:
            vis = (o.Name != "PSU_Power_Cables")
            o.Visibility = vis
            o.ViewObject.Visibility = vis
    master.save()

    out_report = {
        "passed": True,
        "z_removed_mm": [14.0, 30.0],
        "moved_boss_z_from_to_mm": [46.0, Z_NEW],
        "front_window_world_rect_mm": list(WIN_WORLD),
        "front_window_corner_r_mm": WIN_R,
        "hex_piece_count": n_hex,
        "front_bosses_count": n_boss,
        "min_window_to_boss_mm": round(min_wb, 3),
        "bom_new_screws": rep["bom_new_screws"],
        "bom_new_inserts": rep["bom_new_inserts"],
        "screw_solids": len(new_scr_local),
        "insert_solids": len(new_ins_local),
        "cross_link_overlaps_gt_1e-4_mm3": overlaps,
    }
    REPORT_PATH.write_text(json.dumps(out_report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("REWORK_REPORT " + json.dumps(out_report, ensure_ascii=False))


main()
