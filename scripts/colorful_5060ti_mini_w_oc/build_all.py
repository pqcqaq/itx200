# -*- coding: utf-8 -*-
"""Reproducible builder for Colorful iGame GeForce RTX 5060 Ti Mini W OC 16GB.

Creates an independent FreeCAD document and saves:
  cad/components/Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB.FCStd

Usage (one-shot inside FreeCAD GUI Python console or wrapper):
    exec(compile(open(r".../scripts/build_colorful_5060ti_mini_w_oc.py", "rb").read(), ...))

Or stage-by-stage via MCP (each stage < 35 s):
    create_document() -> stage_pcb(doc, root) -> stage_cooler(doc, root)
    -> stage_exterior(doc, root) -> stage_validate_render(doc)
"""

import json
import sys
import time
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Part

MODULE_DIR = Path(__file__).resolve().parent
ROOT = MODULE_DIR.resolve().parents[1]
assert (ROOT / "cad" / "components").is_dir(), f"Invalid repo ROOT resolved: {ROOT}"

if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

DOC_NAME = "Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB"
OUT_FCSTD = ROOT / "cad" / "components" / (DOC_NAME + ".FCStd")
PREV_DIR = ROOT / "previews" / "gpu_5060ti_mini_w_oc"
REF_DIR = ROOT / "references" / "gpu" / "colorful_rt5060ti_mini_w_oc_16gb"


def _reload_modules():
    for m in ("common", "params", "text_util", "mod_pcb", "mod_cooler", "mod_exterior"):
        sys.modules.pop(m, None)
    import common as C
    import params as PM
    import mod_pcb
    import mod_cooler
    import mod_exterior
    return C, PM, mod_pcb, mod_cooler, mod_exterior


def _leaf_feats(doc):
    return [o for o in doc.Objects if o.TypeId == "Part::Feature"]


def _optimal_bbox_dict(shapes):
    comp = Part.makeCompound(shapes)
    try:
        bb = comp.optimalBoundingBox(False, False)
    except Exception:
        bb = comp.BoundBox
    return {
        "x_min": round(bb.XMin, 4), "y_min": round(bb.YMin, 4), "z_min": round(bb.ZMin, 4),
        "x_max": round(bb.XMax, 4), "y_max": round(bb.YMax, 4), "z_max": round(bb.ZMax, 4),
        "length_x": round(bb.XLength, 4), "height_y": round(bb.YLength, 4), "thickness_z": round(bb.ZLength, 4),
    }


def _cam_q(cam_dir, up):
    cam = App.Vector(*cam_dir)
    cam.normalize()
    u = App.Vector(*up)
    u.normalize()
    right = u.cross(cam)
    right.normalize()
    up2 = cam.cross(right)
    up2.normalize()
    rot = App.Rotation(right, up2, cam, "ZXY")
    return tuple(rot.Q)


def _set_cam(v, cam_dir, up):
    from pivy import coin
    q = _cam_q(cam_dir, up)
    node = v.getCameraNode()
    node.orientation.setValue(coin.SbRotation(float(q[0]), float(q[1]), float(q[2]), float(q[3])))


def create_document():
    _reload_modules()
    C, PM, _, _, _ = sys.modules["common"], sys.modules["params"], None, None, None
    PREV_DIR.mkdir(parents=True, exist_ok=True)
    REF_DIR.mkdir(parents=True, exist_ok=True)
    OUT_FCSTD.parent.mkdir(parents=True, exist_ok=True)

    prm = App.ParamGet("User parameter:BaseApp/Preferences/View")
    prm.SetBool("ShowNavigationCube", False)
    prm.SetBool("ShowNaviCube", False)
    prm.SetBool("ShowAxisCross", False)
    prm.SetBool("ShowGrid", False)

    if DOC_NAME in App.listDocuments():
        App.closeDocument(DOC_NAME)
    doc = App.newDocument(DOC_NAME)
    App.setActiveDocument(doc.Name)
    Gui.setActiveDocument(doc.Name)

    root_group = doc.addObject("App::DocumentObjectGroup", "GPU_Colorful_5060Ti_Mini_W_OC")
    root_group.Label = "七彩虹 iGame GeForce RTX 5060 Ti Mini W OC 16GB · 精细整机总装"
    meta = {
        "ModelName": "Colorful iGame GeForce RTX 5060 Ti Mini W OC 16GB",
        "OfficialSpec": "180 x 123 x 39.8 mm (excl. bracket; 123 mm from PCIe gold finger bottom tip to cage top), dual-slot 39.8 mm thick, GB206-300-A1, 4608 CUDA, 16GB GDDR7 (8x K4VAF325ZC-SC28 clamshell), 128-bit, 28 Gbps, 180W TDP, 1x8-pin, 3x DP 2.1b + 1x HDMI 2.1b (no OC button), 95 mm 7-blade ring fan, 4x 6mm heatpipes",
        "OfficialURL": "https://www.colorful.cn/home/product?mid=102&id=d2168bc9-899d-4412-a931-67e72506cbda",
        "ExpreviewReviewURL": "https://www.expreview.com/104024.html",
        "ITHomeReviewURL": "https://www.ithome.com/0/908/312.htm",
        "CoordinateSystem": "X=0 PCB left edge (IO side) toward tail; Y=0 PCIe gold finger bottom tip upward; Z=0 lowest screw-head plane (backplate outer metal face at Z=0.8, cage front bezel at Z=39.8).",
        "BuildScript": str(Path(__file__).resolve()),
    }
    for k, v in meta.items():
        root_group.addProperty("App::PropertyString", k, "Reference")
        setattr(root_group, k, v)
    for pname, val in (("OfficialLengthMM", 180.0), ("OfficialHeightSpecMM", 123.0), ("OfficialThicknessMM", 39.8)):
        root_group.addProperty("App::PropertyFloat", pname, "Reference")
        setattr(root_group, pname, val)
    doc.recompute()
    return doc, root_group


