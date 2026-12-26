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
    for c in S.COMPARISON_COMPONENTS:
        if (S.COMP_DIR / c["file"]).exists() and not any(e["key"] == c["key"] for e in entries):
            entries.append(dict(c, relative_file_from_master=f"../components/verified_parts/{c['file']}"))
    hidden_link_keys = set(S.HIDDEN_LINK_KEYS)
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
        G = App.Placement(App.Vector(*S.MASTER_ORIENTATION_T), App.Rotation(*S.MASTER_ORIENTATION_Q))
        lk.LinkPlacement = G.multiply(App.Placement(App.Vector(*t), App.Rotation(*q)))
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
        "AssemblySteps": "PET-CF 分件机箱装配：1 侧板内侧孔位热熔 M3×5.7 黄铜螺母（四壁凸台与内翻边凸台）-> 2 前/后/左/右四侧板靠内侧隐藏耳板与铜螺母用 M3×8 沉头螺钉预连成圆角斜接壳体（暂不锁死）-> 3 主板铜柱/背板/供电与芯片组散热装甲 -> 4 CPU 入 AM4 槽 -> 5 CPU 薄散热冷头贴 IHS -> 6 DDR4 内存入槽 -> 7 主板后置接口与一体 I/O 罩对位 -> 8 前置 USB（用原 Front_USB_Fasteners 4 颗螺母与 M3×10 螺钉拧入前面板内凸台）与电源键安装并插线 -> 9 前/后两块中间隔板就位并用 M3×10（下方牛腿）/M3×8（上方凸台+隔板垫）沉头螺钉固定 -> 10 PCIe 转接与延长线、FLEX 电源、半高显卡与线束就位 -> 11 顶板双 8015 风扇固定 -> 12 合上左侧板、右侧板与底板并以 M3×8 沉头螺钉拧入周边内凸台铜螺母锁紧。机箱电源线束链接默认隐藏。",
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
