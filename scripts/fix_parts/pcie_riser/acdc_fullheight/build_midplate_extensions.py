# -*- coding: utf-8 -*-
"""
Rebuild AC_DC midplate variants with CONTINUOUS, same-plane extensions for the PCIe riser ears.

Run inside FreeCAD (`main()` in GUI Python console / MCP execute_code, or freecadcmd).

Design (per user feedback replacing the earlier glued-on rectangular bar):
- Starts from original Case_Midplate_Front.FCStd / Case_Midplate_Rear.FCStd (5 mm plate, world X 50..55).
- Fills a continuous region in the SAME 5 mm plane (local z 0..5), so the outer plate edges run straight
  down from the upper block and merge into the existing leg with an R4.5 concave fillet:
    Front: world Y 43.5..72.5,  Z 125.3..180.75
    Rear:  world Y 156..183.5,  Z 125.3..180.75
- Only local coaxial cylindrical bosses (OD 8 mm, from world X=55 to X=58.5 on inner side, fused 0.5 mm
  into the plate) bridge the 3.5 mm gap to the riser mounting ear face at X=58.8, with Ø4.2 through holes
  at world (Y=56.27, Z=129.45) and (Y=164.27, Z=129.45).
- Keeps the 2 M4 screws in Case_Fasteners_Screws_ACDC (RiserMount_Extension_Screws) and verifies 0 overlap.
"""

import os
import json
import time
import shutil
import FreeCAD as App
import Part

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
ACDC = os.path.join(BASE, "cad", "final", "AC_DC_Full_Hight_GPU.FCStd")
ORIG_MASTER = os.path.join(BASE, "cad", "final", "ITX200_MASTER_ASSEMBLY.FCStd")
OUT_JSON = os.path.join(BASE, "references", "normal_assembly", "ac_dc_midplate_riser_mount_validation.json")
V = App.Vector

SPECS = {
    "Front": {
        "link_name": "Case_Midplate_Front",
        "variant_base": "Case_Midplate_Front_ACDC",
        "body_name": "Case_Midplate_Front_Body",
        "y_fill": (43.5, 72.5),
        "y_inner": 43.5,
        "hole_y": 56.27,
    },
    "Rear": {
        "link_name": "Case_Midplate_Rear",
        "variant_base": "Case_Midplate_Rear_ACDC",
        "body_name": "Case_Midplate_Rear_Body",
        "y_fill": (156.0, 183.5),
        "y_inner": 183.5,
        "hole_y": 164.27,
    },
}
Z_FILL = (125.3, 180.75)
Z_HOLE = 129.45
BOSS_R = 4.0
HOLE_R = 2.1
PLATE_X = (50.0, 55.0)
BOSS_FACE_X = 58.5


def _placed(sh, pl):
    s = sh.copy()
    s.Placement = pl.multiply(s.Placement)
    return s


def _save(doc):
    pref = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    old = pref.GetBool("CreateBackupFiles", True)
    pref.SetBool("CreateBackupFiles", False)
    try:
        doc.save()
    finally:
        pref.SetBool("CreateBackupFiles", old)


def _open_or_get(path):
    for doc in App.listDocuments().values():
        if getattr(doc, "FileName", "") and os.path.normcase(doc.FileName) == os.path.normcase(path):
            return doc
    return App.openDocument(path)


def _make_screw_local(y_hole, lpl):
    inv = lpl.inverse()

    def cyl(x0_w, length, radius):
        p0 = inv.multVec(V(x0_w, y_hole, Z_HOLE))
        ax = inv.Rotation.multVec(V(1, 0, 0))
        return Part.makeCylinder(radius, length, p0, ax)

    shank = cyl(51.5, 8.8, 1.9)
    head = cyl(60.25, 3.0, 3.0)
    sock = cyl(61.85, 1.6, 1.6)
    return shank.fuse(head).cut(sock).removeSplitter()


