# -*- coding: utf-8 -*-
"""Reposition the two front USB-A modules slightly upward and closer together.

Targets (master standing world Z of module centers):
- Upper USB module: 26.0 -> 29.5 mm (dz_u = +3.5 mm)
- Lower USB module: 13.0 -> 17.5 mm (dz_l = +4.5 mm)
- Center pitch 13.0 -> 12.0 mm (cutout gap 6.5 -> 5.5 mm)

Moves together with each module:
- Front_USB_Ports features (upper group vs lower group by world Z center);
- Front_USB_Fasteners 4 inserts + 4 screws (grouped by solid world Z center);
- Case_Panel_Front's 4 dedicated USB bosses (with their R2.1 insert bores) and 2 USB cutouts;
- Front_Panel_Leads stays unchanged (verified 0 overlap and 0.00 mm contact with moved modules).

Front panel plate is rebuilt from clean base loft (no hole-plugging patches), preserving the
current big rounded-corner window (74 x 63 mm world, R7) and the midplate boss layout (19+1 bosses).
"""
import json
import math
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[3]
COMP_DIR = ROOT / "cad/components/verified_parts"
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/reposition_front_usb_report.json"
FRONT_SOURCE_BREP = ROOT / "references/cad_snapshots/Case_Panel_Front_original_source.brep"

DZ_U = 3.5
DZ_L = 4.5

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


