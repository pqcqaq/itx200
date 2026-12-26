# -*- coding: utf-8 -*-
"""Generic GUI link-based renderer. Always renders inside a fresh saved temp document so activeView() exists.
Never closes pre-existing source component docs (protects open App::Links in master).
Reads job JSON from C:/Users/pqcmm/AppData/Local/Temp/render_links_jobs.json.
"""
import json
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
from pivy import coin

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
JOB_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/render_links_jobs.json")
DONE_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/render_links_done.json")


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


def render(v, cam_dir, up, out_path, target_xyz=None, height_mm=None, shapes=None, margin=1.10, w=1500, h=1200, bg="White"):
    x, y, z = set_cam(v, cam_dir, up)
    v.setCameraType("Orthographic")
    n = v.getCameraNode()
    if target_xyz is not None and height_mm is not None:
        target = App.Vector(*target_xyz)
        pos = target + z * 900.0
        n.position.setValue(pos.x, pos.y, pos.z)
        n.height.setValue(height_mm)
        n.focalDistance.setValue(900.0)
        n.nearDistance.setValue(1.0)
        n.farDistance.setValue(5000.0)
    else:
        us, vs, ws = [], [], []
        for sh in shapes:
            verts, _ = sh.tessellate(0.5)
            for p in verts:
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
    v.saveImage(str(out_path), w, h, bg)


def run():
    jobs = json.loads(JOB_PATH.read_text(encoding="utf-8"))
    out_dir = Path(jobs["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    prm = App.ParamGet("User parameter:BaseApp/Preferences/View")
    prm.SetBool("ShowNavigationCube", False)
    prm.SetBool("ShowAxisCross", False)
    prm.SetBool("ShowGrid", False)
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    pre_existing = set(App.listDocuments().keys())
    # Remove stale temp docs from prior runs
    for nm in list(pre_existing):
        if nm.startswith("TempLinksPreview"):
            App.closeDocument(nm)
            pre_existing.discard(nm)

    # Ensure linked component docs open (track which ones were already open before we opened them)
    src_docs = {}
    opened_by_us = set()
    keys_all = set(jobs.get("links", {}).keys())
    for j in jobs["views"]:
        keys_all.update(j.get("keys", []))
    for k in sorted(keys_all):
        path = ROOT / "cad/components/verified_parts" / (k + ".FCStd")
        if not path.exists():
            path = Path(jobs.get("extra_files", {}).get(k, str(path)))
        doc = App.openDocument(str(path))
        if doc.Name not in pre_existing:
            opened_by_us.add(doc.Name)
        for o in doc.Objects:
            if o.TypeId == "Part::Feature" and o.ViewObject is not None:
                c = getattr(o, "BaseColor", None)
                if c is not None:
                    o.ViewObject.ShapeColor = (float(c[0]), float(c[1]), float(c[2]))
                o.ViewObject.DisplayMode = "Shaded"
        src_docs[k] = doc

    tdoc = App.newDocument("TempLinksPreview")
    tmp_path = Path(r"C:/Users/pqcmm/AppData/Local/Temp/TempLinksPreview.FCStd")
    tdoc.saveAs(str(tmp_path))

    link_objs = {}
    placements = jobs.get("placements", {})
    rotations = jobs.get("rotations", {})
    for k, doc in src_docs.items():
        lk = tdoc.addObject("App::Link", "L_" + k)
        lk.setLink(doc.getObject("ComponentRoot"))
        t = placements.get(k, [0.0, 0.0, 0.0])
        q = rotations.get(k, [0.0, 0.0, 0.0, 1.0])
        lk.LinkPlacement = App.Placement(App.Vector(*t), App.Rotation(*q))
        lk.addProperty("App::PropertyString", "ComponentKey", "Meta")
        lk.ComponentKey = k
        link_objs[k] = lk

    # Optional cut display objects (world-coordinate shapes stored in temp doc directly)
    import Part
    cut_objs = {}
    for cd in jobs.get("custom_shapes", []):
        po = tdoc.addObject("Part::Feature", cd["name"])
        sh = Part.makeBox(cd["size"][0], cd["size"][1], cd["size"][2], App.Vector(*cd["base"])) if cd.get("type") == "box" else None
        if sh is not None:
            src_sh = link_objs[cd["src_key"]].Shape.copy()
            if cd.get("op") == "common":
                po.Shape = src_sh.common(sh)
            elif cd.get("op") == "cut":
                po.Shape = src_sh.cut(sh)
            po.ViewObject.ShapeColor = tuple(cd.get("color", (0.72, 0.74, 0.78)))
            po.ViewObject.DisplayMode = "Shaded"
            cut_objs[cd["name"]] = po

    tdoc.recompute()
    v = Gui.getDocument(tdoc.Name).activeView()
    v.setCameraType("Orthographic")

    saved = []
    for j in jobs["views"]:
        for k, lk in link_objs.items():
            vis = (k in j.get("keys", []))
            lk.ViewObject.Visibility = vis
            lk.Visibility = vis
        for nm, po in cut_objs.items():
            vis = (nm in j.get("custom_keys", []))
            po.ViewObject.Visibility = vis
            po.Visibility = vis
        tdoc.recompute()
        vis_shapes = [link_objs[k].Shape for k in j.get("keys", []) if k in link_objs] + [cut_objs[nm].Shape for nm in j.get("custom_keys", []) if nm in cut_objs]
        render(v, tuple(j["cam_dir"]), tuple(j["up"]), out_dir / j["name"], target_xyz=j.get("target"), height_mm=j.get("height"), shapes=vis_shapes, margin=j.get("margin", 1.10), w=j.get("w", 1500), h=j.get("h", 1200))
        saved.append(j["name"])

    # Restore source feature visibility and close ONLY temp doc; close source docs ONLY if we opened them and they weren't linked by pre-existing master? (all verified_parts are used by master, so never close them at all!)
    App.closeDocument(tdoc.Name)
    DONE_PATH.write_text(json.dumps({"ok": True, "saved": saved}), encoding="utf-8")
    return "rendered %d views" % len(saved)
