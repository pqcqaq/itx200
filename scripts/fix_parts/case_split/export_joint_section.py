# -*- coding: utf-8 -*-
import json
from pathlib import Path
import FreeCAD as App, Part

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
OUT = Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_section_breps")
OUT.mkdir(parents=True, exist_ok=True)
rep = json.loads((ROOT / "references/normal_assembly/fix_case_split_report.json").read_text(encoding="utf-8"))

# Choose a Left top lid joint with known Y (first one)
jt = [j for j in rep["joints"] if j["kind"] == "lid_top_rail" and j["boss_owner"] == "Case_Panel_Top"][0]
px, py, pz = jt["p0_world"]
# screw axis is X=px, Y=py. Boss top face is pz, cover top is Z=100.
keep_box = Part.makeBox(24, 24, 24, App.Vector(px - 12, py - 12, pz - 12))
half_cut = Part.makeBox(30, 30, 30, App.Vector(px - 15, py, pz - 20))

cols = {
    "Case_Panel_Right": (0.175, 0.180, 0.198),
    "Case_Panel_Top": (0.175, 0.180, 0.198),
    "Case_Fasteners_Inserts": (0.80, 0.60, 0.22),
    "Case_Fasteners_Screws": (0.42, 0.44, 0.48),
}
out_items = {}
meta = {"p0": [px, py, pz], "source_joint": jt}
for k, col in cols.items():
    doc = App.openDocument(str(ROOT / "cad/components/verified_parts" / (k + ".FCStd")))
    root = doc.getObject("ComponentRoot")
    t = rep["placements"][k]["placement_t"]
    q = rep["placements"][k]["rotation_q"]
    pl = App.Placement(App.Vector(*t), App.Rotation(*q))
    sh = None
    for ch in root.Group:
        if ch.TypeId == "Part::Feature":
            s = ch.Shape.copy()
            s.Placement = pl.multiply(s.Placement)
            sh = s if sh is None else Part.makeCompound([sh, s])
    w = Part.makeCompound(sh.Solids) if sh else None
    cut = w.cut(half_cut)
    crop = cut.common(keep_box)
    pth = str(OUT / (k + "_sec.brep"))
    crop.exportBrep(pth)
    out_items["SEC_" + k] = {"brep": pth, "color": list(col)}
    App.closeDocument(doc.Name)

Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_section_items.json").write_text(json.dumps(out_items), encoding="utf-8")
meta["n_items"] = len(out_items)
Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_section_meta.json").write_text(json.dumps(meta), encoding="utf-8")
