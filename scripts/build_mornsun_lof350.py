"""Build MORNSUN LOF350-20Bxx native FreeCAD component from official STEP with photo-matched materials.

Geometry source: references/lof350/official/LOF350-20Bxx.stp (official MORNSUN download).
Official STEP coordinates and relative placements are preserved exactly:
  PCB X 0..127.00 mm, Y 0..76.20 mm, PCB top Z=0, PCB bottom Z=-1.60 mm.

Usage in FreeCAD GUI Python console:
  p = r"<repo>/scripts/build_mornsun_lof350.py"
  exec(compile(open(p, "rb").read(), p, "exec"), {"__file__": p})

Optional globals before exec for staged runs:
  LOF350_MODE = "all" (default) | "build" | "render" | "finalize"
  LOF350_BATCH = "all" (default) | 1 | 2
"""

import json
import math
import os
from collections import deque
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
STP_PATH = ROOT / "references" / "lof350" / "official" / "LOF350-20Bxx.stp"
COLOR_TABLE_PATH = ROOT / "references" / "lof350" / "official" / "step_source_face_colors.json"
OUT_FCSTD = ROOT / "cad" / "components" / "MORNSUN_LOF350_20Bxx.FCStd"
VALIDATION_JSON = ROOT / "references" / "lof350" / "validation.json"
MANIFEST_JSON = ROOT / "references" / "lof350" / "component_manifest.json"
PREVIEW_DIR = ROOT / "previews" / "lof350"

DOC_NAME = "MORNSUN_LOF350_20Bxx"
SRC_DOC_NAME = "TMP_LOF350_STEP_Source"

OPTIONS = {
    "add_nameplate": True,
    "add_transformer_copper_bars": True,
    "add_mounting_silk_rings": True,
    "display_mode": "Shaded",
    "deviation": 0.06,
    "angular_deflection": 10.0,
}

PALETTE = {
    "PCB_GREEN": (0.04, 0.50, 0.25),
    "PCB_HOLE_GREEN": (0.03, 0.34, 0.17),
    "SILK_WHITE": (0.94, 0.95, 0.94),
    "BLACK_PLASTIC": (0.10, 0.105, 0.12),
    "SLEEVE_BLACK": (0.105, 0.11, 0.125),
    "DARK_GROOVE": (0.36, 0.36, 0.38),
    "FERRITE_DARK": (0.20, 0.20, 0.22),
    "PFC_CORE_GREY": (0.38, 0.38, 0.41),
    "BLACK_ANODIZED": (0.16, 0.16, 0.168),
    "DARK_HOUSING": (0.22, 0.23, 0.25),
    "SILVER_ALU": (0.97, 0.98, 0.99),
    "NICKEL_SILVER": (0.80, 0.82, 0.85),
    "TIN_METAL": (0.88, 0.89, 0.91),
    "ALU_METAL": (0.88, 0.90, 0.92),
    "STEEL_SCREW": (0.95, 0.96, 0.98),
    "BRASS_GOLD": (0.88, 0.68, 0.26),
    "COPPER": (0.86, 0.46, 0.20),
    "COPPER_DARK": (0.62, 0.30, 0.12),
    "COPPER_BRIGHT": (0.92, 0.53, 0.25),
    "CREAM_TAPE": (0.99, 0.96, 0.85),
    "CREAM_BOBBIN": (0.95, 0.92, 0.78),
    "YELLOW_TAPE": (0.95, 0.80, 0.24),
    "YELLOW_CAP": (0.97, 0.80, 0.20),
    "BROWN_FUSE": (0.34, 0.17, 0.11),
    "BROWN_BOX": (0.36, 0.18, 0.11),
    "WHITE_NYLON": (0.96, 0.95, 0.90),
    "WHITE_HOUSING": (0.94, 0.95, 0.93),
    "WHITE_STICKER": (0.99, 0.99, 0.99),
    "BLUE_YCAP": (0.015, 0.32, 0.78),
    "BLUE_BAND": (0.05, 0.56, 0.90),
    "LED_GREEN": (0.12, 0.88, 0.22),
    "LED_FLANGE": (0.80, 0.94, 0.80),
    "RED_BAND": (0.62, 0.24, 0.20),
    "CERAMIC_TAN": (0.80, 0.72, 0.56),
    "RESISTOR_DARK": (0.15, 0.15, 0.17),
    "ORANGE_RING": (0.90, 0.52, 0.14),
    "TEXT_BLACK": (0.08, 0.08, 0.10),
}

FONT_BOLD = r"C:/Windows/Fonts/arialbd.ttf"
FONT_REG = r"C:/Windows/Fonts/arial.ttf"
if not Path(FONT_BOLD).exists():
    FONT_BOLD = FONT_REG

GROUP_DEFS = {
    "PCB": ("Grp_PCB_Board", "电路板 PCB（含安装孔与丝印）"),
    "Heatsink": ("Grp_Heatsink_Anodized", "黑色散热罩与黑色阳极散热件"),
    "Transformer": ("Grp_Transformer_Main", "主变压器（黄胶带与铜窗口）"),
    "Magnetics": ("Grp_Magnetics_Windings", "电感、磁环与绕组铜件"),
    "Caps": ("Grp_Electrolytic_Capacitors", "铝电解与聚合物电容"),
    "YCaps": ("Grp_Blue_Y_Capacitors", "蓝色安规电容与压敏件"),
    "Input": ("Grp_Input_Filter_Fuse", "输入滤波、继电器与保险丝"),
    "Power": ("Grp_Power_Semiconductors", "功率管、TO-220/DPAK 与金属支架"),
    "IO": ("Grp_Connectors_Terminals", "输出接线柱与接插件针座"),
    "Controls": ("Grp_Controls_LED", "ADJ 电位器、LED 与小控制件"),
    "SMD": ("Grp_SMD_Components", "贴片 IC、二极管、电阻电容"),
    "Hardware": ("Grp_Hardware_Fasteners", "螺母、螺丝、插针与弯脚"),
    "Cosmetic": ("Grp_Labels_Silkscreen", "铭牌贴纸与外观丝印细节"),
    "Micro": ("Grp_STEP_Micro_Faces_Hidden", "STEP 微小保留面片（默认隐藏）"),
}

MICRO_SHELL_INDICES = {40, 41, 42, 43, 44, 45, 46, 47, 50, 51, 52, 54, 64, 65, 66, 67}
HEALED_SHELL_INDICES = {37, 38, 39, 53, 55, 59, 60, 62, 68, 69, 71}


def V(x, y, z):
    return App.Vector(x, y, z)


def opt_bb(shape):
    try:
        return shape.optimalBoundingBox()
    except Exception:
        return shape.BoundBox


def safe_normal(face):
    try:
        u0, u1, v0, v1 = face.ParameterRange
        n = face.normalAt(0.5 * (u0 + u1), 0.5 * (v0 + v1))
        if n.Length > 1e-6:
            return n
    except Exception:
        pass
    return V(0, 0, 1)


def key_of_rgb(rgb):
    return tuple(round(float(x), 2) for x in rgb[:3])


def deep_copy_faces(faces):
    return [f.copy() for f in faces]


def heal_shell_to_solids(faces_list):
    faces0 = deep_copy_faces(faces_list)
    comp0 = Part.makeCompound(faces0)
    w = comp0.copy()
    try:
        w.fix(0.005, 1e-5, 0.05)
    except Exception:
        pass
    faces = list(w.Faces)
    shell = Part.makeShell(faces)
    try:
        shell.sewShape()
    except Exception:
        pass
    all_faces = list(shell.Faces) if shell.Faces else faces

    edge_map = {}
    for f in all_faces:
        seen = set()
        for e in f.Edges:
            h = e.hashCode(100000000)
            if h not in seen:
                edge_map.setdefault(h, []).append(e)
                seen.add(h)
    free_edges = [v[0] for v in edge_map.values() if len(v) == 1]

    cap_faces = []
    if free_edges:
        try:
            groups = Part.sortEdges(free_edges)
        except Exception:
            groups = []
        wires = []
        for g in groups:
            try:
                wires.append(Part.Wire(g))
            except Exception:
                pass
        info = []
        for wi in wires:
            pts = [v.Point for v in wi.Vertexes]
            if len(pts) < 3:
                info.append((wi, None, None))
                continue
            nx = ny = nz = 0.0
            for k in range(len(pts)):
                a = pts[k]
                b = pts[(k + 1) % len(pts)]
                nx += (a.y - b.y) * (a.z + b.z)
                ny += (a.z - b.z) * (a.x + b.x)
                nz += (a.x - b.x) * (a.y + b.y)
            nv = V(nx, ny, nz)
            if nv.Length < 1e-8:
                info.append((wi, None, None))
            else:
                nv.normalize()
                info.append((wi, nv, pts[0]))
        used = set()
        for i, (wi, n, p) in enumerate(info):
            if i in used or n is None:
                continue
            grp = [wi]
            used.add(i)
            for j in range(i + 1, len(info)):
                if j in used:
                    continue
                w2, n2, p2 = info[j]
                if n2 is None:
                    continue
                if abs(abs(n.dot(n2)) - 1.0) < 1e-3 and abs((p2 - p).dot(n)) < 0.01:
                    grp.append(w2)
                    used.add(j)
            try:
                mf = Part.makeFace(grp, "Part::FaceMakerBullseye")
                if mf.isValid():
                    cap_faces.extend(deep_copy_faces(mf.Faces))
            except Exception:
                pass

    final_faces = all_faces + cap_faces
    if not final_faces:
        return None
    s2 = Part.makeShell(final_faces)
    try:
        s2.sewShape()
    except Exception:
        pass
    shells_to_try = list(s2.Shells) if s2.Shells else ([s2] if s2.ShapeType == "Shell" else [])
    solids = []
    for cs in shells_to_try:
        if cs.isClosed():
            so = Part.makeSolid(cs)
            if so.Volume < 0:
                so.reverse()
            if so.isValid() and so.Volume > 1e-3:
                solids.append(so)
    if solids and s2.isValid():
        comp = Part.makeCompound(solids)
        if comp.isValid():
            return comp
    return None


