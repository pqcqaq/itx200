# -*- coding: utf-8 -*-
"""Render multi-angle history previews for every verified_parts component and the master assembly.

Run inside FreeCAD GUI (module functions are safe to call in small batches via MCP):
    render_component_batch(["Mainboard_X570", ...])
    render_master_batch()
"""
import json
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
from pivy import coin

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
COMP_DIR = ROOT / "cad/components/verified_parts"
OUT_ROOT = ROOT / "previews/component_history"
INDEX_PATH = OUT_ROOT / "index.json"

COMPONENT_VIEWS = [
    {"name": "iso_zpos.png", "cam_dir": (1.0, -1.0, 0.85), "up": (0, 0, 1)},
    {"name": "iso_zneg.png", "cam_dir": (-1.0, 1.0, -0.85), "up": (0, 0, 1)},
    {"name": "face_zpos.png", "cam_dir": (0, 0, 1), "up": (0, 1, 0)},
    {"name": "face_zneg.png", "cam_dir": (0, 0, -1), "up": (0, 1, 0)},
    {"name": "side_front.png", "cam_dir": (0, -1, 0), "up": (0, 0, 1)},
    {"name": "side_back.png", "cam_dir": (0, 1, 0), "up": (0, 0, 1)},
    {"name": "side_right.png", "cam_dir": (1, 0, 0), "up": (0, 0, 1)},
]

CASE_OUTER_PANELS = {
    "Case_Panel_Front", "Case_Panel_Rear", "Case_Panel_Left", "Case_Panel_Right",
    "Case_Panel_Top", "Case_Panel_Bottom",
}
CASE_MID_FASTENERS = {
    "Case_Midplate_Front", "Case_Midplate_Rear", "Case_Fasteners_Inserts", "Case_Fasteners_Screws",
}


def set_cam(v, cam_dir, up):
    z = App.Vector(*cam_dir)
    z.normalize()
    x = App.Vector(*up).cross(z)
    x.normalize()
    y = z.cross(x)
    y.normalize()
    rot = App.Rotation(x, y, z, "ZXY")
    v.getCameraNode().orientation.setValue(coin.SbRotation(rot.Q[0], rot.Q[1], rot.Q[2], rot.Q[3]))
    return x, y, z


def render_view(v, cam_dir, up, out_path, shapes, margin=1.12, w=1400, h=1100):
    x, y, z = set_cam(v, cam_dir, up)
    v.setCameraType("Orthographic")
    n = v.getCameraNode()
    us, vs, ws = [], [], []
    for sh in shapes:
        try:
            b = sh.optimalBoundingBox()
        except Exception:
            b = sh.BoundBox
        for px in (b.XMin, b.XMax):
            for py in (b.YMin, b.YMax):
                for pz in (b.ZMin, b.ZMax):
                    p = App.Vector(px, py, pz)
                    us.append(p.dot(x))
                    vs.append(p.dot(y))
                    ws.append(p.dot(z))
    umin, umax, vmin, vmax, wmin, wmax = min(us), max(us), min(vs), max(vs), min(ws), max(ws)
    cu, cv = (umin + umax) * 0.5, (vmin + vmax) * 0.5
    cp = x * cu + y * cv + z * (wmax + 900.0)
    n.position.setValue(cp.x, cp.y, cp.z)
    n.height.setValue(max(vmax - vmin, (umax - umin) * float(h) / float(w)) * margin)
    n.focalDistance.setValue(900.0)
    n.nearDistance.setValue(1.0)
    n.farDistance.setValue((wmax - wmin) + 3500.0)
    Gui.updateGui()
    v.saveImage(str(out_path), w, h, "White")


def ensure_gui_prefs():
    prm = App.ParamGet("User parameter:BaseApp/Preferences/View")
    for k in ("UseAnimation", "CameraAnimation", "EnableAnimation", "NavigationAnimation"):
        prm.SetBool(k, False)
    prm.SetInt("TransitionTime", 0)
    prm.SetBool("ShowNavigationCube", False)
    prm.SetBool("ShowAxisCross", False)
    prm.SetBool("ShowGrid", False)


def load_index():
    if INDEX_PATH.exists():
        return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    return {"components": {}, "master_views": []}


def save_index(idx):
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8")


def ensure_view(doc):
    Gui.setActiveDocument(doc.Name)
    gd = Gui.getDocument(doc.Name)
    v = gd.activeView()
    if v is None:
        v = gd.createView("Gui::View3DInventor")
    return v


