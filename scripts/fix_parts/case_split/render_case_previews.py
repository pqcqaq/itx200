# -*- coding: utf-8 -*-
"""GUI renderer using pure in-memory BREP Part::Feature objects in ONE temp document.
Never opens source FCStd docs, never creates external links, never touches other docs.
Job JSON path: C:/Users/pqcmm/AppData/Local/Temp/case_render_jobs.json
"""
import json
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Part
from pivy import coin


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


def render(v, cam_dir, up, out_path, shapes, margin=1.08, w=1600, h=1300, target_xyz=None, height_mm=None):
    x, y, z = set_cam(v, cam_dir, up)
    v.setCameraType("Orthographic")
    n = v.getCameraNode()
    if target_xyz is not None and height_mm is not None:
        t = App.Vector(*target_xyz)
        pos = t + z * 900.0
        n.position.setValue(pos.x, pos.y, pos.z)
        n.height.setValue(height_mm)
        n.focalDistance.setValue(900.0)
        n.nearDistance.setValue(1.0)
        n.farDistance.setValue(5000.0)
    else:
        us, vs, ws = [], [], []
        for sh in shapes:
            verts, _ = sh.tessellate(0.4)
            for p in verts:
                us.append(p.dot(x))
                vs.append(p.dot(y))
                ws.append(p.dot(z))
        if not us:
            v.fitAll()
            v.saveImage(str(out_path), w, h, "White")
            return
        umin, umax, vmin, vmax, wmin, wmax = min(us), max(us), min(vs), max(vs), min(ws), max(ws)
        cu, cv = (umin + umax) * 0.5, (vmin + vmax) * 0.5
        cp = x * cu + y * cv + z * (wmax + 900.0)
        n.position.setValue(cp.x, cp.y, cp.z)
        n.height.setValue(max(vmax - vmin, (umax - umin) * float(h) / float(w)) * margin)
        n.focalDistance.setValue(900.0)
        n.nearDistance.setValue(1.0)
        n.farDistance.setValue((wmax - wmin) + 3500.0)
    v.saveImage(str(out_path), w, h, "White")


def run():
    job_path = Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_render_jobs.json")
    jobs = json.loads(job_path.read_text(encoding="utf-8"))
    out_dir = Path(jobs["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    prm = App.ParamGet("User parameter:BaseApp/Preferences/View")
    prm.SetBool("ShowNavigationCube", False)
    prm.SetBool("ShowAxisCross", False)
    prm.SetBool("ShowGrid", False)
    for k in ("UseAnimation", "CameraAnimation", "EnableAnimation", "NavigationAnimation"):
        prm.SetBool(k, False)
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    # Clean stale temp render docs only
    for nm in list(App.listDocuments().keys()):
        if nm.startswith("TempCaseRender"):
            App.closeDocument(nm)

    tdoc = App.newDocument("TempCaseRender")
    tdoc.saveAs(str(Path(r"C:/Users/pqcmm/AppData/Local/Temp/TempCaseRender.FCStd")))
    objs = {}
    for key, info in jobs["items"].items():
        sh = Part.Shape()
        sh.read(info["brep"])
        po = tdoc.addObject("Part::Feature", "F_" + key)
        po.Shape = sh
        col = tuple(info["color"])
        po.ViewObject.ShapeColor = col
        po.ViewObject.LineColor = (0.10, 0.10, 0.12)
        po.ViewObject.DisplayMode = "Shaded"
        po.ViewObject.Visibility = False
        po.Visibility = False
        objs[key] = po

    for cd in jobs.get("custom", []):
        src = objs[cd["src_key"]].Shape.copy()
        bx = cd["box"]
        bshape = Part.makeBox(bx["size"][0], bx["size"][1], bx["size"][2], App.Vector(*bx["base"]))
        res = src.cut(bshape) if cd.get("op") == "cut" else src.common(bshape)
        po = tdoc.addObject("Part::Feature", cd["name"])
        po.Shape = res
        po.ViewObject.ShapeColor = tuple(cd.get("color", (0.5, 0.5, 0.5)))
        po.ViewObject.LineColor = (0.10, 0.10, 0.12)
        po.ViewObject.DisplayMode = "Shaded"
        po.ViewObject.Visibility = False
        po.Visibility = False
        objs[cd["name"]] = po

    tdoc.recompute()
    Gui.setActiveDocument(tdoc.Name)
    v = Gui.getDocument(tdoc.Name).activeView()
    v.setCameraType("Orthographic")

    saved = []
    for j in jobs["views"]:
        keys = list(j.get("keys", [])) + list(j.get("custom_keys", []))
        for k, po in objs.items():
            vis = k in keys
            po.ViewObject.Visibility = vis
            po.Visibility = vis
        tdoc.recompute()
        Gui.setActiveDocument(tdoc.Name)
        shs = [objs[k].Shape for k in keys if objs[k].Shape and not objs[k].Shape.isNull() and objs[k].Shape.Volume > 0]
        render(v, tuple(j["cam_dir"]), tuple(j["up"]), out_dir / j["name"], shs,
               margin=j.get("margin", 1.08), w=j.get("w", 1600), h=j.get("h", 1300),
               target_xyz=j.get("target"), height_mm=j.get("height"))
        saved.append(j["name"])

    App.closeDocument(tdoc.Name)
    # Restore master active document cleanly without touching its links
    if "ITX200_MASTER_ASSEMBLY" in App.listDocuments():
        Gui.setActiveDocument("ITX200_MASTER_ASSEMBLY")

    done = Path(r"C:/Users/pqcmm/AppData/Local/Temp/case_render_done.json")
    done.write_text(json.dumps({"ok": True, "saved": saved}), encoding="utf-8")
    return "saved %d" % len(saved)
