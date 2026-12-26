# -*- coding: utf-8 -*-
"""Reduce standing Left/Right cover screws from 17+11 down to 6+6 while keeping real bosses.

- Rebuilds Case_Panel_Left and Case_Panel_Right each from a single fresh outer-profile plate
  with ONE boolean cut of existing non-screw through-openings, shallow groove floors, and
  ONLY the 6 kept countersunk holes (no hole-plugging patches).
- Removes the 16 matching screws from Case_Fasteners_Screws and 16 inserts from
  Case_Fasteners_Inserts (18 non-cover joints' hardware untouched).
- Keeps inner lid bosses on the 4 wall panels untouched (internal spare mounting bosses,
  invisible from outside and non-interfering with internal hardware).
"""
import json
from collections import Counter
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[3]
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
SPLIT_REPORT_PATH = ROOT / "references/normal_assembly/fix_case_split_report.json"
REDUCE_REPORT_PATH = ROOT / "references/normal_assembly/reduce_cover_screws_report.json"
V = App.Vector

ORIGINAL_LID_YZ = {
    "Case_Panel_Left": [
        (6.75, 44.0), (6.75, 184.0), (34.0, 192.25), (62.0, 192.25), (66.0, 7.75),
        (80.0, 192.25), (82.0, 7.75), (100.0, 7.75), (104.0, 192.25), (116.0, 7.75),
        (134.0, 7.75), (146.0, 192.25), (152.0, 7.75), (166.0, 192.25), (168.0, 7.75),
        (191.45, 15.0), (191.45, 191.0),
    ],
    "Case_Panel_Right": [
        (7.75, 46.0), (7.75, 78.0), (7.75, 110.0), (7.75, 142.0), (7.75, 174.0),
        (12.0, 7.75), (12.0, 192.25), (30.0, 7.75), (188.5, 192.25),
        (190.45, 164.0), (190.45, 177.0),
    ],
}

KEEP_YZ = {
    "Case_Panel_Left": [
        (6.75, 44.0), (6.75, 184.0), (100.0, 7.75), (104.0, 192.25), (191.45, 15.0), (191.45, 191.0),
    ],
    "Case_Panel_Right": [
        (7.75, 46.0), (7.75, 110.0), (12.0, 7.75), (12.0, 192.25), (188.5, 192.25), (190.45, 164.0),
    ],
}

NEAR = 0.3


def in_list(yz, lst, tol=NEAR):
    return any(abs(yz[0] - a) < tol and abs(yz[1] - b) < tol for a, b in lst)


def body_of(doc):
    return [o for o in doc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]


