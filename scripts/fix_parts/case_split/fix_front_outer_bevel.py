# -*- coding: utf-8 -*-
"""Fix Front outer bevel distorted loft seams: keep exact proven window/USB/boss layout,
replace only base slab with clean original outer-envelope slab (no ruled-loft triangles)."""
import json, math, traceback
from pathlib import Path
import FreeCAD as App, Part

ROOT = Path(__file__).resolve().parents[3]
FRONT_PATH = ROOT / "cad/components/verified_parts/Case_Panel_Front.FCStd"
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
BREP_PATH = ROOT / "references/cad_snapshots/Case_Panel_Front_original_source.brep"
REPORT_PATH = ROOT / "references/normal_assembly/fix_front_outer_bevel_report.json"
ERR_PATH = Path(r"C:/Users/pqcmm/AppData/Local/Temp/fix_front_bevel_err.txt")

DZ_U = 3.5
DZ_L = 4.5
WIN_LOCAL = (25.0, -85.5, 146.0, -12.0)
WIN_R = 8.0
HEX_S = 3.4
LATTICE_W_WEB = 1.2
MIN_PIECE_AREA = 2.5
LABEL_ROOT = "机箱前面板（大圆角蜂窝窗 / 前置 USB / 电源按键）"
V = App.Vector

def rr_wire(x0, y0, x1, y1, r, z):
    s2 = math.sqrt(2.0)
    pts = [(V(x0+r, y0, z), V(x1-r, y0, z)), (V(x1, y0+r, z), V(x1, y1-r, z)), (V(x1-r, y1, z), V(x0+r, y1, z)), (V(x0, y1-r, z), V(x0, y0+r, z))]
    edges = [
        Part.makeLine(*pts[0]),
        Part.Arc(V(x1-r, y0, z), V(x1-r+r/s2, y0+r-r/s2, z), V(x1, y0+r, z)).toShape(),
        Part.makeLine(*pts[1]),
        Part.Arc(V(x1, y1-r, z), V(x1-r+r/s2, y1-r+r/s2, z), V(x1-r, y1, z)).toShape(),
        Part.makeLine(*pts[2]),
        Part.Arc(V(x0+r, y1, z), V(x0+r-r/s2, y1-r+r/s2, z), V(x0, y1-r, z)).toShape(),
        Part.makeLine(*pts[3]),
        Part.Arc(V(x0, y0+r, z), V(x0+r-r/s2, y0+r-r/s2, z), V(x0+r, y0, z)).toShape(),
    ]
    return Part.Wire(edges)

def rr_face(x0, y0, x1, y1, r, z=0.0):
    return Part.Face(rr_wire(x0, y0, x1, y1, r, z))

def hex_face(cx, cy, s, z=0.0):
    pts = [V(cx + s * math.cos(math.radians(60 * i)), cy + s * math.sin(math.radians(60 * i)), z) for i in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]]))

