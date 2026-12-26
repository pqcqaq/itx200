"""Post-integration health check of all linked component files and new standalone RAM file.

Run via freecadcmd (headless only). Read-only on component files.
"""
import json
from pathlib import Path

import FreeCAD as App

import part_spec as S


def bb_list(b):
    return [round(b.XMin, 3), round(b.YMin, 3), round(b.ZMin, 3), round(b.XMax, 3), round(b.YMax, 3), round(b.ZMax, 3)]


def check_doc_at_path(path: Path, expected_key: str, placement_t, rotation_q):
    doc = App.openDocument(str(path))
    root = doc.getObject("ComponentRoot")
    res = {
        "file": str(path),
        "exists_root": root is not None,
        "expected_key": expected_key,
        "root_component_key": getattr(root, "ComponentKey", None) if root else None,
        "root_placement_base": [round(root.Placement.Base.x, 6), round(root.Placement.Base.y, 6), round(root.Placement.Base.z, 6)] if root else None,
        "n_root_group": len(root.Group) if root else 0,
        "features": [],
        "invalid_features": [],
        "hidden_features": [],
        "no_basecolor_features": [],
        "non_part_feature_children": [],
        "total_solids": 0,
        "total_faces": 0,
        "world_bbox": None,
    }
    pl = App.Placement(App.Vector(*placement_t), App.Rotation(*rotation_q))
    mins = [1e9, 1e9, 1e9]
    maxs = [-1e9, -1e9, -1e9]
    if root:
        for ch in root.Group:
            if ch.TypeId != "Part::Feature":
                res["non_part_feature_children"].append({"name": ch.Name, "type": ch.TypeId})
                continue
            sh = ch.Shape
            info = {
                "name": ch.Name,
                "label": ch.Label,
                "visibility": bool(ch.Visibility),
                "has_basecolor": "BaseColor" in ch.PropertiesList,
                "is_null": sh.isNull() if sh else True,
                "is_valid": bool(sh.isValid()) if sh and not sh.isNull() else False,
                "n_solids": len(sh.Solids) if sh and not sh.isNull() else 0,
                "n_faces": len(sh.Faces) if sh and not sh.isNull() else 0,
            }
            res["features"].append(info)
            if info["is_null"] or not info["is_valid"] or info["n_faces"] == 0:
                res["invalid_features"].append(ch.Name)
            if not info["visibility"]:
                res["hidden_features"].append(ch.Name)
            if not info["has_basecolor"]:
                res["no_basecolor_features"].append(ch.Name)
            res["total_solids"] += info["n_solids"]
            res["total_faces"] += info["n_faces"]
            if sh and not sh.isNull() and len(sh.Faces) > 0:
                sw = sh.copy()
                sw.Placement = pl.multiply(root.Placement).multiply(sw.Placement)
                b = sw.BoundBox
                mins[0] = min(mins[0], b.XMin); mins[1] = min(mins[1], b.YMin); mins[2] = min(mins[2], b.ZMin)
                maxs[0] = max(maxs[0], b.XMax); maxs[1] = max(maxs[1], b.YMax); maxs[2] = max(maxs[2], b.ZMax)
    if maxs[0] > mins[0]:
        res["world_bbox"] = [round(v, 3) for v in (mins + maxs)]
    App.closeDocument(doc.Name)
    return res


def main():
    comp_results = {}
    for p in sorted(S.COMP_DIR.glob("*.FCStd")):
        key = p.stem
        t, q = S.placement_tuple_for_key(key)
        comp_results[key] = check_doc_at_path(p, key, t, q)

    ram_standalone = S.ROOT / "cad/components/Kingston_FURY_Beast_DDR4.FCStd"
    ram_single = None
    if ram_standalone.exists():
        ram_single = check_doc_at_path(ram_standalone, "Kingston_FURY_Beast_DDR4", [0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0])

    summary = {
        "linked_component_count": len(comp_results),
        "expected_18": len(comp_results) == 18,
        "components": comp_results,
        "ram_standalone": ram_single,
        "problems": {},
    }
    problems = {}
    for key, r in comp_results.items():
        issues = []
        if not r["exists_root"] or r["root_component_key"] != key:
            issues.append(f"root key mismatch: {r['root_component_key']}")
        if r["invalid_features"]:
            issues.append(f"invalid features: {r['invalid_features'][:10]}")
        if r["hidden_features"]:
            issues.append(f"hidden features: {r['hidden_features'][:10]}")
        if r["no_basecolor_features"]:
            issues.append(f"no BaseColor: {r['no_basecolor_features'][:10]}")
        if r["non_part_feature_children"]:
            issues.append(f"non Part::Feature children: {r['non_part_feature_children']}")
        if issues:
            problems[key] = issues
    if ram_single:
        if not ram_single["exists_root"] or ram_single["root_component_key"] != "Kingston_FURY_Beast_DDR4" or ram_single["invalid_features"]:
            problems["Kingston_FURY_Beast_DDR4_standalone"] = {
                "key": ram_single["root_component_key"],
                "invalid": ram_single["invalid_features"],
            }
    else:
        problems["Kingston_FURY_Beast_DDR4_standalone"] = "missing file"
    summary["problems"] = problems
    out = S.REPORT_DIR / "integration_component_health.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("INTEGRATION HEALTH: problems =", json.dumps(problems, ensure_ascii=False)[:2000])
    return summary