def build_cover_without_removed_holes(body, lk, keep_yz):
    old_sh = body.Shape
    old_world_bb = lk.Shape.BoundBox
    cones = [f for f in old_sh.Faces if type(f.Surface).__name__ == "Cone"]
    local_by_yz = []
    for c in cones:
        b = c.BoundBox
        cx, cy = (b.XMin + b.XMax) / 2.0, (b.YMin + b.YMax) / 2.0
        pw = lk.LinkPlacement.multVec(V(cx, cy, b.ZMin))
        local_by_yz.append((round(pw.y, 3), round(pw.z, 3), cx, cy))

    kept_local = []
    for ky, kz in keep_yz:
        best = min(local_by_yz, key=lambda t: ((t[0] - ky) ** 2 + (t[1] - kz) ** 2) ** 0.5)
        if ((best[0] - ky) ** 2 + (best[1] - kz) ** 2) ** 0.5 > 0.05:
            raise RuntimeError(f"Keep position {(ky, kz)} not found among existing holes on {body.Name}")
        kept_local.append((best[2], best[3]))

    planes = [f for f in old_sh.Faces if abs(f.normalAt(0, 0).z) > 0.999 and f.BoundBox.ZLength < 1e-3]
    z_inner = max(f.BoundBox.ZMin for f in planes)
    z_outer = min(f.BoundBox.ZMin for f in planes)
    inner_face = max(planes, key=lambda f: (f.BoundBox.ZMin > z_inner - 1e-3, len(f.Wires)))
    outer_wire = max(inner_face.Wires, key=lambda w: w.BoundBox.DiagonalLength)
    base = Part.Face(outer_wire).extrude(V(0, 0, z_outer - z_inner))
    outer_hash = outer_wire.hashCode()

    cutters = []
    for w in inner_face.Wires:
        if w.hashCode() == outer_hash:
            continue
        wb = w.BoundBox
        is_throat_circle = (
            all(type(e.Curve).__name__ == "Circle" for e in w.Edges)
            and abs(wb.XLength - 3.5) < 0.2 and abs(wb.YLength - 3.5) < 0.2
        )
        if is_throat_circle:
            continue
        f = Part.Face(w)
        f.translate(V(0, 0, z_outer - 0.2 - wb.ZMin))
        cutters.append(f.extrude(V(0, 0, (z_inner - z_outer) + 0.4)))

    for gf in planes:
        zf = gf.BoundBox.ZMin
        if z_outer + 0.05 < zf < z_inner - 0.05:
            g = gf.copy()
            g.translate(V(0, 0, z_outer - 0.2 - zf))
            cutters.append(g.extrude(V(0, 0, zf - z_outer + 0.2)))

    for cx, cy in kept_local:
        cone = Part.makeCone(3.95, 1.75, 2.2, V(cx, cy, z_outer - 0.5), V(0, 0, 1))
        cyl = Part.makeCylinder(1.75, (z_inner - z_outer) + 1.0, V(cx, cy, z_outer - 0.5), V(0, 0, 1))
        cutters.append(cone.fuse(cyl))

    clean = base.cut(Part.makeCompound(cutters)).removeSplitter()
    if clean.isNull() or not clean.isValid() or len(clean.Solids) != 1:
        raise RuntimeError(f"Rebuilt cover {body.Name} is not one valid solid")
    if len([f for f in clean.Faces if type(f.Surface).__name__ == "Cone"]) != 6:
        raise RuntimeError(f"Rebuilt cover {body.Name} does not have exactly 6 countersinks")

    body.Shape = clean
    body.Placement = App.Placement()
    return old_world_bb


