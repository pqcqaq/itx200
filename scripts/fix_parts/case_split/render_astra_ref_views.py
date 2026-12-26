# -*- coding: utf-8 -*-
"""Render ASTRA reference FCStd views read-only in GUI, then close without saving."""
from pathlib import Path
import FreeCAD as App
import FreeCADGui as Gui


def run():
    root = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
    out = root / "previews/orientation_check"
    out.mkdir(parents=True, exist_ok=True)
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    pre = set(App.listDocuments().keys())
    doc = App.openDocument(str(root / "cad/components/ITX200_Fit_AORUS_PSU_Wiring_ASTRA.FCStd"))
    # do NOT recompute (avoid touching or altering saved shape state); close with App.closeDocument discards memory only
    Gui.setActiveDocument(doc.Name)
    gd = Gui.getDocument(doc.Name)
    v = gd.activeView()
    saved = []
    if v is not None:
        v.setCameraType("Orthographic")
        try:
            v.setAxisCross(False)
            v.setCornerCrossVisible(False)
            v.getViewer().setEnabledNaviCube(False)
        except Exception:
            pass
        # 1. saved camera from file
        v.saveImage(str(out / "astra_saved_cam.png"), 1400, 1000, "Grey")
        saved.append("astra_saved_cam.png")
        # 2. standard front view with Z up
        v.viewFront()
        v.fitAll()
        v.saveImage(str(out / "astra_viewFront_Zup.png"), 1400, 1000, "Grey")
        saved.append("astra_viewFront_Zup.png")
        # 3. standard front view rolled so Z right X down (like user triad)
        from pivy import coin
        n = v.getCameraNode()
        # orientation for camera: x=(0,0,1), up=(-1,0,0) -> z = x cross up = (0,0,1)x(-1,0,0)=(0,-1,0)
        r = App.Rotation(App.Vector(0, 0, 1), App.Vector(-1, 0, 0), App.Vector(0, -1, 0), "ZXY")
        n.orientation.setValue(coin.SbRotation(r.Q[0], r.Q[1], r.Q[2], r.Q[3]))
        v.fitAll()
        v.saveImage(str(out / "astra_front_Zright_Xdown.png"), 1400, 1000, "Grey")
        saved.append("astra_front_Zright_Xdown.png")

    App.closeDocument(doc.Name)
    if "ITX200_MASTER_ASSEMBLY" in App.listDocuments():
        Gui.setActiveDocument("ITX200_MASTER_ASSEMBLY")
    Path(r"C:/Users/pqcmm/AppData/Local/Temp/astra_render_done.json").write_text('{"saved": %s}' % str(saved).replace("'", '"'), encoding="utf-8")
    return saved