def color_cap_faces(shape, faces, top_color=None, sleeve_color=None):
    bb = opt_bb(shape)
    zmax = bb.ZMax
    top_c = top_color or PALETTE["SILVER_ALU"]
    sleeve_c = sleeve_color or PALETTE["SLEEVE_BLACK"]
    cap_r = max(1.0, min(bb.XLength, bb.YLength) * 0.5)
    area_main = 0.08 * math.pi * cap_r * cap_r
    out = []
    for f in faces:
        fb = opt_bb(f)
        cm = f.CenterOfMass
        n = safe_normal(f)
        horiz = max(fb.XLength, fb.YLength)
        if fb.ZMax < 0.05 and horiz < max(3.5, cap_r * 0.7):
            out.append(PALETTE["TIN_METAL"])
        elif abs(n.z) > 0.98 and fb.ZLength < 0.05 and abs(fb.ZMax - zmax) < 0.06 and f.Area > area_main:
            out.append(top_c)
        elif abs(n.z) > 0.98 and fb.ZLength < 0.05 and (zmax - 0.45) < fb.ZMax < (zmax - 0.1) and f.Area > area_main:
            out.append(top_c)
        elif cm.z > zmax - 0.65:
            out.append(top_c if (abs(n.z) > 0.98 and f.Area > area_main) else PALETTE["DARK_GROOVE"])
        elif cm.z > zmax - 0.8 and fb.ZLength > 0.15:
            out.append((0.80, 0.81, 0.83))
        elif cm.z > zmax - 2.8 and fb.XLength > 6.0 and fb.YLength > 6.0:
            out.append(sleeve_c)
        elif cm.z < 0.0 and horiz > 2.5:
            out.append(sleeve_c)
        else:
            out.append(sleeve_c)
    return out


def color_terminal_faces(shape, faces):
    out = []
    for f in faces:
        cm = f.CenterOfMass
        surf = f.Surface
        tname = type(surf).__name__
        if cm.z < -1.7:
            out.append(PALETTE["TIN_METAL"])
        elif cm.x > 129.2:
            out.append(PALETTE["STEEL_SCREW"])
        elif tname in ("Cylinder", "SurfaceOfRevolution") and cm.x > 125.5:
            try:
                ax = surf.Axis
                if abs(ax.x) > 0.85:
                    out.append(PALETTE["BRASS_GOLD"])
                    continue
            except Exception:
                pass
            out.append(PALETTE["BRASS_GOLD"])
        else:
            out.append(PALETTE["NICKEL_SILVER"])
    return out


def color_to220_faces(shape, faces, src_cols):
    out = []
    for f, c in zip(faces, src_cols):
        fb = opt_bb(f)
        if key_of_rgb(c) == (1.0, 1.0, 1.0) or (fb.XMin >= 50.7 and fb.ZMax <= 6.1):
            out.append(PALETTE["TIN_METAL"])
        elif fb.XMax <= 49.3:
            out.append(PALETTE["ALU_METAL"])
        else:
            out.append(PALETTE["BLACK_PLASTIC"])
    return out


def color_chip_faces(shape, faces, body_rgb):
    bb = opt_bb(shape)
    use_x = bb.XLength >= bb.YLength
    lo = bb.XMin if use_x else bb.YMin
    span = (bb.XLength if use_x else bb.YLength) or 1.0
    out = []
    for f in faces:
        cm = f.CenterOfMass
        t = ((cm.x if use_x else cm.y) - lo) / span
        out.append(PALETTE["TIN_METAL"] if (t < 0.23 or t > 0.77) else body_rgb)
    return out


def color_diode_shell(shape, faces):
    bb = opt_bb(shape)
    use_x = bb.XLength >= bb.YLength
    lo = bb.XMin if use_x else bb.YMin
    span = (bb.XLength if use_x else bb.YLength) or 1.0
    out = []
    for f in faces:
        cm = f.CenterOfMass
        t = ((cm.x if use_x else cm.y) - lo) / span
        out.append(PALETTE["TIN_METAL"] if (t < 0.18 or t > 0.82) else PALETTE["BLACK_PLASTIC"])
    return out


def color_by_source(faces_colors, mapping, default_rgb):
    return [mapping.get(key_of_rgb(c), default_rgb) for c in faces_colors]


def make_text_solid(text, size, thickness, center_xyz, ux, uy, font=FONT_REG):
    outlines = Part.makeWireString(text, font, size, 0)
    solids = []
    for loops in outlines:
        if not loops:
            continue
        try:
            f = Part.makeFace(loops, "Part::FaceMakerBullseye")
            ex = f.extrude(V(0, 0, thickness))
            if ex.isValid() and ex.Volume > 1e-7:
                solids.append(ex)
        except Exception:
            continue
    if not solids:
        return None
    solid = Part.makeCompound(solids)
    bb = solid.BoundBox
    solid.translate(V(-bb.Center.x, -bb.Center.y, -bb.ZMin))
    uz = ux.cross(uy)
    rot = App.Rotation(ux, uy, uz, "ZXY")
    solid.Placement = App.Placement(V(center_xyz[0], center_xyz[1], center_xyz[2]), rot).multiply(solid.Placement)
    return solid


class ComponentBuilder:
    def __init__(self, doc):
        self.doc = doc
        self.groups = {}
        self.leaves = []
        self.manifest_items = []
        root = doc.addObject("App::Part", "ComponentRoot")
        root.Label = "金升阳 MORNSUN LOF350-20Bxx AC/DC 350W 开板电源（官方 STEP）"
        self.root = root
        for key, value in {
            "ComponentKey": "MORNSUN_LOF350_20Bxx",
            "Manufacturer": "MORNSUN (广州金升阳)",
            "ModelSeries": "LOF350-20Bxx",
            "SourceGeometry": "Official MORNSUN 3D model LOF350-20Bxx.stp (2020-12-23 model header)",
            "SourceURL": "https://www.mornsun.cn/index/goods_category/downloadfile/filename/LOF350-20Bxx.stp.html",
            "OfficialProductPage": "https://www.mornsun.cn/html/products-detail/LOF350-20Bxx.html",
            "CoordinateConvention": "Official STEP coordinates preserved: X AC->DC (0..127mm), Y across board (0..76.2mm), PCB top Z=0, PCB bottom Z=-1.6mm.",
            "AppearanceBasis": "Colors adjusted to match real LOF350-20B12 product photos; geometry positions unchanged from official STEP.",
        }.items():
            root.addProperty("App::PropertyString", key, "Metadata")
            setattr(root, key, value)

        for gkey, (iname, ilabel) in GROUP_DEFS.items():
            gp = doc.addObject("App::Part", iname)
            gp.Label = ilabel
            root.addObject(gp)
            gp.ViewObject.Visibility = (gkey != "Micro")
            gp.Visibility = (gkey != "Micro")
            self.groups[gkey] = gp

    def add_feature(self, obj_name, label, shape, group_key, colors=None, uniform_color=None, visible=True, source_indices=None, notes=""):
        if shape is None or shape.isNull():
            raise ValueError(f"Null shape for {obj_name}")
        nfaces = len(shape.Faces)
        if nfaces == 0:
            raise ValueError(f"No faces in {obj_name}")
        obj = self.doc.addObject("Part::Feature", obj_name)
        obj.Label = label
        obj.Shape = shape
        gp = self.groups[group_key]
        gp.addObject(obj)
        obj.ViewObject.DisplayMode = OPTIONS["display_mode"]
        try:
            obj.ViewObject.Deviation = OPTIONS["deviation"]
            obj.ViewObject.AngularDeflection = OPTIONS["angular_deflection"]
        except Exception:
            pass
        obj.ViewObject.LineColor = (0.12, 0.12, 0.12)
        obj.ViewObject.LineWidth = 1.0

        if uniform_color is not None:
            cols = [tuple(uniform_color)] * nfaces
        elif colors is not None and len(colors) == nfaces:
            cols = [tuple(c[:3]) for c in colors]
        else:
            cols = [PALETTE["NICKEL_SILVER"]] * nfaces
        obj.ViewObject.ShapeColor = tuple(cols[0])
        try:
            obj.ViewObject.DiffuseColor = cols
        except Exception:
            pass
        obj.ViewObject.Visibility = bool(visible and group_key != "Micro")
        obj.Visibility = bool(visible and group_key != "Micro")
        if group_key == "Micro":
            obj.ViewObject.Visibility = False
            obj.Visibility = False

        self.leaves.append(obj)
        bb = opt_bb(shape)
        uniq_cols = []
        for c in cols:
            rc = tuple(round(x, 3) for x in c)
            if rc not in uniq_cols:
                uniq_cols.append(rc)
        self.manifest_items.append({
            "name": obj.Name,
            "label": obj.Label,
            "group": gp.Name,
            "shape_type": shape.ShapeType,
            "solids": len(shape.Solids),
            "faces": nfaces,
            "is_valid": bool(shape.isValid()),
            "volume_mm3": round(shape.Volume, 3) if shape.Solids else 0.0,
            "bbox_optimal_mm": [round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)],
            "visible": bool(obj.ViewObject.Visibility),
            "source_step_indices": source_indices or [],
            "colors_rgb": uniq_cols[:8],
            "notes": notes,
        })
        return obj