def build_front(orig_root, pl_f):
    planes = [f for f in orig_root.Faces if abs(f.normalAt(0, 0).z) > 0.999 and f.BoundBox.ZLength < 1e-3]
    outer_face = next(f for f in planes if abs(f.BoundBox.ZMin) < 1e-3 and f.Area > 5000)
    inner_face = next(f for f in planes if abs(f.BoundBox.ZMin - 3.0) < 1e-3 and f.Area > 5000)
    w0 = outer_face.OuterWire.copy(); w0.translate(V(0, 0, -w0.BoundBox.ZMin))
    w3 = inner_face.OuterWire.copy(); w3.translate(V(0, 0, 3.0 - w3.BoundBox.ZMin))
    base_slab = Part.makeLoft([w0, w3], True, True)

    # Bosses above Z=3: select by local slice at Z=3.2 mapped to world Z
    bosses_above = orig_root.common(Part.makeBox(300, 300, 20, V(-50, -150, 3.0)))
    shelf_upper_keep = []   # 3 bosses at world Z 150,166,182
    shelf_t46 = None
    usb_boss_u = []         # 2 bosses with bore world Z ~26
    usb_boss_l = []         # 2 bosses with bore world Z ~13
    plain_other = []        # remaining non-shelf non-USB bosses

    for s in bosses_above.Solids:
        # identify vertical (local Z) R2.1 insert bores in this boss
        z_bores = []
        for f in s.Faces:
            if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 2.1) < 0.02 and abs(f.Surface.Axis.z) > 0.99:
                c = f.CenterOfMass
                pw = pl_f.multVec(c)
                z_bores.append(pw.z)
        b = s.BoundBox
        is_shelf_row = abs(b.YMin + 49.8) < 0.05 and abs(b.YMax + 41.8) < 0.05
        xc = (b.XMin + b.XMax) / 2.0
        if is_shelf_row:
            if abs(xc - 154.0) < 1.0:
                shelf_t46 = s
            elif abs(xc - 170.0) < 1.0 or abs(xc - 186.0) < 1.0:
                continue  # delete Z=30 and Z=14 shelf bosses
            else:
                shelf_upper_keep.append(s)
        elif len(z_bores) == 1 and abs(z_bores[0] - 26.0) < 0.5 and b.XMin > 165:
            usb_boss_u.append(s)
        elif len(z_bores) == 1 and abs(z_bores[0] - 13.0) < 0.5 and b.XMin > 165:
            usb_boss_l.append(s)
        else:
            plain_other.append(s)

    if shelf_t46 is None or len(shelf_upper_keep) != 3 or len(usb_boss_u) != 2 or len(usb_boss_l) != 2:
        raise RuntimeError(f"Boss grouping failed: shelf_up={len(shelf_upper_keep)} usb_u={len(usb_boss_u)} usb_l={len(usb_boss_l)}")

    def shifted_boss(b, dz_world):
        c = b.copy()
        c.translate(pl_f.Rotation.inverted().multVec(V(0, 0, dz_world)))
        return c

    kept_bosses = (
        list(shelf_upper_keep)
        + [shifted_boss(shelf_t46, 82.0)]
        + [shifted_boss(b, DZ_U) for b in usb_boss_u]
        + [shifted_boss(b, DZ_L) for b in usb_boss_l]
        + list(plain_other)
    )
    if len(kept_bosses) != 20:
        raise RuntimeError(f"Expected 20 final bosses, got {len(kept_bosses)}")
    for i in range(len(kept_bosses)):
        for j in range(i + 1, len(kept_bosses)):
            if kept_bosses[i].BoundBox.intersect(kept_bosses[j].BoundBox) and kept_bosses[i].common(kept_bosses[j]).Volume > 1e-4:
                raise RuntimeError(f"Boss {i} overlaps boss {j}")

    # Cutters on plate: power button hole ONLY + 2 shifted USB cutouts + counterbore ring + window border & hexes
    cut_plate_cutters = []
    sec = orig_root.slice(V(0, 0, 1), 1.5)
    fm = Part.makeFace(sec, "Part::FaceMakerBullseye")
    plate_sec = max(fm.Faces if fm.ShapeType == "Compound" else [fm], key=lambda f: f.Area)
    btn_open_faces = []
    n_usb_cut = 0
    for w in plate_sec.Wires:
        is_hex = len(w.Edges) == 6 and all(type(e.Curve).__name__ == "Line" for e in w.Edges) and 4 < w.BoundBox.XLength < 20 and 4 < w.BoundBox.YLength < 20
        is_outer = w.BoundBox.XLength > 150 and w.BoundBox.YLength > 80
        if is_hex or is_outer:
            continue
        wb = w.BoundBox
        wcx = (wb.XMin + wb.XMax) / 2.0
        # Power button hole center local X ~156; USB cutouts local centers ~174 (upper) & ~187 (lower)
        of = Part.Face(w)
        of.translate(V(0, 0, -wb.ZMin))
        if abs(wcx - 156.0) < 3.0:
            btn_open_faces.append(of)
            fc = of.copy(); fc.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(fc.extrude(V(0, 0, 4.0)))
        elif 168 < wcx < 180:
            dz = DZ_U
            n_usb_cut += 1
            c = of.copy(); c.translate(pl_f.Rotation.inverted().multVec(V(0, 0, dz)))
            c.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(c.extrude(V(0, 0, 4.0)))
        elif wcx >= 180:
            dz = DZ_L
            n_usb_cut += 1
            c = of.copy(); c.translate(pl_f.Rotation.inverted().multVec(V(0, 0, dz)))
            c.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(c.extrude(V(0, 0, 4.0)))
        else:
            raise RuntimeError(f"Unexpected non-hex opening at local X center {wcx}")
    if n_usb_cut != 2 or len(btn_open_faces) != 1:
        raise RuntimeError(f"Opening classification failed: usb={n_usb_cut} btn={len(btn_open_faces)}")

    for gf in planes:
        zf = gf.BoundBox.ZMin
        if 0.05 < zf < 0.65 and gf.Area < 500:
            gcut = gf.copy(); gcut.translate(V(0, 0, -0.2 - zf))
            cut_plate_cutters.append(gcut.extrude(V(0, 0, zf + 0.2)))

    # Big rounded window border groove & hexagons
    wx0, wx1, wz0, wz1 = WIN_WORLD
    cs = [pl_f.inverse().multVec(V(x, 1.5, z)) for x in (wx0, wx1) for z in (wz0, wz1)]
    lx0, lx1 = min(p.x for p in cs), max(p.x for p in cs)
    ly0, ly1 = min(p.y for p in cs), max(p.y for p in cs)
    win_face = rr_face(lx0, ly0, lx1, ly1, WIN_R, 0.0)
    ring_outer = rr_face(lx0 - GROOVE_OFF - GROOVE_W, ly0 - GROOVE_OFF - GROOVE_W,
                         lx1 + GROOVE_OFF + GROOVE_W, ly1 + GROOVE_OFF + GROOVE_W,
                         WIN_R + GROOVE_OFF + GROOVE_W, -0.2).extrude(V(0, 0, GROOVE_DEPTH + 0.2))
    ring_inner = rr_face(lx0 - GROOVE_OFF, ly0 - GROOVE_OFF, lx1 + GROOVE_OFF, ly1 + GROOVE_OFF,
                         max(0.5, WIN_R - GROOVE_OFF), -0.3).extrude(V(0, 0, GROOVE_DEPTH + 0.4))
    cut_plate_cutters.append(ring_outer.cut(ring_inner))

    s = HEX_S
    h_touch = math.sqrt(3.0) * s
    k = 1.0 + LATTICE_W_WEB / h_touch
    dx = k * 1.5 * s; dy = k * h_touch; st = dy / 2.0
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
    new_front = plate_cut.fuse(Part.makeCompound(kept_bosses)).removeSplitter()
    if not new_front.isValid() or len(new_front.Solids) != 1:
        raise RuntimeError("New front panel not one valid solid")
    return new_front