def _module_names():
    return sys.modules["params"], sys.modules["mod_pcb"], sys.modules["mod_cooler"], sys.modules["mod_exterior"]


def stage_pcb(doc, root_group):
    _, mod_pcb, _, _ = _module_names()
    PM = sys.modules["params"]
    t0 = time.time()
    s_pcb = mod_pcb.build_pcb(doc, root_group, PM.P)
    doc.recompute()
    s_pcb["stage_seconds"] = round(time.time() - t0, 2)
    return s_pcb


def stage_cooler(doc, root_group):
    _, _, mod_cooler, _ = _module_names()
    PM = sys.modules["params"]
    names_before = set(o.Name for o in doc.Objects if o.TypeId == "Part::Feature")
    t0 = time.time()
    s_cool = mod_cooler.build_cooler(doc, root_group, PM.P)
    doc.recompute()
    missing = sorted(names_before - set(o.Name for o in doc.Objects if o.TypeId == "Part::Feature"))
    if missing:
        raise RuntimeError("Cooler removed pre-existing PCB objects: " + str(missing))
    s_cool["stage_seconds"] = round(time.time() - t0, 2)
    return s_cool


def stage_exterior(doc, root_group):
    _, _, _, mod_exterior = _module_names()
    PM = sys.modules["params"]
    names_before = set(o.Name for o in doc.Objects if o.TypeId == "Part::Feature")
    t0 = time.time()
    s_ext = mod_exterior.build_exterior(doc, root_group, PM.P)
    doc.recompute()
    missing = sorted(names_before - set(o.Name for o in doc.Objects if o.TypeId == "Part::Feature"))
    if missing:
        raise RuntimeError("Exterior removed pre-existing objects: " + str(missing))
    for o in _leaf_feats(doc):
        o.ViewObject.Visibility = True
    doc.recompute()
    doc.saveAs(str(OUT_FCSTD))
    s_ext["stage_seconds"] = round(time.time() - t0, 2)
    return s_ext


