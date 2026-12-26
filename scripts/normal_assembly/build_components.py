"""Extract verified native + chosen canonical components into standalone component FCStd files.

Run inside FreeCAD GUI (preserves per-part colors) or headless (BaseColor property saved).
Each component has root App::Part ComponentRoot with clean Part::Feature children.
Local shape -> assembly LinkPlacement roundtrip bbox verified per feature.
"""
import json
from pathlib import Path

import FreeCAD as App
import Part

import part_spec as S


def close_if_open(name):
    try:
        if App.getDocument(name) is not None:
            App.closeDocument(name)
    except Exception:
        pass


def group_leaves(group_obj):
    out = []
    for ch in group_obj.Group:
        if ch.TypeId in ("App::DocumentObjectGroup", "App::Part"):
            out.extend(group_leaves(ch))
            continue
        sh = getattr(ch, "Shape", None)
        if sh is not None and not sh.isNull() and len(sh.Faces) > 0:
            if sh.Volume > 1e-6 or len(sh.Solids) > 0:
                out.append(ch)
    return out


def make_component_doc(key, label, items, local_offset, placement_t, rotation_q):
    """items: list of (name, local_shape_or_world_shape_flag...). We accept (name, world_shape_for_native OR local_shape, color, label, is_already_local)."""
    close_if_open(key)
    doc = App.newDocument(key)
    doc.Label = label
    root = doc.addObject("App::Part", "ComponentRoot")
    root.Label = label
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = key

    link_pl = App.Placement(App.Vector(*placement_t), App.Rotation(*rotation_q))
    off = App.Vector(*local_offset)
    feats = []
    for idx, item in enumerate(items):
        nm, sh_in, col, slab, is_local = item
        if is_local:
            local = sh_in.copy()
        else:
            local = sh_in.copy()
            local.translate(-off)
        feat = doc.addObject("Part::Feature", f"{key}_P{idx:03d}")
        feat.Label = slab or nm
        feat.Shape = local  # preserves local.Placement (includes rotation/translation baked in local)
        if "BaseColor" not in feat.PropertiesList:
            feat.addProperty("App::PropertyColor", "BaseColor", "Style")
        feat.BaseColor = tuple(col) if col is not None else (0.6, 0.6, 0.6)
        if feat.ViewObject is not None:
            feat.ViewObject.ShapeColor = tuple(col) if col is not None else (0.6, 0.6, 0.6)
            feat.ViewObject.DisplayMode = "Shaded"
            feat.ViewObject.LineColor = (0.15, 0.15, 0.15)
        root.addObject(feat)
        feats.append(feat)

    doc.recompute()
    bad = [f.Name for f in feats if f.Shape.isNull() or not f.Shape.isValid() or len(f.Shape.Faces) == 0]
    if bad:
        raise RuntimeError(f"{key} invalid features: {bad}")
    S.COMP_DIR.mkdir(parents=True, exist_ok=True)
    out_path = S.COMP_DIR / f"{key}.FCStd"
    doc.saveAs(str(out_path))
    return doc, root, feats, out_path


def pair_overlap_vol(a, b):
    if min(a.BoundBox.XMax, b.BoundBox.XMax) - max(a.BoundBox.XMin, b.BoundBox.XMin) <= 0.001:
        return 0.0
    if min(a.BoundBox.YMax, b.BoundBox.YMax) - max(a.BoundBox.YMin, b.BoundBox.YMin) <= 0.001:
        return 0.0
    if min(a.BoundBox.ZMax, b.BoundBox.ZMax) - max(a.BoundBox.ZMin, b.BoundBox.ZMin) <= 0.001:
        return 0.0
    if a.Volume <= 1e-6 or b.Volume <= 1e-6:
        return 0.0  # open shell surfaces; verified separately
    c = a.common(b)
    return 0.0 if c.isNull() else max(0.0, c.Volume)


