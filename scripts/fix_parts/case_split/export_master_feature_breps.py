# -*- coding: utf-8 -*-
"""Headless export of master component Part::Feature world shapes + BaseColor for clean rendering."""
import json
import sys
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
sys.path.insert(0, str(ROOT / "scripts/normal_assembly"))
import part_spec as S  # noqa: E402

OUT_DIR = Path(r"C:/Users/pqcmm/AppData/Local/Temp/master_feature_breps")
MANIFEST_OUT = Path(r"C:/Users/pqcmm/AppData/Local/Temp/master_feature_breps.json")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / "references/normal_assembly/component_extraction_manifest.json").read_text(encoding="utf-8"))
    comps = list(manifest["components"])
    comps.append({"key": S.CABLE_COMPONENT_KEY, "file": S.CABLE_COMPONENT_KEY + ".FCStd"})

    items = {}
    groups_seen = []
    for e in comps:
        key = e["key"]
        t, q = S.placement_tuple_for_key(key)
        G = App.Placement(App.Vector(*S.MASTER_ORIENTATION_T), App.Rotation(*S.MASTER_ORIENTATION_Q))
        pl = G.multiply(App.Placement(App.Vector(*t), App.Rotation(*q)))
        doc = App.openDocument(str(S.COMP_DIR / e["file"]))
        root = doc.getObject("ComponentRoot")
        idx = 0
        for ch in root.Group:
            if ch.TypeId != "Part::Feature" or ch.Shape.isNull():
                continue
            sols = ch.Shape.Solids
            if not sols:
                continue
            s = ch.Shape.copy()
            s.Placement = pl.multiply(s.Placement)
            b = s.BoundBox
            col = tuple(float(x) for x in getattr(ch, "BaseColor", (0.3, 0.3, 0.32))[:3])
            fid = "%s__%04d" % (key, idx)
            pth = OUT_DIR / (fid + ".brep")
            s.exportBrep(str(pth))
            items[fid] = {
                "brep": str(pth),
                "color": list(col),
                "group": key,
                "center": [round((b.XMin + b.XMax) * 0.5, 3), round((b.YMin + b.YMax) * 0.5, 3), round((b.ZMin + b.ZMax) * 0.5, 3)],
            }
            idx += 1
        groups_seen.append(key)
        App.closeDocument(doc.Name)

    MANIFEST_OUT.write_text(json.dumps({"items": items, "groups": groups_seen}), encoding="utf-8")
    return "exported %d features across %d groups" % (len(items), len(groups_seen))