def render_component_batch(keys):
    ensure_gui_prefs()
    idx = load_index()
    results = []
    for key in keys:
        path = COMP_DIR / f"{key}.FCStd"
        pre_open = App.getDocument(key) if key in App.listDocuments() else None
        doc = pre_open or App.openDocument(str(path))
        root = doc.getObject("ComponentRoot")
        feats = [o for o in (root.Group if root else doc.Objects) if o.TypeId == "Part::Feature" and not o.Shape.isNull()]
        if not feats:
            feats = [o for o in doc.Objects if o.TypeId == "Part::Feature" and not o.Shape.isNull()]
        old_vis = {o.Name: bool(o.ViewObject.Visibility) for o in feats}
        old_mode = {o.Name: str(o.ViewObject.DisplayMode) for o in feats}
        out_dir = OUT_ROOT / key
        out_dir.mkdir(parents=True, exist_ok=True)
        saved_names = []
        root_label = root.Label if root else key
        try:
            bbs = [o.Shape.BoundBox for o in feats]
            vol = sum(o.Shape.Volume for o in feats)
            nsol = sum(len(o.Shape.Solids) for o in feats)
            for o in feats:
                o.ViewObject.Visibility = True
                o.Visibility = True
                o.ViewObject.DisplayMode = "Flat Lines"
            v = ensure_view(doc)
            for vw in COMPONENT_VIEWS:
                render_view(v, vw["cam_dir"], vw["up"], out_dir / vw["name"], [o.Shape for o in feats])
                saved_names.append(vw["name"])
        finally:
            for o in feats:
                o.ViewObject.Visibility = old_vis[o.Name]
                o.Visibility = old_vis[o.Name]
                o.ViewObject.DisplayMode = old_mode[o.Name]
            if pre_open is None:
                App.closeDocument(doc.Name)

        idx["components"][key] = {
            "label": root_label,
            "file": f"cad/components/verified_parts/{key}.FCStd",
            "in_master_by_default_visible": key not in {"PSU_Power_Cables", "Case_Panel_Left_AllHex", "Case_Panel_Right_AllHex", "Case_Panel_Top_AllHex", "Case_Panel_Top_FullHex"} and key != "Case_Frame",
            "in_master_link": key != "Case_Frame",
            "volume_mm3": round(vol, 2),
            "solids": nsol,
            "bbox_local": [round(bbs[0].XMin, 2), round(min(b.YMin for b in bbs), 2), round(min(b.ZMin for b in bbs), 2), round(max(b.XMax for b in bbs), 2), round(max(b.YMax for b in bbs), 2), round(max(b.ZMax for b in bbs), 2)],
            "views": saved_names,
        }
        results.append(key)
    save_index(idx)
    return results


