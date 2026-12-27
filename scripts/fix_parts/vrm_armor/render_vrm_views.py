# -*- coding: utf-8 -*-
"""Render VRM armor closeups and context views in FreeCAD GUI via XMLRPC (reads job spec from Temp JSON)."""
import json
import traceback
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
from pivy import coin

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
JOB_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/vrm_render_jobs.json")
DONE_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/vrm_render_done.json")

PLACEMENTS = {
    "Mainboard_X570": (20.5, 23.9, 43.4),
    "RearIO_Shield_Ports": (0.0, 0.0, 0.0),
    "VRM_Heatsink_Armor": (0.0, 0.0, 0.0),
    "CPU_Cooler_IS53XT_Heatsink": (79.7, 107.7, 34.6),
    "CPU_Cooler_IS53XT_Fan": (79.7, 107.7, 34.6),
    "Memory_DDR4_Kit": (0.0, 0.0, 0.0),
}
IS53_ROT = (1.0, 0.0, 0.0, 0.0)


def set_cam(v, cam_dir, up):
    # cam_dir = vector from target to camera
    z = App.Vector(*cam_dir)
    z.normalize()
    x = App.Vector(*up).cross(z)
    x.normalize()
    y = z.cross(x)
    y.normalize()
    rot = App.Rotation(x, y, z, "ZXY")
    v.getCameraNode().orientation.setValue(coin.SbRotation(rot.Q[0], rot.Q[1], rot.Q[2], rot.Q[3]))
    return x, y, z


def render_view(v, cam_dir, up, out_path, target_xyz=None, height_mm=None, links=None, margin=1.08, w=1500, h=1200):
    x, y, z = set_cam(v, cam_dir, up)
    n = v.getCameraNode()
    v.setCameraType("Orthographic")
    if target_xyz is not None and height_mm is not None:
        cx, cy, cz = target_xyz
        target = App.Vector(cx, cy, cz)
        pos = target + z * 600.0
        n.position.setValue(pos.x, pos.y, pos.z)
        n.height.setValue(height_mm)
        n.focalDistance.setValue(600.0)
        n.nearDistance.setValue(1.0)
        n.farDistance.setValue(3000.0)
    else:
        objs = [l for l in links if l.Visibility] if links else []
        us, vs, ws = [], [], []
        for l in objs:
            sh = l.Shape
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
        cp = x * cu + y * cv + z * (wmax + 600.0)
        n.position.setValue(cp.x, cp.y, cp.z)
        n.height.setValue(max(vmax - vmin, (umax - umin) * float(h) / float(w)) * margin)
        n.focalDistance.setValue(600.0)
        n.nearDistance.setValue(1.0)
        n.farDistance.setValue((wmax - wmin) + 2500.0)
    v.saveImage(str(out_path), w, h, "White")


def run():
    jobs = json.loads(JOB_PATH.read_text(encoding="utf-8"))
    out_dir = Path(jobs["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    # Pre-open linked source docs in GUI so colors apply and links resolve
    opened = {}
    keys_needed = set()
    for j in jobs["views"]:
        keys_needed.update(j["keys"])
    for k in keys_needed:
        p = ROOT / "cad/components/verified_parts" / (k + ".FCStd")
        doc = App.openDocument(str(p))
        for o in doc.Objects:
            if o.TypeId == "Part::Feature" and "BaseColor" in o.PropertiesList and o.ViewObject is not None:
                c = o.BaseColor
                o.ViewObject.ShapeColor = (float(c[0]), float(c[1]), float(c[2]))
                o.ViewObject.DisplayMode = "Shaded"
        # close source doc right away? Keep open hidden or close after link creation -> App::Link works better if source doc open
        opened[k] = doc

    for nm, d in list(App.listDocuments().items()):
        if nm.startswith("TempVRMPreview"):
            App.closeDocument(nm)
    tmp_fcstd = Path(r"C:/Users/pqcmm/AppData/Local/Temp/TempVRMPreview.FCStd")
    tdoc = App.newDocument("TempVRMPreview")
    tdoc.saveAs(str(tmp_fcstd))
    links = {}
    for k in keys_needed:
        lk = tdoc.addObject("App::Link", "L_" + k)
        src = opened[k].getObject("ComponentRoot")
        lk.setLink(src)
        rot = App.Rotation(*IS53_ROT) if k in ("CPU_Cooler_IS53XT", "CPU_Cooler_IS53XT_Heatsink", "CPU_Cooler_IS53XT_Fan") else App.Rotation()
        lk.LinkPlacement = App.Placement(App.Vector(*PLACEMENTS[k]), rot)
        lk.ViewObject.Visibility = True
        links[k] = lk
    tdoc.recompute()

    prm = App.ParamGet("User parameter:BaseApp/Preferences/View")
    prm.SetBool("ShowNavigationCube", False)
    prm.SetBool("ShowAxisCross", False)
    prm.SetBool("ShowGrid", False)

    v = tdoc.activeView() if hasattr(tdoc, "activeView") else Gui.getDocument(tdoc.Name).activeView()
    v = Gui.getDocument(tdoc.Name).activeView()
    v.setCameraType("Orthographic")

    saved = []
    for j in jobs["views"]:
        vis = set(j["keys"])
        for k, lk in links.items():
            lk.ViewObject.Visibility = (k in vis)
            lk.Visibility = (k in vis)
        tdoc.recompute()
        render_view(v, tuple(j["cam_dir"]), tuple(j["up"]), out_dir / j["name"], target_xyz=j.get("target"), height_mm=j.get("height"), links=links)
        saved.append(j["name"])

    # Close ONLY our temp document; close opened component docs without saving
    App.closeDocument(tdoc.Name)
    for k, doc in opened.items():
        try:
            App.closeDocument(doc.Name)
        except Exception:
            pass
    DONE_PATH.write_text(json.dumps({"ok": True, "saved": saved}), encoding="utf-8")
    return "rendered %d views" % len(saved)