def main():
    t0 = time.time()
    mm = App.openDocument(ORIG_MASTER)
    orig_lps = {sp["link_name"]: App.Placement(mm.getObject(sp["link_name"]).LinkPlacement) for sp in SPECS.values()}
    App.closeDocument(mm.Name)

    m = _open_or_get(ACDC)
    notes = {
        "Front": "Continuous same-plane extension (5mm thick, world X 50..55) filling Y 43.5..72.5, Z 125.3..180.75; R4.5 concave fillet at (Y=43.5, Z=125.3); integral boss OD8 to X=58.5 with D4.2 hole at Y=56.27, Z=129.45 for riser ear.",
        "Rear": "Continuous same-plane extension (5mm thick, world X 50..55) filling Y 156..183.5, Z 125.3..180.75; R4.5 concave fillet at (Y=183.5, Z=125.3); integral boss OD8 to X=58.5 with D4.2 hole at Y=164.27, Z=129.45 for riser ear.",
    }

    mid_results = {}
    new_roots = {}
    for key, sp in SPECS.items():
        lname = sp["link_name"]
        lpl = orig_lps[lname]
        src_file = os.path.join(BASE, "cad", "components", lname + ".FCStd")
        new_path = os.path.join(BASE, "cad", "components", sp["variant_base"] + ".FCStd")
        for dn in list(App.listDocuments().keys()):
            d = App.getDocument(dn)
            if getattr(d, "FileName", "") and os.path.normcase(d.FileName) == os.path.normcase(new_path):
                App.closeDocument(dn)
        shutil.copy2(src_file, new_path)
        vdoc = App.openDocument(new_path)
        vdoc.Label = sp["variant_base"]
        vroot = vdoc.getObject("ComponentRoot")
        body = vdoc.getObject(sp["body_name"])
        base_shape = body.Shape.copy()
        base_shape.Placement = App.Placement()

        y0, y1 = sp["y_fill"]
        z0, z1 = Z_FILL
        # local x = 200 - worldZ, local y = -worldY, local z = 55 - worldX (plate local z 0..5)
        lx0, lx1 = 200.0 - z1, 200.0 - z0
        ly0, ly1 = -y1, -y0
        ext = Part.makeBox(lx1 - lx0, ly1 - ly0, 5.0, V(lx0, ly0, 0.0))
        cx, cy = 200.0 - Z_HOLE, -sp["hole_y"]
        boss = Part.makeCylinder(BOSS_R, 4.0, V(cx, cy, -3.5), V(0, 0, 1))
        rough = base_shape.fuse(ext).fuse(boss).removeSplitter()

        tx, ty = 200.0 - z0, -sp["y_inner"]
        edges = [
            e for e in rough.Edges
            if e.BoundBox.ZLength > 4.5 and e.BoundBox.XLength < 1e-3 and e.BoundBox.YLength < 1e-3
            and abs(e.BoundBox.XMin - tx) < 1e-2 and abs(e.BoundBox.YMin - ty) < 1e-2
        ]
        assert len(edges) == 1, (key, "concave edge count", len(edges))
        rough = rough.makeFillet(4.5, edges)

        # Add ONLY material outside the original outer silhouette so every original hole, slot and
        # blind pocket inside the original outline is preserved untouched.
        f0 = [f for f in base_shape.Faces if f.BoundBox.ZLength < 1e-3 and abs(f.BoundBox.ZMin) < 1e-3 and f.Area > 1000][0]
        silhouette = Part.Face(f0.OuterWire).extrude(V(0, 0, 5.0))
        added = rough.cut(silhouette)
        hole = Part.makeCylinder(HOLE_R, 14.0, V(cx, cy, -6.0), V(0, 0, 1))
        final = base_shape.fuse(added).cut(hole).removeSplitter()
        assert len(final.Solids) == 1 and final.isValid()
        assert base_shape.cut(final).Volume < 1e-4

        body.Placement = App.Placement()
        body.Shape = final
        body.Placement = App.Placement()
        if body.ViewObject is not None:
            mat = body.ViewObject.ShapeAppearance[0] if len(body.ViewObject.ShapeAppearance) else App.Material()
            col = tuple(body.ViewObject.ShapeColor)
            body.ViewObject.ShapeAppearance = [mat] * len(final.Faces)
            body.ViewObject.ShapeColor = col
            body.ViewObject.DiffuseColor = [col] * len(final.Faces)

        if vroot is not None:
            if "ExtensionNote" not in vroot.PropertiesList:
                vroot.addProperty("App::PropertyString", "ExtensionNote", "Assembly")
            vroot.ExtensionNote = notes[key]
        vdoc.recompute()
        _save(vdoc)
        new_roots[lname] = vroot
        mid_results[key] = {"volume_mm3": round(final.Volume, 2), "isValid": final.isValid(), "solids": len(final.Solids)}

    for lname, vroot in new_roots.items():
        lk = m.getObject(lname)
        lk.setLink(vroot)
        lk.LinkPlacement = orig_lps[lname]
        lk.Visibility = True
        if lk.ViewObject:
            lk.ViewObject.Visibility = True

    # Ensure the 2 riser-ear M4 screws exist in Case_Fasteners_Screws_ACDC
    scr_lk = m.getObject("Case_Fasteners_Screws")
    scr_doc = scr_lk.LinkedObject.Document
    scr_root = scr_doc.getObject("ComponentRoot")
    old_sobj = scr_doc.getObject("RiserMount_Extension_Screws")
    if old_sobj is not None:
        scr_root.Group = [o for o in scr_root.Group if o != old_sobj]
        scr_doc.removeObject(old_sobj.Name)
    scr_lpl = App.Placement(scr_lk.LinkPlacement)
    screw_solids = [_make_screw_local(SPECS["Front"]["hole_y"], scr_lpl), _make_screw_local(SPECS["Rear"]["hole_y"], scr_lpl)]
    sobj = scr_doc.addObject("Part::Feature", "RiserMount_Extension_Screws")
    sobj.Label = "延长线固定耳 M4 内六角固定螺丝 ×2（穿过固定耳与隔板安装凸台）"
    sobj.Shape = Part.makeCompound(screw_solids)
    if sobj.ViewObject:
        sobj.ViewObject.ShapeColor = (0.74, 0.76, 0.80)
    scr_root.Group = list(scr_root.Group) + [sobj]
    scr_doc.recompute()
    _save(scr_doc)

    m.recompute()
    _save(m)

    # Exact overlap audit against all other visible links
    exclude = {"Case_Midplate_Front", "Case_Midplate_Rear"}
    ts, tnames, tbbs = [], [], []
    for lk in m.Objects:
        if lk.TypeId != "App::Link" or not lk.Visibility or lk.LinkedObject is None or lk.LinkedObject.Document is None:
            continue
        if lk.Name in exclude or "AllHex" in lk.Name or "FullHex" in lk.Name or lk.Name.endswith("_Alt"):
            continue
        sub = lk.LinkedObject.Document
        for o in sub.Objects:
            if o.TypeId.startswith("Part::") and hasattr(o, "Shape") and not o.Shape.isNull() and o.Shape.Volume > 1e-4 and not hasattr(o, "Group"):
                ws = _placed(o.Shape, lk.LinkPlacement)
                for sol in ws.Solids:
                    if sol.Volume < 0.05:
                        continue
                    b = sol.BoundBox
                    ts.append(sol)
                    tnames.append(lk.Name + "/" + o.Name)
                    tbbs.append([b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax])

    audit = {}
    for key, sp in SPECS.items():
        lk = m.getObject(sp["link_name"])
        body = lk.LinkedObject.getObject(sp["body_name"])
        bw = _placed(body.Shape, lk.LinkPlacement)
        hits = []
        npairs = 0
        for sol in bw.Solids:
            b = sol.BoundBox
            bb = [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]
            for j, tb in enumerate(tbbs):
                if tb[0] < bb[3] and tb[3] > bb[0] and tb[1] < bb[4] and tb[4] > bb[1] and tb[2] < bb[5] and tb[5] > bb[2]:
                    npairs += 1
                    c = sol.common(ts[j])
                    if c.Volume > 0.01:
                        hits.append({"target": tnames[j], "vol_mm3": round(c.Volume, 4)})
        audit[key] = {"checked_pairs": npairs, "overlaps": hits, "body": mid_results[key]}

    passed = all(not v["overlaps"] and v["body"]["isValid"] and v["body"]["solids"] == 1 for v in audit.values())
    report = {
        "passed": passed,
        "design": "continuous same-plane 5mm extension (world X 50..55) + integral coaxial bosses OD8 to X=58.5; R4.5 inner fillet",
        "front_fill_world": {"y": list(SPECS["Front"]["y_fill"]), "z": list(Z_FILL)},
        "rear_fill_world": {"y": list(SPECS["Rear"]["y_fill"]), "z": list(Z_FILL)},
        "hole_diameter_mm": HOLE_R * 2,
        "hole_centers_world_yz": {"front": [SPECS["Front"]["hole_y"], Z_HOLE], "rear": [SPECS["Rear"]["hole_y"], Z_HOLE]},
        "results": audit,
        "touched_after_save": sum(1 for o in m.Objects if "Touched" in o.State),
        "elapsed_s": round(time.time() - t0, 2),
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("Midplate continuous rebuild done:", json.dumps({"passed": passed, "audit": audit}, ensure_ascii=False))


if __name__ == "__main__":
    main()