def main():
    master = App.getDocument("ITX200_MASTER_ASSEMBLY") or App.openDocument(str(MASTER_PATH))
    links = {
        obj.ComponentKey: obj for obj in master.Objects
        if obj.TypeId == "App::Link" and "ComponentKey" in obj.PropertiesList
    }

    for key in ("Case_Panel_Left", "Case_Panel_Right"):
        lk = links[key]
        cdoc = lk.LinkedObject.Document
        body = body_of(cdoc)
        old_world_bb = build_cover_without_removed_holes(body, lk, KEEP_YZ[key])
        cdoc.recompute()
        master.recompute()
        nb = lk.Shape.BoundBox
        err = max(abs(a - b) for a, b in [
            (nb.XMin, old_world_bb.XMin), (nb.XMax, old_world_bb.XMax),
            (nb.YMin, old_world_bb.YMin), (nb.YMax, old_world_bb.YMax),
            (nb.ZMin, old_world_bb.ZMin), (nb.ZMax, old_world_bb.ZMax),
        ])
        if err > 0.05:
            raise RuntimeError(f"Cover {key} world bounding box moved by {err} mm")
        cdoc.save()

    # Filter screws and inserts in hardware component docs using world positions
    def world_solids_of(link):
        feat = body_of(link.LinkedObject.Document)
        sols = list(feat.Shape.Solids)
        ws = []
        for s in sols:
            w = s.copy()
            w.Placement = link.LinkPlacement.multiply(w.Placement)
            ws.append(w)
        return feat, sols, ws

    def bbox_dist(b1, b2):
        dx = max(0.0, max(b1.XMin - b2.XMax, b2.XMin - b1.XMax))
        dy = max(0.0, max(b1.YMin - b2.YMax, b2.YMin - b1.YMax))
        dz = max(0.0, max(b1.ZMin - b2.ZMax, b2.ZMin - b1.ZMax))
        return (dx * dx + dy * dy + dz * dz) ** 0.5

    scr_link = links["Case_Fasteners_Screws"]
    ins_link = links["Case_Fasteners_Inserts"]
    scr_feat, scr_solids, scr_world = world_solids_of(scr_link)
    ins_feat, ins_solids, ins_world = world_solids_of(ins_link)

    # Pair every screw to its physical insert (0.15 mm radial clearance in original model)
    insert_for_screw = {}
    for si, sw in enumerate(scr_world):
        sb = sw.BoundBox
        cands = [ii for ii, iw in enumerate(ins_world) if bbox_dist(sb, iw.BoundBox) < 3.0]
        dists = sorted((sw.distToShape(ins_world[ii])[0], ii) for ii in cands)
        if not dists or dists[0][0] > 0.5:
            raise RuntimeError(f"Screw idx {si} has no close insert match (dists={dists[:3]})")
        insert_for_screw[si] = dists[0][1]
    if len(set(insert_for_screw.values())) != len(insert_for_screw):
        raise RuntimeError("Screw->insert pairing is not bijective; abort to avoid mismatched hardware")

    remove_screw = set()
    lid_removed_by_cover = Counter()
    for si, sw in enumerate(scr_world):
        b = sw.BoundBox
        yz = ((b.YMin + b.YMax) / 2.0, (b.ZMin + b.ZMax) / 2.0)
        for cover_key, orig_list in ORIGINAL_LID_YZ.items():
            at_cover_face = (b.XMin < 1.0) if cover_key == "Case_Panel_Left" else (b.XMax > 99.0)
            if at_cover_face and in_list(yz, orig_list) and not in_list(yz, KEEP_YZ[cover_key]):
                remove_screw.add(si)
                lid_removed_by_cover[cover_key] += 1

    keep_screw_indices = sorted(i for i in range(len(scr_solids)) if i not in remove_screw)
    keep_insert_indices = sorted(insert_for_screw[si] for si in keep_screw_indices)
    keep_screws_local = [scr_solids[i] for i in keep_screw_indices]
    keep_inserts_local = [ins_solids[i] for i in keep_insert_indices]

    if len(keep_screws_local) != 30 or len(keep_inserts_local) != 30:
        raise RuntimeError(f"Expected 30 screws & 30 inserts, got {len(keep_screws_local)} / {len(keep_inserts_local)}")

    scr_doc = scr_feat.Document
    ins_doc = ins_feat.Document
    scr_feat.Shape = Part.makeCompound(keep_screws_local)
    scr_feat.Label = "机箱沉头螺丝组"
    ins_feat.Shape = Part.makeCompound(keep_inserts_local)
    ins_feat.Label = "机箱黄铜热熔螺母组"
    scr_doc.recompute()
    ins_doc.recompute()
    scr_doc.save()
    ins_doc.save()
    master.recompute()

    # Global checks in master
    cover_links = [links[k] for k in (
        "Case_Panel_Front", "Case_Panel_Rear", "Case_Panel_Left", "Case_Panel_Right", "Case_Panel_Top", "Case_Panel_Bottom"
    )]
    modified_links = [links["Case_Panel_Left"], links["Case_Panel_Right"], scr_link, ins_link]
    other_solids = []
    for other in master.Objects:
        if other.TypeId != "App::Link" or not hasattr(other, "Shape") or other.Shape.isNull():
            continue
        if other.Name in {m.Name for m in modified_links}:
            continue
        for os in other.Shape.Solids:
            other_solids.append((other.Name, os, os.BoundBox))

    overlaps = []
    for ml in modified_links:
        if not ml.Shape.isValid():
            raise RuntimeError(f"Invalid shape on link {ml.Name}")
        for s in ml.Shape.Solids:
            sb = s.BoundBox
            for oname, os, ob in other_solids:
                if sb.XMax <= ob.XMin + 1e-5 or ob.XMax <= sb.XMin + 1e-5:
                    continue
                if sb.YMax <= ob.YMin + 1e-5 or ob.YMax <= sb.YMin + 1e-5:
                    continue
                if sb.ZMax <= ob.ZMin + 1e-5 or ob.ZMax <= sb.ZMin + 1e-5:
                    continue
                v = s.common(os).Volume
                if v > 1e-4:
                    overlaps.append((ml.Name, oname, round(v, 5)))

    if overlaps:
        raise RuntimeError(f"Unexpected overlaps after screw reduction: {overlaps}")

    # Verify each kept lid screw axis is an open through-hole in its cover (not buried in material)
    for key in ("Case_Panel_Left", "Case_Panel_Right"):
        lk = links[key]
        b = lk.Shape.BoundBox
        xc = (b.XMin + b.XMax) / 2.0
        for yk, zk in KEEP_YZ[key]:
            if lk.Shape.isInside(V(xc, yk, zk), 1e-5, True):
                raise RuntimeError(f"Kept screw position {(yk, zk)} on {key} is not inside an open hole")

    # Update split report BOM / joints to match actual kept hardware
    rep = json.loads(SPLIT_REPORT_PATH.read_text(encoding="utf-8"))
    kept_joints = []
    lid_joint_keep_counts = Counter()
    for j in rep["joints"]:
        if j["kind"] in ("lid_bottom_rail", "lid_top_rail"):
            px, py, pz = j["p0_world"]
            # MASTER_ORIENTATION maps flat (x, y, z) -> (z, y, 200 - x)
            wy, wz = py, 200.0 - px
            cover_key = "Case_Panel_Left" if j["kind"] == "lid_bottom_rail" else "Case_Panel_Right"
            if in_list((wy, wz), KEEP_YZ[cover_key]):
                kept_joints.append(j)
                lid_joint_keep_counts[cover_key] += 1
            continue
        kept_joints.append(j)

    if len(kept_joints) != 30 or lid_joint_keep_counts != Counter({"Case_Panel_Left": 6, "Case_Panel_Right": 6}):
        raise RuntimeError(f"Report joint filter mismatch: total={len(kept_joints)} lid={dict(lid_joint_keep_counts)}")

    rep["joints"] = kept_joints
    rep["bom_new_screws"] = dict(Counter(j["screw"] for j in kept_joints))
    rep["bom_new_inserts"] = len(kept_joints)
    rep["joint_counts"]["total"] = len(kept_joints)
    rep["joint_counts"]["by_kind"] = dict(Counter(j["kind"] for j in kept_joints))
    rep["joint_counts"]["lid_screws"] = {"top": 6, "bottom": 6}
    rep["cover_screw_reduction"] = {
        "screws_per_cover": 6,
        "keep_world_yz_mm": KEEP_YZ,
        "note": "Covers rebuilt as clean un-patched single solids with 6 countersunk holes each; 16 screws and 16 brass inserts removed; unused inner lid bosses on wall panels retained internally as spare mounting points.",
    }
    SPLIT_REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    # Master visibility / link count checks
    all_links = [o for o in master.Objects if o.TypeId == "App::Link"]
    assert len(all_links) == 27
    assert [o.Name for o in all_links if not o.Visibility] == ["PSU_Power_Cables"]
    master.save()

    summary = {
        "passed": True,
        "original_cover_screw_holes_total": 28,
        "screws_after_total": len(keep_screws_local),
        "inserts_after_total": len(keep_inserts_local),
        "cover_screws_removed_from_28": 28 - sum(lid_joint_keep_counts.values()),
        "inserts_removed_from_46_bom": 46 - len(keep_inserts_local),
        "bom_new_screws": rep["bom_new_screws"],
        "lid_screws_each_side": {"Case_Panel_Left": 6, "Case_Panel_Right": 6},
        "keep_world_yz_mm": KEEP_YZ,
        "cross_link_overlaps_gt_1e-4_mm3": overlaps,
        "left_cones": len([f for f in links["Case_Panel_Left"].Shape.Faces if type(f.Surface).__name__ == "Cone"]),
        "right_cones": len([f for f in links["Case_Panel_Right"].Shape.Faces if type(f.Surface).__name__ == "Cone"]),
    }
    REDUCE_REPORT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


main()