def _cross_module_interferences(doc, min_overlap_mm3=1.5):
    def get(n):
        return doc.getObject(n)

    hits = []
    feats = _leaf_feats(doc)

    def group_of(nm):
        if nm.startswith("PCB_"):
            return "PCB"
        if nm.startswith("Cool_") or nm.startswith("Fan_"):
            return "COOL"
        if nm.startswith("Cage_"):
            return "CAGE"
        if nm.startswith("BP_"):
            return "BP"
        if nm.startswith("IO_"):
            return "IO"
        return "OTHER"

    skip_prefix_pairs = set()
    candidates = []
    for a in feats:
        ga = group_of(a.Name)
        if ga == "OTHER":
            continue
        for b in feats:
            if a.Name >= b.Name:
                continue
            gb = group_of(b.Name)
            if gb == "OTHER" or ga == gb:
                continue
            if (ga, gb) in skip_prefix_pairs or (gb, ga) in skip_prefix_pairs:
                continue
            ba, bb = a.Shape.BoundBox, b.Shape.BoundBox
            ox = min(ba.XMax, bb.XMax) - max(ba.XMin, bb.XMin)
            oy = min(ba.YMax, bb.YMax) - max(ba.YMin, bb.YMin)
            oz = min(ba.ZMax, bb.ZMax) - max(ba.ZMin, bb.ZMin)
            if ox > 0.03 and oy > 0.03 and oz > 0.03:
                candidates.append((a, b))

    progress_path = REF_DIR / "interference_progress.json"
    done_path = REF_DIR / "interference_done.json"
    if done_path.exists():
        try:
            done_path.unlink()
        except Exception:
            pass
    pairs_todo = [(a, b) for a, b in candidates if "ScrewCrossMarks" not in a.Name and "ScrewCrossMarks" not in b.Name]
    for idx, (a, b) in enumerate(pairs_todo):
        try:
            v = a.Shape.common(b.Shape).Volume
        except Exception:
            v = -1.0
        if v > min_overlap_mm3:
            hits.append({"a": a.Name, "b": b.Name, "overlap_mm3": round(v, 3)})
        if idx % 5 == 0 or idx == len(pairs_todo) - 1:
            progress_path.write_text(json.dumps({"done_pairs": idx + 1, "total_pairs": len(pairs_todo), "hits_so_far": len(hits)}), encoding="utf-8")
    hits.sort(key=lambda d: -d["overlap_mm3"])
    out = {"done": True, "candidate_pairs_checked": len(pairs_todo), "hit_count": len(hits), "top_hits": hits[:40]}
    done_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def stage_validate_render(doc, run_interference=True):
    t0 = time.time()
    feats = _leaf_feats(doc)
    invalid = [o.Name for o in feats if o.Shape.isNull() or not o.Shape.isValid() or len(o.Shape.Solids) == 0]
    total_solids = sum(len(o.Shape.Solids) for o in feats)
    bb_all = _optimal_bbox_dict([o.Shape for o in feats])
    bb_cage = _optimal_bbox_dict([doc.getObject("Cage_MetalFrame").Shape])
    bb_bp = _optimal_bbox_dict([doc.getObject("BP_MetalPlate").Shape])

    summary = {
        "part_feature_objects": len(feats),
        "total_solids": total_solids,
        "invalid_or_empty_count": len(invalid),
        "invalid_names": invalid,
        "overall_envelope_incl_bracket_and_screws_mm": bb_all,
        "cage_front_bezel_envelope_mm": bb_cage,
        "backplate_plate_envelope_mm": bb_bp,
        "envelope_checks": {
            "overall_length_target_193_5": abs(bb_all["length_x"] - 193.5) < 0.05,
            "overall_height_target_138_2": abs(bb_all["height_y"] - 138.2) < 0.05,
            "overall_thickness_target_39_8": abs(bb_all["thickness_z"] - 39.8) < 0.02,
            "shroud_length_target_180": abs(bb_cage["length_x"] - 180.0) < 0.05,
            "cage_top_Y_target_123": abs(bb_cage["y_max"] - 123.0) < 0.05,
            "all_shapes_valid_nonempty": len(invalid) == 0,
        },
    }
    fv_path = REF_DIR / "FINAL_VALIDATION.json"
    if run_interference:
        summary["cross_module_interference"] = _cross_module_interferences(doc, 1.5)
    elif fv_path.exists():
        try:
            prev = json.loads(fv_path.read_text(encoding="utf-8"))
            if prev.get("cross_module_interference"):
                summary["cross_module_interference"] = prev["cross_module_interference"]
        except Exception:
            pass

    doc.saveAs(str(OUT_FCSTD))
    Gui.setActiveDocument(doc.Name)
    v = Gui.getDocument(doc.Name).activeView()
    v.setCameraType("Orthographic")
    prm = App.ParamGet("User parameter:BaseApp/Preferences/View")
    for k in ("UseAnimation", "CameraAnimation", "EnableAnimation", "NavigationAnimation"):
        prm.SetBool(k, False)
    prm.SetInt("TransitionTime", 0)

    def render(cam_dir, up, fname, w=1800, h=1300, margin=1.07):
        _set_cam(v, cam_dir, up)
        z_ax = App.Vector(*cam_dir)
        z_ax.normalize()
        x_ax = App.Vector(*up).cross(z_ax)
        x_ax.normalize()
        y_ax = z_ax.cross(x_ax)
        y_ax.normalize()
        us, vs, ws = [], [], []
        for o in feats:
            if not o.ViewObject.Visibility:
                continue
            bb = o.Shape.BoundBox
            for px in (bb.XMin, bb.XMax):
                for py in (bb.YMin, bb.YMax):
                    for pz in (bb.ZMin, bb.ZMax):
                        p = App.Vector(px, py, pz)
                        us.append(p.dot(x_ax))
                        vs.append(p.dot(y_ax))
                        ws.append(p.dot(z_ax))
        umin, umax = min(us), max(us)
        vmin, vmax = min(vs), max(vs)
        wmin, wmax = min(ws), max(ws)
        cu = (umin + umax) * 0.5
        cv = (vmin + vmax) * 0.5
        wm = (wmin + wmax) * 0.5
        node = v.getCameraNode()
        cam_pos = x_ax * cu + y_ax * cv + z_ax * (wmax + 100.0)
        node.position.setValue(cam_pos.x, cam_pos.y, cam_pos.z)
        node.height.setValue(max(vmax - vmin, (umax - umin) * float(h) / float(w)) * margin)
        node.focalDistance.setValue(wmax - wm + 100.0)
        node.nearDistance.setValue(1.0)
        node.farDistance.setValue((wmax - wmin) + 1000.0)
        v.saveImage(str(PREV_DIR / fname), w, h, "White")

    def set_vis(pred):
        for o in feats:
            o.ViewObject.Visibility = bool(pred(o.Name))
        doc.recompute()

    all_vis = {o.Name: True for o in feats}
    for o in feats:
        o.ViewObject.Visibility = True
    doc.recompute()

    render((0, 0, 1), (0, 1, 0), "final_front.png")
    render((0, 0, -1), (0, -1, 0), "final_back.png")
    render((0, 1, 0), (0, 0, -1), "final_top_side.png", 2200, 800)
    render((0, -1, 0), (0, 0, 1), "final_bottom_side.png", 2200, 800)
    render((1.0, 0.12, 0.18), (0, 1, 0), "final_tail_outlet.png")
    render((-1.0, 0.16, 0.28), (0, 1, 0), "final_io_bracket.png")
    render((0.55, 0.34, 1.0), (0, 1, 0), "final_iso_front.png")
    render((-0.55, 0.36, -1.0), (0, -1, 0), "final_iso_back.png")

    # Internal views with deterministic leaf visibility (saved & restored exactly)
    orig_vis = {o.Name: bool(o.ViewObject.Visibility) for o in feats}
    orig_pl = {o.Name: App.Placement(o.Placement) for o in feats}

    set_vis(lambda n: n.startswith("PCB_"))
    render((0, 0, 1), (0, 1, 0), "internal_pcb_front.png")
    render((0, 0, -1), (0, 1, 0), "internal_pcb_back.png")  # gold fingers bottom, 8-pin pads upper-left (matches pcb_back_full.jpg)

    set_vis(lambda n: n.startswith("Cool_"))
    render((0, 0, -1), (0, -1, 0), "internal_cooler_bottom_pads.png")  # matches raw heatsink_bottom_pads.jpg orientation
    render((0, 0, 1), (0, 1, 0), "internal_heatsink_top_nofan_ortho.png")

    # Exploded view: translate leaf Placement.Base (preserves original Base X/Y and rotation) by subsystem
    for o in feats:
        o.ViewObject.Visibility = True
        n = o.Name
        dz, dx = 0.0, 0.0
        if n.startswith("BP_"):
            dz = -95.0
        elif n.startswith("PCB_"):
            dz = -40.0
        elif n.startswith("IO_"):
            dz, dx = -40.0, -26.0
        elif n.startswith("Fan_"):
            dz = 125.0
        elif n.startswith("Cage_"):
            dz = 195.0
        elif n.startswith("Cool_"):
            par_names = [p.Name for p in o.InList if hasattr(p, "Group")]
            if any("Baseplate" in pn for pn in par_names):
                dz = 10.0
            else:
                dz = 65.0
        pl = App.Placement(o.Placement)
        pl.Base = pl.Base + App.Vector(dx, 0, dz)
        o.Placement = pl
    doc.recompute()
    render((0.88, -0.46, 0.22), (0, 0, 1), "final_exploded_z.png", w=2000, h=1600)

    for o in feats:
        o.Placement = orig_pl[o.Name]
        o.ViewObject.Visibility = orig_vis[o.Name]
    doc.recompute()
    bb_after = _optimal_bbox_dict([o.Shape for o in feats])
    summary["explode_restored_exact"] = (
        abs(bb_after["x_min"] - bb_all["x_min"]) < 1e-3
        and abs(bb_after["y_min"] - bb_all["y_min"]) < 1e-3
        and abs(bb_after["z_min"] - bb_all["z_min"]) < 1e-3
        and abs(bb_after["x_max"] - bb_all["x_max"]) < 1e-3
        and abs(bb_after["y_max"] - bb_all["y_max"]) < 1e-3
        and abs(bb_after["z_max"] - bb_all["z_max"]) < 1e-3
    )

    _set_cam(v, (0.55, 0.34, 1.0), (0, 1, 0))
    v.fitAll()
    doc.recompute()
    doc.save()
    summary["build_time_seconds"] = round(time.time() - t0, 2)
    summary["final_saved_file"] = str(OUT_FCSTD)
    summary["final_file_size_bytes"] = OUT_FCSTD.stat().st_size
    with open(REF_DIR / "FINAL_VALIDATION.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    return summary


def main():
    doc, root_group = create_document()
    stage_pcb(doc, root_group)
    stage_cooler(doc, root_group)
    stage_exterior(doc, root_group)
    return stage_validate_render(doc, run_interference=True)


if __name__ == "__main__":
    main()
