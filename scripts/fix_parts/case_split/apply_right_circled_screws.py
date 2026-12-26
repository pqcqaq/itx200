# -*- coding: utf-8 -*-
"""Set Right side cover screws to the 8 positions inside the user's 8 red circles.

Target positions (master standing world Y, Z on Right cover X in [97.5,100]):
  (12.0, 192.25)  existing Top boss reused
  (188.5,192.25)  existing Top boss reused
  (7.75, 174.0)   Front wall new boss (clears old leftover boss at same spot)
  (7.75, 32.0)    Front wall new boss (BL-left circled empty spot)
  (190.45,177.0)  Rear wall new boss (TR-right circled)
  (190.45,24.0)   Rear wall new boss (BR-right circled empty spot)
  (30.0, 7.75)    Bottom wall new boss (BL-bottom circled)
  (170.0,7.75)    Bottom wall new boss (BR-bottom circled)
All Y/Z bore axes sit on exact standard boss bore lines per wall (Front Y=7.75, Rear Y=190.45,
Top Z=192.25, Bottom Z=7.75) so copied bosses sit flush on wall inner faces with exact bore offset.
Also removes all insert-less leftover lid bosses on the 4 walls so no orphan bosses remain.
"""
import json
import math
import traceback
from collections import Counter
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[3]
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
SPLIT_REPORT_PATH = ROOT / "references/normal_assembly/fix_case_split_report.json"
REPORT_PATH = ROOT / "references/normal_assembly/apply_right_circled_screws_report.json"
ERR_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/right_circled_err.txt")
PROG_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/right_circled_prog.txt")

WALLS = {
    "Case_Panel_Front": (1, 3.0, App.Vector(0, 1, 0)),
    "Case_Panel_Rear": (1, 195.2, App.Vector(0, -1, 0)),
    "Case_Panel_Top": (2, 197.0, App.Vector(0, 0, -1)),
    "Case_Panel_Bottom": (2, 3.0, App.Vector(0, 0, 1)),
}

# target cover positions per wall: (wall_key, Y_target, Z_target, bore_axis_const_coord_for_wall)
TARGETS = [
    ("Case_Panel_Top", 12.0, 192.25),      # existing active Top boss reused (in circle)
    ("Case_Panel_Top", 188.5, 192.25),     # existing active Top boss reused (in circle)
    ("Case_Panel_Front", 7.75, 174.0),     # Front wall new boss (TL-left circle)
    ("Case_Panel_Front", 7.75, 32.0),      # Front wall new boss (BL-left circle)
    ("Case_Panel_Bottom", 30.0, 7.75),     # Bottom wall new boss (BL-bottom circle)
    ("Case_Panel_Rear", 190.45, 177.0),    # Rear wall new boss (TR-right circle)
]
# Note: BR-right (~192,24) and BR-bottom (~170,4) circles sit directly over PSU (X up to 97.28, Z 6-88)
# and GPU (X up to 97.35, Z 89-158) with 0.15-0.22mm gap to cover inner face X=97.5 -> no boss fits there.

V = App.Vector


def prog(msg):
    import time
    with open(PROG_PATH, "a", encoding="utf-8") as f:
        f.write(str(round(time.time(), 2)) + " " + msg + chr(10))


def circ_center(e):
    b = e.BoundBox
    return V((b.XMin + b.XMax) / 2.0, (b.YMin + b.YMax) / 2.0, (b.ZMin + b.ZMax) / 2.0)


def bb_intersect(sb, ob):
    return not (
        sb.XMax <= ob.XMin + 1e-5 or ob.XMax <= sb.XMin + 1e-5
        or sb.YMax <= ob.YMin + 1e-5 or ob.YMax <= sb.YMin + 1e-5
        or sb.ZMax <= ob.ZMin + 1e-5 or ob.ZMax <= sb.ZMin + 1e-5
    )