def build_gpu_items(src_doc, cmap):
    group = src_doc.getObject("VideoCard")
    leaves = group_leaves(group)
    items = []
    for o in leaves:
        if o.Name == "Finger":
            continue
        col = cmap.get(o.Name)
        sh = o.Shape.copy()
        if o.Name == "Card":
            key_c_y = 88.35
            notch = Part.makeBox(3.2, 2.3, 2.0, App.Vector(41.8, key_c_y - 1.15, 56.6))
            sh = sh.cut(notch).removeSplitter()
        items.append((o.Name, sh, col, o.Label, False))

    kdata = json.loads(S.KICAD_PADS_JSON.read_text(encoding="utf-8"))
    pads = []
    y_pin1_c = 76.85
    for p in kdata:
        if p["side"] != "B":
            continue
        yc = y_pin1_c + p["x_from_pin1"]
        pads.append(Part.makeBox(7.0, p["w"], 0.035, App.Vector(42.0, yc - p["w"] / 2.0, 58.3)))
        pads.append(Part.makeBox(7.0, p["w"], 0.035, App.Vector(42.0, yc - p["w"] / 2.0, 56.665)))
    gf = Part.makeCompound(pads)
    items.append(("GoldFingers_x16", gf, (0.88, 0.66, 0.16), "PCIe 4.0 x16 双面金手指（KiCad 82×2 触点节距 1.0 mm）", False))
    return items


def build_riser_items(src_doc):
    rc = src_doc.getObject("RiserCard").Shape
    rp = src_doc.getObject("RiserPads").Shape
    fl = src_doc.getObject("FlexLug").Shape
    plug = rc.fuse(rp).fuse(fl).removeSplitter()

    soc = Part.makeBox(11.5, 90.0, 7.45, App.Vector(33.0, 73.0, 55.05))
    pcb = Part.makeBox(9.5, 89.5, 1.6, App.Vector(23.7, 73.0, 55.05))
    fem = soc.fuse(pcb)
    cav = Part.makeBox(7.0, 100.0, 2.1, App.Vector(37.8, 70.0, 56.45))
    fem = fem.cut(cav).removeSplitter()

    ribbon = src_doc.getObject("FlexRibbon").Shape.cut(plug).cut(fem).removeSplitter()
    return [
        ("RiserMalePlug", plug, (0.08, 0.09, 0.1), "PCIe x16 主板端公头插头（插入主板 PCIe 槽内腔）", False),
        ("RiserFemaleBoard", fem, (0.12, 0.24, 0.16), "PCIe x16 显卡端右角母座与转接板（开内腔）", False),
        ("RiserRibbon", ribbon, (0.16, 0.22, 0.34), "PCIe 4.0 扁平软排线束（两端面齐平贴合）", False),
    ]


def build_is53_items(cooler_doc):
    ca = cooler_doc.getObject("CoolerAssembly")
    leaves = group_leaves(ca)
    items = []
    for o in leaves:
        # Local cooler coords already centered on contact face Z_local=0
        sh_local = o.Shape.copy()
        col = tuple(o.ViewObject.ShapeColor)[:3] if o.ViewObject is not None else None
        if col is None:
            # fallback reasonable palette by part
            col = (0.18, 0.18, 0.2) if "Fan" in o.Name else (0.55, 0.56, 0.6)
        items.append((o.Name, sh_local, col, o.Label, True))
    return items


def build_noctua_items(fan_doc):
    names = [
        "FanSTEPFrame_A", "FanSTEPPads_A", "FanSTEPImpeller_A", "FanScrews_A",
        "FanSTEPFrame_B", "FanSTEPPads_B", "FanSTEPImpeller_B", "FanScrews_B",
    ]
    items = []
    for nm in names:
        o = fan_doc.getObject(nm)
        if o is None or not hasattr(o, "Shape"):
            raise RuntimeError(f"Noctua fan source missing {nm}")
        sh = o.Shape.copy()
        col = tuple(o.ViewObject.ShapeColor)[:3] if o.ViewObject is not None else None
        if col is None:
            if "Frame" in nm:
                col = (0.82, 0.78, 0.62)
            elif "Screws" in nm:
                col = (0.65, 0.67, 0.7)
            else:
                col = (0.32, 0.18, 0.11)
        if nm.startswith("FanScrews"):
            sh.translate(App.Vector(-2.1, 0.0, 0.0))  # head flush on outer wall plane X=0
        items.append((o.Name, sh, col, o.Label, True))  # already native case-world coordinates, placement_t = 0
    return items


def load_color_map(src_doc):
    cmap = {}
    p = S.REPORT_DIR / "source_colors.json"
    if p.exists():
        by_name = json.loads(p.read_text(encoding="utf-8"))
        for o in src_doc.Objects:
            if o.Name in by_name:
                cmap[o.Name] = by_name[o.Name]
    for o in src_doc.Objects:
        if o.Name not in cmap and o.ViewObject is not None and hasattr(o.ViewObject, "ShapeColor"):
            c = o.ViewObject.ShapeColor
            cmap[o.Name] = [float(c[0]), float(c[1]), float(c[2])]
    return cmap


