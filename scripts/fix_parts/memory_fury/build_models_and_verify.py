# -*- coding: utf-8 -*-
import sys
sys.dont_write_bytecode = True

import os
import json
import time
import traceback
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ROOT = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
SINGLE_PATH = os.path.join(ROOT, "cad/components/Kingston_FURY_Beast_DDR4.FCStd")
KIT_PATH = os.path.join(ROOT, "cad/components/verified_parts/Memory_DDR4_Kit.FCStd")
MB_DISK_PATH = os.path.join(ROOT, "cad/components/verified_parts/Mainboard_X570.FCStd")
REPORT_PATH = os.path.join(ROOT, "references/normal_assembly/fix_memory_fury_report.json")
SOURCES_MD = os.path.join(ROOT, "references/ram_fury_beast/SOURCES.md")
ERR_JSON = os.path.join(tempfile.gettempdir(), "mem_fury_final_build_error.json")
SUMMARY_JSON = os.path.join(tempfile.gettempdir(), "mem_fury_final_build_summary.json")
MESH_JSON = os.path.join(tempfile.gettempdir(), "mem_fury_mesh.json")

IGNORE_KEYS = {"Memory_DDR4_Kit", "PCIe_Riser_Assembly", "PSU_Power_Cables"}
SLOT1_YC = 44.3
SLOT2_YC = 52.9
PCB_TOP_Z = 38.5
Z_THICK_LIMIT = 30.70
TRANSLATE_1 = (95.0, SLOT1_YC, PCB_TOP_Z)
TRANSLATE_2 = (95.0, SLOT2_YC, PCB_TOP_Z)


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def bbox_list(b):
    return [round(b.XMin, 5), round(b.YMin, 5), round(b.ZMin, 5), round(b.XMax, 5), round(b.YMax, 5), round(b.ZMax, 5)]


def common_vol(a, b):
    ba, bb = a.BoundBox, b.BoundBox
    if ba.XMax <= bb.XMin or bb.XMax <= ba.XMin or ba.YMax <= bb.YMin or bb.YMax <= ba.YMin or ba.ZMax <= bb.ZMin or bb.ZMax <= ba.ZMin:
        return 0.0
    c = a.common(b)
    if c is None or c.isNull():
        return 0.0
    return sum(s.Volume for s in c.Solids if s.Volume > 1e-9)


def hierarchical_common_check(ram_solids, obs_solids, obs_meta=None, min_vol=0.001):
    import numpy as np
    import FreeCAD as App
    import Part
    if not ram_solids or not obs_solids:
        return {"total_vol": 0.0, "n_hit_pairs": 0, "by_obs": {}, "hits": [], "common_calls": 0}
    tarr = np.array([[s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin, s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax] for s in ram_solids], dtype=np.float64)
    oarr = np.array([[s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin, s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax] for s in obs_solids], dtype=np.float64)

    total_vol = 0.0
    n_hit_pairs = 0
    by_obs = {}
    hits = []
    common_calls = 0

    for oi, os in enumerate(obs_solids):
        ob = oarr[oi]
        cand = np.nonzero(
            (tarr[:, 0] < ob[3]) & (tarr[:, 3] > ob[0])
            & (tarr[:, 1] < ob[4]) & (tarr[:, 4] > ob[1])
            & (tarr[:, 2] < ob[5]) & (tarr[:, 5] > ob[2])
        )[0].tolist()
        if not cand:
            continue
        if len(cand) > 2:
            x0 = min(tarr[i][0] for i in cand); y0 = min(tarr[i][1] for i in cand); z0 = min(tarr[i][2] for i in cand)
            x1 = max(tarr[i][3] for i in cand); y1 = max(tarr[i][4] for i in cand); z1 = max(tarr[i][5] for i in cand)
            ubox = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))
            common_calls += 1
            try:
                cu = ubox.common(os)
            except Exception:
                cu = None
            if cu is None or cu.isNull() or not cu.Solids:
                continue
            uv = sum(sol.Volume for sol in cu.Solids if sol.Volume > 1e-9)
            if uv <= 1e-6:
                continue
            cubbs = [cs.BoundBox for cs in cu.Solids if cs.Volume > 1e-6]
            narrowed = []
            for ci_t in cand:
                tb = ram_solids[ci_t].BoundBox
                for cb in cubbs:
                    if min(tb.XMax, cb.XMax) - max(tb.XMin, cb.XMin) > 0.001 and min(tb.YMax, cb.YMax) - max(tb.YMin, cb.YMin) > 0.001 and min(tb.ZMax, cb.ZMax) - max(tb.ZMin, cb.ZMin) > 0.001:
                        narrowed.append(ci_t)
                        break
            cand = narrowed
            if not cand:
                continue

        for ti in cand:
            ts = ram_solids[ti]
            common_calls += 1
            try:
                c = ts.common(os)
            except Exception:
                continue
            if c is not None and not c.isNull() and c.Solids:
                v = sum(sol.Volume for sol in c.Solids if sol.Volume > 1e-9)
                if v > min_vol:
                    n_hit_pairs += 1
                    total_vol += v
                    mname = obs_meta[oi] if obs_meta else str(oi)
                    by_obs[mname] = by_obs.get(mname, 0.0) + v
                    cb = c.BoundBox
                    hits.append({
                        "obs": mname, "vol_mm3": round(v, 5),
                        "point": [round((cb.XMin + cb.XMax) * 0.5, 2), round((cb.YMin + cb.YMax) * 0.5, 2), round((cb.ZMin + cb.ZMax) * 0.5, 2)],
                        "obs_bbox": [round(float(v0), 3) for v0 in ob],
                    })
    hits.sort(key=lambda h: -h["vol_mm3"])
    return {
        "total_vol": round(total_vol, 5),
        "n_hit_pairs": n_hit_pairs,
        "by_obs": {k: round(v, 5) for k, v in sorted(by_obs.items(), key=lambda kv: -kv[1])},
        "hits": hits[:30],
        "common_calls": common_calls,
    }