def build_front(orig_root, pl_f):
    planes = [f for f in orig_root.Faces if abs(f.normalAt(0, 0).z) > 0.999 and f.BoundBox.ZLength < 1e-3]
    outer_face = next(f for f in planes if abs(f.BoundBox.ZMin) < 1e-3 and f.Area > 5000)
    inner_face = next(f for f in planes if abs(f.BoundBox.ZMin - 3.0) < 1e-3 and f.Area > 5000)
    # Clean exact outer envelope base slab (no loft triangles): fill original inner holes and outer blind grooves within Z [0,3]
    slab_box = Part.makeBox(300, 300, 3.0, V(-50, -150, 0.0))
    slab0 = orig_root.common(slab_box)
    _sec = orig_root.slice(V(0, 0, 1), 1.5)
    _fm = Part.makeFace(_sec, "Part::FaceMakerBullseye")
    _ps = max(_fm.Faces if _fm.ShapeType == "Compound" else [_fm], key=lambda f: f.Area)
    _oh = _ps.OuterWire.hashCode()
    _fill_wires = [w for w in _ps.Wires if w.hashCode() != _oh]
    _oh0 = outer_face.OuterWire.hashCode()
    for w in outer_face.Wires:
        if w.hashCode() != _oh0:
            _fill_wires.append(w)
    _fills = []
    for w in _fill_wires:
        _f = Part.Face(w)
        _f.translate(V(0, 0, -0.2 - w.BoundBox.ZMin))
        _fills.append(_f.extrude(V(0, 0, 3.4)))
    base_slab = slab0.fuse(Part.makeCompound(_fills)).common(slab_box).removeSplitter()

    bosses_above = orig_root.common(Part.makeBox(300, 300, 20, V(-50, -150, 3.0)))
    shelf_template = None
    usb_u = []
    usb_l = []
    plain_other = []
    for s in bosses_above.Solids:
        z_bores = []
        for f in s.Faces:
            if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 2.1) < 0.02 and abs(f.Surface.Axis.z) > 0.99:
                z_bores.append(pl_f.multVec(f.CenterOfMass).z)
        b = s.BoundBox
        is_shelf_row = abs(b.YMin + 49.8) < 0.05 and abs(b.YMax + 41.8) < 0.05
        xc = (b.XMin + b.XMax) / 2.0
        if is_shelf_row:
            if abs(xc - 18.0) < 1.0:
                shelf_template = s  # keep this one (world Z=182); drop other 5 original shelf bosses
            continue
        if len(z_bores) == 1 and abs(z_bores[0] - 26.0) < 0.5 and b.XMin > 165:
            usb_u.append(s)
        elif len(z_bores) == 1 and abs(z_bores[0] - 13.0) < 0.5 and b.XMin > 165:
            usb_l.append(s)
        else:
            plain_other.append(s)

    if shelf_template is None or len(usb_u) != 2 or len(usb_l) != 2:
        raise RuntimeError("Boss classification failed for shelf template / USB bosses")

    def move_boss_world_dz(b, dz):
        c = b.copy()
        c.translate(pl_f.Rotation.inverted().multVec(V(0, 0, dz)))
        return c

    # Template bore world Z = 182 -> targets at world Z = 46 and Z = 30
    b_s46 = move_boss_world_dz(shelf_template, 46.0 - 182.0)   # local center X -> 154
    b_s30 = move_boss_world_dz(shelf_template, 30.0 - 182.0)   # local center X -> 170

    kept_bosses = (
        [shelf_template, b_s46, b_s30]
        + [move_boss_world_dz(b, DZ_U) for b in usb_u]
        + [move_boss_world_dz(b, DZ_L) for b in usb_l]
        + list(plain_other)
    )
    if len(kept_bosses) != 19:
        raise RuntimeError(f"Expected 19 bosses, got {len(kept_bosses)}")
    for i in range(len(kept_bosses)):
        for j in range(i + 1, len(kept_bosses)):
            if kept_bosses[i].BoundBox.intersect(kept_bosses[j].BoundBox) and kept_bosses[i].common(kept_bosses[j]).Volume > 1e-4:
                raise RuntimeError(f"Boss {i} overlaps boss {j}")

    # Window face in local coords
    lx0, ly0, lx1, ly1 = WIN_LOCAL
    win_face = rr_face(lx0, ly0, lx1, ly1, WIN_R, 0.0)

    # Ensure ZERO overlap of every boss footprint with window and report min clearance
    min_win_boss = 1e9
    for b in kept_bosses:
        sw = b.slice(V(0, 0, 1), 3.2)
        xs = [w.BoundBox.XMin for w in sw] + [w.BoundBox.XMax for w in sw]
        ys = [w.BoundBox.YMin for w in sw] + [w.BoundBox.YMax for w in sw]
        bf = Part.Face(Part.makePolygon([V(min(xs), min(ys), 0), V(max(xs), min(ys), 0), V(max(xs), max(ys), 0), V(min(xs), max(ys), 0), V(min(xs), min(ys), 0)]))
        if bf.common(win_face).Area > 1e-5:
            raise RuntimeError(f"Boss footprint overlaps honeycomb window: {b.BoundBox}")
        min_win_boss = min(min_win_boss, bf.distToShape(win_face)[0])

    # Plate cutters: power button + 2 shifted USB cutouts + counterbore ring + window hexes (NO border groove ring)
    cut_plate_cutters = []
    sec = orig_root.slice(V(0, 0, 1), 1.5)
    fm = Part.makeFace(sec, "Part::FaceMakerBullseye")
    plate_sec = max(fm.Faces if fm.ShapeType == "Compound" else [fm], key=lambda f: f.Area)
    n_usb = 0; n_btn = 0
    for w in plate_sec.Wires:
        is_hex = len(w.Edges) == 6 and all(type(e.Curve).__name__ == "Line" for e in w.Edges) and 4 < w.BoundBox.XLength < 20 and 4 < w.BoundBox.YLength < 20
        is_outer = w.BoundBox.XLength > 150 and w.BoundBox.YLength > 80
        if is_hex or is_outer:
            continue
        wb = w.BoundBox
        wcx = (wb.XMin + wb.XMax) / 2.0
        of = Part.Face(w)
        of.translate(V(0, 0, -wb.ZMin))
        if abs(wcx - 156.0) < 3.0:
            n_btn += 1
            fc = of.copy(); fc.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(fc.extrude(V(0, 0, 4.0)))
        elif 168 < wcx < 180:
            n_usb += 1
            c = of.copy(); c.translate(pl_f.Rotation.inverted().multVec(V(0, 0, DZ_U)))
            c.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(c.extrude(V(0, 0, 4.0)))
        elif wcx >= 180:
            n_usb += 1
            c = of.copy(); c.translate(pl_f.Rotation.inverted().multVec(V(0, 0, DZ_L)))
            c.translate(V(0, 0, -0.5))
            cut_plate_cutters.append(c.extrude(V(0, 0, 4.0)))
        else:
            raise RuntimeError(f"Unexpected opening at {wcx}")
    if n_usb != 2 or n_btn != 1:
        raise RuntimeError("Opening counts wrong")

    for gf in planes:
        zf = gf.BoundBox.ZMin
        if 0.05 < zf < 0.65 and gf.Area < 500:
            gcut = gf.copy(); gcut.translate(V(0, 0, -0.2 - zf))
            cut_plate_cutters.append(gcut.extrude(V(0, 0, zf + 0.2)))

    # Dense small hexes clipped cleanly to rounded-rect window
    s = HEX_S
    h_touch = math.sqrt(3.0) * s
    k = 1.0 + LATTICE_W_WEB / h_touch
    dx = k * 1.5 * s; dy = k * h_touch; st = dy / 2.0
    hex_prisms = []
    for i in range(-40, 41):
        cx = 85.0 + i * dx
        if cx < lx0 - s or cx > lx1 + s:
            continue
        for j in range(-30, 31):
            cy = -48.0 + (i % 2) * st + j * dy
            if cy < ly0 - h_touch or cy > ly1 + h_touch:
                continue
            inter = hex_face(cx, cy, s, 0.0).common(win_face)
            if inter.isNull():
                continue
            for cf in inter.Faces:
                if cf.Area < MIN_PIECE_AREA:
                    continue
                c = cf.copy(); c.translate(V(0, 0, -0.2 - c.BoundBox.ZMin))
                hex_prisms.append(c.extrude(V(0, 0, 3.4)))

    plate_cut = base_slab.cut(Part.makeCompound(cut_plate_cutters + hex_prisms)).removeSplitter()
    new_front = plate_cut.fuse(Part.makeCompound(kept_bosses)).removeSplitter()
    if not new_front.isValid() or len(new_front.Solids) != 1:
        raise RuntimeError("New front panel not one valid solid")
    return new_front, len(hex_prisms), min_win_boss




