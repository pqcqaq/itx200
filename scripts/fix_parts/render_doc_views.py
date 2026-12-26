# -*- coding: utf-8 -*-
"""Generic GUI renderer: opens component FCStd directly (read-only intent, closes without saving),
applies BaseColor, renders requested orthographic views.

Job JSON path in env RENDER_JOBS_JSON (or default Temp/render_doc_jobs.json), result JSON written next to done file.
"""
import json
import os
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
from pivy import coin

JOB_PATH = Path(os.environ.get("RENDER_JOBS_JSON", r"C:/Users/pqcmm/AppData/Local/Temp/render_doc_jobs.json"))
DONE_PATH = JOB_PATH.with_suffix(".done.json")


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


def render(v, cam_dir, up, out_path, target_xyz=None, height_mm=None, shapes=None, margin=1.10, w=1600, h=1200):
    x, y, z = set_cam(v, cam_dir, up)
    v.setCameraType("Orthographic")
    n = v.getCameraNode()
    if target_xyz is not None and height_mm is not None:
        target = App.Vector(*target_xyz)
        pos = target + z * 800.0
        n.position.setValue(pos.x, pos.y, pos.z)
        n.height.setValue(height_mm)
        n.focalDistance.setValue(800.0)
        n.nearDistance.setValue(1.0)
        n.farDistance.setValue(4000.0)
    else:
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
        cp = x * cu + y * cv + z * (wmax + 800.0)
        n.position.setValue(cp.x, cp.y, cp.z)
        n.height.setValue(max(vmax - vmin, (umax - umin) * float(h) / float(w)) * margin)
        n.focalDistance.setValue(800.0)
        n.nearDistance.setValue(1.0)
        n.farDistance.setValue((wmax - wmin) + 3000.0)
    v.saveImage(str(out_path), w, h, "White")


def run():
    jobs = json.loads(JOB_PATH.read_text(encoding="utf-8"))
    saved = []
    prm = App.ParamGet("User parameter:BaseApp/Preferences/View")
    prm.SetBool("ShowNavigationCube", False)
    prm.SetBool("ShowAxisCross", False)
    prm.SetBool("ShowGrid", False)
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    for group in jobs["groups"]:
        fpath = group["file"]
        out_dir = Path(group["out_dir"])
        out_dir.mkdir(parents=True, exist_ok=True)
        # Reuse already-open doc if present so App::Links in master never lose their source document
        pre_open = None
        for name, d in list(App.listDocuments().items()):
            if d.FileName and Path(d.FileName).resolve() == Path(fpath).resolve():
                pre_open = name
        doc = App.openDocument(fpath)
        Gui.setActiveDocument(doc.Name)
        v = Gui.getDocument(doc.Name).activeView()
        if v is None:
            try:
                Gui.getDocument(doc.Name).new3dView()
            except Exception:
                pass
            v = Gui.getDocument(doc.Name).activeView()
        v.setCameraType("Orthographic")
        feats = []
        for o in doc.Objects:
            if o.TypeId == "Part::Feature" and hasattr(o, "Shape") and not o.Shape.isNull():
                if o.ViewObject is not None:
                    o.ViewObject.Visibility = True
                    o.Visibility = True
                    c = getattr(o, "BaseColor", None)
                    if c is not None:
                        o.ViewObject.ShapeColor = (float(c[0]), float(c[1]), float(c[2]))
                    o.ViewObject.DisplayMode = "Shaded"
                    o.ViewObject.LineWidth = 0.8
                feats.append(o)
        doc.recompute()

        for vw in group["views"]:
            hide_sub = vw.get("hide_contains", [])
            only_sub = vw.get("only_contains", None)
            vis_shapes = []
            for o in feats:
                vis = True
                for h in hide_sub:
                    if h in o.Name or h in o.Label:
                        vis = False
                if only_sub is not None and not any(s in o.Name or s in o.Label for s in only_sub):
                    vis = False
                o.ViewObject.Visibility = vis
                o.Visibility = vis
                if vis:
                    vis_shapes.append(o.Shape)
            v.fitAll() if vw.get("fit_all") else None
            render(v, tuple(vw["cam_dir"]), tuple(vw["up"]), out_dir / vw["name"], target_xyz=vw.get("target"), height_mm=vw.get("height"), shapes=vis_shapes, margin=vw.get("margin", 1.10), w=vw.get("w", 1600), h=vw.get("h", 1200))
            saved.append(str(out_dir / vw["name"]))
        # restore visibility and NEVER close pre-existing docs (preserve master link integrity)
        for o in feats:
            o.ViewObject.Visibility = True
        if pre_open is None:
            App.closeDocument(doc.Name)
    DONE_PATH.write_text(json.dumps({"ok": True, "saved": saved}), encoding="utf-8")
    return "rendered %d images" % len(saved)
