# -*- coding: utf-8 -*-
"""Export world-coordinate BREP snapshots of the 10 new case components and verify
against the CURRENT on-disk Mainboard_X570 and VRM_Heatsink_Armor (post-WiFi revision).
"""
import json
import sys
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
sys.path.insert(0, str(ROOT / "scripts/normal_assembly"))
import part_spec as S  # noqa: E402

OUT_DIR = Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_world_brep")
REPORT = ROOT / "references/normal_assembly/fix_case_split_report.json"
OUT_JSON = ROOT / "references/normal_assembly/case_vs_current_wifi_check.json"

COL_MAP = {
    "Case_Panel_Front": (0.175, 0.180, 0.198),
    "Case_Panel_Rear": (0.175, 0.180, 0.198),
    "Case_Panel_Top": (0.175, 0.180, 0.198),
    "Case_Panel_Bottom": (0.175, 0.180, 0.198),
    "Case_Panel_Right": (0.175, 0.180, 0.198),
    "Case_Panel_Left": (0.175, 0.180, 0.198),
    "Case_Midplate_Front": (0.225, 0.230, 0.248),
    "Case_Midplate_Rear": (0.225, 0.230, 0.248),
    "Case_Fasteners_Inserts": (0.780, 0.590, 0.235),
    "Case_Fasteners_Screws": (0.480, 0.505, 0.545),
}


def world_shapes_of(doc_path, key):
    doc = App.openDocument(str(doc_path))
    t, q = S.placement_tuple_for_key(key)
    pl = App.Placement(App.Vector(*t), App.Rotation(*q))
    root = doc.getObject("ComponentRoot")
    out = []
    for ch in root.Group:
        if ch.TypeId == "Part::Feature" and not ch.Shape.isNull():
            s = ch.Shape.copy()
            s.Placement = pl.multiply(s.Placement)
            out.append((ch.Name, s))
    App.closeDocument(doc.Name)
    return out


def main():
    rep = json.loads(REPORT.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    case_world = {}
    colors = {}
    manifest = {}
    for k, pl in rep["placements"].items():
        doc = App.openDocument(str(ROOT / "cad/components/verified_parts" / (k + ".FCStd")))
        t, q = pl["placement_t"], pl["rotation_q"]
        link_pl = App.Placement(App.Vector(*t), App.Rotation(*q))
        root = doc.getObject("ComponentRoot")
        sols = []
        for ch in root.Group:
            if ch.TypeId == "Part::Feature":
                s = ch.Shape.copy()
                s.Placement = link_pl.multiply(s.Placement)
                sols.extend(s.Solids)
        comp = Part.makeCompound(sols)
        comp.exportBrep(str(OUT_DIR / (k + ".brep")))
        case_world[k] = comp
        colors[k] = list(COL_MAP[k])
        manifest[k] = str(OUT_DIR / (k + ".brep"))
        App.closeDocument(doc.Name)

    # Check against fresh on-disk Mainboard_X570 (with new WiFi detail features) and VRM
    hits = []
    checked_solids = 0
    for nkey in ("Mainboard_X570", "VRM_Heatsink_Armor"):
        for fname, sh in world_shapes_of(S.COMP_DIR / (nkey + ".FCStd"), nkey):
            for sol in sh.Solids:
                checked_solids += 1
                sb = sol.BoundBox
                for ck, csh in case_world.items():
                    cb = csh.BoundBox
                    if min(sb.XMax, cb.XMax) - max(sb.XMin, cb.XMin) <= 0.001:
                        continue
                    if min(sb.YMax, cb.YMax) - max(sb.YMin, cb.YMin) <= 0.001:
                        continue
                    if min(sb.ZMax, cb.ZMax) - max(sb.ZMin, cb.ZMin) <= 0.001:
                        continue
                    # common against compound (only a few bbox overlaps expected)
                    v = sol.common(csh).Volume
                    if v > 1e-4:
                        hits.append({"neighbor_comp": nkey, "feat": fname, "case_comp": ck, "vol": round(v, 5)})

    res = {
        "passed": len(hits) == 0,
        "checked_current_neighbor_solids": checked_solids,
        "hits_gt_1e-4_mm3": hits,
    }
    OUT_JSON.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_world_brep_manifest.json").write_text(
        json.dumps({"brep": manifest, "colors": colors}, indent=2), encoding="utf-8"
    )
    return res
