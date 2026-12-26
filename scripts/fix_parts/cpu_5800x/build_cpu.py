import sys
sys.dont_write_bytecode = True
import os
import json
import time
import math
import hashlib
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = r"C:/Users/pqcmm/AppData/Local/Temp/cpu_5800x_work"
CPU_FCSTD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/cad/components/verified_parts/CPU_Ryzen5800X.FCStd"
LAYOUT_JSON = os.path.join(HERE, "ihs_marking_layout.json")
PARAMS_JSON = os.path.join(HERE, "cpu_params.json")
BUILD_JSON = os.path.join(WORK, "build_info.json")
BUILD_ERR = os.path.join(WORK, "build_error.json")
SOURCES_MD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/references/cpu_5800x/SOURCES.md"


def dump_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


try:
    t0 = time.time()
    os.makedirs(WORK, exist_ok=True)
    import FreeCAD as App
    import Part
    from FreeCAD import Vector as V

    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)

    with open(PARAMS_JSON, encoding="utf-8") as f:
        params = json.load(f)
    with open(LAYOUT_JSON, encoding="utf-8") as f:
        layout = json.load(f)
    sources_text = None
    if os.path.exists(SOURCES_MD):
        with open(SOURCES_MD, encoding="utf-8", errors="replace") as f:
            sources_text = f.read()

    timings = {}
    ts = time.time()

    def wire_from_xy(pts, z):
        vs = [V(float(x), float(y), float(z)) for x, y in pts]
        vs.append(vs[0])
        w = Part.makePolygon(vs)
        return w

    def rounded_rect_pts(half, r, n_arc):
        pts = []
        c = half - r
        centers = [(c, c, 0.0), (-c, c, 90.0), (-c, -c, 180.0), (c, -c, 270.0)]
        for cx, cy, a0 in centers:
            for i in range(n_arc + 1):
                a = math.radians(a0 + 90.0 * i / n_arc)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        clean = []
        for p in pts:
            if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-6:
                clean.append(p)
        if len(clean) > 1 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 1e-6:
            clean.pop()
        return clean

    def chamfered_square_poly(half, chamfer_specs):
        base = [(-half, -half), (half, -half), (half, half), (-half, half)]
        out = []
        for i, p in enumerate(base):
            spec = None
            for cs in chamfer_specs:
                cx, cy = cs["corner_xy"]
                if abs(p[0] - cx) < 1e-6 and abs(p[1] - cy) < 1e-6:
                    spec = cs
                    break
            if spec is None:
                out.append(p)
            else:
                pp = base[(i - 1) % 4]
                pn = base[(i + 1) % 4]
                L = float(spec["leg_mm"])
                d1x, d1y = pp[0] - p[0], pp[1] - p[1]
                d2x, d2y = pn[0] - p[0], pn[1] - p[1]
                l1 = math.hypot(d1x, d1y)
                l2 = math.hypot(d2x, d2y)
                a = (p[0] + L * d1x / l1, p[1] + L * d1y / l1)
                b = (p[0] + L * d2x / l2, p[1] + L * d2y / l2)
                out.append(a)
                out.append(b)
        return out

    def tri_prism(x0, y0, leg, z0, z1):
        pts = [(x0, y0), (x0 + leg, y0), (x0, y0 - leg)]
        return Part.Face(wire_from_xy(pts, z0)).extrude(V(0, 0, z1 - z0))

    def box_at(x0, x1, y0, y1, z0, z1):
        return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))

    # Open target document
    doc = App.openDocument(CPU_FCSTD)
    root = doc.getObject("ComponentRoot")
    if root is None or root.TypeId != "App::Part":
        raise RuntimeError("ComponentRoot missing or not App::Part")
    if getattr(root, "ComponentKey", None) != "CPU_Ryzen5800X":
        raise RuntimeError("Unexpected ComponentKey: %r" % getattr(root, "ComponentKey", None))
    root.Placement = App.Placement(V(0, 0, 0), App.Rotation())

    removed = []
    for o in list(doc.Objects):
        if o.TypeId == "Part::Feature":
            removed.append(o.Name)
            try:
                root.removeObject(o)
            except Exception:
                pass
            doc.removeObject(o.Name)
    doc.recompute()

    # 1. Substrate
    sp = params["substrate"]
    sub_poly = chamfered_square_poly(sp["size_xy"] / 2.0, sp["chamfer_corners"])
    sub_shape = Part.Face(wire_from_xy(sub_poly, sp["z_min_local"])).extrude(V(0, 0, sp["z_max_local"] - sp["z_min_local"]))
    sub_shape = sub_shape.removeSplitter()
    timings["substrate_s"] = round(time.time() - ts, 3)

    # 2. IHS base + shoulder loft + underside SMD clearance pocket
    ts = time.time()
    ip = params["ihs"]
    n_arc = int(ip["arc_segments"])
    half = float(ip["half_xy"])
    r_bot = float(ip["corner_radius_mm"])
    inset = float(ip["shoulder_inset_mm"])
    z_bot = float(ip["z_bottom_local"])
    z_mid = float(ip["z_shoulder_start_local"])
    z_top = float(ip["z_top_local"])
    pts_bot = rounded_rect_pts(half, r_bot, n_arc)
    pts_top = rounded_rect_pts(half - inset, r_bot - inset, n_arc)
    wb = wire_from_xy(pts_bot, z_bot)
    wm = wire_from_xy(pts_bot, z_mid)
    wt = wire_from_xy(pts_top, z_top)
    ihs_low = Part.Face(wb).extrude(V(0, 0, z_mid - z_bot))
    ihs_sh = Part.makeLoft([wm, wt], True, True)
    ihs_base = ihs_low.fuse(ihs_sh).removeSplitter()
    ph = float(ip["pocket_half_xy"])
    pd = float(ip["pocket_depth_mm"])
    if ph > 0 and pd > 0:
        pocket = box_at(-ph, ph, -ph, ph, -pd, z_top + 0.05)
        ihs_base = ihs_base.cut(pocket).removeSplitter()
    if not ihs_base.isValid() or len(ihs_base.Solids) != 1:
        raise RuntimeError("IHS base invalid before laser cuts")
    ihs_base.exportBrep(os.path.join(WORK, "ihs_base.brep"))
    timings["ihs_base_s"] = round(time.time() - ts, 3)

    # 3. Gold triangles
    gp = params["pin1_gold_triangle"]
    gx, gy = gp["right_angle_local"]
    g_front = tri_prism(gx, gy, float(gp["front_leg_mm"]), float(gp["front_z_local"][0]), float(gp["front_z_local"][1]))
    g_back = tri_prism(gx, gy, float(gp["back_leg_mm"]), float(gp["back_z_local"][0]), float(gp["back_z_local"][1]))
    gold_shape = Part.makeCompound([g_front, g_back])

    # 4. SMD capacitors (bodies + terminals, disjoint)
    cp = params["smd_caps"]
    smd_positions = [(float(x), float(y), str(ax)) for x, y, ax in cp["positions"]]
    bl = float(cp["body_length_mm"])
    bw = float(cp["body_width_mm"])
    tl = float(cp["terminal_length_mm"])
    bz0, bz1 = float(cp["body_z_local"][0]), float(cp["body_z_local"][1])
    bodies = []
    terms = []
    for cx, cy, axis in smd_positions:
        if axis == "x":
            bodies.append(box_at(cx - bl / 2, cx + bl / 2, cy - bw / 2, cy + bw / 2, bz0, bz1))
            terms.append(box_at(cx - bl / 2 - tl, cx - bl / 2, cy - bw / 2, cy + bw / 2, bz0, bz1))
            terms.append(box_at(cx + bl / 2, cx + bl / 2 + tl, cy - bw / 2, cy + bw / 2, bz0, bz1))
        else:
            bodies.append(box_at(cx - bw / 2, cx + bw / 2, cy - bl / 2, cy + bl / 2, bz0, bz1))
            terms.append(box_at(cx - bw / 2, cx + bw / 2, cy - bl / 2 - tl, cy - bl / 2, bz0, bz1))
            terms.append(box_at(cx - bw / 2, cx + bw / 2, cy + bl / 2, cy + bl / 2 + tl, bz0, bz1))
    smd_bodies_shape = Part.makeCompound(bodies)
    smd_terms_shape = Part.makeCompound(terms)

    # 5. Laser engraving cutters & dark inlays
    ts = time.time()
    lp = params["laser"]
    cut_z0, cut_z1 = float(lp["cut_z_local"][0]), float(lp["cut_z_local"][1])
    inl_z0, inl_z1 = float(lp["inlay_z_local"][0]), float(lp["inlay_z_local"][1])
    cut_h = cut_z1 - cut_z0
    inl_h = inl_z1 - inl_z0

    text_cutters = []
    text_inlays = []
    dm_cutters = []
    dm_inlays = []
    skipped_geom = []

    def clean_pts(pts):
        out = []
        for x, y in pts:
            if not out or math.hypot(x - out[-1][0], y - out[-1][1]) > 1e-4:
                out.append((float(x), float(y)))
        if len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 1e-4:
            out.pop()
        return out

    def face_from_group_at(g, z0):
        ow = clean_pts(g["outer"])
        if len(ow) < 3:
            return None
        wires = [wire_from_xy(ow, z0)]
        for hw in g.get("holes", []):
            hp = clean_pts(hw)
            if len(hp) >= 3:
                wires.append(wire_from_xy(hp, z0))
        try:
            f = Part.makeFace(wires, "Part::FaceMakerBullseye")
            if not f.isNull() and f.isValid() and f.Area > 1e-8:
                return f
        except Exception:
            pass
        try:
            f = Part.Face(wires[0])
            if not f.isNull() and f.isValid() and f.Area > 1e-8:
                return f
        except Exception:
            pass
        return None

    def add_poly_group(groups, tag):
        if isinstance(groups, dict):
            iterable = [(k, v) for k, v in groups.items()]
        else:
            iterable = [("all", groups)]
        for subname, faces in iterable:
            for gi, g in enumerate(faces):
                fc = face_from_group_at(g, cut_z0)
                fi = face_from_group_at(g, inl_z0)
                sc = fc.extrude(V(0, 0, cut_h)) if fc is not None else None
                si = fi.extrude(V(0, 0, inl_h)) if fi is not None else None
                if sc is not None and sc.isValid() and sc.Volume > 1e-9 and si is not None and si.isValid() and si.Volume > 1e-9:
                    text_cutters.append(sc)
                    text_inlays.append(si)
                else:
                    skipped_geom.append("%s_%s_%d" % (tag, subname, gi))

    add_poly_group(layout["ryzen_faces"], "ryzen")
    add_poly_group(layout["amd_small_faces"], "amd_small")
    add_poly_group(layout["amd_arrow_faces"], "amd_arrow")
    add_poly_group(layout["circle_mark_faces"], "circle_mark")

    char_cache = {}

    def char_template(font, size, ch):
        key = (font, round(float(size), 5), ch)
        if key in char_cache:
            return char_cache[key]
        f = None
        try:
            ws = Part.makeWireString(ch, font, float(size), 0.0)
            wires = None
            if ws:
                if isinstance(ws[0], list):
                    for entry in ws:
                        if entry:
                            wires = entry
                            break
                else:
                    wires = ws
            if wires:
                cand = Part.makeFace(wires, "Part::FaceMakerBullseye")
                if not cand.isNull() and cand.isValid() and cand.Area > 1e-9:
                    cand = cand.copy()
                    cand.rotate(V(0, 0, 0), V(1, 0, 0), 180)
                    f = cand
        except Exception as e:
            skipped_geom.append("font_err_%s_%s" % (ch, str(e)[:40]))
            f = None
        char_cache[key] = f
        return f

    def emit_font_face(f_rot, tx, ty):
        f = f_rot.copy()
        f.translate(V(float(tx), float(ty), 0.0))
        fc = f.copy()
        fc.translate(V(0, 0, cut_z0))
        sc = fc.extrude(V(0, 0, cut_h))
        fi = f.copy()
        fi.translate(V(0, 0, inl_z0))
        si = fi.extrude(V(0, 0, inl_h))
        if sc.isValid() and sc.Volume > 1e-9 and si.isValid() and si.Volume > 1e-9:
            text_cutters.append(sc)
            text_inlays.append(si)
            return True
        skipped_geom.append("char_extrude_invalid_%s" % repr(f))
        return False

    opn_font = layout["opn_font"]
    opn_size = float(layout["opn_size_mm"])
    for c in layout["opn_chars"]:
        t = char_template(opn_font, opn_size, c["ch"])
        if t is None:
            skipped_geom.append("opn_missing_char_%s" % c["ch"])
            continue
        b = t.BoundBox
        cx = 0.5 * (b.XMin + b.XMax)
        emit_font_face(t, c["x_mm"] - cx, c["baseline_y_mm"])

    # Top model line: arialbi, exact cap height and left/right extents
    ml = layout["model_line"]
    # Measure cap height per unit size from H
    ws_h = Part.makeWireString("H", ml["font"], 1.0, 0.0)
    fh = Part.makeFace(ws_h[0], "Part::FaceMakerBullseye")
    cap_per_size = fh.BoundBox.YMax - max(0.0, fh.BoundBox.YMin)
    ml_size = float(ml["target_cap_height_mm"]) / cap_per_size
    ws_ml = Part.makeWireString(ml["text"], ml["font"], ml_size, 0.0)
    ml_faces = []
    for entry in ws_ml:
        if isinstance(entry, list):
            cw = entry
        else:
            cw = entry.Wires if hasattr(entry, "Wires") else []
        if not cw:
            continue
        f = Part.makeFace(cw, "Part::FaceMakerBullseye")
        f = f.copy()
        f.rotate(V(0, 0, 0), V(1, 0, 0), 180)
        b = f.BoundBox
        ml_faces.append((0.5 * (b.XMin + b.XMax), b.XLength, f))
    c_first = ml_faces[0][0]
    c_last = ml_faces[-1][0]
    w_first = ml_faces[0][1]
    w_last = ml_faces[-1][1]
    x0_t = float(ml["target_left_x_mm"]) + w_first / 2.0
    xN_t = float(ml["target_right_x_mm"]) - w_last / 2.0
    for nat_cx, w, f in ml_faces:
        tx_center = x0_t + (nat_cx - c_first) / (c_last - c_first) * (xN_t - x0_t)
        cur_cx = 0.5 * (f.BoundBox.XMin + f.BoundBox.XMax)
        emit_font_face(f, tx_center - cur_cx, ml["target_baseline_y_mm"])

    # Small D letter near circle mark
    dl = layout["d_letter"]
    td = char_template(dl["font"], float(dl["size_mm"]), dl["text"])
    if td is not None:
        b = td.BoundBox
        emit_font_face(td, float(dl["cx_mm"]) - 0.5 * (b.XMin + b.XMax), float(dl["baseline_y_mm"]))

    # DataMatrix 20x20 row-run rectangles
    for x0, y0, x1, y1 in layout["dm_row_runs_local_xy"]:
        dm_cutters.append(box_at(x0, x1, y0, y1, cut_z0, cut_z1))
        dm_inlays.append(box_at(x0, x1, y0, y1, inl_z0, inl_z1))

    all_cutters = text_cutters + dm_cutters
    valid_cutters = []
    invalid_cutter_count = 0
    for c in all_cutters:
        if c is not None and not c.isNull() and c.isValid() and c.Volume > 1e-9 and len(c.Solids) >= 1:
            valid_cutters.append(c)
        else:
            invalid_cutter_count += 1

    cut_key_src = json.dumps({"v": "cpu5800x_laser_v1", "params": params, "laser_chars": layout["opn_chars"], "model": ml, "dm": layout["dm_row_runs_local_xy"]}, sort_keys=True)
    cut_key = hashlib.md5(cut_key_src.encode("utf-8")).hexdigest()[:12]
    cache_brep = os.path.join(WORK, "ihs_cut_%s.brep" % cut_key)

    timings["laser_geom_prep_s"] = round(time.time() - ts, 3)
    ts = time.time()
    used_cache = False
    batch_stats = []
    skipped_cutters = 0
    ihs = None
    if os.path.exists(cache_brep):
        cand = Part.read(cache_brep)
        if cand is not None and not cand.isNull() and cand.isValid() and len(cand.Solids) == 1 and abs(cand.BoundBox.ZMin - z_bot) < 1e-5:
            ihs = cand
            used_cache = True
    if ihs is None:
        ihs = ihs_base
        bs = int(lp["batch_size"])
        nbatch = (len(valid_cutters) + bs - 1) // bs
        checkpoint_path = os.path.join(WORK, "ihs_cut_checkpoint.brep")
        for bi in range(nbatch):
            tb = time.time()
            batch = valid_cutters[bi * bs:(bi + 1) * bs]
            done = False
            try:
                cand = ihs.cut(Part.makeCompound(batch))
                if cand is not None and not cand.isNull() and cand.isValid() and len(cand.Solids) == 1:
                    ihs = cand
                    done = True
            except Exception:
                done = False
            mode = "batch"
            if not done:
                mode = "fallback_single"
                for c in batch:
                    try:
                        c2 = ihs.cut(c)
                        if c2 is not None and not c2.isNull() and c2.isValid() and len(c2.Solids) == 1:
                            ihs = c2
                        else:
                            skipped_cutters += 1
                    except Exception:
                        skipped_cutters += 1
            batch_stats.append({"batch": bi, "n": len(batch), "mode": mode, "s": round(time.time() - tb, 3)})
            if (bi + 1) % 5 == 0 or bi == nbatch - 1:
                ihs.exportBrep(checkpoint_path)
        ihs.exportBrep(cache_brep)
        ihs.exportBrep(os.path.join(WORK, "ihs_engraved.brep"))
    timings["laser_cut_s"] = round(time.time() - ts, 3)

    ts = time.time()
    before_rs_faces = len(ihs.Faces)
    rs_used = False
    try:
        rs = ihs.removeSplitter()
        if rs is not None and not rs.isNull() and rs.isValid() and len(rs.Solids) == 1 and abs(rs.BoundBox.ZMin - z_bot) < 1e-5:
            ihs = rs
            rs_used = True
    except Exception:
        rs_used = False
    timings["remove_splitter_s"] = round(time.time() - ts, 3)

    text_inl_comp = Part.makeCompound(text_inlays)
    dm_inl_comp = Part.makeCompound(dm_inlays)

    # Verify inlay Z bounds and sampled zero overlap with cut IHS
    inl_all_solids = text_inl_comp.Solids + dm_inl_comp.Solids
    inl_local_zmin = min(s.BoundBox.ZMin for s in inl_all_solids)
    inl_local_zmax = max(s.BoundBox.ZMax for s in inl_all_solids)
    sample_n = min(6, len(inl_all_solids))
    step = max(1, len(inl_all_solids) // sample_n)
    sample_overlap_vol = 0.0
    sampled_cnt = 0
    for idx in range(0, len(inl_all_solids), step):
        s = inl_all_solids[idx]
        c = s.common(ihs)
        if c is not None and c.Solids:
            sample_overlap_vol += sum(x.Volume for x in c.Solids)
        sampled_cnt += 1

    # Create clean Part::Feature children under ComponentRoot
    def add_feat(name, label, shape, color, role):
        f = doc.addObject("Part::Feature", name)
        f.Label = label
        f.Shape = shape
        if "BaseColor" not in f.PropertiesList:
            f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = tuple(float(c) for c in color)
        if "PartRole" not in f.PropertiesList:
            f.addProperty("App::PropertyString", "PartRole", "Spec")
        f.PartRole = role
        if f.ViewObject is not None:
            f.ViewObject.ShapeColor = tuple(float(c) for c in color)
            f.ViewObject.DisplayMode = "Shaded"
            f.ViewObject.LineColor = (0.15, 0.15, 0.15)
        root.addObject(f)
        f.Visibility = True
        return f

    f_sub = add_feat("Substrate", "AM4 有机封装基板", sub_shape, sp["color"], "Substrate")
    f_gold = add_feat("Pin1_Gold_Triangle", "Pin-1 金三角标记", gold_shape, gp["color"], "Pin1_Gold_Triangle")
    f_smd = add_feat("SMD_Caps", "基板贴片电容陶瓷体", smd_bodies_shape, cp["body_color"], "SMD_Caps")
    f_smd_t = add_feat("SMD_Cap_Terminals", "基板贴片电容银端头", smd_terms_shape, cp["terminal_color"], "SMD_Cap_Terminals")
    f_ihs = add_feat("IHS", "AM4 IHS 镍金属顶盖", ihs, ip["color"], "IHS")
    f_inl = add_feat("Laser_Marks_Inlay", "IHS 激光丝印深色填充", text_inl_comp, lp["inlay_color"], "Laser_Marks_Inlay")
    f_dm = add_feat("Laser_DataMatrix_Inlay", "IHS DataMatrix 激光标记填充", dm_inl_comp, lp["inlay_color"], "Laser_DataMatrix_Inlay")

    root.Visibility = True
    doc.recompute()

    feats = [f_sub, f_gold, f_smd, f_smd_t, f_ihs, f_inl, f_dm]
    feat_checks = {}
    all_basic_ok = True
    for f in feats:
        sh = f.Shape
        ok = (sh is not None and not sh.isNull() and sh.isValid() and f.Visibility is True
              and "BaseColor" in f.PropertiesList and len(sh.Faces) > 0 and len(sh.Solids) > 0)
        b = sh.BoundBox if sh is not None and not sh.isNull() else None
        feat_checks[f.Name] = {
            "ok": bool(ok),
            "isValid": bool(sh.isValid()) if sh is not None and not sh.isNull() else False,
            "visibility": bool(f.Visibility),
            "has_BaseColor": "BaseColor" in f.PropertiesList,
            "n_solids": len(sh.Solids) if sh is not None and not sh.isNull() else 0,
            "n_faces": len(sh.Faces) if sh is not None and not sh.isNull() else 0,
            "volume_mm3": round(sh.Volume, 4) if sh is not None and not sh.isNull() else 0.0,
            "local_bbox": [round(v, 5) for v in [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]] if b else None,
        }
        if not ok:
            all_basic_ok = False

    # Pairwise non-inlay sibling overlap check (solid-level bbox prefilter)
    def shape_pair_overlap(a, b):
        total = 0.0
        for sa in a.Solids:
            ba = sa.BoundBox
            for sb in b.Solids:
                bb = sb.BoundBox
                if (min(ba.XMax, bb.XMax) - max(ba.XMin, bb.XMin) <= 1e-5 or
                    min(ba.YMax, bb.YMax) - max(ba.YMin, bb.YMin) <= 1e-5 or
                    min(ba.ZMax, bb.ZMax) - max(ba.ZMin, bb.ZMin) <= 1e-5):
                    continue
                c = sa.common(sb)
                if c is not None and c.Solids:
                    total += sum(s.Volume for s in c.Solids)
        return total

    non_inl_feats = [f_sub, f_gold, f_smd, f_smd_t, f_ihs]
    sibling_overlaps = []
    for i in range(len(non_inl_feats)):
        for j in range(i + 1, len(non_inl_feats)):
            v = shape_pair_overlap(non_inl_feats[i].Shape, non_inl_feats[j].Shape)
            if v > 1e-6:
                sibling_overlaps.append({"a": non_inl_feats[i].Name, "b": non_inl_feats[j].Name, "vol": v})

    # Convert to world coordinates exactly per task formula
    t_vec = V(*params["placement_t"])
    t_pl = App.Placement(t_vec, App.Rotation())
    world_shapes = []
    world_info = {}
    min_world_zmin = 1e9
    for f in feats:
        s_local = f.Shape
        sh = s_local.copy()
        sh.Placement = t_pl.multiply(sh.Placement)
        world_shapes.append(sh)
        wb = sh.BoundBox
        world_info[f.Name] = {
            "world_bbox": [round(v, 5) for v in [wb.XMin, wb.YMin, wb.ZMin, wb.XMax, wb.YMax, wb.ZMax]],
            "world_ZMin": round(wb.ZMin, 6),
        }
        min_world_zmin = min(min_world_zmin, wb.ZMin)

    ts = time.time()
    w = WorldObstacles()
    w_init_s = round(time.time() - ts, 3)
    ts = time.time()
    wres = w.check(world_shapes, ignore_keys={"CPU_Ryzen5800X", "Memory_DDR4_Kit"})
    w_check_s = round(time.time() - ts, 3)

    zmin_ihs_world = world_info["IHS"]["world_ZMin"]
    checks_passed = bool(
        all_basic_ok
        and not sibling_overlaps
        and min_world_zmin >= 34.599
        and abs(zmin_ihs_world - 34.6) < 0.001
        and wres["total_vol"] == 0.0
        and ihs.isValid() and len(ihs.Solids) == 1
        and skipped_cutters == 0
        and len(skipped_geom) == 0
        and sample_overlap_vol < 1e-5
    )

    sources_ref_files = sorted([
        "references/cpu_5800x/tpu_5800x_cpu-front.jpg",
        "references/cpu_5800x/tpu_5800x_cpu-back.jpg",
        "references/cpu_5800x/tpu_5800x_cpu-installed.jpg",
        "references/cpu_5800x/_cand/b_76.jpg",
        "references/cpu_5800x/_cand/b_55.jpg",
        "references/cpu_5800x/_cand/b_53.jpg",
        "references/cpu_5800x/_cand/b_42.jpg",
        "references/cpu_5800x/_cand/cpu_43.jpg",
        "references/cpu_5800x/_cand/cpu_40.jpg",
        "references/cpu_5800x/_cand/cpu_35.jpg",
    ])

    info = {
        "build_version": "1.0",
        "checks_passed": checks_passed,
        "saved": False,
        "removed_old_features": removed,
        "params": params,
        "timings": timings,
        "w_init_s": w_init_s,
        "w_check_s": w_check_s,
        "feature_checks_pre_save": feat_checks,
        "sibling_overlaps_non_inlay": sibling_overlaps,
        "world_info_pre_save": world_info,
        "min_world_zmin_all": round(min_world_zmin, 6),
        "ihs_local_zmin": round(ihs.BoundBox.ZMin, 7),
        "ihs_local_zmax": round(ihs.BoundBox.ZMax, 7),
        "ihs_solid_count": len(ihs.Solids),
        "ihs_faces_before_removeSplitter": before_rs_faces,
        "ihs_faces_after_removeSplitter": len(ihs.Faces),
        "removeSplitter_used": rs_used,
        "laser_summary": {
            "opn_lines": [
                "100-000000063",
                "BG 2036SUS",
                "9JD8602U00148",
                "DIFFUSED IN USA",
                "DIFFUSED IN TAIWAN",
                "MADE IN CHINA",
                "© 2020 AMD",
            ],
            "opn_font": opn_font,
            "opn_size_mm": opn_size,
            "model_line_text": ml["text"],
            "model_line_font": ml["font"],
            "model_line_size_mm": round(ml_size, 5),
            "model_line_target_cap_height_mm": ml["target_cap_height_mm"],
            "d_letter_size_mm": dl["size_mm"],
            "engrave_depth_mm": lp["engrave_depth_mm"],
            "cut_z_local_range": [cut_z0, cut_z1],
            "cut_z_world_range": [round(cut_z0 + params["placement_t"][2], 4), round(cut_z1 + params["placement_t"][2], 4)],
            "inlay_z_local_range": [inl_z0, inl_z1],
            "inlay_z_world_range": [round(inl_z0 + params["placement_t"][2], 4), round(inl_z1 + params["placement_t"][2], 4)],
            "inlay_local_zmin_measured": round(inl_local_zmin, 6),
            "inlay_local_zmax_measured": round(inl_local_zmax, 6),
            "text_logo_inlay_solid_count": len(text_inl_comp.Solids),
            "datamatrix_inlay_solid_count": len(dm_inl_comp.Solids),
            "datamatrix_modules": "20x20",
            "datamatrix_dark_modules": int(sum(int(v) for row in layout["datamatrix"]["grid"] for v in row)),
            "datamatrix_row_run_rectangles": len(dm_cutters),
            "cutters_total_valid": len(valid_cutters),
            "invalid_cutters_dropped_before_boolean": invalid_cutter_count,
            "skipped_cutters_in_boolean": skipped_cutters,
            "skipped_geometry_items": skipped_geom,
            "batch_stats_summary": {
                "n_batches": len(batch_stats),
                "batch_mode_counts": {
                    m: sum(1 for b in batch_stats if b["mode"] == m)
                    for m in sorted(set(b["mode"] for b in batch_stats))
                } if batch_stats else {"cache_hit": 1},
                "max_batch_s": max([b["s"] for b in batch_stats], default=0.0),
            },
            "used_brep_cache": used_cache,
            "brep_cache_path": cache_brep,
            "inlay_sample_overlap_check": {"sampled": sampled_cnt, "overlap_vol_mm3": round(sample_overlap_vol, 8)},
        },
        "w_check_pre_save": wres,
        "sources_md_present_at_build": sources_text is not None,
        "sources_md_text_at_build": sources_text,
        "reference_files_used": sources_ref_files,
        "sources_notes": {
            "laser_opn_and_layout": "Measured directly on references/cpu_5800x/tpu_5800x_cpu-front.jpg (959x720) and cross-checked on tpu_5800x_cpu-installed.jpg, _cand/b_76.jpg, _kg_ihs_rot90.png.",
            "opn_code": "100-000000063 confirmed on AMD official page HTML (references/cpu_5800x/_amd_page.html) and front photo.",
            "ihs_outline": "AM4 5800X lid is a rounded square with straight sides and 4 large rounded corners (no mid-side notches). Two-notch lids belong to AM5 (see _cand/b_42.jpg Ryzen 7 7800X3D). Lid flat size ~37.5x37.5 mm per Pokde AM5/AM4 cooler compatibility article (_pokde_am5.html: 37.5 x 37.5 mm shared with AM4) and photo pixel measurement.",
            "substrate_chamfer_note": "SOURCES.md sec.3 allows specific 1-pin-1 larger chamfer (or 4-corner heuristic pending official data) and explicitly requires non-box chamfered outline; direct macro photos show near-square 90-deg corners. Modeled single Pin-1 corner chamfer leg=2.0 mm at local (-20,+20) per task 2.0-3.0 mm range and >6-face check, keeping 40x40 outer bbox and clean seat for 1.5 mm front gold triangle.",
            "gold_triangle": "Pin-1 local (-X,+Y) confirmed by SOURCES.md, Mainboard AM4 PIN 1 P006 world bbox (X 58.0..59.6, Y 127.0..128.6) and front/back photos. Legs 1.5 mm (front IHS-side visible surface, SOURCES/prompt 1.5-2.0 mm) and 1.8 mm (pin side, measured ~1.75-1.86 mm on back photo), thickness 0.03 mm each, right-angle vertex 1.30 mm in from both square edges (SOURCES 1.2-1.8 mm).",
            "smd_caps": "Placed 20 rim MLCCs (overall 0.96 x 0.45 x 0.28 mm body+terminals, SOURCES suggested ~1.0 x 0.5 x 0.35 mm) on the exposed narrow green substrate rim around IHS (center offset 19.38 mm, rim spans 19.155..19.605 mm between IHS half-size 18.75 and substrate edge 20.0), local Z -0.28..0 (world 36.62..36.90), verified zero overlap with IHS, substrate and motherboard/socket/cooler via w.check. Delidded photos (_cand/cpu_43.jpg, cpu_40.jpg) show internal MLCCs under IHS too; SOURCES sec.3 explicitly recommends exposed-rim placement to avoid socket P004/P005 interference.",
            "sources_md_reconciliation": "SOURCES.md initial notes give rough eyeball estimates for DataMatrix (~10-11 mm, 16x16) and small text (char height 1.4-1.7 mm, spacing 2.1-2.4 mm). Exact pixel measurement on tpu_5800x_cpu-front.jpg (substrate 670.5 px = 40 mm) proves DataMatrix is 20x20 modules at 6.025 mm overall (101 px, L-finder/clock-track match 1.0) and 7-line block spans y 462..616 = 154 px = 9.19 mm total -> baseline pitch ~1.41 mm and cap height ~0.81 mm (consola size 1.0 gives cap height 0.8167 mm). Exact measured values used and documented.",
        },
    }

    if not checks_passed:
        dump_json(BUILD_JSON, info)
        App.closeDocument(doc.Name)
        os._exit(2)

    # Save target FCStd (only allowed FCStd)
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    doc.save()
    st = os.stat(CPU_FCSTD)
    info["saved"] = True
    info["fcstd_size_bytes"] = st.st_size
    info["total_build_s"] = round(time.time() - t0, 3)
    dump_json(BUILD_JSON, info)
    App.closeDocument(doc.Name)
    os._exit(0)
except Exception:
    try:
        dump_json(BUILD_ERR, {"traceback": traceback.format_exc()})
    except Exception:
        pass
    os._exit(1)
