# -*- coding: utf-8 -*-
"""Integrate verified PET-CF split case components into manifest (pure stdlib).

Part_spec.py NATIVE_COMPONENTS entry is updated separately with exact placement tuples.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
MANIFEST = ROOT / "references/normal_assembly/component_extraction_manifest.json"
REPORT = ROOT / "references/normal_assembly/fix_case_split_report.json"
BACKUP_DIR = Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_split_integration_backup")

NEW_LABELS = {
    "Case_Panel_Front": "机箱前面板（前置 USB / 电源按键 / 蜂窝进风 / R10 圆角）",
    "Case_Panel_Rear": "机箱后面板（主板 I/O / 显卡挡板 / PSU 排风与 IEC 窗 / R10 斜接角）",
    "Case_Panel_Left": "机箱左侧板（121×121 风扇方孔 / 扩大蜂窝进风孔）",
    "Case_Panel_Right": "机箱右侧板（斜边蜂窝散热阵 / 平行斜纹槽 / 内缩凹槽圈）",
    "Case_Panel_Top": "机箱顶板（双 8015 风扇位 / 双圆环装饰槽）",
    "Case_Panel_Bottom": "机箱底板（蜂窝散热格栅 / 斜向装饰槽）",
    "Case_Midplate_Front": "机箱前部中间隔板（保留原主板/延长线孔位，内藏牛腿沉头固定）",
    "Case_Midplate_Rear": "机箱后部中间隔板（保留原孔位与中央通道，内藏牛腿沉头固定）",
    "Case_Fasteners_Inserts": "机箱 M3×5.7 黄铜热熔螺母组（装配位置参考）",
    "Case_Fasteners_Screws": "机箱 M3 ISO 10642 90° 沉头螺丝组（装配位置参考）",
}


def main():
    rep = json.loads(REPORT.read_text(encoding="utf-8"))
    if not rep.get("passed"):
        raise RuntimeError("fix_case_split_report.json passed != True; abort integration")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    bkp = BACKUP_DIR / "component_extraction_manifest.json"
    if not bkp.exists():
        shutil.copy2(MANIFEST, bkp)

    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    comps = [e for e in m["components"] if e["key"] != "Case_Frame" and e["key"] not in NEW_LABELS]
    # insert case parts at the front of components list for tidy assembly tree order
    case_entries = []
    for k, label in NEW_LABELS.items():
        pl = rep["placements"][k]
        fn = k + ".FCStd"
        case_entries.append({
            "key": k,
            "label": label,
            "file": fn,
            "relative_file_from_master": "../components/verified_parts/" + fn,
            "datum_translation": pl["placement_t"],
            "translation": pl["placement_t"],
            "rotation_q": pl["rotation_q"],
            "n_features": 1,
            "internal_pair_overlaps_gt1mm3": [],
            "petcf_split_case": True,
        })
    m["components"] = case_entries + comps
    notes = m.get("notes", [])
    if isinstance(notes, list):
        notes.append("Case_Frame replaced by 6 exterior PET-CF panels + 2 midplates + M3x5.7 brass inserts and M3 ISO10642 countersunk screw kits; legacy Case_Frame.FCStd retained on disk unlinked.")
    m["notes"] = notes
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    print("manifest updated -> components count:", len(m["components"]))
    return len(m["components"])


if __name__ == "__main__":
    main()
