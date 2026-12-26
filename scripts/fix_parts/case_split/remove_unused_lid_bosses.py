# -*- coding: utf-8 -*-
"""Remove the 16 unused lid-screw bosses (empty R2.1 x ~6.3 mm insert pockets) on wall panels.

Operates directly on native component local body.Shape (no boolean on App::Link proxy shapes).
Only cuts inward of each wall's inner plane inside each unused boss footprint; plate body and
outer envelope BB are unchanged. Active 31 insert bores and 8 fan holes (depth 3.0 mm) untouched.
"""
import json
import traceback
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[3]
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
REPORT_PATH = ROOT / "references/normal_assembly/remove_unused_lid_bosses_report.json"
ERR_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/remove_unused_bosses_error.txt")
PROG_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/boss_prog.txt")

WALLS = {
    "Case_Panel_Front": (1, 3.0, App.Vector(0, 1, 0)),
    "Case_Panel_Rear": (1, 195.2, App.Vector(0, -1, 0)),
    "Case_Panel_Top": (2, 197.0, App.Vector(0, 0, -1)),
    "Case_Panel_Bottom": (2, 3.0, App.Vector(0, 0, 1)),
}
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


def find_empty_deep_bores(world_shape, ins_items):
    # Bores of depth ~6.3 mm without a brass insert inside (excludes 3 mm fan holes)
    out = []
    for f in world_shape.Faces:
        if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 2.1) < 0.02:
            cs = [e for e in f.Edges if type(e.Curve).__name__ == "Circle" and e.Length > 12.0]
            if len(cs) < 2:
                continue
            p1, p2 = circ_center(cs[0]), circ_center(cs[-1])
            span = (p2 - p1).Length
            if span < 5.0:
                continue  # skip 3 mm fan holes and tiny edge circles
            ax = (p2 - p1).normalize()
            mid = (p1 + p2) * 0.5
            probe = Part.makeCylinder(1.9, span + 2.0, p1 - ax * 1.0, ax)
            pb = probe.BoundBox
            ov = 0.0
            for hbb, hs in ins_items:
                if bb_intersect(pb, hbb):
                    ov += probe.common(hs).Volume
                    if ov > 2.0:
                        break
            if ov <= 2.0:
                out.append(mid)
    return out