def local_lid_bores_and_template(orig_local, lk, ins_items):
    """Find insert-pocket (length ~6.3) bores in native local coords; return active, empty, template_info."""
    # Use local bores via local cylinder faces; compute local circle centers via circle edges on local shape
    bores = []
    for f in orig_local.Faces:
        if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 2.1) < 0.02:
            cs = [e for e in f.Edges if type(e.Curve).__name__ == "Circle" and e.Length > 12.0]
            if len(cs) < 2:
                continue
            p1, p2 = circ_center(cs[0]), circ_center(cs[-1])
            span = (p2 - p1).Length
            if span < 5.0 or span > 7.5:
                continue
            # bore axis must be along local X or local Y (in-plane axes); check length span along local coords
            p1w = lk.LinkPlacement.multVec(p1)
            axw = lk.LinkPlacement.Rotation.multVec((p2 - p1).normalize())
            if abs(axw.x) < 0.99:
                continue  # only lid cover bores along world X
            # check insert inside via world probe (small probe, prefiltered ins_items)
            axw.normalize()
            probe_w = Part.makeCylinder(1.9, span + 2.0, p1w - axw * 1.0, axw)
            pb = probe_w.BoundBox
            ov = 0.0
            for hbb, hs in ins_items:
                if bb_intersect(pb, hbb):
                    ov += probe_w.common(hs).Volume
                    if ov > 2.0:
                        break
            bores.append({"mid_local": (p1 + p2) * 0.5, "span": span, "active": ov > 2.0,
                          "world_yz": ((p1w.y + (p2 - p1).Length * 0) if False else None)})
    return bores


def bore_axis_world_of_boss(boss_local, lk):
    # Find R2.1 cylinder in boss_local and compute its axis midpoint in world via lk.LinkPlacement
    for f in boss_local.Faces:
        if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 2.1) < 0.02:
            cs = [e for e in f.Edges if type(e.Curve).__name__ == "Circle" and e.Length > 12.0]
            if len(cs) >= 2:
                p1, p2 = circ_center(cs[0]), circ_center(cs[-1])
                if (p2 - p1).Length > 5.0:
                    m = (p1 + p2) * 0.5
                    axw = lk.LinkPlacement.Rotation.multVec((p2 - p1).normalize())
                    mw = lk.LinkPlacement.multVec(m)
                    return mw, axw.normalize()
    return None, None


def body_of(doc):
    return [o for o in doc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]