def render_master_batch():
    ensure_gui_prefs()
    idx = load_index()
    mdoc = App.getDocument("ITX200_MASTER_ASSEMBLY")
    v = ensure_view(mdoc)
    v.setCameraType("Orthographic")
    out_dir = OUT_ROOT / "00_MASTER_ASSEMBLY"
    out_dir.mkdir(parents=True, exist_ok=True)

    for k in ("Case_Panel_Left_AllHex", "Case_Panel_Right_AllHex", "Case_Panel_Top_AllHex", "Case_Panel_Top_FullHex", "PSU_Power_Cables"):
        p = COMP_DIR / f"{k}.FCStd"
        if p.exists():
            App.openDocument(str(p))
    mdoc.recompute()

    links = {o.ComponentKey: o for o in mdoc.Objects if o.TypeId == "App::Link" and "ComponentKey" in o.PropertiesList}
    default_hidden = {"PSU_Power_Cables", "Case_Panel_Left_AllHex", "Case_Panel_Right_AllHex", "Case_Panel_Top_AllHex", "Case_Panel_Top_FullHex"}
    default_vis = {k: (k not in default_hidden) for k in links}

    specs = [
        {"name": "iso_front_right.png", "cam_dir": (1.15, -1.3, 0.9), "up": (0, 0, 1), "hide": set()},
        {"name": "iso_front_left.png", "cam_dir": (-1.15, -1.3, 0.9), "up": (0, 0, 1), "hide": set()},
        {"name": "iso_rear_left_io.png", "cam_dir": (-1.15, 1.3, 0.85), "up": (0, 0, 1), "hide": set()},
        {"name": "iso_rear_right_psu.png", "cam_dir": (1.15, 1.3, 0.85), "up": (0, 0, 1), "hide": set()},
        {"name": "front.png", "cam_dir": (0, -1, 0), "up": (0, 0, 1), "hide": set()},
        {"name": "rear.png", "cam_dir": (0, 1, 0), "up": (0, 0, 1), "hide": set()},
        {"name": "left_fan_panel.png", "cam_dir": (-1, 0, 0), "up": (0, 0, 1), "hide": set()},
        {"name": "right_hex_panel.png", "cam_dir": (1, 0, 0), "up": (0, 0, 1), "hide": set()},
        {"name": "top_dual_fan.png", "cam_dir": (0, 0, 1), "up": (0, 1, 0), "hide": set()},
        {"name": "bottom_grille.png", "cam_dir": (0, 0, -1), "up": (0, 1, 0), "hide": set()},
        {"name": "interior_iso_no_panels.png", "cam_dir": (1.2, -1.1, 0.85), "up": (0, 0, 1), "hide": set(CASE_OUTER_PANELS)},
        {"name": "interior_iso_open_core.png", "cam_dir": (-1.2, -1.1, 0.85), "up": (0, 0, 1), "hide": set(CASE_OUTER_PANELS | CASE_MID_FASTENERS)},
        {"name": "compare_left_allhex_installed.png", "cam_dir": (-1.3, -0.7, 0.55), "up": (0, 0, 1), "hide": {"Case_Panel_Left"}},
        {"name": "compare_right_allhex_installed.png", "cam_dir": (1.3, -0.7, 0.55), "up": (0, 0, 1), "hide": {"Case_Panel_Right"}},
        {"name": "compare_top_allhex_installed.png", "cam_dir": (0.85, -0.9, 0.85), "up": (0, 0, 1), "hide": {"Case_Panel_Top"}},
        {"name": "compare_top_fullhex_installed.png", "cam_dir": (0.85, -0.9, 0.85), "up": (0, 0, 1), "hide": {"Case_Panel_Top", "Case_Fans_Noctua_8015"}},
        {"name": "rear_io_closeup.png", "cam_dir": (-0.35, 1.0, 0.3), "up": (0, 0, 1), "hide": set(), "target": (34, 195, 103), "height": 105},
    ]

    saved = []
    origin_objs = []
    for d in App.listDocuments().values():
        for o in d.Objects:
            if o.TypeId in ("App::Origin", "App::Line", "App::Plane") and o.ViewObject is not None:
                origin_objs.append((o, bool(o.ViewObject.Visibility)))
                o.ViewObject.Visibility = False
    try:
        for s in specs:
            base_vis = set(k for k in links if k not in default_hidden)
            cur_vis = base_vis - s["hide"]
            if s["name"].startswith("compare_left"):
                cur_vis.discard("Case_Panel_Left")
                cur_vis.add("Case_Panel_Left_AllHex")
            if s["name"].startswith("compare_right"):
                cur_vis.discard("Case_Panel_Right")
                cur_vis.add("Case_Panel_Right_AllHex")
            if s["name"].startswith("compare_top"):
                cur_vis.discard("Case_Panel_Top")
                cur_vis.add("Case_Panel_Top_AllHex")
            if s["name"].startswith("compare_top_fullhex"):
                cur_vis.discard("Case_Panel_Top_AllHex")
                cur_vis.discard("Case_Fans_Noctua_8015")
                cur_vis.add("Case_Panel_Top_FullHex")
            for k, l in links.items():
                vis = k in cur_vis
                l.Visibility = vis
                l.ViewObject.Visibility = vis
            mdoc.recompute()
            v_shapes = [links[k].Shape for k in sorted(cur_vis) if hasattr(links[k], "Shape") and not links[k].Shape.isNull()]
            out_path = out_dir / s["name"]
            if s.get("target") and s.get("height"):
                render_target_view(v, s["cam_dir"], s["up"], out_path, v_shapes, tuple(s["target"]), float(s["height"]))
            else:
                render_view(v, s["cam_dir"], s["up"], out_path, v_shapes, margin=1.08, w=1600, h=1200)
            saved.append(s["name"])
    finally:
        for o, vis in origin_objs:
            o.ViewObject.Visibility = vis
        for k, l in links.items():
            vis = default_vis[k]
            l.Visibility = vis
            l.ViewObject.Visibility = vis
        mdoc.recompute()
        v.viewIsometric()
        v.fitAll()
        Gui.updateGui()

    idx["master_views"] = saved
    save_index(idx)
    return saved


def render_target_view(v, cam_dir, up, out_path, shapes, target_xyz, height_mm, w=1500, h=1200):
    x, y, z = set_cam(v, cam_dir, up)
    v.setCameraType("Orthographic")
    n = v.getCameraNode()
    target = App.Vector(*target_xyz)
    pos = target + z * 900.0
    n.position.setValue(pos.x, pos.y, pos.z)
    n.height.setValue(height_mm)
    n.focalDistance.setValue(900.0)
    n.nearDistance.setValue(1.0)
    n.farDistance.setValue(5000.0)
    Gui.updateGui()
    v.saveImage(str(out_path), w, h, "White")
