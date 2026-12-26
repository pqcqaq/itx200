# -*- coding: utf-8 -*-
"""Render 4 rigid whole-assembly orientations around Y axis (front bezel Y=0 kept facing -Y front).
Fast bbox-based framing (no per-view tessellation). Builds a 2x2 labeled Chinese comparison board.
"""
import json
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Part
from pivy import coin
from PySide import QtGui, QtCore

MANIFEST = Path(r"C:/Users/pqcmm/AppData/Local/Temp/master_feature_breps.json")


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


def render_rotated(v, objs, orig_pl, rot, pivot, cam_dir_local, up_local, out_path, w=1500, h=1200, margin=1.08):
    # rotate ONLY the scene around pivot; camera stays fixed in world axes
    M = App.Placement(pivot, rot).multiply(App.Placement(-pivot, App.Rotation()))
    for fid, po in objs.items():
        o = orig_pl[fid]
        po.Placement = M.multiply(o)
    Gui.ActiveDocument.Document.recompute()
    x, y, z = set_cam(v, tuple(cam_dir_local), tuple(up_local))
    v.setCameraType("Orthographic")
    n = v.getCameraNode()
    us, vs, ws = [], [], []
    for fid, po in objs.items():
        if not po.Visibility:
            continue
        bb = po.Shape.BoundBox  # already in world after placement update
        for cx in (bb.XMin, bb.XMax):
            for cy in (bb.YMin, bb.YMax):
                for cz in (bb.ZMin, bb.ZMax):
                    p = App.Vector(cx, cy, cz)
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
    n.farDistance.setValue(6000.0)
    v.saveImage(str(out_path), w, h, "White")


def run():
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items_meta = man["items"]
    out_dir = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/previews/orientation_check")
    out_dir.mkdir(parents=True, exist_ok=True)
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    for nm in list(App.listDocuments().keys()):
        if nm.startswith("TempMasterBrepView") or nm.startswith("TempOrientOpt"):
            App.closeDocument(nm)

    tdoc = App.newDocument("TempOrientOpt")
    tdoc.saveAs(str(Path(r"C:/Users/pqcmm/AppData/Local/Temp/TempOrientOpt.FCStd")))

    objs, orig_pl = {}, {}
    for fid, m in items_meta.items():
        if m["group"] == "PSU_Power_Cables":
            continue  # hidden cables stay hidden for clean orientation comparison
        sh = Part.Shape()
        sh.read(m["brep"])
        po = tdoc.addObject("Part::Feature", "F_" + fid.replace("_", "x"))
        po.Shape = sh
        po.ViewObject.ShapeColor = tuple(m["color"])
        po.ViewObject.LineColor = (0.10, 0.10, 0.12)
        po.ViewObject.DisplayMode = "Shaded"
        objs[fid] = po
        orig_pl[fid] = App.Placement(po.Placement)

    tdoc.recompute()
    Gui.setActiveDocument(tdoc.Name)
    v = Gui.getDocument(tdoc.Name).activeView()
    try:
        v.setAxisCross(False)
        v.setCornerCrossVisible(False)
        v.getViewer().setEnabledNaviCube(False)
    except Exception:
        pass

    pivot = App.Vector(100, 100, 50)
    # Four rotations about world Y axis (so old front face Y=0 normal -Y stays pointing -Y new front)
    def dir_cn(v):
        for axis, name in [((0, 0, 1), "顶面/朝上"), ((0, 0, -1), "底面/贴桌朝下"), ((0, -1, 0), "正前方"), ((0, 1, 0), "正后方"), ((-1, 0, 0), "左侧"), ((1, 0, 0), "右侧")]:
            if abs(v.x - axis[0]) < 1e-6 and abs(v.y - axis[1]) < 1e-6 and abs(v.z - axis[2]) < 1e-6:
                return name
        return str(v)

    face_defs = [
        ("前按键USB板", App.Vector(0, -1, 0)),
        ("后IO电源板", App.Vector(0, 1, 0)),
        ("双猫扇侧板", App.Vector(-1, 0, 0)),
        ("右蜂窝侧板", App.Vector(1, 0, 0)),
        ("散热穿出底板", App.Vector(0, 0, -1)),
        ("原顶盖蜂窝板", App.Vector(0, 0, 1)),
    ]
    opts = []
    for tag, ang in [("A", 0.0), ("B", -90.0), ("C", 90.0), ("D", 180.0)]:
        rot = App.Rotation(App.Vector(0, 1, 0), ang)
        fmap = {name: dir_cn(rot.multVec(n)) for name, n in face_defs}
        # find which original panel is on TOP and FRONT and where cooler exits
        top_panel = [k for k, d in fmap.items() if d == "顶面/朝上"][0]
        front_panel = [k for k, d in fmap.items() if d == "正前方"][0]
        cool_dir = fmap["散热穿出底板"]
        title = "%s：顶=%s，正=%s，散热穿出朝%s" % (tag, top_panel, front_panel, cool_dir)
        opts.append((tag, ang, title))
    imgs = []
    for tag, ang, title in opts:
        rot = App.Rotation(App.Vector(0, 1, 0), ang)
        p = out_dir / ("opt_%s.png" % tag)
        # local camera relative to rotated scene: iso from front-right-top in local frame
        render_rotated(v, objs, orig_pl, rot, pivot, (1.15, -1.35, 0.95), (0, 0, 1), p, w=1400, h=1120, margin=1.08)
        imgs.append((tag, title, p))

    App.closeDocument(tdoc.Name)
    if "ITX200_MASTER_ASSEMBLY" in App.listDocuments():
        Gui.setActiveDocument("ITX200_MASTER_ASSEMBLY")

    # Compose 2x2 board with Chinese labels
    W, H = 1800, 1560
    board = QtGui.QImage(W, H, QtGui.QImage.Format_RGB32)
    board.fill(QtGui.QColor(245, 246, 248))
    painter = QtGui.QPainter(board)
    font_title = QtGui.QFont("Microsoft YaHei", 20, QtGui.QFont.Bold)
    font_small = QtGui.QFont("Microsoft YaHei", 13)
    painter.setPen(QtGui.QColor(25, 30, 40))
    painter.setFont(font_title)
    painter.drawText(30, 44, "机箱整体朝向四选一（整体刚体旋转、内部配合不变；视角固定为前右上方看，世界+Z为上）")
    positions = [(20, 75), (910, 75), (20, 815), (910, 815)]
    for (tag, title, pth), (ox, oy) in zip(imgs, positions):
        im = QtGui.QImage(str(pth)).scaled(870, 670, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
        painter.setPen(QtGui.QColor(20, 40, 80))
        painter.setFont(QtGui.QFont("Microsoft YaHei", 16, QtGui.QFont.Bold))
        painter.drawText(ox + 10, oy + 28, title)
        painter.drawImage(ox + (870 - im.width()) // 2, oy + 45, im)
    painter.end()
    board_path = out_dir / "four_options_board.png"
    board.save(str(board_path))
    Path(r"C:/Users/pqcmm/AppData/Local/Temp/orient_board_done.txt").write_text("done", encoding="utf-8")
    return "board saved"
