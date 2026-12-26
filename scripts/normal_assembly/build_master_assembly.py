"""Build master assembly FCStd using App::Link references to component FCStd files.

Runs in FreeCAD (freecadcmd is sufficient). Source/component documents are opened
to establish links; master file is saved and reopened to verify external links.
"""
import json
from pathlib import Path

import FreeCAD as App
import Part

import part_spec as S


def main():
    manifest_path = S.REPORT_DIR / "component_extraction_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = list(manifest["components"])

    cable_path = S.COMP_DIR / f"{S.CABLE_COMPONENT_KEY}.FCStd"
    if cable_path.exists() and not any(e["key"] == S.CABLE_COMPONENT_KEY for e in entries):
        entries.append({
            "key": S.CABLE_COMPONENT_KEY,
            "label": S.CABLE_COMPONENT_LABEL,
            "file": f"{S.CABLE_COMPONENT_KEY}.FCStd",
            "relative_file_from_master": f"../components/verified_parts/{S.CABLE_COMPONENT_KEY}.FCStd",
            "datum_translation": [0.0, 0.0, 0.0],
            "rotation_q": [0.0, 0.0, 0.0, 1.0],
        })
    hidden_link_keys = {"PSU_Power_Cables"}
    label_map = {s["key"]: s["label"] for s in S.NATIVE_COMPONENTS}
    # Always source placement and label from part_spec to reflect latest placements/rotations
    for e in entries:
        t, q = S.placement_tuple_for_key(e["key"])
        e["datum_translation"] = t
        e["rotation_q"] = q
        if e["key"] in label_map:
            e["label"] = label_map[e["key"]]

    # Close only documents belonging to master or verified_parts (never touch unrelated user docs)
    for name, d in list(App.listDocuments().items()):
        fn = (d.FileName or "").replace("\\", "/")
        if name == "ITX200_MASTER_ASSEMBLY" or "verified_parts" in fn:
            try:
                App.closeDocument(name)
            except Exception:
                pass

    doc = App.newDocument("ITX200_MASTER_ASSEMBLY")
    doc.Label = "ITX200 正常装机总装（App::Link 引用独立组件）"
    S.MASTER_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.saveAs(str(S.MASTER_PATH))  # must exist on disk before external App::Link

    root = doc.addObject("App::Part", "MasterAssembly")
    root.Label = "ITX200 正常装机总装（链接 verified_parts 组件）"
    root.addProperty("App::PropertyString", "AssemblyPolicy", "Assembly")
    root.AssemblyPolicy = "Normal PC assembly flow; App::Link relative references to cad/components/verified_parts; non-overlapping placements verified by solid common volume."

    links = []
    for e in entries:
        cpath = S.COMP_DIR / e["file"]
        if not cpath.exists():
            raise RuntimeError(f"Missing component file {cpath}")
        cdoc = App.openDocument(str(cpath))
        croot = cdoc.getObject("ComponentRoot")
        if croot is None:
            raise RuntimeError(f"ComponentRoot missing in {cpath}")
        lk = doc.addObject("App::Link", e["key"])
        lk.Label = e["label"]
        lk.setLink(croot)
        t = e["datum_translation"]
        q = e.get("rotation_q", [0.0, 0.0, 0.0, 1.0])
        lk.LinkPlacement = App.Placement(App.Vector(*t), App.Rotation(*q))
        lk.Visibility = e["key"] not in hidden_link_keys
        if "ComponentKey" not in lk.PropertiesList:
            lk.addProperty("App::PropertyString", "ComponentKey", "Assembly")
        lk.ComponentKey = e["key"]
        root.addObject(lk)
        links.append((e["key"], lk, cdoc.Name))

    notes = doc.addObject("App::FeaturePython", "AssemblyNotes")
    notes.Label = "总装说明与装机顺序"
    root.addObject(notes)
    notes_info = {
        "AssemblySteps": "1 机箱框架 -> 2 主板铜柱/背板/供电与芯片组装甲 -> 3 CPU 入 AM4 槽与背面背板对齐 -> 4 CPU 薄散热冷头贴 IHS -> 5 DDR4 内存入槽 -> 6 后置 IO 挡板与接口 -> 7 机箱侧壁双 8015 风扇与前置 USB/电源键安装并插面板线 -> 8 PCIe 转接公头入主板 PCIe 槽、软排线就位、母座固定 -> 9 FLEX 电源入位对准后窗风扇孔与 IEC 孔并固定 -> 10 半高显卡金手指插入转接母座、挡板贴后窗、显卡固定 -> 11 连接电源 24pin/EPS8/显卡供电线束并理顺走线。",
        "GPUSizeNote": "机箱设计为半高（Low Profile 69 mm 高、40 mm 厚）显卡位，原生适配技嘉 GV-N4060OC-8GL。七彩虹 RTX 5060 Ti Mini W OC 官方高度 123 mm 为全高卡，超过机箱半高卡槽空间，保留为 cad/components 下独立组件文件不强行装入。",
        "LinkMechanism": "App::Link external links with relative paths (../components/verified_parts/*.FCStd).",
    }
    for k, v in notes_info.items():
        notes.addProperty("App::PropertyString", k, "Assembly")
        setattr(notes, k, v)

    doc.recompute()
    doc.save()

    # Close only master & verified_parts linked docs before reopening master fresh
    for name, d in list(App.listDocuments().items()):
        fn = (d.FileName or "").replace("\\", "/")
        if name == "ITX200_MASTER_ASSEMBLY" or "verified_parts" in fn:
            App.closeDocument(name)
    reopened = App.openDocument(str(S.MASTER_PATH))
    reopened.recompute()

    check = {"link_count": 0, "broken_links": [], "empty_shapes": [], "links": [], "open_docs_after_reopen": list(App.listDocuments().keys())}
    shapes_for_bbox = []
    for lk in [o for o in reopened.Objects if o.TypeId == "App::Link"]:
        key = getattr(lk, "ComponentKey", lk.Name)
        sh = lk.Shape
        b = sh.BoundBox if not sh.isNull() else None
        info = {
            "key": key,
            "visible": bool(lk.Visibility),
            "has_shape": sh is not None and not sh.isNull(),
            "nsolids": len(sh.Solids) if sh is not None and not sh.isNull() else 0,
            "placement_base": [lk.Placement.Base.x, lk.Placement.Base.y, lk.Placement.Base.z],
            "bbox": [round(b.XMin, 2), round(b.YMin, 2), round(b.ZMin, 2), round(b.XMax, 2), round(b.YMax, 2), round(b.ZMax, 2)] if b else None,
        }
        if not info["has_shape"] or info["nsolids"] == 0:
            check["empty_shapes"].append(key)
        check["links"].append(info)
        check["link_count"] += 1
        if sh is not None and not sh.isNull():
            shapes_for_bbox.append(sh)
    comp = Part.makeCompound(shapes_for_bbox)
    bb = comp.BoundBox
    check["overall_bbox"] = [round(bb.XMin, 3), round(bb.YMin, 3), round(bb.ZMin, 3), round(bb.XMax, 3), round(bb.YMax, 3), round(bb.ZMax, 3)]
    S.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (S.REPORT_DIR / "master_link_check.json").write_text(json.dumps(check, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"links": check["link_count"], "empty": check["empty_shapes"], "overall_bbox": check["overall_bbox"]}, ensure_ascii=False))
    return check