def map_simple_source(colors, rules, default):
    out = []
    for c in colors:
        k = key_of_rgb(c)
        matched = None
        for rk, target in rules:
            if all(abs(a - b) < 0.02 for a, b in zip(k, rk)):
                matched = target
                break
        out.append(matched if matched is not None else default)
    return out


def rebuild_chip_box(cx, cy, zmin, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(cx - dx / 2, cy - dy / 2, zmin))


def rebuild_special_cap_f58(faces_list):
    shapes = []
    cx, cy = 111.60, 55.81
    r_core, r_coil, r_sleeve_in, r_sleeve_out = 2.75, 3.62, 3.62, 3.75
    z0, z1 = 1.0, 17.5

    core = Part.makeCylinder(r_core, z1 - z0, V(cx, cy, z0), V(0, 0, 1))
    shapes.append(("Choke_F58_Core", "立式电感磁芯（等价实体重建）", core, (0.22, 0.22, 0.24), "Magnetics"))

    winding = Part.makeCylinder(r_coil, (z1 - 0.06) - (z0 + 0.06), V(cx, cy, z0 + 0.06), V(0, 0, 1)).cut(
        Part.makeCylinder(r_core, (z1 - z0) + 1.0, V(cx, cy, z0 - 0.5), V(0, 0, 1))
    )
    shapes.append(("Choke_F58_CopperWinding", "立式电感橙铜绕组环（等价实体重建）", winding, (0.88, 0.50, 0.14), "Magnetics"))

    sleeve = Part.makeCylinder(r_sleeve_out, 16.52 - 1.48, V(cx, cy, 1.48), V(0, 0, 1)).cut(
        Part.makeCylinder(r_sleeve_in, 16.52 - 1.48 + 1.0, V(cx, cy, 1.48 - 0.5), V(0, 0, 1))
    )
    for deg in (-39.0, 4.0, 44.0):
        cut_box = Part.makeBox(1.2, 1.45, 1.85, V(3.5, -0.725, 2.0))
        cut_box.rotate(V(0, 0, 0), V(0, 0, 1), deg)
        cut_box.translate(V(cx, cy, 0))
        sleeve = sleeve.cut(cut_box)
    shapes.append(("Choke_F58_BlackTapeSleeve", "立式电感黑色外缠绝缘带（含原侧窗）", sleeve, (0.10, 0.10, 0.12), "Magnetics"))

    for i, py in enumerate((58.82, 52.82), start=1):
        pin = Part.makeBox(1.04, 0.55, z0 - (-3.02), V(cx - 0.52, py - 0.275, -3.02))
        shapes.append((f"Choke_F58_Pin{i}", f"立式电感扁平引脚 {i}（等价实体）", pin, PALETTE["TIN_METAL"], "Magnetics"))
    return shapes


def find_heatsink_top_face(faces36, colors36):
    best = None
    for f, c in zip(faces36, colors36):
        if c[0] > 0.42 or c[1] > 0.42 or c[2] > 0.42:
            continue
        b = f.BoundBox
        if b.ZLength < 1e-3 and f.Area > 1500 and abs(b.ZMin - 20.8) < 0.2:
            if best is None or f.Area > best.Area:
                best = f
    return best


def place_nameplate(builder, hs_top_face):
    z_top = opt_bb(hs_top_face).ZMax
    ob = opt_bb(hs_top_face)
    hole_boxes = []
    wires = hs_top_face.Wires
    if len(wires) > 1:
        # Outer wire is the one with largest bbox diagonal area
        wire_infos = []
        for w in wires:
            wb = opt_bb(w)
            wire_infos.append((wb.XLength * wb.YLength, wb))
        wire_infos.sort(key=lambda x: -x[0])
        inner_wbs = [wb for _, wb in wire_infos[1:]]
    else:
        inner_wbs = []

    margin = 0.9
    outer_x0 = ob.XMin + 1.6
    outer_x1 = ob.XMax - 1.6
    outer_y0 = ob.YMin + 1.6
    outer_y1 = ob.YMax - 1.6

    candidates = []
    for (lx, ly) in [(16.5, 36.0), (15.5, 34.0), (17.0, 38.0), (36.0, 16.5), (34.0, 15.5)]:
        nx_steps = max(1, int((outer_x1 - outer_x0 - lx) / 1.0) + 1)
        ny_steps = max(1, int((outer_y1 - outer_y0 - ly) / 1.0) + 1)
        for ix in range(nx_steps + 1):
            x0 = outer_x0 + ix * 1.0
            x1 = x0 + lx
            if x1 > outer_x1 + 0.01:
                continue
            for iy in range(ny_steps + 1):
                y0 = outer_y0 + iy * 1.0
                y1 = y0 + ly
                if y1 > outer_y1 + 0.01:
                    continue
                ok = True
                min_gap = 1e9
                for wb in inner_wbs:
                    # Axis-aligned rectangle clearance to hole bbox
                    gx = max(wb.XMin - x1, x0 - wb.XMax, 0.0)
                    gy = max(wb.YMin - y1, y0 - wb.YMax, 0.0)
                    if gx < margin and gy < margin and (gx == 0 or gy == 0):
                        if (x1 > wb.XMin - margin and x0 < wb.XMax + margin) and (y1 > wb.YMin - margin and y0 < wb.YMax + margin):
                            ok = False
                            break
                    gap = math.hypot(gx, gy)
                    min_gap = min(min_gap, gap)
                if not ok:
                    continue
                # Spot check points on face to confirm solid plate
                good = True
                for fx in (0.1, 0.3, 0.5, 0.7, 0.9):
                    for fy in (0.1, 0.3, 0.5, 0.7, 0.9):
                        pt = V(x0 + fx * (x1 - x0), y0 + fy * (y1 - y0), z_top)
                        try:
                            if not hs_top_face.isInside(pt, 1e-4, True):
                                good = False
                                break
                        except Exception:
                            good = False
                            break
                    if not good:
                        break
                if good:
                    cxm = 0.5 * (x0 + x1)
                    cym = 0.5 * (y0 + y1)
                    # Prefer location away from slots, reasonably central along cover X range
                    score = min_gap * 5.0 - abs(cxm - (outer_x0 + outer_x1) * 0.5) * 0.4
                    candidates.append((score, x0, x1, y0, y1, min_gap))

    if not candidates:
        x0, x1, y0, y1 = 18.0, 34.0, 12.0, 48.0
        min_gap = 0.0
    else:
        candidates.sort(key=lambda t: -t[0])
        _, x0, x1, y0, y1, min_gap = candidates[0]

    dx = x1 - x0
    dy = y1 - y0
    z_plate = z_top + 0.01
    plate_h = 0.14
    plate = Part.makeBox(dx, dy, plate_h, V(x0, y0, z_plate))
    builder.add_feature("Nameplate_WhiteSticker", "散热罩白色铭牌贴纸（贴合顶板）", plate, "Cosmetic",
                        uniform_color=PALETTE["WHITE_STICKER"], notes="放置于散热顶板无开孔空白区，附 MORNSUN 蓝条与型号文字")

    z_top_plate = z_plate + plate_h + 0.01
    cx_l = 0.5 * (x0 + x1)
    cy_l = 0.5 * (y0 + y1)
    band_w = max(2.6, min(dx, dy) * 0.23)
    if dy >= dx:
        text_ux = V(0, 1, 0)
        text_uy = V(-1, 0, 0)
        L_long = dy
        band_dx, band_dy = band_w, dy - 0.5
        band_cx = x0 + 0.25 + band_w / 2.0
        band_cy = cy_l
    else:
        text_ux = V(1, 0, 0)
        text_uy = V(0, 1, 0)
        L_long = dx
        band_dx, band_dy = dx - 0.5, band_w
        band_cx = cx_l
        band_cy = y1 - 0.25 - band_w / 2.0

    band = Part.makeBox(band_dx, band_dy, 0.06, V(band_cx - band_dx / 2, band_cy - band_dy / 2, z_top_plate))
    builder.add_feature("Nameplate_BlueBand", "铭牌 MORNSUN 蓝色厂牌条", band, "Cosmetic", uniform_color=PALETTE["BLUE_BAND"])

    z_band_top = z_top_plate + 0.06 + 0.01

    def local_to_world(u_off, v_off):
        p = V(cx_l, cy_l, 0) + text_ux * u_off + text_uy * v_off
        return (p.x, p.y)

    band_v_off = ((band_cx - cx_l) * text_uy.x + (band_cy - cy_l) * text_uy.y)
    bx, by = local_to_world(0.0, band_v_off)
    t1 = make_text_solid("MORNSUN", min(2.5, band_w * 0.60), 0.03, (bx, by, z_band_top), text_ux, text_uy, FONT_BOLD)
    if t1 is not None:
        builder.add_feature("Nameplate_Text_MORNSUN", "铭牌厂牌字 MORNSUN", t1, "Cosmetic", uniform_color=PALETTE["WHITE_STICKER"])

    lines = [
        ("LOF350-20B12", 1.95, FONT_BOLD),
        ("INPUT: 100-240V~ 50/60Hz", 1.18, FONT_REG),
        ("OUTPUT: 12V 25A(20.5CFM)", 1.15, FONT_REG),
        ("12V 15A(Air cooling)", 1.12, FONT_REG),
        ("RoHS  CE  MADE IN CHINA", 1.12, FONT_REG),
    ]
    away = 1.0 if band_v_off < 0 else -1.0
    inner_edge_v = band_v_off + away * band_w * 0.5
    far_edge_v = away * (min(dx, dy) * 0.5 - 0.35)
    avail_short = max(4.0, (far_edge_v - inner_edge_v) * away)
    slot_h = avail_short / len(lines)
    max_line_w = L_long - 1.8
    for i, (txt, sz, fnt) in enumerate(lines):
        sz_eff = min(sz, slot_h * 0.86)
        v_off = inner_edge_v + away * (avail_short * (i + 0.5) / len(lines))
        px, py = local_to_world(0.0, v_off)
        ts = make_text_solid(txt, sz_eff, 0.03, (px, py, z_top_plate), text_ux, text_uy, fnt)
        if ts is not None and max_line_w > 5.0:
            tb = ts.BoundBox
            tw = abs(text_ux.x) * tb.XLength + abs(text_ux.y) * tb.YLength
            if tw > max_line_w:
                ts = make_text_solid(txt, sz_eff * (max_line_w / tw), 0.03, (px, py, z_top_plate), text_ux, text_uy, fnt)
        if ts is not None:
            builder.add_feature(f"Nameplate_Text_Line{i+1}", f"铭牌参数文字行{i+1}（{txt[:18]}）", ts, "Cosmetic", uniform_color=PALETTE["TEXT_BLACK"])


