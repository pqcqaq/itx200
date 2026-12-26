# -*- coding: utf-8 -*-
"""Render master feature BREPs in a single isolated temp doc with clean overlay flags.
Never opens source FCStd docs, never creates App::Links, never closes other docs.
"""
import json
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Part
from pivy import coin

JOB = Path(r"C:/Users/pqcmm/AppData/Local/Temp/master_brep_views_job.json")
MANIFEST = Path(r"C:/Users/pqcmm/AppData/Local/Temp/master_feature_breps.json")
DONE = Path(r"C:/Users/pqcmm/AppData/Local/Temp/master_brep_views_done.json")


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


def run():
    job = json.loads(JOB.read_text(encoding="utf-8"))
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items_meta = man["items"]
    out_dir = Path(job["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    for nm in list(App.listDocuments().keys()):
        if nm.startswith("TempMasterBrepView"):
            App.closeDocument(nm)

    tdoc = App.newDocument("TempMasterBrepView")
    tdoc.saveAs(str(Path(r"C:/Users/pqcmm/AppData/Local/Temp/TempMasterBrepView.FCStd")))

    objs = {}
    centers = {}
    group_of = {}
    orig_pl = {}
    for fid, m in items_meta.items():
        sh = Part.Shape()
        sh.read(m["brep"])
        po = tdoc.addObject("Part::Feature", "F_" + fid.replace("_", "x"))
        po.Shape = sh
        po.ViewObject.ShapeColor = tuple(m["color"])
        po.ViewObject.LineColor = (0.10, 0.10, 0.12)
        po.ViewObject.LineWidth = 1.0
        po.ViewObject.DisplayMode = "Shaded"
        po.ViewObject.Visibility = False
        po.Visibility = False
        objs[fid] = po
        centers[fid] = m["center"]
        group_of[fid] = m["group"]
        orig_pl[fid] = App.Placement(po.Placement)

    tdoc.recompute()
    Gui.setActiveDocument(tdoc.Name)
    v = Gui.getDocument(tdoc.Name).activeView()
    v.setCameraType("Orthographic")
    try:
        v.setAxisCross(False)
        v.setCornerCrossVisible(False)
        v.getViewer().setEnabledNaviCube(False)
    except Exception:
        pass

    saved = []
    for j in job["views"]:
        gset = set(j["groups"])
        offs = j.get("offsets", {})
        hbox = j.get("hw_box")
        hw_groups = {"Case_Fasteners_Inserts", "Case_Fasteners_Screws"}
        for fid, po in objs.items():
            g = group_of[fid]
            vis = g in gset
            if vis and hbox is not None and g in hw_groups:
                c = centers[fid]
                inside = any(
                    b[0] <= c[0] <= b[3] and b[1] <= c[1] <= b[4] and b[2] <= c[2] <= b[5]
                    for b in hbox
                )
                if not inside:
                    vis = False
            po.ViewObject.Visibility = vis
            po.Visibility = vis
            o = orig_pl[fid]
            d = offs.get(g, (0.0, 0.0, 0.0))
            po.Placement = App.Placement(App.Vector(o.Base.x + d[0], o.Base.y + d[1], o.Base.z + d[2]), o.Rotation)
        tdoc.recompute()

        # camera and framing
        cam_dir, up = tuple(j["cam_dir"]), tuple(j["up"])
        x, y, z = set_cam(v, cam_dir, up)
        v.setCameraType("Orthographic")
        n = v.getCameraNode()
        w, h = j.get("w", 1800), j.get("h", 1400)
        vis_objs = [objs[fid] for fid in objs if objs[fid].Visibility]
        if "target" in j and "height" in j:
            t = App.Vector(*j["target"])
            pos = t + z * 900.0
            n.position.setValue(pos.x, pos.y, pos.z)
            n.height.setValue(j["height"])
            n.focalDistance.setValue(900.0)
        else:
            us, vs, ws = [], [], []
            for po in vis_objs:
                sh = po.Shape.copy()
                sh.Placement = po.Placement.multiply(sh.Placement)
                verts, _ = sh.tessellate(0.5)
                for p in verts:
                    us.append(p.dot(x))
                    vs.append(p.dot(y))
                    ws.append(p.dot(z))
            umin, umax, vmin, vmax, wmin, wmax = min(us), max(us), min(vs), max(vs), min(ws), max(ws)
            cu, cv = (umin + umax) * 0.5, (vmin + vmax) * 0.5
            cp = x * cu + y * cv + z * (wmax + 900.0)
            n.position.setValue(cp.x, cp.y, cp.z)
            n.height.setValue(max(vmax - vmin, (umax - umin) * float(h) / float(w)) * j.get("margin", 1.08))
            n.focalDistance.setValue(900.0)
        n.nearDistance.setValue(1.0)
        n.farDistance.setValue(5000.0)
        v.saveImage(str(out_dir / j["name"]), w, h, "White")
        saved.append(j["name"])

    # Restore original placements before closing temp doc
    for fid, po in objs.items():
        po.Placement = orig_pl[fid]
    App.closeDocument(tdoc.Name)
    if "ITX200_MASTER_ASSEMBLY" in App.listDocuments():
        Gui.setActiveDocument("ITX200_MASTER_ASSEMBLY")

    DONE.write_text(json.dumps({"ok": True, "saved": saved}), encoding="utf-8")
    return "rendered %d views" % len(saved)