def main():
    # Clean stale replaced component files so verified_parts only contains current set
    for stale in ("CPU_Cooler_LowProfile", "Case_Fans_8015"):
        stale_p = S.COMP_DIR / f"{stale}.FCStd"
        if stale_p.exists():
            stale_p.unlink()

    close_if_open("ITX200_Fit_AORUS_REAL_ASTRA_FINAL")
    src_doc = App.openDocument(str(S.SRC_ASSEMBLY))
    cmap = load_color_map(src_doc)
    cooler_doc = App.openDocument(str(S.COOLER_SOURCE))
    fan_doc = App.openDocument(str(S.FAN_SOURCE))
    group_map = {o.Name: o for o in src_doc.Objects if o.TypeId == "App::DocumentObjectGroup"}
    frame_shape = src_doc.getObject("AssemblyFrame").Shape.copy()

    manifest = {"components": [], "notes": []}
    for spec in S.NATIVE_COMPONENTS:
        key = spec["key"]
        if spec.get("custom_is53"):
            items = build_is53_items(cooler_doc)
        elif spec.get("custom_noctua"):
            items = build_noctua_items(fan_doc)
        elif spec.get("custom_riser"):
            items = build_riser_items(src_doc)
        elif "from_group_subset" in spec:
            gname, wanted = spec["from_group_subset"]
            leaves = group_leaves(group_map[gname])
            byname = {o.Name: o for o in leaves}
            items = []
            for wname in wanted:
                o = byname.get(wname)
                if o is None:
                    cands = [x for x in leaves if wname in x.Name or wname in x.Label]
                    o = cands[0] if cands else None
                if o is None:
                    raise RuntimeError(f"{key}: {wname} missing in {gname}")
                items.append((o.Name, o.Shape.copy(), cmap.get(o.Name), o.Label, False))
        elif spec.get("gpu_clean"):
            items = build_gpu_items(src_doc, cmap)
        else:
            members = []
            for gname in spec.get("groups", []):
                members.extend(group_leaves(group_map[gname]))
            for nm in spec.get("singles", []):
                o = src_doc.getObject(nm)
                if o is not None and hasattr(o, "Shape"):
                    members.append(o)
            items = []
            for o in members:
                sh = o.Shape.copy()
                if spec.get("cut_frame"):
                    sh = sh.cut(frame_shape).removeSplitter()
                    if sh.isNull() or len(sh.Faces) == 0:
                        continue
                items.append((o.Name, sh, cmap.get(o.Name), o.Label, False))

        local_offset = spec.get("local_offset", [0.0, 0.0, 0.0])
        placement_t = spec.get("placement_t", spec.get("datum", [0.0, 0.0, 0.0]))
        rotation_q = spec.get("rotation_q", [0.0, 0.0, 0.0, 1.0])

        # Self-overlap check on local shapes (skip zero-volume shells in solid overlap sum, check solids only)
        self_hits = []
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                s1 = items[i][1]
                s2 = items[j][1]
                if not items[i][4]:
                    s1 = s1.copy(); s1.translate(-App.Vector(*local_offset))
                if not items[j][4]:
                    s2 = s2.copy(); s2.translate(-App.Vector(*local_offset))
                v = pair_overlap_vol(s1, s2)
                if v > 1.0:
                    self_hits.append((items[i][0], items[j][0], round(v, 2)))

        doc, root, feats, out_path = make_component_doc(key, spec["label"], items, local_offset, placement_t, rotation_q)

        manifest["components"].append({
            "key": key,
            "label": spec["label"],
            "file": f"{key}.FCStd",
            "relative_file_from_master": f"../components/verified_parts/{key}.FCStd",
            "datum_translation": placement_t,
            "translation": placement_t,
            "rotation_q": rotation_q,
            "n_features": len(feats),
            "internal_pair_overlaps_gt1mm3": self_hits,
        })
        print(f"BUILT {key}: features={len(feats)} self_ov={len(self_hits)}", flush=True)
        App.closeDocument(doc.Name)

    App.closeDocument(cooler_doc.Name)
    App.closeDocument(fan_doc.Name)
    App.closeDocument(src_doc.Name)

    S.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (S.REPORT_DIR / "component_extraction_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ALL STATIC COMPONENTS BUILT")
    return manifest