def add_transformer_copper_bars(builder, faces3, colors3):
    z_top = 20.8
    cands = []
    for f in faces3:
        b = opt_bb(f)
        if b.ZLength < 0.05 and abs(b.ZMax - z_top) < 0.1 and 600 < f.Area < 900 and len(f.Wires) == 1:
            cands.append((f.Area, b))
    if not cands:
        return
    cands.sort(key=lambda t: -t[0])
    b = cands[0][1]
    inset_x, inset_y = 1.8, 1.8
    ix0, ix1 = b.XMin + inset_x, b.XMax - inset_x
    iy0, iy1 = b.YMin + inset_y, b.YMax - inset_y
    split_x = ix0 + (ix1 - ix0) * 0.78

    bed = Part.makeBox(split_x - ix0 - 0.3, iy1 - iy0, 0.04, V(ix0, iy0, z_top))
    builder.add_feature("Transformer_WindowDarkBed", "主变压器窗口铁芯暗隙衬底", bed, "Transformer",
                        uniform_color=(0.16, 0.12, 0.09),
                        notes="衬于铜绕组下方 0.04 mm 的深棕灰暗隙层，衬托铜 Litz 线束立体感")

    z_bed_top = z_top + 0.04
    span_y = iy1 - iy0
    n_strands = max(10, int(round(span_y / 1.12)))
    pitch = span_y / n_strands
    r = pitch * 0.495
    for i in range(n_strands):
        yc = iy0 + (i + 0.5) * pitch
        cyl = Part.makeCylinder(r, split_x - ix0 - 0.3, V(ix0, yc, z_bed_top + r), V(1, 0, 0))
        builder.add_feature(f"Transformer_LitzStrand_{i+1:02d}", f"主变压器窗口铜 Litz 绕组圆线 {i+1}", cyl, "Transformer",
                            uniform_color=PALETTE["COPPER_BRIGHT"],
                            notes="位于 STEP 主变压器顶面内矩形区（Z=20.8）暗隙衬底上的铜绕组外观表现层")

    fx0 = split_x + 0.4
    if ix1 - fx0 > 1.8:
        bed2 = Part.makeBox(ix1 - fx0, iy1 - iy0, 0.04, V(fx0, iy0, z_top))
        builder.add_feature("Transformer_FoilWindowDarkBed", "主变压器小窗铁芯暗隙衬底", bed2, "Transformer",
                            uniform_color=(0.16, 0.12, 0.09))
        n_f = 4
        fp = (ix1 - fx0) / n_f
        for k in range(n_f):
            fx = fx0 + (k + 0.5) * fp
            bar = Part.makeBox(fp * 0.80, (iy1 - iy0) * 0.62, 0.30, V(fx - fp * 0.40, iy0 + (iy1 - iy0) * 0.19, z_bed_top))
            builder.add_feature(f"Transformer_CopperFoilTab_{k+1}", f"主变压器小窗铜箔扁带 {k+1}", bar, "Transformer",
                                uniform_color=PALETTE["COPPER_BRIGHT"],
                                notes="对应实物变压器小窗口内的扁平铜箔外观细节")


def add_mounting_silk_rings(builder, pcb_top_face):
    inner_wires = []
    wires = list(pcb_top_face.Wires)
    if len(wires) <= 1:
        return
    infos = []
    for w in wires:
        wb = opt_bb(w)
        infos.append((wb.XLength * wb.YLength, w, wb))
    infos.sort(key=lambda t: -t[0])
    for _, w, wb in infos[1:5]:
        cx = 0.5 * (wb.XMin + wb.XMax)
        cy = 0.5 * (wb.YMin + wb.YMax)
        radii = []
        for e in w.Edges:
            try:
                if type(e.Curve).__name__ == "Circle":
                    radii.append(e.Curve.Radius)
            except Exception:
                pass
        r_hole = sum(radii) / len(radii) if radii else 2.03
        r_out = r_hole + 3.1
        r_in = r_hole + 1.9
        z0 = opt_bb(pcb_top_face).ZMax + 0.01
        ring = Part.makeCylinder(r_out, 0.025, V(cx, cy, z0), V(0, 0, 1)).cut(
            Part.makeCylinder(r_in, 0.05, V(cx, cy, z0 - 0.01), V(0, 0, 1))
        )
        builder.add_feature(f"PCB_SilkRing_{int(round(cx))}_{int(round(cy))}", f"安装孔丝印白圈 ({cx:.1f},{cy:.1f})", ring, "PCB",
                            uniform_color=PALETTE["SILK_WHITE"],
                            notes=f"对应 STEP 安装孔中心 ({cx:.2f},{cy:.2f})，孔半径约 {r_hole:.2f} mm")


def extract_source_faces_and_colors():
    if not STP_PATH.exists():
        raise FileNotFoundError(str(STP_PATH))
    import Import
    if SRC_DOC_NAME in App.listDocuments():
        App.closeDocument(SRC_DOC_NAME)
    sdoc = App.newDocument(SRC_DOC_NAME)
    Import.insert(str(STP_PATH), sdoc.Name)
    sdoc.recompute()

    src_objs = {}
    for o in sdoc.Objects:
        if o.TypeId == "Part::Feature" and o.Name.startswith("Part__Feature"):
            idx = int(o.Name.replace("Part__Feature", "") or 0)
            src_objs[idx] = o
    missing = [i for i in range(74) if i not in src_objs]
    if missing:
        App.closeDocument(sdoc.Name)
        raise RuntimeError(f"Expected 74 STEP leaf objects, missing indices {missing}")

    faces_map = {}
    shapes_info = {}
    shape_map = {}
    for i in range(74):
        o = src_objs[i]
        sh = o.Shape
        shape_map[i] = sh.copy()
        faces_map[i] = deep_copy_faces(sh.Faces)
        shapes_info[i] = {
            "shape_type": sh.ShapeType,
            "solids": len(sh.Solids),
            "faces": len(sh.Faces),
            "is_valid": bool(sh.isValid()),
            "volume": float(sh.Volume),
        }

    colors_map = None
    if COLOR_TABLE_PATH.exists():
        data = json.load(open(str(COLOR_TABLE_PATH), "r", encoding="utf-8"))
        ct = data["colors"]
        candidate = {int(k): v for k, v in ct.items()}
        if all(i in candidate and len(candidate[i]) == shapes_info[i]["faces"] for i in range(74)):
            colors_map = candidate

    App.closeDocument(sdoc.Name)

    if colors_map is None:
        # Fallback: read DiffuseColor from GUI ImportGui if available, else ShapeColor-like grey
        import ImportGui
        if SRC_DOC_NAME in App.listDocuments():
            App.closeDocument(SRC_DOC_NAME)
        gdoc = App.newDocument(SRC_DOC_NAME)
        ImportGui.insert(str(STP_PATH), gdoc.Name)
        gdoc.recompute()
        colors_map = {}
        for o in gdoc.Objects:
            if o.TypeId == "Part::Feature" and o.Name.startswith("Part__Feature"):
                idx = int(o.Name.replace("Part__Feature", "") or 0)
                dc = list(o.ViewObject.DiffuseColor)
                if len(dc) == 1:
                    dc = dc * len(o.Shape.Faces)
                colors_map[idx] = [[float(c[0]), float(c[1]), float(c[2])] for c in dc[:len(o.Shape.Faces)]]
        App.closeDocument(gdoc.Name)

    return faces_map, colors_map, shapes_info, shape_map


