"""Apply colors in FreeCAD GUI, render verification views, save and reopen master.

Only touches component files inside cad/components/verified_parts and the master
assembly cad/final/ITX200_MASTER_ASSEMBLY.FCStd. Never closes or modifies unrelated docs.
"""
import json
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
from pivy import coin

import part_spec as S

PREV_DIR = S.ROOT / "previews" / "normal_assembly"
HIDDEN_KEYS = set(S.HIDDEN_LINK_KEYS)


def set_colors_in_docs(docs):
    for doc in docs:
        for o in doc.Objects:
            if o.TypeId == "Part::Feature" and "BaseColor" in o.PropertiesList and o.ViewObject is not None:
                try:
                    c = o.BaseColor
                    o.ViewObject.ShapeColor = (float(c[0]), float(c[1]), float(c[2]))
                    o.ViewObject.DisplayMode = "Shaded"
                    o.ViewObject.LineColor = (0.12, 0.12, 0.12)
                    o.ViewObject.LineWidth = 1.0
                except Exception:
                    pass


def set_camera(v, cam_dir, up):
    cam = App.Vector(*cam_dir)
    cam.normalize()
    z = cam
    x = App.Vector(*up).cross(z)
    x.normalize()
    y = z.cross(x)
    y.normalize()
    rot = App.Rotation(x, y, z, "ZXY")
    v.getCameraNode().orientation.setValue(coin.SbRotation(rot.Q[0], rot.Q[1], rot.Q[2], rot.Q[3]))


def render_links(v, link_objs, cam_dir, up, out_path, w=1700, h=1300, margin=1.08):
    set_camera(v, cam_dir, up)
    try:
        v.setAxisCross(False)
        v.setCornerCrossVisible(False)
        v.getViewer().setEnabledNaviCube(False)
    except Exception:
        pass
    # Collect visible link world shapes
    objs = [l for l in link_objs if l.Visibility]
    if not objs:
        objs = link_objs
    z = App.Vector(*cam_dir)
    z.normalize()
    x = App.Vector(*up).cross(z)
    x.normalize()
    y = z.cross(x)
    y.normalize()
    us, vs, ws = [], [], []
    for l in objs:
        sh = l.Shape
        bb = sh.BoundBox
        for px in (bb.XMin, bb.XMax):
            for py in (bb.YMin, bb.YMax):
                for pz in (bb.ZMin, bb.ZMax):
                    p = App.Vector(px, py, pz)
                    us.append(p.dot(x))
                    vs.append(p.dot(y))
                    ws.append(p.dot(z))
    umin, umax, vmin, vmax, wmin, wmax = min(us), max(us), min(vs), max(vs), min(ws), max(ws)
    n = v.getCameraNode()
    cu, cv = (umin + umax) * 0.5, (vmin + vmax) * 0.5
    cp = x * cu + y * cv + z * (wmax + 120.0)
    n.position.setValue(cp.x, cp.y, cp.z)
    n.height.setValue(max(vmax - vmin, (umax - umin) * float(h) / float(w)) * margin)
    n.focalDistance.setValue(wmax - (wmin + wmax) * 0.5 + 120.0)
    n.nearDistance.setValue(1.0)
    n.farDistance.setValue((wmax - wmin) + 1200.0)
    v.saveImage(str(out_path), w, h, "White")


def set_links_vis(links, visible_keys):
    for l in links:
        ok = l.ComponentKey in visible_keys
        l.Visibility = ok
        if l.ViewObject is not None:
            l.ViewObject.Visibility = ok