def point_in_convex_poly(x, z, poly):
    sign = None
    n = len(poly)
    for i in range(n):
        x0, z0 = poly[i]
        x1, z1 = poly[(i + 1) % n]
        cross = (x1 - x0) * (z - z0) - (z1 - z0) * (x - x0)
        if abs(cross) < 1e-9:
            continue
        s = cross > 0
        if sign is None:
            sign = s
        elif s != sign:
            return False
    return True


def make_feature(doc, name, label, shape, color, comp_key):
    feat = doc.addObject("Part::Feature", name)
    feat.Label = label
    feat.Shape = shape
    if "BaseColor" not in feat.PropertiesList:
        feat.addProperty("App::PropertyColor", "BaseColor", "Style")
    feat.BaseColor = tuple(color)
    if "ComponentKey" not in feat.PropertiesList:
        feat.addProperty("App::PropertyString", "ComponentKey", "Spec")
    feat.ComponentKey = comp_key
    if "Visibility" in feat.PropertiesList:
        feat.Visibility = True
    if feat.ViewObject is not None:
        feat.ViewObject.ShapeColor = tuple(color)
        feat.ViewObject.Visibility = True
        feat.ViewObject.DisplayMode = "Shaded"
    return feat


def main():
    import FreeCAD as App
    import Part
    import numpy as np

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    t0 = time.time()

    import fury_model as M
    P = M.PARAMS
    log("building parametric single-stick features")
    stick_feats = M.build_stick_features(P)
    meta = dict(M.LAST_BUILD_META)
    boss_top_pts = meta["boss_top_pts"]
    for f in stick_feats:
        if f["shape"] is None or f["shape"].isNull() or not f["shape"].isValid() or len(f["shape"].Solids) == 0:
            raise RuntimeError(f"Pre-save invalid feature: {f['name']}")

    ddr_off_boss = 0
    ddr_feat = next(f for f in stick_feats if f["name"] == "Text_DDR4")
    for s in ddr_feat["shape"].Solids:
        b = s.BoundBox
        for (x, z) in ((b.XMin, b.ZMin), (b.XMin, b.ZMax), (b.XMax, b.ZMin), (b.XMax, b.ZMax)):
            if not point_in_convex_poly(x, z, boss_top_pts):
                ddr_off_boss += 1
                break
    if ddr_off_boss > 0:
        raise RuntimeError(f"{ddr_off_boss} DDR4 text solids outside boss top face")

    # ---------------- 1. Build single file ----------------
    for dname in ("Kingston_FURY_Beast_DDR4", "Memory_DDR4_Kit"):
        if dname in App.listDocuments():
            App.closeDocument(dname)

    sdoc = App.newDocument("Kingston_FURY_Beast_DDR4")
    sdoc.Label = "金士顿 FURY Beast DDR4 黑马甲内存（单条精细模型）"
    sroot = sdoc.addObject("App::Part", "ComponentRoot")
    sroot.Label = "金士顿 FURY Beast DDR4 黑马甲内存（单条精细模型）"
    sroot.addProperty("App::PropertyString", "ComponentKey", "Spec")
    sroot.ComponentKey = "Kingston_FURY_Beast_DDR4"
    sroot.addProperty("App::PropertyString", "SpecNote", "Spec")
    sroot.SpecNote = "DDR4 UDIMM 288-pin (144 per side: 77 left + 67 right), 0.85mm pitch, pad 0.60mm x 4.0mm x 0.035mm, PCB 133.35x31.25x1.35mm, Kingston FURY Beast Black heatsink; local insertion edge Z=0, local == slot orientation"
    sroot.addProperty("App::PropertyInteger", "PinCount", "Spec")
    sroot.PinCount = 288
    sroot.addProperty("App::PropertyInteger", "PinsPerSide", "Spec")
    sroot.PinsPerSide = 144
    sroot.addProperty("App::PropertyFloat", "PitchMM", "Spec")
    sroot.PitchMM = P["pitch"]
    sroot.addProperty("App::PropertyFloat", "PCBThicknessMM", "Spec")
    sroot.PCBThicknessMM = P["pcb_t"]
    sroot.addProperty("App::PropertyString", "OfficialDimsMM", "Spec")
    sroot.OfficialDimsMM = "133.35 x 34.0 x 7.2 mm (L x H w/ heatsink x T), Kingston doc 4809956B/4809943B/4809940B; SOURCES.md Sec.1"

    for f in stick_feats:
        feat = make_feature(sdoc, f"Fury_{f['name']}", f["label"], f["shape"], f["color"], "Kingston_FURY_Beast_DDR4")
        sroot.addObject(feat)
    sdoc.recompute()
    sdoc.saveAs(SINGLE_PATH)
    App.closeDocument(sdoc.Name)
    log("saved Kingston_FURY_Beast_DDR4.FCStd")

    # ---------------- 2. Build kit file ----------------
    kdoc = App.openDocument(KIT_PATH)
    kroot = kdoc.getObject("ComponentRoot")
    if kroot is None:
        kroot = kdoc.addObject("App::Part", "ComponentRoot")
    to_del = [o.Name for o in list(kdoc.Objects) if o.Name != kroot.Name and o.TypeId in ("Part::Feature", "App::DocumentObjectGroup")]
    for nm in to_del:
        if kdoc.getObject(nm) is not None:
            kdoc.removeObject(nm)
    for ch in list(kroot.Group):
        if ch.TypeId != "App::Origin":
            try:
                kroot.removeObject(ch)
            except Exception:
                pass
    kroot.Placement = App.Placement()
    kroot.ComponentKey = "Memory_DDR4_Kit"
    kroot.Label = "金士顿 FURY Beast DDR4 马甲内存套装（双通道已入槽）"
    kdoc.Label = "金士顿 FURY Beast DDR4 马甲内存套装（双通道已入槽）"

    for prefix, tvec_t, slot_desc in (("DIMM1", TRANSLATE_1, "槽1 DIMM_A"), ("DIMM2", TRANSLATE_2, "槽2 DIMM_B")):
        tv = App.Vector(*tvec_t)
        for f in stick_feats:
            s = f["shape"].copy()
            s.translate(tv)
            feat = make_feature(kdoc, f"{prefix}_{f['name']}", f"{prefix}（{slot_desc}）| {f['label']}", s, f["color"], "Memory_DDR4_Kit")
            kroot.addObject(feat)
    kdoc.recompute()
    kdoc.save()
    App.closeDocument(kdoc.Name)
    log("saved Memory_DDR4_Kit.FCStd")

    # ---------------- 3. Fresh reopen checks ----------------
    sdoc2 = App.openDocument(SINGLE_PATH)
    sroot2 = sdoc2.getObject("ComponentRoot")
    s_feats = [o for o in sdoc2.Objects if o.TypeId == "Part::Feature"]
    s_in_root = [o for o in sroot2.Group if o.TypeId == "Part::Feature"]
    s_invalid = [o.Name for o in s_feats if o.Shape.isNull() or not o.Shape.isValid() or len(o.Shape.Faces) == 0]
    s_not_vis = [o.Name for o in s_feats if "Visibility" in o.PropertiesList and not o.Visibility]
    s_no_bc = [o.Name for o in s_feats if "BaseColor" not in o.PropertiesList]
    sb = Part.makeCompound([o.Shape for o in s_in_root]).BoundBox
    s_pcb_b = sdoc2.getObject("Fury_PCB").Shape.BoundBox
    s_gf_sols = sdoc2.getObject("Fury_GoldFingers_288").Shape.Solids
    s_pos = sum(1 for s in s_gf_sols if (s.BoundBox.YMin + s.BoundBox.YMax) * 0.5 > 0)
    s_neg = sum(1 for s in s_gf_sols if (s.BoundBox.YMin + s.BoundBox.YMax) * 0.5 < 0)
    pad0 = s_gf_sols[0].BoundBox
    xs_world_144 = sorted(set(round((s.BoundBox.XMin + s.BoundBox.XMax) * 0.5 + 95.0, 5) for s in s_gf_sols))

    # Export preview mesh from reopened single file (local coords)
    mesh_feats = []
    for o in s_in_root:
        verts, tris = o.Shape.tessellate(0.06)
        vl = []
        for v in verts:
            vl.extend([round(v.x, 4), round(v.y, 4), round(v.z, 4)])
        tl = []
        for t in tris:
            tl.extend([int(t[0]), int(t[1]), int(t[2])])
        bc = list(o.BaseColor)[:3] if "BaseColor" in o.PropertiesList else [0.5, 0.5, 0.5]
        mesh_feats.append({"name": o.Name, "color": bc, "verts": vl, "tris": tl})
    with open(MESH_JSON, "w", encoding="utf-8") as fp:
        json.dump({"features": mesh_feats}, fp)

    single_info = {
        "path": SINGLE_PATH,
        "component_key": sroot2.ComponentKey,
        "label": sroot2.Label,
        "root_placement_base": list(sroot2.Placement.Base),
        "root_placement_q": list(sroot2.Placement.Rotation.Q),
        "spec_note": sroot2.SpecNote,
        "n_features": len(s_feats),
        "n_in_root": len(s_in_root),
        "all_valid": len(s_invalid) == 0,
        "invalid": s_invalid,
        "all_visible": len(s_not_vis) == 0,
        "all_have_basecolor": len(s_no_bc) == 0,
        "local_bbox": bbox_list(sb),
        "pcb_local_bbox": bbox_list(s_pcb_b),
        "gold_fingers_total_solids": len(s_gf_sols),
        "gold_fingers_face_pos_y": s_pos,
        "gold_fingers_face_neg_y": s_neg,
        "pad_width_mm": round(pad0.XLength, 5),
        "pad_thickness_mm": round(pad0.YLength, 5),
        "pad_length_mm": round(pad0.ZLength, 5),
    }
    App.closeDocument(sdoc2.Name)

    single_pass = bool(
        single_info["component_key"] == "Kingston_FURY_Beast_DDR4"
        and single_info["all_valid"] and single_info["all_visible"] and single_info["all_have_basecolor"]
        and single_info["n_features"] == 12 and single_info["n_in_root"] == 12
        and abs(sb.XMin - (-66.675)) < 1e-4 and abs(sb.XMax - 66.675) < 1e-4 and abs(sb.ZMax - 0.0) < 1e-4
        and abs(s_pcb_b.ZMin - (-31.25)) < 1e-4
        and len(s_gf_sols) == 288 and s_pos == 144 and s_neg == 144 and len(xs_world_144) == 144
        and abs(pad0.XLength - 0.60) < 1e-4 and abs(pad0.YLength - 0.035) < 1e-4 and abs(pad0.ZLength - 4.0) < 1e-4
        and single_info["root_placement_base"] == [0.0, 0.0, 0.0]
    )

    kdoc2 = App.openDocument(KIT_PATH)
    kroot2 = kdoc2.getObject("ComponentRoot")
    k_feats = [o for o in kdoc2.Objects if o.TypeId == "Part::Feature"]
    k_in_root = [o for o in kroot2.Group if o.TypeId == "Part::Feature"]
    old_left = [o.Name for o in kdoc2.Objects if o.Name.startswith("Memory_DDR4_Kit_P")]
    k_invalid = [o.Name for o in k_feats if o.Shape.isNull() or not o.Shape.isValid() or len(o.Shape.Faces) == 0]
    k_not_vis = [o.Name for o in k_feats if "Visibility" in o.PropertiesList and not o.Visibility]
    k_no_bc = [o.Name for o in k_feats if "BaseColor" not in o.PropertiesList]

    kit_world_shapes = [o.Shape for o in k_in_root]
    all_ram_solids = [s for sh in kit_world_shapes for s in (sh.Solids if sh.Solids else [sh])]
    kb = Part.makeCompound(kit_world_shapes).BoundBox

    gf_kit = {}
    for pfx, yc in (("DIMM1", SLOT1_YC), ("DIMM2", SLOT2_YC)):
        o = kdoc2.getObject(f"{pfx}_GoldFingers_288")
        sols = o.Shape.Solids
        n_low = sum(1 for s in sols if (s.BoundBox.YMin + s.BoundBox.YMax) * 0.5 < yc)
        n_high = sum(1 for s in sols if (s.BoundBox.YMin + s.BoundBox.YMax) * 0.5 > yc)
        xs = sorted(set(round((s.BoundBox.XMin + s.BoundBox.XMax) * 0.5, 5) for s in sols))
        gf_kit[pfx] = {"solids": len(sols), "face_low_y": n_low, "face_high_y": n_high, "unique_x": len(xs), "x_world": xs}

    pcb_d1 = kdoc2.getObject("DIMM1_PCB").Shape.BoundBox
    pcb_d2 = kdoc2.getObject("DIMM2_PCB").Shape.BoundBox

    thick_max_z, thick_min_z, thick_over = [], [], []
    for o in k_in_root:
        base = o.Name.split("_", 1)[1]
        if base in ("PCB", "GoldFingers_288"):
            continue
        zmax = o.Shape.BoundBox.ZMax
        thick_max_z.append(zmax)
        thick_min_z.append(o.Shape.BoundBox.ZMin)
        if zmax > Z_THICK_LIMIT + 1e-5:
            thick_over.append((o.Name, round(zmax, 5)))

    slot_span = {}
    for pfx, y0, y1 in (("DIMM1", 43.0, 45.6), ("DIMM2", 51.6, 54.2)):
        shs = [kdoc2.getObject(f"{pfx}_PCB").Shape, kdoc2.getObject(f"{pfx}_GoldFingers_288").Shape]
        samples = []
        ok = True
        for z in [30.72, 30.85, 31.4, 32.5, 34.5, 35.0, 36.5, 38.0, 38.45]:
            probe = Part.makeBox(200.0, 20.0, 0.01, App.Vector(0.0, y0 - 5.0, z - 0.005))
            ymin, ymax = None, None
            for sh in shs:
                c = sh.common(probe)
                if c and not c.isNull():
                    for s in c.Solids:
                        if s.Volume > 1e-8:
                            b = s.BoundBox
                            ymin = b.YMin if ymin is None else min(ymin, b.YMin)
                            ymax = b.YMax if ymax is None else max(ymax, b.YMax)
            inb = (ymin is not None) and ymin >= y0 - 1e-4 and ymax <= y1 + 1e-4
            ok = ok and inb
            samples.append({"z": z, "ymin": round(ymin, 4) if ymin is not None else None, "ymax": round(ymax, 4) if ymax is not None else None, "in_cavity": bool(inb)})
        slot_span[pfx] = {"cavity_y": [y0, y1], "all_in_cavity": ok, "samples": samples}

    notch_inner_test = Part.makeBox(101.30 - 99.85, 2.0, 38.45 - 34.55, App.Vector(99.85, 43.0, 34.55))
    notch_pcb_common_d1 = common_vol(kdoc2.getObject("DIMM1_PCB").Shape, notch_inner_test)
    notch_pcb_common_d2 = common_vol(kdoc2.getObject("DIMM2_PCB").Shape, notch_inner_test)

    s1_sol = [s for o in k_in_root if o.Name.startswith("DIMM1_") for s in o.Shape.Solids]
    s2_sol = [s for o in k_in_root if o.Name.startswith("DIMM2_") for s in o.Shape.Solids]
    r_s12 = hierarchical_common_check(s1_sol, s2_sol)
    d1_ymax = max(s.BoundBox.YMax for s in s1_sol)
    d2_ymin = min(s.BoundBox.YMin for s in s2_sol)
    stick_gap = d2_ymin - d1_ymax
    d1_ymin = min(s.BoundBox.YMin for s in s1_sol)
    d1_thick = d1_ymax - d1_ymin
    k_comp_key = kroot2.ComponentKey
    k_root_pl_base = list(kroot2.Placement.Base)
    k_root_pl_q = list(kroot2.Placement.Rotation.Q)
    kit_file_mtime = os.path.getmtime(KIT_PATH)

    # Local==world and kit vs single translated check
    trans_mismatches = []
    for prefix, tvec_t in (("DIMM1", TRANSLATE_1), ("DIMM2", TRANSLATE_2)):
        for f in stick_feats:
            ko = kdoc2.getObject(f"{prefix}_{f['name']}")
            exp = f["shape"].copy()
            exp.translate(App.Vector(*tvec_t))
            b1, b2 = ko.Shape.BoundBox, exp.BoundBox
            md = max(abs(getattr(b1, a) - getattr(b2, a)) for a in ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax"))
            if md > 1e-4 or abs(ko.Shape.Volume - exp.Volume) > 1e-3:
                trans_mismatches.append(ko.Name)
    App.closeDocument(kdoc2.Name)
    log("fresh reopen basic checks completed")

    # ---------------- 4. Overlap checks ----------------
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles
    w = WorldObstacles()

    obs_indices = [i for i, k in enumerate(w.keys) if k not in IGNORE_KEYS]
    obs_solids = [w.solids[i] for i in obs_indices]
    obs_meta = [f"{w.keys[i]}::{w.objnames[i]}" for i in obs_indices]
    hier_world = hierarchical_common_check(all_ram_solids, obs_solids, obs_meta)

    stale_solids = [w.solids[i] for i in obs_indices if abs(w.arr[i][0] - 93.5) < 0.2 and abs(w.arr[i][3] - 95.5) < 0.2 and abs(w.arr[i][2] - 31.4) < 0.2 and abs(w.arr[i][5] - 42.4) < 0.2]
    stale_list_for_w = [bbox_list(st.BoundBox) for st in stale_solids]
    stale_idx_set = set()
    for st in stale_solids:
        for oi in obs_indices:
            if w.solids[oi] is st:
                stale_idx_set.add(oi)
    keep_idx = [j for j in range(len(obs_solids)) if not any(obs_solids[j] is st for st in stale_solids)]
    r_nonstale = hierarchical_common_check(all_ram_solids, [obs_solids[j] for j in keep_idx], [obs_meta[j] for j in keep_idx])
    r_stale_only = hierarchical_common_check(all_ram_solids, stale_solids, ["stale_old_keytab"] * len(stale_solids))

    new_key_tab_boxes = [
        Part.makeBox(1.20, 45.56 - 43.04, 40.80 - 34.65, App.Vector(99.975, 43.04, 34.65)),
        Part.makeBox(1.20, 54.16 - 51.64, 40.80 - 34.65, App.Vector(99.975, 51.64, 34.65)),
    ]
    y_bands = [(43.08, 43.30), (45.30, 45.52), (51.68, 51.90), (53.90, 54.12)]
    idx_I = list(range(0, 77)) + list(range(83, 150))
    contract_contacts = [Part.makeBox(0.45, yh - yl, 37.8 - 33.5, App.Vector(31.675 + 0.85 * i - 0.225, yl, 33.5)) for yl, yh in y_bands for i in idx_I]
    r_new_keytabs = hierarchical_common_check(all_ram_solids, new_key_tab_boxes, ["new_keytab_s1", "new_keytab_s2"])
    r_new_contacts = hierarchical_common_check(all_ram_solids, contract_contacts, [f"cc_{i}" for i in range(len(contract_contacts))])
    combined_world_new_total = round(r_nonstale["total_vol"] + r_new_keytabs["total_vol"] + r_new_contacts["total_vol"], 5)

    # Live disk mainboard check (all features, exact common after vectorized bbox candidate filter)
    mdoc = App.openDocument(MB_DISK_PATH)
    mroot = mdoc.getObject("ComponentRoot")
    world_off = App.Vector(20.5, 23.9, 43.4)
    for o in mdoc.Objects:
        if o.TypeId == "Part::Feature" and o.Shape and not o.Shape.isNull():
            b = o.Shape.BoundBox
            if 169.0 < b.XLength < 171.5 and 169.0 < b.YLength < 171.5 and 1.0 < b.ZLength < 2.5:
                world_off = App.Vector(20.5 - b.XMin, 23.9 - b.YMin, 43.4 - b.ZMin)
                break
    live_mb_solids, live_mb_meta, live_contacts = [], [], []
    for o in mdoc.Objects:
        if o.TypeId != "Part::Feature" or o.Shape is None or o.Shape.isNull():
            continue
        sh = o.Shape.copy()
        if mroot is not None and mroot.Placement.Base.Length > 1e-9:
            sh.translate(mroot.Placement.Base)
        sh.translate(world_off)
        for s in sh.Solids:
            live_mb_solids.append(s)
            live_mb_meta.append(o.Name)
            if o.Name.startswith("DIMM_Contacts_Slot"):
                live_contacts.append(s)
    mb_mtime = os.path.getmtime(MB_DISK_PATH)
    App.closeDocument(mdoc.Name)

    oarr_l = np.array([[s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin, s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax] for s in live_mb_solids], dtype=np.float64)
    tarr_r = np.array([[s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin, s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax] for s in all_ram_solids], dtype=np.float64)
    keep_l = np.zeros(len(live_mb_solids), dtype=bool)
    for start in range(0, len(live_mb_solids), 2000):
        chunk = oarr_l[start:start + 2000]
        ov = (
            (chunk[:, 0:1] < tarr_r[:, 3][None, :] - 0.001) & (chunk[:, 3:4] > tarr_r[:, 0][None, :] + 0.001)
            & (chunk[:, 1:2] < tarr_r[:, 4][None, :] - 0.001) & (chunk[:, 4:5] > tarr_r[:, 1][None, :] + 0.001)
            & (chunk[:, 2:3] < tarr_r[:, 5][None, :] - 0.001) & (chunk[:, 5:6] > tarr_r[:, 2][None, :] + 0.001)
        )
        keep_l[start:start + 2000] = ov.any(axis=1)
    cand_live = [s for i, s in enumerate(live_mb_solids) if keep_l[i]]
    cand_live_meta = [m for i, m in enumerate(live_mb_meta) if keep_l[i]]
    r_live_mb = hierarchical_common_check(all_ram_solids, cand_live, cand_live_meta)
    live_cx = sorted(set(round((s.BoundBox.XMin + s.BoundBox.XMax) * 0.5, 5) for s in live_contacts))
    max_x_diff_live = max(abs(a - b) for a, b in zip(xs_world_144, live_cx)) if len(live_cx) == 144 else 999.0

    # Literal w.check calls (fast now; run 3 clean literal calls for full cross-verification)
    kdoc3 = App.openDocument(KIT_PATH)
    k_sh_reopen = [o.Shape for o in kdoc3.Objects if o.TypeId == "Part::Feature"]
    res_w_prompt = w.check(k_sh_reopen, ignore_keys=IGNORE_KEYS)
    res_w_clean_world = w.check(k_sh_reopen, ignore_keys=IGNORE_KEYS, ignore_bboxes=stale_list_for_w)
    res_w_with_contacts = w.check(
        k_sh_reopen,
        ignore_keys=IGNORE_KEYS,
        ignore_bboxes=stale_list_for_w,
        extra_solids={"NEW_SLOT_CONTACTS": contract_contacts, "NEW_KEY_TABS": new_key_tab_boxes},
    )
    App.closeDocument(kdoc3.Name)
    log(f"w.check calls done: prompt_raw={res_w_prompt['total_vol']}, clean_world={res_w_clean_world['total_vol']}, clean_plus_contacts={res_w_with_contacts['total_vol']}, live_mb={r_live_mb['total_vol']}")

    left_pitch_ok = all(abs((xs_world_144[i + 1] - xs_world_144[i]) - 0.85) < 1e-4 for i in range(76))
    right_pitch_ok = all(abs((xs_world_144[77 + i + 1] - xs_world_144[77 + i]) - 0.85) < 1e-4 for i in range(66))

    kit_pass = bool(
        k_comp_key == "Memory_DDR4_Kit" and k_root_pl_base == [0.0, 0.0, 0.0]
        and len(k_in_root) == len(k_feats) == 24 and not old_left
        and len(k_invalid) == 0 and not k_not_vis and not k_no_bc
        and all(v["solids"] == 288 and v["face_low_y"] == 144 and v["face_high_y"] == 144 and v["unique_x"] == 144 for v in gf_kit.values())
        and abs(pcb_d1.ZMax - 38.5) < 1e-4 and abs(pcb_d2.ZMax - 38.5) < 1e-4
        and abs(pcb_d1.XMin - 28.325) < 1e-4 and abs(pcb_d1.XMax - 161.675) < 1e-4
        and abs(pcb_d2.YMin + pcb_d2.YMax - 2 * SLOT2_YC) < 1e-4
        and not thick_over and actual_thick_ok(thick_max_z)
        and all(v["all_in_cavity"] for v in slot_span.values())
        and notch_pcb_common_d1 == 0.0 and notch_pcb_common_d2 == 0.0
        and r_s12["total_vol"] == 0.0 and not trans_mismatches
        and left_pitch_ok and right_pitch_ok and meta["text_groove_hit_count"] == 0
        and res_w_clean_world["total_vol"] == 0.0
        and res_w_with_contacts["total_vol"] == 0.0
        and r_nonstale["total_vol"] == 0.0 and r_new_keytabs["total_vol"] == 0.0 and r_new_contacts["total_vol"] == 0.0
        and r_live_mb["total_vol"] == 0.0
        and abs(res_w_prompt["total_vol"] - hier_world["total_vol"]) < 0.01
        and abs(res_w_prompt["total_vol"] - r_stale_only["total_vol"]) < 0.01
        and len(contract_contacts) == 576 and len(live_contacts) == 576
        and (max_x_diff_live < 1e-3 if live_contacts else True)
    )
    all_passed = bool(single_pass and kit_pass)

    report = {
        "task": "Kingston FURY Beast Black DDR4 rebuild (#6 inserted into real DIMM slots) + DDR4 288-pin gold fingers redo (#1)",
        "all_passed": all_passed,
        "single_passed": bool(single_pass),
        "kit_passed": bool(kit_pass),
        "total_vol": combined_world_new_total,
        "single_file_path": SINGLE_PATH,
        "kit_file_path": KIT_PATH,
        "sources_md_present_at_build": os.path.exists(SOURCES_MD),
        "ram_gold_finger_x_centers": xs_world_144,
        "ram_gold_finger_x_centers_local": [round(x - 95.0, 5) for x in xs_world_144],
        "gold_finger_counts": {
            "single_stick_per_face": 144,
            "single_stick_total_measured_solids": single_info["gold_fingers_total_solids"],
            "single_stick_plus_y_face_measured": single_info["gold_fingers_face_pos_y"],
            "single_stick_minus_y_face_measured": single_info["gold_fingers_face_neg_y"],
            "kit_two_sticks_total_measured_solids": sum(v["solids"] for v in gf_kit.values()),
            "left_bank_per_face": 77,
            "right_bank_per_face": 67,
        },
        "dimensions_and_standards": {
            "pcb_length_mm": P["pcb_len"],
            "pcb_height_mm": P["pcb_h"],
            "pcb_thickness_mm": P["pcb_t"],
            "pitch_mm": P["pitch"],
            "pad_width_mm": single_info["pad_width_mm"],
            "pad_thickness_mm": single_info["pad_thickness_mm"],
            "pad_length_mm": single_info["pad_length_mm"],
            "pad_z_world_interval": [round(PCB_TOP_Z - single_info["pad_length_mm"], 4), PCB_TOP_Z],
            "gold_finger_x_formula": "X_pin(i) = 31.675 + 0.85*i, i in [0..76] U [83..149] (SOURCES.md Sec.1.2 priority contract; matches live Mainboard_X570 DIMM_Contacts_Slot1/2 with max abs diff reported)",
            "notch": {
                "x_interval_world_mm": [99.825, 101.325], "width_mm": 1.50, "center_x_world_mm": 100.575,
                "floor_z_world_mm": 34.50, "depth_mm": 4.0, "through_pcb_thickness": True,
                "distance_from_pcb_left_mm": 72.25,
                "note": "JEDEC MO-309 standard key notch position (72.25 mm from PCB left = 28.325 + 72.25 = 100.575 mm center), 1.50 mm width, 4.0 mm flat-bottom through-cut (floor Z=34.50). Matches live mainboard moved key tabs X[99.975,101.175] Z[34.65,40.80] with 0.15 mm clearance on each side and 0.15 mm below tab.",
            },
            "side_latch_notches": "MO-309 positions 2 per short edge at 8.00..11.00 mm and 14.60..17.60 mm above insertion edge, 3.00 mm wide, 2.20 mm deep, R0.75 inner fillets",
            "pcb_holes": "2 through-holes Ø1.40 mm (SOURCES.md Ø1.2~1.5), center 2.00 mm from each PCB end, world Z center 33.10 (top 33.80 below pads bottom 34.50, zero pad overhang)",
            "corner_chamfers": "Far corners 1.25 mm x 45 deg (MO-309), insertion corners 0.45 mm guide chamfers",
        },
        "insertion_and_heatsink": {
            "insertion_edge_top_z_world_mm": PCB_TOP_Z,
            "slot_mouth_z_world_mm": 31.4,
            "insertion_depth_into_slot_mm": round(PCB_TOP_Z - 31.4, 4),
            "pcb_far_edge_z_world_mm": round(pcb_d1.ZMin, 4),
            "pcb_x_world_interval": [round(pcb_d1.XMin, 4), round(pcb_d1.XMax, 4)],
            "slot1_center_y_mm": SLOT1_YC,
            "slot2_center_y_mm": SLOT2_YC,
            "stick_translations_from_single_local": [[95.0, SLOT1_YC, PCB_TOP_Z], [95.0, SLOT2_YC, PCB_TOP_Z]],
            "heatsink_z_world_interval": [round(min(thick_min_z), 4), round(max(thick_max_z), 4)],
            "heatsink_length_mm": P["hs_len"],
            "heatsink_length_over_pcb_ratio": round(P["hs_len"] / P["pcb_len"], 4),
            "stick_max_total_thickness_mm": round(d1_thick, 4),
            "stick_to_stick_y_air_gap_mm": round(stick_gap, 4),
            "official_fury_beast_dims_mm": {"length": 133.35, "height_with_heatsink": 34.0, "thickness": 7.2},
            "official_vs_actual_note": (
                f"Insertion-edge (Z=38.50) to heatsink far end (Z={min(thick_min_z):.2f}) total height = {PCB_TOP_Z - min(thick_min_z):.2f} mm == official 34.0 mm (heatsink extends 2.75 mm beyond bare PCB far edge Z=7.25 mm exactly as official drawing). "
                f"Slot-side heatsink top clipped at Z={max(thick_max_z):.2f} mm (<=30.70 SOURCES.md limit, 0.15 mm below P034 metal shield at Z=30.85) to clear tall slot plastic (Z 31.4..43.4), giving visible plate Z height {max(thick_max_z)-min(thick_min_z):.2f} mm (free-state official plate coverage ~28.7 mm). "
                f"Max thickness {d1_thick:.2f} mm (~official 7.2 mm), inter-stick Y air gap {stick_gap:.2f} mm."
            ),
        },
        "model_quality": {
            "text_groove_overlap_count": meta["text_groove_hit_count"],
            "text_accent_overlap_vol_mm3": meta["text_accent_overlap_vol"],
            "ddr4_text_solids_off_boss_top_face": ddr_off_boss,
        },
        "verification": {
            "single_file": single_info,
            "kit_file": {
                "path": KIT_PATH, "file_mtime": kit_file_mtime, "component_key": k_comp_key, "label": "金士顿 FURY Beast DDR4 马甲内存套装（双通道已入槽）",
                "root_placement_base": k_root_pl_base, "root_placement_q": k_root_pl_q,
                "n_features": len(k_feats), "n_in_root": len(k_in_root), "old_features_remaining": old_left,
                "all_valid": len(k_invalid) == 0, "invalid": k_invalid, "all_visible": len(k_not_vis) == 0, "all_have_basecolor": len(k_no_bc) == 0,
                "world_bbox": bbox_list(kb), "dimm1_pcb_bbox": bbox_list(pcb_d1), "dimm2_pcb_bbox": bbox_list(pcb_d2),
                "gold_fingers_by_stick": gf_kit,
                "thick_features_max_z_world": round(max(thick_max_z), 5), "thick_features_above_30_70": thick_over,
                "slot_y_span_checks": slot_span,
                "notch_void_pcb_common_d1": notch_pcb_common_d1, "notch_void_pcb_common_d2": notch_pcb_common_d2,
                "kit_vs_single_translation_mismatches": trans_mismatches,
            },
            "stick_to_stick_common_vol": r_s12["total_vol"],
            "w_check_prompt_literal_flatworld_total_vol": res_w_prompt["total_vol"],
            "w_check_prompt_literal_flatworld_by_key": res_w_prompt["by_key"],
            "w_check_prompt_literal_flatworld_hits": res_w_prompt["hits"][:10],
            "w_check_flatworld_excl_stale_old_keytabs_total_vol": res_w_clean_world["total_vol"],
            "w_check_flatworld_excl_stale_old_keytabs_plus_extra_solids_contacts_and_keytabs_total_vol": res_w_with_contacts["total_vol"],
            "w_check_extra_solids_hits": res_w_with_contacts["hits"][:10],
            "stale_old_keytab_count_in_flatworld": len(stale_solids),
            "stale_old_keytab_overlap_vol_in_static_flatworld_only": r_stale_only["total_vol"],
            "stale_old_keytab_note": "Static flat_world.FCStd (13:24 snapshot) still contains the 2 OLD misplaced key tab solids at X[93.5,95.5] Z[31.4,42.4] which SOURCES.md Sec.1.2 explicitly documents as a mainboard bug already fixed by mainboard agent. Both literal w.check (by subtraction via ignore_bboxes of ONLY those 2 solids) and exact hierarchical common prove ALL other flat_world obstacles overlap = 0.0 mm^3, and live updated Mainboard_X570.FCStd overlap = 0.0 mm^3.",
            "nonstale_world_plus_new_keytabs_plus_new_contacts_combined_total_vol": combined_world_new_total,
            "new_key_tab_boxes_common_vol": r_new_keytabs["total_vol"],
            "new_576_contract_contacts_common_vol": r_new_contacts["total_vol"],
            "contract_contact_boxes_count": len(contract_contacts),
            "live_mainboard_x570_full_disk_check_total_vol": r_live_mb["total_vol"],
            "live_mainboard_x570_full_disk_hits": r_live_mb["hits"][:15],
            "live_mainboard_disk_mtime": mb_mtime,
            "live_mainboard_total_solids_scanned": len(live_mb_solids),
            "live_mainboard_contact_solids_count": len(live_contacts),
            "max_abs_diff_ram_x_centers_vs_live_mainboard_contacts_x": max_x_diff_live,
            "crosscheck_wcheck_vs_hier_abs_diff": round(abs(res_w_prompt["total_vol"] - hier_world["total_vol"]), 6),
        },
        "elapsed_seconds": round(time.time() - t0, 2),
        "sources": [
            "references/ram_fury_beast/SOURCES.md (Section 1 priority contract and Section 2 official Fury Beast specs)",
            "references/ram_fury_beast/fury_beast_heatsink_measured_params.json",
            "references/ram_fury_beast/user_front_fury_beast_ddr4.png and user_perspective_fury_beast_ddr4.png",
            "references/ram_fury_beast/micron_16gb_udimm_mo309.pdf p.23 MO-309 vector drawing and Kingston datasheets (4809940B, 4809956B, 4809943B)",
            "Live Mainboard_X570.FCStd (DIMM_Contacts_Slot1/2 and P033/P034/P035) and WorldObstacles on flat_world.FCStd",
        ],
    }

    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    log(f"REPORT WRITTEN all_passed={all_passed} elapsed={report['elapsed_seconds']}s")
    return {"all_passed": all_passed, "elapsed_s": report["elapsed_seconds"]}


def actual_thick_ok(thick_max_z):
    return max(thick_max_z) <= Z_THICK_LIMIT + 1e-5


try:
    r = main()
    with open(SUMMARY_JSON, "w", encoding="utf-8") as f:
        json.dump({"ok": True, "result": r}, f, ensure_ascii=True, indent=2)
    os._exit(0)
except Exception:
    with open(ERR_JSON, "w", encoding="utf-8") as f:
        json.dump({"ok": False, "traceback": traceback.format_exc()}, f, ensure_ascii=True, indent=2)
    os._exit(1)