def build_model():
    OUT_FCSTD.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for d in OUT_FCSTD.parent.glob(OUT_FCSTD.stem + ".*.FCBak"):
        pass

    if DOC_NAME in App.listDocuments():
        old = App.getDocument(DOC_NAME)
        if (not old.FileName) or Path(old.FileName).resolve() == OUT_FCSTD.resolve():
            App.closeDocument(DOC_NAME)
        else:
            raise RuntimeError(f"Document name {DOC_NAME} already open from another file")

    faces_map, colors_map, src_info, shape_map = extract_source_faces_and_colors()
    doc = App.newDocument(DOC_NAME)
    doc.Label = "MORNSUN LOF350-20Bxx 官方 STEP 配色组件"
    builder = ComponentBuilder(doc)

    pcb_top_face = None

    for idx in range(74):
        faces = deep_copy_faces(faces_map[idx])
        src_cols = colors_map[idx]
        shape_comp = shape_map[idx].copy()

        if idx in MICRO_SHELL_INDICES:
            builder.add_feature(f"StepMicroFace_{idx:03d}", f"STEP 微小表面细节片 #{idx}（默认隐藏）", shape_comp, "Micro",
                                uniform_color=(0.5, 0.5, 0.5), visible=False, source_indices=[idx],
                                notes="原 STEP 中的微小保留面片（面积/厚度极小），完整保留几何但默认隐藏，不删除任何源几何")
            continue

        if idx == 48:
            cands = [f for f in faces if f.BoundBox.ZLength < 1e-3 and abs(f.BoundBox.ZMin) < 1e-3 and f.Area > 5000]
            top_f = max(cands, key=lambda f: f.Area)
            pcb_solid = top_f.extrude(V(0, 0, -1.6))
            if pcb_solid.Volume < 0:
                pcb_solid.reverse()
            if not pcb_solid.isValid():
                raise RuntimeError("Extruded PCB solid invalid")
            pcb_top_face = top_f
            hole_xy = [(5.7, 5.7), (121.3, 5.7), (5.7, 70.5), (121.3, 70.5)]
            cols = []
            for f in pcb_solid.Faces:
                n = safe_normal(f)
                cm = f.CenterOfMass
                near_hole = min(math.hypot(cm.x - hx, cm.y - hy) for hx, hy in hole_xy) < 3.0
                if abs(n.z) < 0.9 and near_hole:
                    cols.append(PALETTE["PCB_HOLE_GREEN"])
                else:
                    cols.append(PALETTE["PCB_GREEN"])
            builder.add_feature("PCB_MainBoard", "绿色 FR-4 PCB 电路板（STEP 原轮廓 4 孔实体）", pcb_solid, "PCB",
                                colors=cols, source_indices=[48],
                                notes="由官方 STEP 板顶面（外轮廓+4个内孔环）向下精确拉伸 1.60 mm 得到的单一有效实体，孔位与轮廓与 STEP 完全一致")
            continue

        if idx in (37, 38):
            healed = heal_shell_to_solids(faces)
            shape = healed if healed is not None else shape_comp
            cols = color_terminal_faces(shape, shape.Faces)
            label = f"M3.5 金属框螺钉接线柱（十字盘头 · 铜螺杆镍框） #{idx}"
            builder.add_feature(f"Terminal_Screw_M35_{idx}", label, shape, "IO",
                                colors=cols, source_indices=[idx],
                                notes="由 STEP 闭合壳面经深拷贝缝合并合为有效实体；铜色螺纹段+银色金属框与盘头配色")
            continue

        if idx in (39, 53, 55, 68):
            healed = heal_shell_to_solids(faces)
            shape = healed if healed is not None else shape_comp
            cols = color_cap_faces(shape, shape.Faces)
            if idx == 39:
                sbb = opt_bb(shape)
                for k, f in enumerate(shape.Faces):
                    fb = opt_bb(f)
                    if fb.YMin < sbb.YMin + 0.2 and abs(safe_normal(f).y) > 0.4 and fb.ZLength > 8.0:
                        cols[k] = (0.78, 0.79, 0.81)
            builder.add_feature(f"Cap_Electrolytic_{idx}", f"铝电解电容（黑套管银顶 Y 防爆纹） #{idx}", shape, "Caps",
                                colors=cols, source_indices=[idx],
                                notes="STEP 电容壳体恢复为正体积实体并重新按实物黑套管/银铝顶分色")
            continue

        if idx == 58:
            sub_shapes = rebuild_special_cap_f58(faces)
            for nm, lbl, sh, col, gk in sub_shapes:
                builder.add_feature(nm, lbl, sh, gk, uniform_color=col, source_indices=[58],
                                    notes="原 STEP 该壳体拓扑损坏 isValid=False 且为开放多曲面子件合并；隔离渲染确认其为立式电感（深灰磁芯 r2.75 Z1..17.5、橙铜绕组 r2.75..3.65、黑外缠带 r3.65..3.75 Z1.48..16.52 带 3 个侧窗、双扁平脚中心 Y=58.82/52.82 至 Z=-3.02），按实测尺寸原位重建为互不重叠的有效实体")
            continue

        if idx in (49, 63):
            bb = opt_bb(shape_comp)
            dx, dy, dz = max(0.6, bb.XLength), max(0.8, bb.YLength), max(0.25, bb.ZLength)
            box = rebuild_chip_box(0.5 * (bb.XMin + bb.XMax), 0.5 * (bb.YMin + bb.YMax), bb.ZMin, dx, dy, dz)
            cols = color_chip_faces(box, box.Faces, PALETTE["RESISTOR_DARK"])
            builder.add_feature(f"SMD_MicroResistor_{idx}", f"微型贴片电阻 #{idx}（等价有效实体）", box, "SMD",
                                colors=cols, source_indices=[idx],
                                notes="原 STEP 微小贴片壳体 isValid=False，按原包围盒中心与尺寸重建为有效贴片电阻实体")
            continue

        if idx == 59 or idx == 60 or idx == 69 or idx == 71:
            healed = heal_shell_to_solids(faces)
            shape = healed if healed is not None else shape_comp
            cols = color_chip_faces(shape, shape.Faces, PALETTE["CERAMIC_TAN"])
            builder.add_feature(f"SMD_ChipPassive_{idx}", f"贴片陶瓷电容/电阻组件 #{idx}", shape, "SMD",
                                colors=cols, source_indices=[idx],
                                notes="恢复为正体积实体并着米黄陶瓷体+两端镀锡端头")
            continue

        if idx == 62:
            healed = heal_shell_to_solids(faces)
            shape = healed if healed is not None else shape_comp
            cols = color_chip_faces(shape, shape.Faces, PALETTE["RESISTOR_DARK"])
            builder.add_feature("SMD_PowerResistor_62", "贴片功率电阻/磁珠本体 #62", shape, "SMD",
                                colors=cols, source_indices=[62])
            continue

        # Explicit feature catalog for remaining items:
        if idx == 0:
            rules = [((0.8, 0.8, 0.8), PALETTE["FERRITE_DARK"]), ((1.0, 1.0, 1.0), PALETTE["TIN_METAL"]),
                     ((0.95, 0.76, 0.18), PALETTE["YELLOW_TAPE"]), ((0.6, 0.6, 0.0), PALETTE["YELLOW_TAPE"])]
            builder.add_feature("Magnetic_Core_Coil_00", "输入共模电感/磁件组件（黄胶带+铁氧体磁芯）#00", shape_comp, "Magnetics",
                                colors=map_simple_source(src_cols, rules, PALETTE["FERRITE_DARK"]), source_indices=[0])
        elif idx in (1, 2):
            rules = [((0.35, 0.35, 0.35), PALETTE["FERRITE_DARK"]), ((0.8, 0.8, 0.8), PALETTE["SILVER_ALU"])]
            builder.add_feature(f"Small_Ring_Insulator_{idx:02d}", f"小型磁环/磁芯垫片 #{idx:02d}", shape_comp, "Magnetics",
                                colors=map_simple_source(src_cols, rules, PALETTE["FERRITE_DARK"]), source_indices=[idx])
        elif idx == 3:
            cols = [PALETTE["TIN_METAL"] if opt_bb(f).ZMax < -0.2 else PALETTE["CREAM_TAPE"] for f in shape_comp.Faces]
            builder.add_feature("Main_Transformer_Body", "主变压器本体（奶油黄绝缘胶带与引脚）", shape_comp, "Transformer",
                                colors=cols, source_indices=[3],
                                notes="奶油黄胶带色按实物照片调整；窗口内 Litz 铜线与铜箔由独立外观特征表现")
        elif idx == 4:
            cols = []
            for f, c in zip(shape_comp.Faces, src_cols):
                ck = key_of_rgb(c)
                if ck == (0.84, 0.45, 0.39):
                    cols.append(PALETTE["RED_BAND"])
                elif ck == (0.8, 0.8, 0.8):
                    cols.append(PALETTE["ALU_METAL"])
                elif f.CenterOfMass.z < 0.2:
                    cols.append(PALETTE["TIN_METAL"])
                else:
                    cols.append(PALETTE["NICKEL_SILVER"])
            builder.add_feature("Input_Relay_Filter_Module", "输入 EMI 滤波/屏蔽壳模块（金属壳+顶部标贴）", shape_comp, "Input",
                                colors=cols, source_indices=[4])
        elif idx in (5, 8):
            rules = [((0.8, 0.8, 0.8), PALETTE["TIN_METAL"]), ((0.25, 0.25, 0.25), PALETTE["BLACK_PLASTIC"])]
            builder.add_feature(f"SOT_Package_Bottom_{idx}", f"板底贴片功率晶体管 #{idx}", shape_comp, "SMD",
                                colors=map_simple_source(src_cols, rules, PALETTE["BLACK_PLASTIC"]), source_indices=[idx])
        elif idx == 6:
            rules = [((0.0, 0.25, 0.52), PALETTE["BLUE_YCAP"]), ((1.0, 1.0, 1.0), PALETTE["SILVER_ALU"])]
            builder.add_feature("Trimmer_Potentiometer_ADJ", "蓝色 ADJ 输出电压可调电位器", shape_comp, "Controls",
                                colors=map_simple_source(src_cols, rules, PALETTE["BLUE_YCAP"]), source_indices=[6])
        elif idx in (7, 9):
            rules = [((0.44, 0.64, 1.0), PALETTE["BLUE_YCAP"]), ((0.8, 0.8, 0.8), PALETTE["TIN_METAL"])]
            builder.add_feature(f"Blue_Disc_Capacitor_{idx}", f"蓝色圆盘安规/压敏电容 #{idx}", shape_comp, "YCaps",
                                colors=map_simple_source(src_cols, rules, PALETTE["BLUE_YCAP"]), source_indices=[idx])
        elif idx == 10:
            builder.add_feature("Cap_Electrolytic_Small_10", "小型径向铝电解电容 #10", shape_comp, "Caps",
                                colors=color_cap_faces(shape_comp, shape_comp.Faces), source_indices=[10])
        elif idx == 11:
            rules = [((0.8, 0.8, 0.8), PALETTE["TIN_METAL"]), ((0.25, 0.25, 0.25), PALETTE["BLACK_PLASTIC"])]
            builder.add_feature("IC_SOIC16_SMD", "板底 SOIC-16 贴片集成电路", shape_comp, "SMD",
                                colors=map_simple_source(src_cols, rules, PALETTE["BLACK_PLASTIC"]), source_indices=[11])
        elif idx in (12, 19, 23):
            rules = [((0.8, 0.8, 0.8), PALETTE["TIN_METAL"]), ((0.25, 0.25, 0.25), PALETTE["BLACK_PLASTIC"]),
                     ((1.0, 1.0, 1.0), PALETTE["ALU_METAL"])]
            builder.add_feature(f"TO252_DPAK_{idx}", f"TO-252 / DPAK 功率封装 #{idx}", shape_comp, "Power",
                                colors=map_simple_source(src_cols, rules, PALETTE["BLACK_PLASTIC"]), source_indices=[idx])
        elif idx in (13, 14):
            builder.add_feature(f"Aluminum_Fin_Bracket_{idx}", f"立式铝合金散热片/支架 #{idx}", shape_comp, "Power",
                                uniform_color=PALETTE["ALU_METAL"], source_indices=[idx])
        elif idx in (15, 16, 17):
            builder.add_feature(f"Tin_Pin_Post_{idx}", f"镀锡插针/焊脚 #{idx}", shape_comp, "Hardware",
                                uniform_color=PALETTE["TIN_METAL"], source_indices=[idx])
        elif idx == 18:
            rules = [((0.8, 0.8, 0.8), PALETTE["WHITE_NYLON"]), ((0.0, 0.5, 0.0), PALETTE["TIN_METAL"])]
            builder.add_feature("Connector_White_Header_18", "白色尼龙接插件针座 #18", shape_comp, "IO",
                                colors=map_simple_source(src_cols, rules, PALETTE["WHITE_NYLON"]), source_indices=[18])
        elif idx == 20:
            rules = [((0.35, 0.35, 0.35), PALETTE["BROWN_FUSE"]), ((0.8, 0.8, 0.8), PALETTE["TIN_METAL"])]
            builder.add_feature("Fuse_Box_FUSE", "输入保险丝 FUSE（棕褐色本体+镀锡引脚）", shape_comp, "Input",
                                colors=map_simple_source(src_cols, rules, PALETTE["BROWN_FUSE"]), source_indices=[20])
        elif idx in (21, 22):
            builder.add_feature(f"TO220_Power_Transistor_{idx}", f"TO-220 功率晶体管（黑塑封+银金属背板+镀锡脚） #{idx}", shape_comp, "Power",
                                colors=color_to220_faces(shape_comp, shape_comp.Faces, src_cols), source_indices=[idx])
        elif 24 <= idx <= 31:
            builder.add_feature(f"SOT_Lead_Cluster_{idx}", f"贴片引脚弯脚组 #{idx}", shape_comp, "Hardware",
                                uniform_color=PALETTE["TIN_METAL"], source_indices=[idx])
        elif idx in (32, 33):
            rules = [((0.9, 0.92, 0.93), PALETTE["TIN_METAL"]), ((0.35, 0.35, 0.35), PALETTE["BLACK_PLASTIC"])]
            builder.add_feature(f"SOT23_IC_{idx}", f"SOT-23 贴片三极管/IC #{idx}", shape_comp, "SMD",
                                colors=map_simple_source(src_cols, rules, PALETTE["BLACK_PLASTIC"]), source_indices=[idx])
        elif idx == 34:
            cols = []
            for f, c in zip(shape_comp.Faces, src_cols):
                cmz = f.CenterOfMass.z
                if key_of_rgb(c) == (0.0, 1.0, 0.0):
                    cols.append(PALETTE["LED_GREEN"])
                elif cmz < 5.0:
                    cols.append(PALETTE["TIN_METAL"])
                else:
                    cols.append(PALETTE["LED_FLANGE"])
            builder.add_feature("LED_Green_Indicator", "绿色 LED 指示灯（绿发光体+白法兰+银引脚）", shape_comp, "Controls",
                                colors=cols, source_indices=[34])
        elif idx == 35:
            builder.add_feature("Hex_Nut_Metal", "镀锌六角螺母", shape_comp, "Hardware",
                                uniform_color=PALETTE["NICKEL_SILVER"], source_indices=[35])
        elif idx == 36:
            buckets = {}
            for f, c in zip(faces, src_cols):
                buckets.setdefault(key_of_rgb(c), []).append(f)

            pfc_top_faces = []
            pfc_clip_faces = []
            black_faces = []
            black_cols = []
            for f in buckets.get((0.35, 0.35, 0.35), []):
                fb = opt_bb(f)
                n = safe_normal(f)
                cmz = f.CenterOfMass.z
                if abs(n.z) > 0.98 and fb.ZLength < 0.05 and abs(fb.ZMax - 21.0) < 0.08 and f.Area > 500:
                    pfc_top_faces.append(f)
                elif abs(n.z) > 0.98 and fb.ZLength < 0.3 and fb.ZMin > 20.95 and fb.ZMax < 21.25 and f.Area < 100 and 59.0 < fb.XMin and fb.XMax < 90.0 and 35.5 < fb.YMin and fb.YMax < 66.5:
                    pfc_clip_faces.append(f)
                else:
                    black_faces.append(f)
                    if abs(n.z) > 0.9 and 16.0 < cmz < 20.4 and f.Area > 1200:
                        black_cols.append((0.06, 0.06, 0.07))
                    else:
                        black_cols.append(PALETTE["BLACK_ANODIZED"])
            if pfc_top_faces:
                builder.add_feature("GrpF36_PFC_FerriteCoreTop", "PFC 电感深灰铁氧体磁芯顶面（Z=21.0）", Part.makeCompound(deep_copy_faces(pfc_top_faces)),
                                    "Magnetics", uniform_color=PALETTE["PFC_CORE_GREY"], source_indices=[36],
                                    notes="与黑色阳极散热罩区分材质：实物 PFC 磁芯为深灰色铁氧体")
            if pfc_clip_faces:
                builder.add_feature("GrpF36_PFC_MetalClips", "PFC 磁芯顶部镀镍金属卡扣压片组", Part.makeCompound(deep_copy_faces(pfc_clip_faces)),
                                    "Hardware", uniform_color=PALETTE["NICKEL_SILVER"], source_indices=[36],
                                    notes="PFC 磁芯顶面 8 个独立小压片岛面，实物为银色金属固定卡扣")
            if black_faces:
                builder.add_feature("GrpF36_BlackAnodized", "黑色阳极氧化散热罩与黑色磁件壳体组", Part.makeCompound(deep_copy_faces(black_faces)),
                                    "Heatsink", colors=black_cols, source_indices=[36],
                                    notes="由 F36 合并壳体中原始黑色面拆出，顶面为哑光黑阳极氧化色、内部底板加深以呈现散热槽纵深")
            color_spec = [
                ((1.0, 1.0, 1.0), "GrpF36_WhiteInsulators", "白色绝缘骨架与尼龙塑件组（F36）", "Magnetics", PALETTE["WHITE_NYLON"]),
                ((0.44, 0.64, 1.0), "GrpF36_BlueCaps", "蓝色安规 Y 电容组合（F36）", "YCaps", PALETTE["BLUE_YCAP"]),
                ((0.07, 0.8, 1.0), "GrpF36_CyanCap", "蓝色圆柱电容/压敏件（F36 亮蓝）", "YCaps", PALETTE["BLUE_YCAP"]),
                ((0.98, 0.63, 0.0), "GrpF36_CopperConductors", "铜绕组与铜导电排线圈组（F36）", "Magnetics", PALETTE["COPPER"]),
                ((0.84, 0.45, 0.39), "GrpF36_CopperWindings", "铜绕组线圈组（F36 暖铜色）", "Magnetics", PALETTE["COPPER_BRIGHT"]),
                ((1.0, 1.0, 0.0), "GrpF36_YellowX2Cap", "黄色 X2 薄膜安规电容组（F36）", "Input", PALETTE["YELLOW_CAP"]),
                ((0.6, 0.6, 0.0), "GrpF36_OliveTape", "变压器侧黄绿色胶带组（F36）", "Transformer", PALETTE["CREAM_BOBBIN"]),
                ((0.95, 0.76, 0.18), "GrpF36_YellowSideTape", "变压器侧黄色胶带组（F36）", "Transformer", PALETTE["YELLOW_TAPE"]),
                ((0.03, 0.17, 0.01), "GrpF36_GreenCore", "绿色磁芯/包封骨架组（F36）", "Magnetics", (0.10, 0.42, 0.24)),
                ((0.18, 0.18, 0.18), "GrpF36_DarkStrip", "深灰黑色磁条/绝缘压条组（F36）", "Magnetics", PALETTE["FERRITE_DARK"]),
                ((0.6, 0.6, 0.6), "GrpF36_MetalGrey", "镀镍金属支架结构件组（F36）", "Hardware", PALETTE["NICKEL_SILVER"]),
                ((0.85, 0.85, 0.85), "GrpF36_SmallSolder", "焊脚与小型金属触点组（F36）", "Hardware", PALETTE["TIN_METAL"]),
            ]
            assigned_keys = {(0.35, 0.35, 0.35)}
            for spec_key, nm, lbl, gkey, col in color_spec:
                matched_keys = [k for k in buckets.keys() if abs(k[0] - spec_key[0]) < 0.03 and abs(k[1] - spec_key[1]) < 0.03 and abs(k[2] - spec_key[2]) < 0.03]
                group_faces = []
                for mk in matched_keys:
                    group_faces.extend(buckets[mk])
                    assigned_keys.add(mk)
                if group_faces:
                    gshape = Part.makeCompound(deep_copy_faces(group_faces))
                    builder.add_feature(nm, lbl, gshape, gkey, uniform_color=col, source_indices=[36],
                                        notes=f"由 F36 合并壳体中同色原始面 {len(group_faces)} 面按材料拆分")
            remaining_faces = []
            for k, fl in buckets.items():
                if k not in assigned_keys:
                    remaining_faces.extend(fl)
            if remaining_faces:
                rem_shape = Part.makeCompound(deep_copy_faces(remaining_faces))
                builder.add_feature("GrpF36_OtherParts", "其他辅助金属/绝缘结构组（F36）", rem_shape, "Hardware",
                                    uniform_color=PALETTE["TIN_METAL"], source_indices=[36])
        elif idx in (56, 57, 70, 72):
            healed = heal_shell_to_solids(faces)
            shp = healed if healed is not None else shape_comp
            builder.add_feature(f"SMD_Diode_Package_{idx}", f"贴片二极管塑封本体与引脚 #{idx}", shp, "SMD",
                                colors=color_diode_shell(shp, shp.Faces), source_indices=[idx],
                                notes="由 STEP 二极管壳面缝合恢复为有效实体并着塑封黑+镀锡脚" if healed is not None else "STEP 壳体保持原拓扑 isValid=True，按引脚镀锡/本体塑封黑分色")
        elif idx == 61:
            builder.add_feature("Flat_Ferrite_Inductor_61", "扁平黑磁芯电感/磁件 #61", shape_comp, "Magnetics",
                                uniform_color=(0.22, 0.22, 0.24), source_indices=[61])
        elif idx == 73:
            builder.add_feature("PanHead_Cross_Screw_73", "十字盘头金属螺钉 #73", shape_comp, "Hardware",
                                uniform_color=PALETTE["STEEL_SCREW"], source_indices=[73])
        else:
            builder.add_feature(f"StepPart_{idx:03d}", f"STEP 零件 #{idx}", shape_comp, "Hardware",
                                uniform_color=PALETTE["NICKEL_SILVER"], source_indices=[idx])

    # Cosmetic details on top of exact STEP geometry
    if OPTIONS["add_nameplate"]:
        hs_top = find_heatsink_top_face(faces_map[36], colors_map[36])
        if hs_top is not None:
            place_nameplate(builder, hs_top)
    if OPTIONS["add_transformer_copper_bars"]:
        add_transformer_copper_bars(builder, faces_map[3], colors_map[3])
    if OPTIONS["add_mounting_silk_rings"] and pcb_top_face is not None:
        add_mounting_silk_rings(builder, pcb_top_face)

    doc.recompute()

    # Validate every leaf shape validity and no duplication in root Shape
    invalid_leaves = []
    leaf_solids_sum = 0
    leaf_vol_sum = 0.0
    solid_features = 0
    shell_only_features = 0
    for o in builder.leaves:
        sh = o.Shape
        if sh.isNull() or not sh.isValid():
            invalid_leaves.append(o.Name)
        if len(sh.Solids) > 0:
            solid_features += 1
            leaf_solids_sum += len(sh.Solids)
            leaf_vol_sum += sum(s.Volume for s in sh.Solids)
        else:
            shell_only_features += 1

    root_solids = len(builder.root.Shape.Solids)
    root_vol = sum(s.Volume for s in builder.root.Shape.Solids)
    total_faces = sum(len(o.Shape.Faces) for o in builder.leaves)
    non_solid_visible = [o.Name for o in builder.leaves if len(o.Shape.Solids) == 0 and o.Name != "Grp_STEP_Micro_Faces_Hidden" and not o.Name.startswith("StepMicroFace_")]
    if invalid_leaves:
        raise RuntimeError(f"Invalid leaf shapes found: {invalid_leaves}")
    if root_solids != leaf_solids_sum or abs(root_vol - leaf_vol_sum) > max(1e-2, abs(leaf_vol_sum) * 1e-7):
        raise RuntimeError(f"Root Shape duplication/mismatch: root solids={root_solids} vs sum={leaf_solids_sum}, root vol={root_vol} vs sum={leaf_vol_sum}")

    # PCB hole probes
    pcb_obj = doc.getObject("PCB_MainBoard")
    hole_checks = {}
    for hx, hy in [(5.7, 5.7), (121.3, 5.7), (5.7, 70.5), (121.3, 70.5)]:
        hole_checks[f"{hx},{hy}"] = not pcb_obj.Shape.isInside(V(hx, hy, -0.8), 1e-4, True)

    ob = opt_bb(builder.root.Shape)
    validation = {
        "passed": True,
        "model_file": str(OUT_FCSTD),
        "geometry_source": "Official MORNSUN LOF350-20Bxx.stp (positions preserved exactly)",
        "step_items_total": 74,
        "leaf_feature_count": len(builder.leaves),
        "part_container_count": sum(1 for o in doc.Objects if o.TypeId == "App::Part"),
        "invalid_shape_count": len(invalid_leaves),
        "solid_feature_count": solid_features,
        "surface_shell_feature_count": shell_only_features,
        "non_solid_visible_features": non_solid_visible,
        "total_leaf_faces": total_faces,
        "total_leaf_solids": leaf_solids_sum,
        "root_shape_solids": root_solids,
        "root_solids_match_leaf_sum": root_solids == leaf_solids_sum,
        "total_solid_volume_mm3": round(leaf_vol_sum, 3),
        "root_vs_leaf_volume_diff_mm3": round(root_vol - leaf_vol_sum, 6),
        "overall_optimal_bbox_mm": [round(v, 3) for v in (ob.XMin, ob.YMin, ob.ZMin, ob.XMax, ob.YMax, ob.ZMax)],
        "overall_size_mm": [round(v, 3) for v in (ob.XLength, ob.YLength, ob.ZLength)],
        "pcb_mounting_hole_centers_empty_probes": hole_checks,
        "cosmetic_options": OPTIONS,
        "notes": [
            "官方 STEP 坐标与相对位置完全保持不变（PCB 顶面 Z=0、底面 Z=-1.6mm、X 0..127、Y 0..76.2）。",
            "原 STEP 索引 0..35 的有效实体完整保留原 Solid 拓扑（未拆成散装面片）；多个非实体壳体经深拷贝缝合并合为有效实体、PCB #48 由顶面精确拉伸为 1.60 mm 实体、损坏壳体 #58（经隔离渲染确认为立式铜绕组电感）与微贴片 #49/#63 按实测尺寸原位重建为互不重叠的有效实体。",
            "16 个极微小面片保留在默认隐藏的 Grp_STEP_Micro_Faces_Hidden 组中（isValid=True），未删除任何源几何。",
            "颜色按官方 LOF350-20B12 实物照片材质调整（黑阳极散热罩、奶油黄变压器+铜绕组、黑套管银顶电容、蓝安规电容、棕保险盒、镀镍/镀锡金属、绿 PCB 白丝印），DisplayMode=Shaded 平滑着色。",
            "官方 STEP 内部模型日期为 2020-12-23，其器件布局与第 5 页示意图一致；用户选择的建模基准为该官方 STEP 本身。",
        ],
    }
    json.dump(validation, open(str(VALIDATION_JSON), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump({"root": builder.root.Name, "leaf_count": len(builder.leaves), "components": builder.manifest_items},
              open(str(MANIFEST_JSON), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # Save, close, fresh reopen
    doc.saveAs(str(OUT_FCSTD))
    App.closeDocument(doc.Name)
    reopened = App.openDocument(str(OUT_FCSTD))
    reopened.recompute()
    re_invalid = [o.Name for o in reopened.Objects if o.TypeId == "Part::Feature" and (o.Shape.isNull() or not o.Shape.isValid())]
    rr = reopened.getObject("ComponentRoot")
    rr_vol = sum(s.Volume for s in rr.Shape.Solids)
    leaf_vol_reopen = sum(s.Volume for o in reopened.Objects if o.TypeId == "Part::Feature" for s in o.Shape.Solids)
    validation["reopen_check"] = {
        "invalid_shapes_after_reopen": re_invalid,
        "root_solids_after_reopen": len(rr.Shape.Solids),
        "root_solid_volume_sum_after_reopen": round(rr_vol, 3),
        "leaf_solid_volume_sum_after_reopen": round(leaf_vol_reopen, 3),
        "volume_diff_after_reopen_mm3": round(rr_vol - leaf_vol_reopen, 6),
        "passed": (len(re_invalid) == 0 and len(rr.Shape.Solids) == leaf_solids_sum
                   and abs(rr_vol - leaf_vol_reopen) < max(1e-2, leaf_vol_reopen * 1e-7)
                   and abs(rr_vol - leaf_vol_sum) < max(1e-2, leaf_vol_sum * 1e-7)),
    }
    if not validation["reopen_check"]["passed"]:
        raise RuntimeError(f"Reopen check failed: {validation['reopen_check']}")
    reopened.save()
    json.dump(validation, open(str(VALIDATION_JSON), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("LOF350 build & reopen validation PASSED:", json.dumps(validation["reopen_check"]), "bbox size:", validation["overall_size_mm"])
    return reopened


def render_previews(doc=None, batch="all"):
    import FreeCADGui as Gui
    if doc is None:
        doc = App.getDocument(DOC_NAME) if DOC_NAME in App.listDocuments() else App.openDocument(str(OUT_FCSTD))
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    view = Gui.getDocument(doc.Name).activeView()
    view.viewAxonometric()
    Gui.updateGui()

    micro = doc.getObject("Grp_STEP_Micro_Faces_Hidden")
    if micro is not None:
        micro.ViewObject.Visibility = False

    shots_batch1 = [
        ("isometric.png", "iso_front_left", (1.25, -1.35, 1.05)),
        ("isometric_rear_ac.png", "iso_ac_side", (-1.35, -1.1, 1.0)),
        ("isometric_opposite.png", "iso_back_right", (-1.2, 1.35, 1.05)),
        ("top.png", "top", None),
        ("bottom.png", "bottom", None),
    ]
    shots_batch2 = [
        ("front_dc_terminals.png", "front_dc", (1.0, 0.0, 0.0)),
        ("rear_ac_input.png", "rear_ac", (-1.0, 0.0, 0.0)),
        ("side_y0.png", "side_y0", (0.0, -1.0, 0.0)),
        ("side_y76.png", "side_y76", (0.0, 1.0, 0.0)),
    ]

    def look_direction(direction, ortho=True):
        d = V(*direction)
        d.normalize()
        up_world = V(0, 0, 1) if abs(d.z) < 0.95 else V(0, 1, 0)
        right = up_world.cross(d)
        if right.Length < 1e-6:
            right = V(1, 0, 0)
        right.normalize()
        up = d.cross(right)
        up.normalize()
        m = App.Matrix()
        m.A11, m.A21, m.A31 = right.x, right.y, right.z
        m.A12, m.A22, m.A32 = up.x, up.y, up.z
        m.A13, m.A23, m.A33 = d.x, d.y, d.z
        rot = App.Rotation(m)
        if ortho:
            view.setCameraType("Orthographic")
        view.setCameraOrientation(rot.Q)
        view.fitAll()
        view.redraw()
        Gui.updateGui()

    selected = []
    if batch in ("all", 1, "1"):
        selected.extend(shots_batch1)
    if batch in ("all", 2, "2"):
        selected.extend(shots_batch2)

    for fname, key, direction in selected:
        if key in ("top", "bottom"):
            view.viewTop() if key == "top" else view.viewBottom()
            view.fitAll()
            view.redraw()
            Gui.updateGui()
            view.saveImage(str(PREVIEW_DIR / fname), 1800, 1350, "White")
        else:
            look_direction(direction)
            if key in ("front_dc", "rear_ac", "side_y0", "side_y76"):
                rbb = doc.getObject("ComponentRoot").Shape.optimalBoundingBox()
                w_proj = rbb.YLength if key in ("front_dc", "rear_ac") else rbb.XLength
                h_proj = rbb.ZLength
                aspect = 2000.0 / 1000.0
                ch = max(h_proj * 1.28, (w_proj / aspect) * 1.14)
                cam = view.getCameraNode()
                cam.height.setValue(ch)
                view.redraw()
                Gui.updateGui()
                view.saveImage(str(PREVIEW_DIR / fname), 2000, 1000, "White")
            else:
                view.saveImage(str(PREVIEW_DIR / fname), 1800, 1350, "White")

    # Heatsink-cover-off internal view (hide cover, its label/screw, render, then restore)
    if batch in ("all", 2, "2"):
        hide_targets = [
            doc.getObject("GrpF36_BlackAnodized"),
            doc.getObject("Grp_Labels_Silkscreen"),
            doc.getObject("PanHead_Cross_Screw_73"),
        ]
        hidden_now = []
        for o in hide_targets:
            if o is not None and o.ViewObject.Visibility:
                o.ViewObject.Visibility = False
                hidden_now.append(o)
        look_direction((1.2, -1.3, 1.35))
        view.saveImage(str(PREVIEW_DIR / "internals_heatsink_cover_hidden.png"), 1800, 1350, "White")
        for o in hidden_now:
            o.ViewObject.Visibility = True
            o.Visibility = True

    if micro is not None:
        micro.ViewObject.Visibility = False
        micro.Visibility = False
    look_direction((1.25, -1.35, 1.05))
    doc.recompute()
    doc.save()
    print("Preview images rendered into", str(PREVIEW_DIR))


def finalize(doc=None):
    if doc is None:
        doc = App.getDocument(DOC_NAME) if DOC_NAME in App.listDocuments() else App.openDocument(str(OUT_FCSTD))
    micro = doc.getObject("Grp_STEP_Micro_Faces_Hidden")
    if micro is not None:
        micro.ViewObject.Visibility = False
    doc.recompute()
    doc.save()
    print("Finalized and saved", doc.FileName)


MODE = globals().get("LOF350_MODE", "all")
if MODE in ("build", "all"):
    _doc = build_model()
elif MODE in ("render", "finalize"):
    _doc = App.getDocument(DOC_NAME) if DOC_NAME in App.listDocuments() else App.openDocument(str(OUT_FCSTD))
else:
    raise ValueError(f"Unknown LOF350_MODE={MODE}")

if MODE in ("render", "all"):
    render_previews(_doc, batch=globals().get("LOF350_BATCH", "all"))
if MODE == "finalize":
    finalize(_doc)