def main():
    PROG_PATH.unlink(missing_ok=True)
    ERR_PATH.unlink(missing_ok=True)
    prog("open master")
    master = App.openDocument(str(MASTER_PATH))
    prog("master opened")
    links = {o.ComponentKey: o for o in master.Objects if o.TypeId == "App::Link" and "ComponentKey" in o.PropertiesList}

    ins_solids = list(links["Case_Fasteners_Inserts"].Shape.Solids) + [
        s for s in links["Front_USB_Fasteners"].Shape.Solids
        if max(s.BoundBox.XLength, s.BoundBox.YLength, s.BoundBox.ZLength) < 7.0
    ]
    if len(ins_solids) != 31:
        raise RuntimeError(f"Expected 31 inserts, got {len(ins_solids)}")
    ins_items = [(s.BoundBox, s) for s in ins_solids]

    # Stage 1: compute and verify all 4 new local shapes in memory WITHOUT assigning to docs
    prepared = {}
    for wk, (ax, inner_c, n_in) in WALLS.items():
        prog("start " + wk)
        lk = links[wk]
        doc = lk.LinkedObject.Document
        body = [o for o in doc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
        orig_local = body.Shape
        orig_world_bb = lk.Shape.BoundBox
        orig_vol = orig_local.Volume

        empties_w = find_empty_deep_bores(lk.Shape, ins_items)
        prog(f"{wk}: empty deep bores = {len(empties_w)}")

        # Slice world shape at 0.4 mm inward from inner face
        coord = inner_c + 0.4 * n_in[ax]
        slice_wires = lk.Shape.slice(n_in, coord * n_in[ax])
        fm = Part.makeFace(slice_wires, "Part::FaceMakerBullseye")
        sec_faces = fm.Faces if fm.ShapeType == "Compound" else [fm]

        inv_pl = lk.LinkPlacement.inverse()
        local_boxes = []
        for mid in empties_w:
            qvals = [mid.x, mid.y, mid.z]
            qvals[ax] = coord
            q = V(*qvals)
            containing = [sf for sf in sec_faces if sf.isInside(q, 1e-4, True)]
            if len(containing) != 1:
                raise RuntimeError(f"{wk}: bore not uniquely in one boss section ({len(containing)})")
            sb = containing[0].BoundBox
            lo = [sb.XMin, sb.YMin, sb.ZMin]
            hi = [sb.XMax, sb.YMax, sb.ZMax]
            # Measure boss inward height via wall column bbox (cheap bbox only, once per boss)
            p0 = lo[:]; p1 = hi[:]
            p0[ax] = inner_c if n_in[ax] > 0 else inner_c - 20.0
            p1[ax] = inner_c + 20.0 if n_in[ax] > 0 else inner_c
            prism = Part.makeBox(p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2], V(p0[0], p0[1], p0[2]))
            col = lk.Shape.common(prism)
            cb = col.BoundBox
            clo = [cb.XMin, cb.YMin, cb.ZMin]
            chi = [cb.XMax, cb.YMax, cb.ZMax]
            if n_in[ax] > 0:
                clo[ax] = max(inner_c, clo[ax])
            else:
                chi[ax] = min(inner_c, chi[ax])
            wbox = Part.makeBox(chi[0]-clo[0], chi[1]-clo[1], chi[2]-clo[2], V(clo[0], clo[1], clo[2]))
            # Check box does not overlap any active insert solid
            wb = wbox.BoundBox
            for hbb, hs in ins_items:
                if bb_intersect(wb, hbb) and wbox.common(hs).Volume > 1e-3:
                    raise RuntimeError(f"{wk}: cutter box overlaps active insert")
            # Convert box to local coordinates via rigid inverse placement (90 deg rotations -> axis-aligned)
            wbox_local = wbox.copy()
            wbox_local.transformShape(inv_pl.toMatrix(), True)
            # Rebuild clean axis-aligned local box from its local bbox to keep exact plane alignment
            lb = wbox_local.BoundBox
            lbox = Part.makeBox(lb.XLength, lb.YLength, lb.ZLength, V(lb.XMin, lb.YMin, lb.ZMin))
            local_boxes.append(lbox)

        prog(f"{wk}: cutting native local shape with {len(local_boxes)} boxes")
        local_new = orig_local.cut(Part.makeCompound(local_boxes)).removeSplitter()
        if local_new.isNull() or not local_new.isValid() or len(local_new.Solids) != 1:
            raise RuntimeError(f"{wk}: local_new not one valid solid")

        # Verify every removed bore midpoint above inner plane is now outside wall solid (in world)
        local_new_world = local_new.copy()
        local_new_world.transformShape(lk.LinkPlacement.toMatrix(), True)
        for mid in empties_w:
            if local_new_world.isInside(mid, 1e-4, True):
                raise RuntimeError(f"{wk}: removed boss bore point still inside wall after cut")
        if local_new.Volume >= orig_vol:
            raise RuntimeError(f"{wk}: wall volume did not decrease")

        prepared[wk] = (doc, body, local_new, orig_local, orig_vol, orig_world_bb, len(local_boxes))
        prog(f"{wk}: prepared OK, removed vol={orig_vol - local_new.Volume:.1f}")

    # Stage 2: assign all in memory and verify link volume + outer BB invariant before saving anything
    for wk, (doc, body, local_new, orig_local, orig_vol, orig_world_bb, n_cut) in prepared.items():
        body.Shape = local_new
        # Do NOT modify body.Placement
    master.recompute()

    for wk, (doc, body, local_new, orig_local, orig_vol, orig_world_bb, n_cut) in prepared.items():
        lk = links[wk]
        vol_err = abs(lk.Shape.Volume - local_new.Volume)
        bb1, bb2 = lk.Shape.BoundBox, orig_world_bb
        bb_err = max(abs(a - b) for a, b in [(bb1.XMin, bb2.XMin), (bb1.XMax, bb2.XMax), (bb1.YMin, bb2.YMin), (bb1.YMax, bb2.YMax), (bb1.ZMin, bb2.ZMin), (bb1.ZMax, bb2.ZMax)])
        prog(f"{wk}: assigned check vol_err={vol_err:.4f} bb_err={bb_err:.4f} solids={len(lk.Shape.Solids)}")
        if vol_err > 0.5 or bb_err > 0.05 or len(lk.Shape.Solids) != 1 or not lk.Shape.isValid():
            raise RuntimeError(f"{wk}: post-assign check failed (nothing saved yet): vol_err={vol_err}, bb_err={bb_err}")

    # All verified -> save 4 components and master
    for wk, (doc, body, *_rest) in prepared.items():
        doc.save()
        prog("saved " + wk)
    master.save()

    report = {
        "passed": True,
        "removed_unused_lid_bosses_total": sum(v[6] for v in prepared.values()),
        "removed_per_wall": {wk: v[6] for wk, v in prepared.items()},
        "active_inserts_preserved": 31,
        "outer_envelope_bb_unchanged": True,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("REMOVE_UNUSED_BOSSES_REPORT " + json.dumps(report, ensure_ascii=False), flush=True)


try:
    main()
except Exception:
    ERR_PATH.write_text(traceback.format_exc(), encoding="utf-8")
    raise