def main():
    ERR_PATH.unlink(missing_ok=True)
    master = App.openDocument(str(MASTER_PATH))
    master.recompute()
    links = {o.ComponentKey: o for o in master.Objects if o.TypeId == "App::Link" and "ComponentKey" in o.PropertiesList}
    lk_f = links["Case_Panel_Front"]
    pl_f = lk_f.LinkPlacement

    orig_w = Part.Shape(); orig_w.read(str(BREP_PATH))
    orig_root = orig_w.copy(); orig_root.transformShape(pl_f.inverse().toMatrix(), True)

    new_front_root, n_hex, min_wb = build_front(orig_root, pl_f)
    if not new_front_root.isValid() or len(new_front_root.Solids) != 1:
        raise RuntimeError("New front not valid single solid")

    # Verify outer Z=0 is 1 single planar face
    z0_faces = [f for f in new_front_root.Faces if type(f.Surface).__name__ == "Plane" and f.BoundBox.ZLength < 1e-3 and abs(f.BoundBox.ZMin) < 1e-4]
    if len(z0_faces) != 1:
        raise RuntimeError(f"Outer face split into {len(z0_faces)} faces")

    # Check bevel side faces (touching outer Z=0 wire) are all analytic & clean (no long diagonal ruled triangles)
    ow = z0_faces[0].OuterWire
    ohash = {e.hashCode() for e in ow.Edges}
    bevel_faces = [f for f in new_front_root.Faces if any(e.hashCode() in ohash for e in f.Edges) and not (f.BoundBox.ZLength < 1e-3 and abs(f.BoundBox.ZMin) < 1e-4)]
    btypes = {type(f.Surface).__name__ for f in bevel_faces}
    if not btypes.issubset({"Plane", "Cylinder"}):
        raise RuntimeError(f"Unexpected bevel surface types: {btypes}")

    new_world = new_front_root.copy()
    new_world.transformShape(pl_f.toMatrix(), True)

    # Cross-link overlap check vs all other links (fast per-solid bbox prefilter)
    other_pool = []
    for o in master.Objects:
        if o.TypeId != "App::Link" or o.Name == lk_f.Name or not hasattr(o, "Shape") or o.Shape.isNull():
            continue
        for os in o.Shape.Solids:
            other_pool.append((o.ComponentKey if "ComponentKey" in o.PropertiesList else o.Name, os.BoundBox, os))
    overlaps = []
    for s in new_world.Solids:
        sb = s.BoundBox
        for ok, ob, os in other_pool:
            if sb.XMax <= ob.XMin + 1e-5 or ob.XMax <= sb.XMin + 1e-5 or sb.YMax <= ob.YMin + 1e-5 or ob.YMax <= sb.YMin + 1e-5 or sb.ZMax <= ob.ZMin + 1e-5 or ob.ZMax <= sb.ZMin + 1e-5:
                continue
            v = s.common(os).Volume
            if v > 1e-4:
                overlaps.append((ok, round(v, 5)))
    if overlaps:
        raise RuntimeError(f"Cross-link overlaps (nothing saved): {overlaps[:10]}")

    f_doc = lk_f.LinkedObject.Document
    f_body = [o for o in f_doc.getObject("ComponentRoot").Group if o.TypeId == "Part::Feature"][0]
    f_body.Shape = new_front_root
    # Keep body Placement unchanged
    f_doc.getObject("ComponentRoot").Label = LABEL_ROOT
    lk_f.Label = LABEL_ROOT
    f_doc.recompute()
    if abs(lk_f.Shape.Volume - new_front_root.Volume) > 0.5:
        raise RuntimeError("Link volume mismatch before save")
    master.recompute()
    f_doc.save()
    master.save()

    rep = {
        "passed": True,
        "outer_planar_face_count": len(z0_faces),
        "bevel_face_types": sorted(btypes),
        "bevel_face_count": len(bevel_faces),
        "hex_piece_count": n_hex,
        "min_window_to_boss_mm": round(min_wb, 3),
        "vol_new_mm3": round(new_front_root.Volume, 2),
        "cross_link_overlaps_gt_1e-4_mm3": overlaps,
    }
    REPORT_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FIX_FRONT_BEVEL_REPORT " + json.dumps(rep, ensure_ascii=False))

try:
    main()
except Exception:
    ERR_PATH.write_text(traceback.format_exc(), encoding="utf-8")
    raise
