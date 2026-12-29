# -*- coding: utf-8 -*-
"""Visibility snapshot / preserve helpers for AC_DC_Full_Hight_GPU.FCStd rebuild scripts.

Rebuild scripts must NOT reset component Visibility to preset defaults. Capture visibility
at entry and restore it right before saving master so the user's chosen visible set persists.
"""

import json
import os
import zipfile
from pathlib import Path

SNAPSHOT_JSON = Path(__file__).resolve().parents[1] / "references" / "normal_assembly" / "assembly_visibility_state.json"


def capture_visibility(doc):
    out = {}
    for o in doc.Objects:
        try:
            if "Visibility" in o.PropertiesList:
                out[o.Name] = bool(o.Visibility)
        except Exception:
            pass
    return out


def apply_visibility(doc, vis_map):
    by_name = {o.Name: o for o in doc.Objects}
    for name, val in vis_map.items():
        o = by_name.get(name)
        if o is None:
            continue
        target = bool(val)
        try:
            if "Visibility" in o.PropertiesList and bool(o.Visibility) != target:
                o.Visibility = target
        except Exception:
            pass
        try:
            if o.ViewObject is not None and bool(o.ViewObject.Visibility) != target:
                o.ViewObject.Visibility = target
        except Exception:
            pass


def save_snapshot(doc, path=None):
    path = Path(path) if path is not None else SNAPSHOT_JSON
    payload = {
        "document": doc.Name,
        "file": "cad/final/AC_DC_Full_Hight_GPU.FCStd",
        "recorded_from": "capture_visibility snapshot",
        "visibility": capture_visibility(doc),
    }
    with open(str(path), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def restore_from_snapshot(doc, path=None):
    path = Path(path) if path is not None else SNAPSHOT_JSON
    with open(str(path), encoding="utf-8") as f:
        payload = json.load(f)
    apply_visibility(doc, payload.get("visibility", {}))


def save_preserving_view(doc):
    import FreeCAD as App
    target = getattr(doc, "FileName", "") or ""
    gui_bytes = None
    if not App.GuiUp and target and os.path.exists(target):
        with zipfile.ZipFile(target, "r") as z:
            if "GuiDocument.xml" in z.namelist():
                gui_bytes = z.read("GuiDocument.xml")

    pref = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    old_bak = pref.GetBool("CreateBackupFiles", True)
    pref.SetBool("CreateBackupFiles", False)
    try:
        doc.save()
    finally:
        pref.SetBool("CreateBackupFiles", old_bak)

    if gui_bytes is not None and target and os.path.exists(target):
        tmp_zip = target + ".tmp_viewpatch"
        with zipfile.ZipFile(target, "r") as zin, zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zout:
            names = zin.namelist()
            for item in zin.infolist():
                data = gui_bytes if item.filename == "GuiDocument.xml" else zin.read(item.filename)
                zout.writestr(item, data)
            if "GuiDocument.xml" not in names:
                zout.writestr("GuiDocument.xml", gui_bytes)
        os.replace(tmp_zip, target)