def translate_feature_solids_by_group(feat, pl_link):
    # For each solid in feature Shape, compute world center Z, translate by local vector for upper/lower dz
    s_comp = feat.Shape
    solids = s_comp.Solids if s_comp.Solids else [s_comp]
    new_solids = []
    for s in solids:
        w = s.copy()
        w.Placement = pl_link.multiply(w.Placement)
        b = w.BoundBox
        zc = (b.ZMin + b.ZMax) / 2.0
        dz = DZ_U if zc > 19.5 else DZ_L
        loc_v = pl_link.Rotation.inverted().multVec(V(0, 0, dz))
        sc = s.copy()
        sc.translate(loc_v)
        new_solids.append(sc)
    return Part.makeCompound(new_solids)


def main():
    master = App.openDocument(str(MASTER_PATH))
    master.recompute()
    links = {o.ComponentKey: o for o in master.Objects if o.TypeId == "App::Link" and "ComponentKey" in o.PropertiesList}

    lk_f = links["Case_Panel_Front"]
    orig_world = Part.Shape(); orig_world.read(str(FRONT_SOURCE_BREP))
    orig_root = orig_world.copy(); orig_root.transformShape(lk_f.LinkPlacement.inverse().toMatrix(), True)
    new_front_root = build_front(orig_root, lk_f.LinkPlacement)

    lk_up = links["Front_USB_Ports"]
    lk_uf = links["Front_USB_Fasteners"]
    up_doc = lk_up.LinkedObject.Document
    uf_doc = lk_uf.LinkedObject.Document

    # Compute new local shapes per feature for ports & fasteners
    new_up_feats = [(f, translate_feature_solids_by_group(f, lk_up.LinkPlacement)) for f in up_doc.getObject("ComponentRoot").Group if f.TypeId == "Part::Feature"]
    new_uf_feats = [(f, translate_feature_solids_by_group(f, lk_uf.LinkPlacement)) for f in uf_doc.getObject("ComponentRoot").Group if f.TypeId == "Part::Feature"]

    def to_world_of(lk, local_shape):
        w = local_shape.copy()
        w.Placement = lk.LinkPlacement.multiply(w.Placement)
        return w

    def to_world_feat(lk, feat, new_local):
        w = new_local.copy()
        w.Placement = lk.LinkPlacement.multiply(feat.Placement)
        return w

    new_world_f = to_world_of(lk_f, new_front_root)
    new_up_world_parts = [to_world_feat(lk_up, f, nl) for f, nl in new_up_feats]
    new_uf_world_parts = [to_world_feat(lk_uf, f, nl) for f, nl in new_uf_feats]

    # Build pool of solids of modified groups and all other links
    mod_world = {
        "Case_Panel_Front": new_world_f,
        "Front_USB_Ports": Part.makeCompound([s for p in new_up_world_parts for s in p.Solids]),
        "Front_USB_Fasteners": Part.makeCompound([s for p in new_uf_world_parts for s in p.Solids]),
    }
    overlaps = []
    pool = []
    for o in master.Objects:
        if o.TypeId != "App::Link":
            continue
        k = getattr(o, "ComponentKey", o.Name)
        ws = mod_world[k] if k in mod_world else o.Shape
        for s in ws.Solids:
            pool.append((k, s.BoundBox, s))
    mod_keys = set(mod_world.keys())
    seen_pairs = set()
    for s_mk in mod_keys:
        for s in mod_world[s_mk].Solids:
            sb = s.BoundBox
            for ok, ob, os in pool:
                if ok == s_mk:
                    continue
                pair_id = tuple(sorted((s_mk, ok))) + (round(sb.XMin,3), round(sb.ZMin,3), round(ob.XMin,3), round(ob.ZMin,3))
                if sb.XMax <= ob.XMin + 1e-5 or ob.XMax <= sb.XMin + 1e-5 or sb.YMax <= ob.YMin + 1e-5 or ob.YMax <= sb.YMin + 1e-5 or sb.ZMax <= ob.ZMin + 1e-5 or ob.ZMax <= sb.ZMin + 1e-5:
                    continue
                v = s.common(os).Volume
                if v > 1e-4:
                    overlaps.append((s_mk, ok, round(v, 4)))
    if overlaps:
        raise RuntimeError(f"Cross-link overlaps after USB move (nothing written): {overlaps[:10]}")

    # Verify leads contact with moved ports (distance ~0)
    leads_dist = mod_world["Front_USB_Ports"].distToShape(by_key_shape(links["Front_Panel_Leads"]))[0]
    if leads_dist > 0.2:
        raise RuntimeError(f"USB leads detached from moved ports (min dist {leads_dist})")

    # Write component files
    for f, nl in new_up_feats:
        f.Shape = nl
        f.Label = f.Label  # unchanged
    up_doc.recompute()
    up_doc.save()

    for f, nl in new_uf_feats:
        f.Shape = nl
    uf_doc.recompute()
    uf_doc.save()

    f_doc = lk_f.LinkedObject.Document
    f_body = [o for o in f_doc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
    f_body.Shape = new_front_root
    f_doc.getObject("ComponentRoot").Label = LABEL_ROOT
    f_doc.recompute()
    f_doc.save()

    master.recompute()
    for o in master.Objects:
        if o.TypeId == "App::Link" and o.ViewObject is not None:
            vis = (o.Name != "PSU_Power_Cables")
            o.Visibility = vis
            o.ViewObject.Visibility = vis
    master.save()

    out_report = {
        "passed": True,
        "usb_centers_world_z_old_mm": [26.0, 13.0],
        "usb_centers_world_z_new_mm": [26.0 + DZ_U, 13.0 + DZ_L],
        "dz_upper_mm": DZ_U,
        "dz_lower_mm": DZ_L,
        "center_pitch_old_mm": 13.0,
        "center_pitch_new_mm": 12.0,
        "cutout_vertical_gap_old_mm": 6.5,
        "cutout_vertical_gap_new_mm": 5.5,
        "moved_usb_ports_and_fasteners_and_4_bosses_together": True,
        "leads_min_distance_mm": round(leads_dist, 4),
        "cross_link_overlaps_gt_1e-4_mm3": overlaps,
    }
    REPORT_PATH.write_text(json.dumps(out_report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("USB_REPOSITION_REPORT " + json.dumps(out_report, ensure_ascii=False))


def by_key_shape(lk):
    return lk.Shape


main()