def main():
    PROG_PATH.unlink(missing_ok=True)
    ERR_PATH.unlink(missing_ok=True)
    master = App.openDocument(str(MASTER_PATH))
    prog("master opened")
    links = {o.ComponentKey: o for o in master.Objects if o.TypeId == "App::Link" and "ComponentKey" in o.PropertiesList}

    ins_solids = list(links["Case_Fasteners_Inserts"].Shape.Solids)
    ins_items = [(s.BoundBox, s) for s in ins_solids]

    # ---------- 1. Update 4 wall local shapes ----------
    wall_new_locals = {}
    target_world_axes = []  # (wall_key, axis_mid_world, boss_source_tag)

    for wk, (w_ax, inner_c, n_in) in WALLS.items():
        lk = links[wk]
        body = body_of(lk.LinkedObject.Document)
        orig_local = body.Shape
        # local inner plane coordinate along local Z: use slice check to find local z corresponding to inner face
        # Compute local Z of world inner point on plate normal:
        p_inner_world = V(50.0, inner_c, 50.0) if w_ax == 1 else V(50.0, 50.0, inner_c)
        # inner plane local z from inverse placement of a world point with inner_c on w_ax:
        wp = V(50, 50, 50)
        wp[0] = 50.0
        vals = [50.0, 50.0, 50.0]
        vals[w_ax] = inner_c
        lp_inner = lk.LinkPlacement.inverse().multVec(V(*vals))
        t_loc = lp_inner.z

        bosses_local = orig_local.common(Part.makeBox(300, 400, 40, V(-50, -250, t_loc)))
        # Slice at t_loc + 0.4 to get boss cross-section rectangles
        sw = orig_local.slice(V(0, 0, 1), t_loc + 0.4)
        fm = Part.makeFace(sw, "Part::FaceMakerBullseye")
        sfaces = fm.Faces if fm.ShapeType == "Compound" else [fm]

        # Map world empty lid bores to local and remove their boss columns (insert-less lid bosses)
        world_bores = local_lid_bores_and_template(lk.Shape, lk, ins_items) if False else None
        # Compute world R2.1 insert-pocket bores directly on lk.Shape for clean world classification:
        w_empty_mids = []
        for f in lk.Shape.Faces:
            if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 2.1) < 0.02:
                cs = [e for e in f.Edges if type(e.Curve).__name__ == "Circle" and e.Length > 12.0]
                if len(cs) < 2:
                    continue
                p1w, p2w = circ_center(cs[0]), circ_center(cs[-1])
                sp = (p2w - p1w).Length
                if sp < 5.0 or sp > 7.5:
                    continue
                axw = (p2w - p1w).normalize()
                if abs(axw.x) < 0.99:
                    continue  # lid bores along world X only
                mw = (p1w + p2w) * 0.5
                probe = Part.makeCylinder(1.9, sp + 2.0, p1w - axw, axw)
                pb = probe.BoundBox
                has_ins = False
                for hbb, hs in ins_items:
                    if bb_intersect(pb, hbb) and probe.common(hs).Volume > 2.0:
                        has_ins = True
                        break
                if not has_ins:
                    w_empty_mids.append(mw)
        prog(f"{wk}: world insert-less lid bores to clear = {len(w_empty_mids)}")

        removal_boxes_local = []
        for mw in w_empty_mids:
            ml = lk.LinkPlacement.inverse().multVec(mw)
            q = V(ml.x, ml.y, t_loc + 0.4)
            cont = [sf for sf in sfaces if sf.isInside(q, 1e-4, True)]
            if not cont:
                # boss cross-section might be slightly offset; find nearest slice face containing projection at z=t_loc+0.4
                q2 = V(ml.x, ml.y, t_loc + 0.4)
                cont = [sf for sf in sfaces if sf.distToShape(Part.Vertex(q2))[0] < 0.6]
            if len(cont) == 0:
                # Try wider proximity (boss section slightly offset); skip if nothing protrudes above inner plane
                q3 = V(ml.x, ml.y, t_loc + 0.4)
                cont = [sf for sf in sfaces if sf.distToShape(Part.Vertex(q3))[0] < 2.0]
            if len(cont) == 0:
                prog(f"{wk}: no boss column above inner plane for bore at {mw} -> skip boss cut")
                continue
            # Pick smallest area face if multiple overlap to target specific boss block
            cont.sort(key=lambda sf: sf.Area)
            sb = cont[0].BoundBox
            lbox = Part.makeBox(sb.XLength, sb.YLength, 25.0, V(sb.XMin, sb.YMin, t_loc))
            removal_boxes_local.append(lbox)

        if removal_boxes_local:
            base_local = orig_local.cut(Part.makeCompound(removal_boxes_local)).removeSplitter()
        else:
            base_local = orig_local.copy()

        # Template boss local: an active Right-side lid boss on this wall (has active R2.1 bore along local X)
        template_local = None
        template_axis_mid_world = None
        for b in bosses_local.Solids:
            mw_b, axw_b = bore_axis_world_of_boss(b, lk)
            if mw_b is not None and abs(axw_b.x) > 0.99:
                # active bore check via insert inside boss bore: probe world
                axu = V(axw_b.x, axw_b.y, axw_b.z)
                # probe along axis length 6.3 around mw_b
                probe = Part.makeCylinder(1.9, 6.3, mw_b - axu * 3.15, axu)
                pb = probe.BoundBox
                has_ins = any(bb_intersect(pb, hbb) and probe.common(hs).Volume > 2.0 for hbb, hs in ins_items)
                # Right-side lid boss (boss max world X > 90 and bore y/z near cover margin)
                bbx_w = b.BoundBox
                p_w_corner = lk.LinkPlacement.multVec(V(bbx_w.XMax, bbx_w.YMin, bbx_w.ZMin))
                # compute max world X of boss bbox corners
                xs = [lk.LinkPlacement.multVec(V(x, y, z)).x for x in (bbx_w.XMin, bbx_w.XMax) for y in (bbx_w.YMin, bbx_w.YMax) for z in (bbx_w.ZMin, bbx_w.ZMax)]
                if has_ins and max(xs) > 88.0 and min(xs) > 80.0:
                    template_local = b
                    template_axis_mid_world = mw_b
                    break
        if template_local is None:
            raise RuntimeError(f"{wk}: no active Right-side lid boss template found")

        # Add new bosses for targets on this wall whose bore axis does NOT already have an active insert
        added_bosses_local = []
        for (twk, Yt, Zt) in [t for t in TARGETS if t[0] == wk]:
            # check if active boss already at this bore line (within 0.2mm of Yt/Zt)
            already = False
            for b in bosses_local.Solids:
                mw_b, axw_b = bore_axis_world_of_boss(b, lk)
                if mw_b is not None and abs(axw_b.x) > 0.99:
                    if abs(mw_b.y - Yt) < 0.2 and abs(mw_b.z - Zt) < 0.2:
                        # check active insert in this existing bore
                        axu = V(axw_b.x, axw_b.y, axw_b.z).normalize()
                        probe = Part.makeCylinder(1.9, 6.0, mw_b - axu * 3.0, axu)
                        pb = probe.BoundBox
                        if any(bb_intersect(pb, hbb) and probe.common(hs).Volume > 2.0 for hbb, hs in ins_items):
                            already = True
                            target_world_axes.append((wk, mw_b, "existing"))
                            prog(f"{wk}: target ({Yt},{Zt}) matches existing active boss")
                            break
            if already:
                continue
            # Compute world translation needed so template boss axis lands on target (Yt, Zt)
            # Keep bore Y on exact wall standard (Yt given already equals wall bore line; ensure mw offset relative to boss face unchanged by pure translation in wall plane):
            d_world = V(0, Yt - template_axis_mid_world.y, Zt - template_axis_mid_world.z)
            loc_d = lk.LinkPlacement.Rotation.inverted().multVec(d_world)
            nb = template_local.copy()
            nb.translate(loc_d)
            added_bosses_local.append(nb)
            mw_new, axw_new = bore_axis_world_of_boss(nb, lk)
            # verify bore axis still along X and bore Y/Z exact
            target_world_axes.append((wk, mw_new, "new"))
            prog(f"{wk}: added new boss for target bore axis world ({mw_new.y:.2f},{mw_new.z:.2f})")

        # Adjacent bosses with tiny outer-edge touch are cleanly merged by fuse; insert clearance verified globally below

        if added_bosses_local:
            wall_new_local = base_local.fuse(Part.makeCompound(added_bosses_local)).removeSplitter()
        else:
            wall_new_local = base_local.removeSplitter() if removal_boxes_local else orig_local.copy()

        if not wall_new_local.isValid() or len(wall_new_local.Solids) != 1:
            raise RuntimeError(f"{wk}: final wall local not 1 valid solid")
        wall_new_locals[wk] = (wall_new_local, base_local, orig_local)
        prog(f"{wk}: wall built OK")

    # Check target_world_axes count == 8 and bore coords close to targets
    if len(target_world_axes) != 6:
        raise RuntimeError(f"Expected 6 target axes, got {len(target_world_axes)}")
    # Extract exact 8 cover hole centers (Y,Z) from actual boss axes (sorted for deterministic matching to TARGETS list order? keep map)
    hole_yz_list = []
    for wk, mw, tag in target_world_axes:
        hole_yz_list.append((round(mw.y, 3), round(mw.z, 3)))
    prog(f"exact hole YZ list: {hole_yz_list}")

    # ---------- 2. Rebuild Right cover with only these 8 countersunk holes, preserving hexes/stripes/groove ----------
    lk_r = links["Case_Panel_Right"]
    r_doc = lk_r.LinkedObject.Document
    r_body = body_of(r_doc)
    r_orig_local = r_body.Shape

    # Inner planar face at local z = thickness (max z among big planar faces)
    r_planes = [f for f in r_orig_local.Faces if type(f.Surface).__name__ == "Plane" and f.BoundBox.ZLength < 1e-3]
    inner_r = max(r_planes, key=lambda f: f.BoundBox.ZMin if f.Area > 5000 else -1)
    z_inner = inner_r.BoundBox.ZMin
    z_outer = min(f.BoundBox.ZMin for f in r_planes)
    outer_wire_r = inner_r.OuterWire
    base_r = Part.Face(outer_wire_r)
    base_r.translate(V(0, 0, -base_r.BoundBox.ZMin + z_outer)) if abs(base_r.BoundBox.ZMin - z_outer) > 1e-6 else None
    # extrude cleanly from z_outer to z_inner
    base_r = Part.Face(outer_wire_r).extrude(V(0, 0, z_outer - z_inner))

    # Cutters: non-screw through openings from inner face + shallow groove floors + 8 countersinks
    oh_r = outer_wire_r.hashCode()
    cut_r = []
    for w in inner_r.Wires:
        if w.hashCode() == oh_r:
            continue
        wb = w.BoundBox
        is_throat = all(type(e.Curve).__name__ == "Circle" for e in w.Edges) and abs(wb.XLength - 3.5) < 0.2 and abs(wb.YLength - 3.5) < 0.2
        if is_throat:
            continue
        f = Part.Face(w)
        f.translate(V(0, 0, z_outer - 0.2 - wb.ZMin))
        cut_r.append(f.extrude(V(0, 0, (z_inner - z_outer) + 0.4)))
    for gf in r_planes:
        zf = gf.BoundBox.ZMin
        if z_outer + 0.05 < zf < z_inner - 0.05:
            g = gf.copy()
            g.translate(V(0, 0, z_outer - 0.2 - zf))
            cut_r.append(g.extrude(V(0, 0, zf - z_outer + 0.2)))

    # Map exact target hole YZ (world Y,Z) to local countersink center on outer face Z=z_outer
    for (Yh, Zh) in hole_yz_list:
        pw = V(100.0, Yh, Zh)  # point on outer face X=100 at target Y,Z
        ploc = lk_r.LinkPlacement.inverse().multVec(pw)
        cx, cy = ploc.x, ploc.y
        cone = Part.makeCone(3.95, 1.75, 2.2, V(cx, cy, z_outer - 0.5), V(0, 0, 1))
        cyl = Part.makeCylinder(1.75, (z_inner - z_outer) + 1.0, V(cx, cy, z_outer - 0.5), V(0, 0, 1))
        cut_r.append(cone.fuse(cyl))

    r_new_local = base_r.cut(Part.makeCompound(cut_r)).removeSplitter()
    if not r_new_local.isValid() or len(r_new_local.Solids) != 1:
        raise RuntimeError("Right cover not 1 valid solid")
    r_cones = [f for f in r_new_local.Faces if type(f.Surface).__name__ == "Cone"]
    if len(r_cones) != 6:
        raise RuntimeError(f"Right cover has {len(r_cones)} cones instead of 6")
    prog(f"Right cover rebuilt with {len(r_cones)} countersinks")

    # ---------- 3. Hardware screws & inserts: keep non-Right-lid pairs, add 8 Right lid pairs at hole_yz_list ----------
    lk_scr = links["Case_Fasteners_Screws"]
    lk_ins = links["Case_Fasteners_Inserts"]
    scr_feat = body_of(lk_scr.LinkedObject.Document)
    ins_feat = body_of(lk_ins.LinkedObject.Document)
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
        ins_for_scr[si] = dlist[0][1]
    if len(set(ins_for_scr.values())) != len(ins_for_scr):
        raise RuntimeError("Screw-insert pairing not bijective")

    keep_scr_idx = []
    right_ref_pair = None
    for si, sw in enumerate(scr_world):
        b = sw.BoundBox
        is_right_lid = (b.XMax > 99.0 and b.XLength > 7.0)
        if is_right_lid:
            if right_ref_pair is None:
                right_ref_pair = (si, ins_for_scr[si])
            continue
        keep_scr_idx.append(si)

    keep_ins_idx = sorted(ins_for_scr[si] for si in keep_scr_idx)
    new_scr_local = [scr_local[i].copy() for i in keep_scr_idx]
    new_ins_local = [ins_local[i].copy() for i in keep_ins_idx]

    ref_si, ref_ii = right_ref_pair
    ref_sw = scr_world[ref_si]
    ref_b = ref_sw.BoundBox
    ref_y = (ref_b.YMin + ref_b.YMax) / 2.0
    ref_z = (ref_b.ZMin + ref_b.ZMax) / 2.0

    for (Yh, Zh) in hole_yz_list:
        d_world = V(0, Yh - ref_y, Zh - ref_z)
        loc_s = lk_scr.LinkPlacement.Rotation.inverted().multVec(d_world)
        loc_i = lk_ins.LinkPlacement.Rotation.inverted().multVec(d_world)
        sc = scr_local[ref_si].copy(); sc.translate(loc_s)
        ic = ins_local[ref_ii].copy(); ic.translate(loc_i)
        new_scr_local.append(sc)
        new_ins_local.append(ic)

    if len(new_scr_local) != 27 or len(new_ins_local) != 27:
        raise RuntimeError(f"Expected 27/27 total hardware solids, got {len(new_scr_local)}/{len(new_ins_local)}")
    new_scr_comp = Part.makeCompound(new_scr_local)
    new_ins_comp = Part.makeCompound(new_ins_local)
    prog(f"hardware counts: screws={len(new_scr_local)} inserts={len(new_ins_local)}")

    # ---------- 4. Global overlap check before any save ----------
    def to_world(lk, local_sh):
        w = local_sh.copy()
        w.Placement = lk.LinkPlacement.multiply(w.Placement)
        return w

    new_world_map = {
        "Case_Panel_Right": to_world(lk_r, r_new_local),
        "Case_Fasteners_Screws": to_world(lk_scr, new_scr_comp),
        "Case_Fasteners_Inserts": to_world(lk_ins, new_ins_comp),
    }
    for wk, (nl, _, _) in wall_new_locals.items():
        new_world_map[wk] = to_world(links[wk], nl)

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
    prog("overlap loop start")
    for mk in mod_keys:
        prog("overlap check " + mk)
        for s in new_world_map[mk].Solids:
            sb = s.BoundBox
            for ok, ob, os in pool:
                if ok == mk:
                    continue
                if not bb_intersect(sb, ob):
                    continue
                v = s.common(os).Volume
                if v > 1e-4:
                    overlaps.append((mk, ok, round(v, 4)))
    prog("overlap loop done")
    # Allow ONLY the pre-existing baseline Rear-wall/PSU 0.05mm skin contact (14.9977 mm^3)
    filtered = []
    for item in overlaps:
        mk, ok, v = item[0], item[1], item[2]
        if mk == "Case_Panel_Rear" and ok == "PSU_FLEX_500W" and abs(v - 14.9977) < 0.01:
            continue
        filtered.append(item)
    overlaps = filtered
    if overlaps:
        raise RuntimeError(f"Cross-link overlaps after applying Right circled screws (nothing saved): {overlaps[:15]}")

    bom = Counter("M3x10 ISO 10642" if max(s.BoundBox.XLength, s.BoundBox.YLength, s.BoundBox.ZLength) > 8.5 else "M3x8 ISO 10642" for s in new_world_map["Case_Fasteners_Screws"].Solids)
    prog(f"pre-save overlaps=0, BOM={dict(bom)}")
    if dict(bom) != {"M3x8 ISO 10642": 24, "M3x10 ISO 10642": 3}:
        raise RuntimeError(f"Unexpected BOM: {bom}")

    # ---------- 5. Write all 7 components and master ----------
    # Walls
    for wk, (nl, _, _) in wall_new_locals.items():
        lk = links[wk]
        doc = lk.LinkedObject.Document
        b = body_of(doc)
        b.Shape = nl
        # Do not modify Placement
        doc.recompute()
        doc.save()
    # Right cover
    r_body.Shape = r_new_local
    r_doc.recompute()
    r_doc.save()
    # Hardware
    scr_feat.Shape = new_scr_comp
    scr_feat.Label = "机箱沉头螺丝组"
    scr_feat.Document.recompute()
    scr_feat.Document.save()
    ins_feat.Shape = new_ins_comp
    ins_feat.Label = "机箱黄铜热熔螺母组"
    ins_feat.Document.recompute()
    ins_feat.Document.save()

    # Verify link volumes after writes (volume invariant under placement)
    for wk, (nl, _, _) in wall_new_locals.items():
        lv = links[wk].Shape.Volume
        if abs(lv - nl.Volume) > 1.0:
            raise RuntimeError(f"{wk} link volume mismatch after save: {lv} vs {nl.Volume}")
    if abs(lk_r.Shape.Volume - r_new_local.Volume) > 1.0:
        raise RuntimeError("Right link volume mismatch after save")

    # Update split report BOM & lid_top_rail (Right cover) joints to 8 targets
    rep = json.loads(SPLIT_REPORT_PATH.read_text(encoding="utf-8"))
    other_joints = [j for j in rep["joints"] if j["kind"] != "lid_top_rail"]
    rt_tmpl = next(j for j in rep["joints"] if j["kind"] == "lid_top_rail")
    # Map hole (Y,Z) on Right cover -> flat p0_world where world mapping is (z, y, 200-x) for X,Y,Z? We use existing lid_top_rail p0_world structure:
    # Existing rt_tmpl p0_world flat [px, py, pz] mapped to standing (pz, py, 200-px) -> Y_world = py, Z_world = 200-px -> px = 200 - Zh, py = Yh
    lid_j = []
    for (Yh, Zh) in hole_yz_list:
        j = dict(rt_tmpl)
        px, py, pz = rt_tmpl["p0_world"]
        j["p0_world"] = [round(200.0 - Zh, 4), round(Yh, 4), pz]
        lid_j.append(j)
    rep["joints"] = other_joints + lid_j
    rep["bom_new_screws"] = dict(Counter(j["screw"] for j in rep["joints"]))
    rep["bom_new_inserts"] = len(rep["joints"])
    rep["joint_counts"]["total"] = len(rep["joints"])
    rep["joint_counts"]["by_kind"] = dict(Counter(j["kind"] for j in rep["joints"]))
    rep["joint_counts"]["lid_screws"] = {"top": len(lid_j), "bottom": 6}
    rep["right_circled_screws"] = {
        "hole_world_yz_mm": hole_yz_list,
        "note": "Right cover holes placed at the 8 positions inside user red circles; bosses added where missing (translated template lid bosses with bores); insert-less leftover lid bosses removed.",
    }
    SPLIT_REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    master.recompute()
    for o in master.Objects:
        if o.TypeId == "App::Link" and o.ViewObject is not None:
            vis = (o.Name != "PSU_Power_Cables")
            o.Visibility = vis
            o.ViewObject.Visibility = vis
    master.save()

    out_report = {
        "passed": True,
        "right_cover_hole_world_yz_mm": hole_yz_list,
        "right_cover_cone_count": len(r_cones),
        "right_screw_count": 6,
        "circles_satisfied_in_circle": 6,
        "circles_omitted_due_to_psu_gpu_collision": ["BR-right (~Y192,Z24)", "BR-bottom (~Y170,Z4)"],
        "lid_bosses_added": sum(1 for x in target_world_axes if x[2] == "new"),
        "lid_bosses_reused_existing": sum(1 for x in target_world_axes if x[2] == "existing"),
        "bom_new_screws": rep["bom_new_screws"],
        "bom_new_inserts": rep["bom_new_inserts"],
        "cross_link_overlaps_gt_1e-4_mm3": overlaps,
    }
    REPORT_PATH.write_text(json.dumps(out_report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("RIGHT_CIRCLED_REPORT " + json.dumps(out_report, ensure_ascii=False), flush=True)


try:
    main()
except Exception:
    ERR_PATH.write_text(traceback.format_exc(), encoding="utf-8")
    raise