def main():
    prm = App.ParamGet("User parameter:BaseApp/Preferences/View")
    prm.SetBool("ShowNavigationCube", False)
    prm.SetBool("ShowAxisCross", False)
    prm.SetBool("ShowGrid", False)
    for k in ("UseAnimation", "CameraAnimation", "EnableAnimation", "NavigationAnimation"):
        prm.SetBool(k, False)
    prm.SetInt("TransitionTime", 0)

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    manifest_path = S.REPORT_DIR / "component_extraction_manifest.json"
    manifest_files = []
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest_files = [e["file"] for e in manifest["components"]]
    if S.CABLE_COMPONENT_KEY + ".FCStd" not in manifest_files:
        manifest_files.append(S.CABLE_COMPONENT_KEY + ".FCStd")
    comp_paths = [S.COMP_DIR / fn for fn in sorted(set(manifest_files))]
    comp_keys = {p.stem for p in comp_paths}
    # 0. Close master and active verified_parts component docs first so no stale in-memory copy can overwrite disk
    for name, d in list(App.listDocuments().items()):
        fn = (d.FileName or "").replace("\\", "/")
        if name == S.MASTER_PATH.stem or name in comp_keys or ("verified_parts" in fn and name in {p.stem for p in S.COMP_DIR.glob("*.FCStd")}):
            try:
                App.closeDocument(name)
            except Exception:
                pass

    # 1. Color and save active component files (never touch legacy unlinked Case_Frame.FCStd)
    comp_docs = []
    for p in comp_paths:
        doc = App.openDocument(str(p))
        set_colors_in_docs([doc])
        doc.recompute()
        doc.save()
        comp_docs.append(doc)
    for doc in comp_docs:
        try:
            App.closeDocument(doc.Name)
        except Exception:
            pass

    # 2. Open master assembly fresh
    if S.MASTER_PATH.exists():
        for name, d in list(App.listDocuments().items()):
            if d.FileName and Path(d.FileName).resolve() == S.MASTER_PATH.resolve():
                App.closeDocument(name)
    master = App.openDocument(str(S.MASTER_PATH))
    master.recompute()
    Gui.setActiveDocument(master.Name)
    v = Gui.getDocument(master.Name).activeView()
    v.setCameraType("Orthographic")

    links = [o for o in master.Objects if o.TypeId == "App::Link" and "ComponentKey" in o.PropertiesList]
    for l in links:
        vis = l.ComponentKey not in HIDDEN_KEYS
        l.Visibility = vis
        if l.ViewObject is not None:
            l.ViewObject.Visibility = vis
    # Propagate colors on links to linked children display
    for l in links:
        try:
            l.ViewObject.DisplayMode = "Shaded"
        except Exception:
            pass
    master.recompute()

    PREV_DIR.mkdir(parents=True, exist_ok=True)
    for old_png in PREV_DIR.glob("*.png"):
        try:
            old_png.unlink()
        except Exception:
            pass
    all_keys = {l.ComponentKey for l in links}

    # Record exact placements for restore assertion
    orig_pl = {l.ComponentKey: App.Placement(l.LinkPlacement) for l in links}

    vis_keys = all_keys - HIDDEN_KEYS
    # Whole-master rigid orientation G (Option C): (x,y,z)_old -> (z_old, y_old, 200 - x_old).
    # Cameras keep world Z up; displayed scene is rotated, not the camera.
    R_rot = App.Rotation(*S.MASTER_ORIENTATION_Q)

    def rc(d):
        """Rotate a camera direction tuple from legacy design coordinates to new world coordinates."""
        vv = R_rot.multVec(App.Vector(*d))
        return (vv.x, vv.y, vv.z)

    set_links_vis(links, vis_keys)
    master.recompute()
    render_links(v, links, rc((-1.15, -1.35, 0.95)), (0, 0, 1), PREV_DIR / "full_isometric.png")
    render_links(v, links, rc((0, -1, 0)), (0, 0, 1), PREV_DIR / "front_panel_view.png")
    render_links(v, links, rc((0, 1, 0)), (0, 0, 1), PREV_DIR / "rear_io_psu_view.png")
    render_links(v, links, rc((0, 0, 1)), rc((0, 1, 0)), PREV_DIR / "top_view.png")

    CASE_SPLIT_KEYS = {
        "Case_Panel_Front", "Case_Panel_Rear", "Case_Panel_Top", "Case_Panel_Bottom",
        "Case_Panel_Right", "Case_Panel_Left", "Case_Midplate_Front", "Case_Midplate_Rear",
        "Case_Fasteners_Inserts", "Case_Fasteners_Screws",
    }
    # Interior view without case panels/midplates (PSU power cables stay hidden)
    set_links_vis(links, vis_keys - CASE_SPLIT_KEYS)
    master.recompute()
    render_links(v, links, rc((1.15, -1.25, 0.85)), (0, 0, 1), PREV_DIR / "interior_iso_no_case.png")
    render_links(v, links, rc((0, 0, 1)), rc((0, 1, 0)), PREV_DIR / "interior_top_no_case.png")
    render_links(v, links, rc((0, -1, 0)), (0, 0, 1), PREV_DIR / "interior_front_xz_no_case.png")

    # Riser cable detailed inspection views (match against user GIGA-MEGA reference)
    set_links_vis(links, {"PCIe_Riser_Assembly"})
    master.recompute()
    render_links(v, links, rc((0.9, -1.0, 0.75)), (0, 0, 1), PREV_DIR / "pcie_riser_alone_iso1.png")
    render_links(v, links, rc((-0.85, -1.0, 0.8)), (0, 0, 1), PREV_DIR / "pcie_riser_alone_iso2.png")
    render_links(v, links, rc((0, -1, 0.05)), (0, 0, 1), PREV_DIR / "pcie_riser_alone_front.png")
    set_links_vis(links, {"Mainboard_X570", "GPU_Gigabyte_4060LP", "PCIe_Riser_Assembly"})
    master.recompute()
    render_links(v, links, rc((0.6, -1.0, 0.7)), (0, 0, 1), PREV_DIR / "gpu_riser_mating.png")
    render_links(v, links, rc((0, -1, 0)), (0, 0, 1), PREV_DIR / "gpu_riser_side_xz.png")

    # Memory FURY Beast seated in DIMM slots
    set_links_vis(links, {"Memory_DDR4_Kit"})
    master.recompute()
    render_links(v, links, rc((0.7, -1.0, 0.75)), (0, 0, 1), PREV_DIR / "memory_fury_alone_iso.png")
    render_links(v, links, rc((0.4, -1.0, 0.35)), (0, 0, 1), PREV_DIR / "memory_fury_alone_front.png")
    set_links_vis(links, {"Mainboard_X570", "Memory_DDR4_Kit", "CPU_Ryzen5800X"})
    master.recompute()
    render_links(v, links, rc((0.45, -1.0, -0.55)), (0, 0, 1), PREV_DIR / "memory_in_dimm_slots_under.png")
    render_links(v, links, rc((0.1, -1.0, -0.05)), (0, 0, 1), PREV_DIR / "memory_in_dimm_slots_side.png")

    # CPU 5800X package (IHS laser etching on old Z=34.6 face; 1331 PGA gold pins & pin-1 triangle on substrate socket side)
    set_links_vis(links, {"CPU_Ryzen5800X"})
    master.recompute()
    render_links(v, links, rc((0.0, 0.0, -1.0)), rc((0, -1, 0)), PREV_DIR / "cpu_ihs_etching_face.png")
    render_links(v, links, rc((0.0, 0.0, 1.0)), rc((0, -1, 0)), PREV_DIR / "cpu_pins_pga_face.png")
    render_links(v, links, rc((0.6, -0.75, 0.85)), (0, 0, 1), PREV_DIR / "cpu_pins_angle.png")
    render_links(v, links, rc((0.75, -0.85, -0.75)), (0, 0, 1), PREV_DIR / "cpu_package_angle.png")
    set_links_vis(links, {"Mainboard_X570", "CPU_Ryzen5800X"})
    master.recompute()
    render_links(v, links, rc((0.45, -0.8, -0.6)), (0, 0, 1), PREV_DIR / "cpu_in_socket_check.png")
    set_links_vis(links, {"Mainboard_X570", "CPU_Ryzen5800X", "CPU_Cooler_IS53XT_Heatsink", "CPU_Cooler_IS53XT_Fan", "Board_Backplate_Armor"})
    master.recompute()
    render_links(v, links, rc((0.6, -1.0, 0.55)), (0, 0, 1), PREV_DIR / "is53_cooler_mounted_closeup.png")
    render_links(v, links, rc((0.5, -1.0, -0.4)), (0, 0, 1), PREV_DIR / "is53_cooler_from_below.png")

    # Fans and IEC C14 inlet closeups
    set_links_vis(links, {"Case_Fans_Noctua_8015"})
    master.recompute()
    render_links(v, links, rc((1.0, -0.5, 0.5)), (0, 0, 1), PREV_DIR / "noctua_15mm_fans_closeup.png")
    set_links_vis(links, {"PSU_FLEX_500W"})
    master.recompute()
    render_links(v, links, rc((0, 1, 0)), (0, 0, 1), PREV_DIR / "psu_iec_c14_straight_rear.png")
    render_links(v, links, rc((0.3, 1.0, 0.35)), (0, 0, 1), PREV_DIR / "psu_iec_c14_closeup.png")
    set_links_vis(links, {"PSU_FLEX_500W", "Case_Panel_Rear"})
    master.recompute()
    render_links(v, links, rc((0, 1, 0)), (0, 0, 1), PREV_DIR / "rear_iec_straight_in_case.png")
    render_links(v, links, rc((0.15, 1.0, 0.15)), (0, 0, 1), PREV_DIR / "rear_iec_in_case.png")

    # Exploded view (translate link placements only, then restore exactly)
    explode_offsets = {
        "Case_Panel_Front": (0, -85, 0),
        "Case_Panel_Rear": (0, 85, 0),
        "Case_Panel_Left": (-95, 0, 0),
        "Case_Panel_Bottom": (95, 0, 0),
        "Case_Panel_Right": (0, 0, 95),
        "Case_Panel_Left": (0, 0, -95),
        "Case_Midplate_Front": (-40, 0, 25),
        "Case_Midplate_Rear": (40, 0, 25),
        "Case_Fasteners_Inserts": (0, 0, 0),
        "Case_Fasteners_Screws": (0, 0, 0),
        "Board_Backplate_Armor": (0, 0, -25),
        "Mainboard_X570": (0, 0, 0),
        "CPU_Ryzen5800X": (0, 0, -35),
        "CPU_Cooler_IS53XT_Heatsink": (0, 0, -75),
        "CPU_Cooler_IS53XT_Fan": (0, 0, -105),
        "Memory_DDR4_Kit": (0, 0, -40),
        "RearIO_Shield_Ports": (0, 40, 0),
        "VRM_Heatsink_Armor": (0, 0, -25),
        "Chipset_PCH_Cooling": (0, 0, -25),
        "Case_Fans_Noctua_8015": (-45, 0, 0),
        "Front_USB_Ports": (0, -35, 0),
        "Front_USB_Fasteners": (0, -45, 0),
        "Power_Button_Switch": (0, -50, 0),
        "Front_Panel_Leads": (0, -30, -15),
        "GPU_Gigabyte_4060LP": (-25, 0, 75),
        "PCIe_Riser_Assembly": (0, 0, 38),
        "PSU_FLEX_500W": (55, 0, 60),
        "PSU_Power_Cables": (55, 0, 60),
    }
    # Exploded view: legacy offsets defined in design coordinates, rotate them by G (Option C) for the new world.
    for l in links:
        o = orig_pl[l.ComponentKey]
        dx, dy, dz = explode_offsets.get(l.ComponentKey, (0, 0, 0))
        dv = R_rot.multVec(App.Vector(dx, dy, dz))
        l.LinkPlacement = App.Placement(App.Vector(o.Base.x + dv.x, o.Base.y + dv.y, o.Base.z + dv.z), o.Rotation)
    set_links_vis(links, vis_keys)
    master.recompute()
    render_links(v, links, rc((-1.15, -1.35, 0.95)), (0, 0, 1), PREV_DIR / "exploded_components.png", w=1800, h=1500)

    # Restore exact placements and visibility (PSU power cables stay hidden), save master
    for l in links:
        l.LinkPlacement = orig_pl[l.ComponentKey]
        vis = l.ComponentKey not in HIDDEN_KEYS
        l.Visibility = vis
        if l.ViewObject is not None:
            l.ViewObject.Visibility = vis
    master.recompute()

    # Verify restored exact before saving
    max_pos_err = 0.0
    for l in links:
        o = orig_pl[l.ComponentKey]
        max_pos_err = max(max_pos_err, (l.LinkPlacement.Base - o.Base).Length)
    set_camera(v, rc((-1.15, -1.35, 0.95)), (0, 0, 1))
    v.fitAll()
    master.save()
    master_path_str = master.FileName
    App.closeDocument(master.Name)

    # Close linked component docs loaded as dependencies so reopen test is clean
    for name, d in list(App.listDocuments().items()):
        if d.FileName and "verified_parts" in d.FileName.replace("\\", "/"):
            App.closeDocument(name)

    reopened = App.openDocument(str(S.MASTER_PATH))
    reopened.recompute()
    rlinks = [o for o in reopened.Objects if o.TypeId == "App::Link" and "ComponentKey" in o.PropertiesList]
    invalid = []
    no_solids = []
    for l in rlinks:
        if l.Shape.isNull() or not l.Shape.isValid():
            invalid.append(l.ComponentKey)
        if not l.Shape.isNull() and len(l.Shape.Solids) == 0:
            no_solids.append(l.ComponentKey)
    hidden_in_saved_master = sorted(l.ComponentKey for l in rlinks if not l.Visibility)
    res = {
        "master_file": str(S.MASTER_PATH),
        "link_count": len(rlinks),
        "hidden_links": hidden_in_saved_master,
        "expected_hidden_links": sorted(HIDDEN_KEYS),
        "visibility_matches_spec": set(hidden_in_saved_master) == HIDDEN_KEYS and all(bool(l.Visibility) for l in rlinks if l.ComponentKey not in HIDDEN_KEYS),
        "all_links_visible": all(bool(l.Visibility) for l in rlinks),
        "invalid_link_shapes": invalid,
        "links_without_solids": no_solids,
        "restore_max_pos_error_mm": max_pos_err,
        "preview_files": sorted(p.name for p in PREV_DIR.glob("*.png")),
        "open_docs_left_in_gui": list(App.listDocuments().keys()),
    }
    (S.REPORT_DIR / "final_gui_reopen_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    # Keep master open in front of user with iso camera fitted
    Gui.setActiveDocument(reopened.Name)
    rv = Gui.getDocument(reopened.Name).activeView()
    rv.setCameraType("Orthographic")
    set_camera(rv, rc((-1.15, -1.35, 0.95)), (0, 0, 1))
    rv.fitAll()
    print("FINALIZE OK:", json.dumps(res, ensure_ascii=False))
    return res
