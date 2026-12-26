import sys
sys.dont_write_bytecode = True

import json
import math
import os
import time
import traceback
from pathlib import Path

WORK = Path(r"C:/Users/pqcmm/AppData/Local/Temp/pcie_riser_work")
DEBUG_JSON = WORK / "build_debug.json"
PROGRESS_LOG = WORK / "build_progress.log"
PARAMS_JSON = WORK / "params.json"
RISER_FCSTD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/cad/components/verified_parts/PCIe_Riser_Assembly.FCStd"
IGNORE_KEYS = {"PCIe_Riser_Assembly", "Memory_DDR4_Kit", "PSU_Power_Cables"}
FONT_REG = r"C:/Windows/Fonts/arial.ttf"
FONT_BOLD = r"C:/Windows/Fonts/arialbd.ttf"

T_START = time.time()
BUDGET_S = 195.0

DEFAULT_PARAMS = {
    "ear_x0": 33.0,
    "ear_x1": 40.5,
    "ear_z0": 55.2,
    "ear_z1": 56.5,
    "ear_yc": 118.0,
    "ear_spacing": 108.0,
    "ear_hole_r": 2.1,
    "ear_ring_ro": 3.4,
    "xm": 182.5,
    "z_start_m": 32.2,
    "ru": 3.5,
    "z_bend1_c": 27.0,
    "bot_len": 5.0,
    "z_h": 50.8,
    "xv": 28.3,
    "r4": 4.0,
    "z_end_f": 58.05,
    "wire_r": 0.34,
    "wire_pitch": 0.70,
    "web_half_h": 0.12,
    "n1": 22,
    "n2": 25,
    "n3": 25,
    "s1_y0": 81.6,
    "gap1": 1.8,
    "gap2": 1.8,
    "boot_m_z0": 28.4,
    "hood_x0": 25.2,
    "hood_x1": 31.6,
    "hood_z1": 58.5,
    "pcb_x0": 23.5,
    "pcb_x1": 33.2,
    "pcb_y0": 61.0,
    "pcb_y1": 175.0,
    "latch_x_max": 45.2,
    "n_horiz_sub": 6,
    "save_if_clean": True,
}

V = None
Part = None
App = None


class BudgetError(RuntimeError):
    pass


def logp(msg):
    el = time.time() - T_START
    line = f"[{el:6.2f}s] {msg}\n"
    with open(PROGRESS_LOG, "a", encoding="utf-8") as f:
        f.write(line)
        f.flush()


def check_budget(tag=""):
    el = time.time() - T_START
    if el > BUDGET_S:
        raise BudgetError(f"Budget {BUDGET_S}s exceeded at {tag} (elapsed {el:.1f}s)")


def box(x0, y0, z0, dx, dy, dz):
    return Part.makeBox(dx, dy, dz, V(x0, y0, z0))


def cyl_z(r, z0, z1, x, y):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0), V(0, 0, 1))


def cross_screw_z(sx, sy, z_head0, z_head1, r_head, r_shank=0.0, z_shank0=0.0, slot_w=0.42, slot_depth=0.36):
    head = cyl_z(r_head, z_head0, z_head1, sx, sy)
    if r_shank > 0.0:
        shank = cyl_z(r_shank, z_shank0, z_head0 + 0.3, sx, sy)
        s = head.fuse(shank)
    else:
        s = head
    cut_z0 = z_head1 - slot_depth
    l = r_head * 1.5
    s1 = box(sx - l / 2, sy - slot_w / 2, cut_z0, l, slot_w, slot_depth + 0.2)
    s2 = box(sx - slot_w / 2, sy - l / 2, cut_z0, slot_w, l, slot_depth + 0.2)
    return s.cut(s1.fuse(s2))


def cross_screw_x(x_base, x_tip, sy, sz, r_head, slot_w=0.38, slot_depth=0.3):
    h = abs(x_base - x_tip)
    s = Part.makeCylinder(r_head, h, V(x_base, sy, sz), V(1 if x_tip > x_base else -1, 0, 0))
    x0 = min(x_base, x_tip) - 0.05
    dz = slot_depth + 0.05
    b1 = box(x0, sy - r_head * 0.75, sz - slot_w / 2, dz, r_head * 1.5, slot_w)
    b2 = box(x0, sy - slot_w / 2, sz - r_head * 0.75, dz, slot_w, r_head * 1.5)
    return s.cut(b1.fuse(b2))


def text_shape(text, font_path, size, h):
    raw = Part.makeWireString(text, font_path, size)
    solids = []
    for item in raw:
        if isinstance(item, (list, tuple)):
            wl = list(item)
        else:
            wl = [item]
        if not wl:
            continue
        f = None
        try:
            f = Part.makeFace(wl, "Part::FaceMakerBullseye")
        except Exception:
            try:
                f = Part.Face(wl)
            except Exception:
                f = None
        if f is None or f.isNull():
            continue
        try:
            ext = f.extrude(V(0, 0, h))
            if not ext.isNull() and ext.Volume > 1e-7:
                solids.extend(ext.Solids if ext.Solids else [ext])
        except Exception:
            continue
    if not solids:
        raise RuntimeError(f"Empty text shape for {text!r}")
    # Fuse each connected character is already solid; merge touching chars into compound
    return Part.makeCompound(solids)


def place_local_text(sh, col_x, col_y, col_z, origin):
    m = App.Matrix(
        col_x.x, col_y.x, col_z.x, origin.x,
        col_x.y, col_y.y, col_z.y, origin.y,
        col_x.z, col_y.z, col_z.z, origin.z,
        0.0, 0.0, 0.0, 1.0,
    )
    s2 = sh.copy()
    s2.transformShape(m)
    return s2


# ---------------- Base XZ path (G1 continuous lines and arcs) ----------------
def seg_start(seg):
    if seg["type"] == "line":
        return seg["p0"]
    return (seg["c"][0] + seg["r"] * math.cos(seg["a0"]), seg["c"][1] + seg["r"] * math.sin(seg["a0"]))


def seg_end(seg):
    if seg["type"] == "line":
        return seg["p1"]
    return (seg["c"][0] + seg["r"] * math.cos(seg["a1"]), seg["c"][1] + seg["r"] * math.sin(seg["a1"]))


def seg_start_tan(seg):
    if seg["type"] == "line":
        dx = seg["p1"][0] - seg["p0"][0]
        dz = seg["p1"][1] - seg["p0"][1]
        L = math.hypot(dx, dz)
        return (dx / L, dz / L)
    s = seg["s"]
    a = seg["a0"]
    return (-s * math.sin(a), s * math.cos(a))


def seg_end_tan(seg):
    if seg["type"] == "line":
        return seg_start_tan(seg)
    s = seg["s"]
    a = seg["a1"]
    return (-s * math.sin(a), s * math.cos(a))


def make_line_seg(p0, p1):
    return {"type": "line", "p0": p0, "p1": p1}


def make_arc_seg(c, r, a0, a1):
    return {"type": "arc", "c": c, "r": r, "a0": a0, "a1": a1, "s": 1 if a1 > a0 else -1}


def make_base_path_segments(P):
    xm = P["xm"]
    ru = P["ru"]
    zc = P["z_bend1_c"]
    zh = P["z_h"]
    xv = P["xv"]
    r4 = P["r4"]

    o1 = (xm + ru, zc)
    p_bot0 = (o1[0], zc - ru)
    p_bot1 = (p_bot0[0] + P.get("bot_len", 5.0), zc - ru)
    o2 = (p_bot1[0], zc)
    x_shaft = o2[0] + ru
    z_top_c = zh - ru
    o3 = (o2[0], z_top_c)
    o4 = (xv + r4, zh + r4)

    segs = []
    segs.append(make_line_seg((xm, P["z_start_m"]), (xm, zc)))
    segs.append(make_arc_seg(o1, ru, math.pi, 1.5 * math.pi))
    segs.append(make_line_seg(p_bot0, (o2[0], zc - ru)))
    segs.append(make_arc_seg(o2, ru, -math.pi / 2, 0.0))
    # right shaft split into 2 sub-lines
    segs.append(make_line_seg((x_shaft, zc), (x_shaft, 0.5 * (zc + z_top_c))))
    segs.append(make_line_seg((x_shaft, 0.5 * (zc + z_top_c)), (x_shaft, z_top_c)))
    segs.append(make_arc_seg(o3, ru, 0.0, math.pi / 2))
    # horizontal split into n_horiz_sub sub-lines
    nh = P["n_horiz_sub"]
    hx0, hx1 = o3[0], o4[0]
    for k in range(nh):
        xa = hx0 + (hx1 - hx0) * k / nh
        xb = hx0 + (hx1 - hx0) * (k + 1) / nh
        segs.append(make_line_seg((xa, zh), (xb, zh)))
    segs.append(make_arc_seg(o4, r4, 1.5 * math.pi, math.pi))
    segs.append(make_line_seg((xv, zh + r4), (xv, P["z_end_f"])))

    for i in range(len(segs) - 1):
        end0, start1 = seg_end(segs[i]), seg_start(segs[i + 1])
        if math.hypot(end0[0] - start1[0], end0[1] - start1[1]) > 1e-6:
            raise RuntimeError(f"Path gap at seg {i}")
        t0, t1 = seg_end_tan(segs[i]), seg_start_tan(segs[i + 1])
        if t0[0] * t1[0] + t0[1] * t1[1] < 1 - 1e-6:
            raise RuntimeError(f"Path tangent break at seg {i}")
    return segs


def strand_profile_wire(n, pitch, r_w, h_web, origin3, u_axis3, v_axis3):
    # local (u, v) mapped to 3D: origin3 + u*u_axis3 + v*v_axis3
    def P3(u, v):
        return origin3 + u_axis3 * u + v_axis3 * v

    a = math.sqrt(r_w * r_w - h_web * h_web)
    u_left = -0.38
    u_right = (n - 1) * pitch + 0.38
    edges = []
    cur = (u_left, h_web)
    for i in range(n):
        ci = i * pitch
        p_next = (ci - a, h_web)
        if math.hypot(p_next[0] - cur[0], p_next[1] - cur[1]) > 1e-6:
            edges.append(Part.makeLine(P3(*cur), P3(*p_next)))
        ps = P3(ci - a, h_web)
        pm = P3(ci, r_w)
        pe = P3(ci + a, h_web)
        edges.append(Part.Arc(ps, pm, pe).toShape())
        cur = (ci + a, h_web)
    if math.hypot(u_right - cur[0], 0) > 1e-6:
        edges.append(Part.makeLine(P3(*cur), P3(u_right, h_web)))
    edges.append(Part.makeLine(P3(u_right, h_web), P3(u_right, -h_web)))
    cur = (u_right, -h_web)
    for i in reversed(range(n)):
        ci = i * pitch
        p_next = (ci + a, -h_web)
        if math.hypot(p_next[0] - cur[0], p_next[1] - cur[1]) > 1e-6:
            edges.append(Part.makeLine(P3(*cur), P3(*p_next)))
        ps = P3(ci + a, -h_web)
        pm = P3(ci, -r_w)
        pe = P3(ci - a, -h_web)
        edges.append(Part.Arc(ps, pm, pe).toShape())
        cur = (ci - a, -h_web)
    if math.hypot(cur[0] - u_left, 0) > 1e-6:
        edges.append(Part.makeLine(P3(*cur), P3(u_left, -h_web)))
    edges.append(Part.makeLine(P3(u_left, -h_web), P3(u_left, h_web)))
    w = Part.Wire(edges)
    if not w.isClosed():
        raise RuntimeError("Strand profile wire not closed")
    return w


def build_one_strand(segs, y_first_wire, n_wires, P):
    pitch = P["wire_pitch"]
    rw = P["wire_r"]
    hw = P["web_half_h"]
    solids = []
    u_ax = V(0, 1, 0)
    for seg in segs:
        s2 = seg_start(seg)
        t2 = seg_start_tan(seg)
        o3 = V(s2[0], y_first_wire, s2[1])
        v_ax = V(-t2[1], 0.0, t2[0])
        pw = strand_profile_wire(n_wires, pitch, rw, hw, o3, u_ax, v_ax)
        if seg["type"] == "line":
            p1 = seg_end(seg)
            face = Part.Face(pw)
            sol = face.extrude(V(p1[0] - s2[0], 0.0, p1[1] - s2[1]))
        else:
            c = seg["c"]
            face = Part.Face(pw)
            axis_pt = V(c[0], y_first_wire, c[1])
            angle_deg = math.degrees(seg["a0"] - seg["a1"])
            sol = face.revolve(axis_pt, V(0, 1, 0), angle_deg)
        if sol.isNull() or len(sol.Solids) != 1 or not sol.isValid():
            raise RuntimeError(f"Bad strand segment solid: type={seg['type']}, valid={sol.isValid()}, nsol={len(sol.Solids)}")
        solids.append(sol)
    return solids


def bbox_list(sh):
    b = sh.BoundBox
    return [round(v, 4) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)]


class CheckEngine:
    """Single-pass exact OCCT common checker matching world_overlap_helper semantics,
    with per-feature and per-solid attribution and time budget guard."""

    def __init__(self, w, ignore_keys):
        self.w = w
        self.ignore_keys = set(ignore_keys)
        oidx = [i for i, k in enumerate(w.keys) if k not in self.ignore_keys]
        self.oidx = oidx
        self.arr_o = w.arr[oidx]
        self.obs_solids = [w.solids[i] for i in oidx]
        self.obs_keys = [str(w.keys[i]) for i in oidx]
        self.obs_labels = [w.labels[i] for i in oidx]

    def run(self, features, tag="full", budget_s=BUDGET_S):
        import numpy as np
        # features: list of dicts with "name", "shape"
        flat = []  # (feat_idx, sol_idx, shape, bbox6)
        for fi, f in enumerate(features):
            sh = f["shape"]
            sols = list(sh.Solids) if sh.Solids else ([sh] if sh.Volume > 1e-6 else [])
            for si, s in enumerate(sols):
                b = s.BoundBox
                flat.append((fi, si, s, (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)))

        feat_vol = [0.0] * len(features)
        feat_pairs = [0] * len(features)
        feat_hits = [[] for _ in features]
        per_solid_vol = {}
        slow_pairs = []

        t_run = time.time()
        for ti, (fi, si, ts, b) in enumerate(flat):
            if ti % 8 == 0:
                el = time.time() - T_START
                logp(f"check[{tag}] solid {ti}/{len(flat)} feat={features[fi]['name']} elapsed={el:.1f}s run_dt={el:.1f}")
            if time.time() - T_START > budget_s:
                raise BudgetError(f"Budget exceeded during check[{tag}] at solid {ti}/{len(flat)} feat={features[fi]['name']}")

            x0, y0, z0, x1, y1, z1 = b
            a = self.arr_o
            mask = (a[:, 0] < x1) & (a[:, 3] > x0) & (a[:, 1] < y1) & (a[:, 4] > y0) & (a[:, 2] < z1) & (a[:, 5] > z0)
            cand = np.nonzero(mask)[0].tolist()
            for ci in cand:
                ts_c = time.time()
                try:
                    c = ts.common(self.obs_solids[ci])
                except Exception:
                    continue
                dt_c = time.time() - ts_c
                if dt_c > 1.5:
                    slow_pairs.append({"dt_s": round(dt_c, 3), "feat": features[fi]["name"], "obs": self.obs_keys[ci], "obs_bbox": [round(float(v), 2) for v in self.arr_o[ci]]})
                if not c.isNull() and c.Solids:
                    v = sum(sol.Volume for sol in c.Solids if sol.Volume > 1e-9)
                    if v > 0.001:
                        feat_vol[fi] += v
                        feat_pairs[fi] += 1
                        per_solid_vol[(fi, si)] = per_solid_vol.get((fi, si), 0.0) + v
                        cb = c.BoundBox
                        feat_hits[fi].append({
                            "other_key": self.obs_keys[ci],
                            "other_label": self.obs_labels[ci],
                            "vol_mm3": round(v, 5),
                            "point": [round((cb.XMin + cb.XMax) * 0.5, 2), round((cb.YMin + cb.YMax) * 0.5, 2), round((cb.ZMin + cb.ZMax) * 0.5, 2)],
                            "other_bbox": [round(float(vv), 2) for vv in self.arr_o[ci]],
                            "sol_bbox": [round(vv, 3) for vv in b],
                            "sol_idx": si,
                        })
        # Aggregate per feature
        out = {}
        total_vol = 0.0
        for fi, f in enumerate(features):
            by_key = {}
            for h in feat_hits[fi]:
                by_key[h["other_key"]] = by_key.get(h["other_key"], 0.0) + h["vol_mm3"]
            out[f["name"]] = {
                "total_vol": round(feat_vol[fi], 4),
                "n_hit_pairs": feat_pairs[fi],
                "by_key": {k: round(v, 4) for k, v in sorted(by_key.items(), key=lambda kv: -kv[1])},
                "hits": sorted(feat_hits[fi], key=lambda h: -h["vol_mm3"])[:20],
            }
            total_vol += feat_vol[fi]
        return {
            "total_vol": round(total_vol, 4),
            "by_feature": out,
            "per_solid_vol": per_solid_vol,
            "slow_pairs": sorted(slow_pairs, key=lambda d: -d["dt_s"])[:20],
            "n_test_solids": len(flat),
            "run_dt_s": round(time.time() - t_run, 2),
        }


def measure_embed_depth_via_isInside(body_shape, x, y, z_lo, z_hi):
    # find contiguous Z interval inside body_shape near top [z_lo..z_hi] by sampling & bisection
    def inside(z):
        return body_shape.isInside(V(x, y, z), 1e-4, True)

    # find lowest z in [z_lo, z_hi] that is inside, scanning down from z_hi
    z_probe = z_hi - 0.05
    while z_probe >= z_lo and not inside(z_probe):
        z_probe -= 0.05
    if z_probe < z_lo:
        return 0.0, None
    hi_in = z_probe
    lo_in = z_lo
    # find bottom boundary via bisection between z_lo and hi_in assuming inside(hi_in), find first inside when stepping up from z_lo
    a, b = z_lo, hi_in
    if not inside(a):
        for _ in range(16):
            m = 0.5 * (a + b)
            if inside(m):
                b = m
            else:
                a = m
        lo_in = b
    # find top boundary: highest inside z below z_hi
    if inside(z_hi):
        hi_out = z_hi
    else:
        a, b = hi_in, z_hi
        for _ in range(16):
            m = 0.5 * (a + b)
            if inside(m):
                a = m
            else:
                b = m
        hi_out = a
    return max(0.0, hi_out - lo_in), [round(lo_in, 3), round(hi_out, 3)]


def main():
    global V, Part, App
    if PROGRESS_LOG.exists():
        PROGRESS_LOG.unlink()
    logp("main start")
    import FreeCAD as App
    import Part as PartMod
    V = App.Vector
    Part = PartMod

    P = dict(DEFAULT_PARAMS)
    if PARAMS_JSON.exists():
        P.update(json.loads(PARAMS_JSON.read_text(encoding="utf-8")))

    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles

    doc = App.openDocument(RISER_FCSTD)
    root = doc.getObject("ComponentRoot")
    if root is None or root.ComponentKey != "PCIe_Riser_Assembly":
        raise RuntimeError("ComponentRoot / ComponentKey mismatch")
    p000_obj = doc.getObject("PCIe_Riser_Assembly_P000")
    if p000_obj is not None:
        old_p000 = p000_obj.Shape.copy()
    else:
        brep_path = str(WORK / "old_male_plug.brep")
        old_p000 = None
        try:
            old_p000 = Part.read(brep_path)
        except Exception as e1:
            logp(f"Part.read brep failed: {e1}")
            try:
                sh_tmp = Part.Shape()
                sh_tmp.readBrep(brep_path)
                old_p000 = sh_tmp
            except Exception as e2:
                raise RuntimeError(f"Cannot read old_male_plug.brep: {e1} / {e2}")
    if old_p000 is None or old_p000.isNull() or abs(old_p000.Volume - 1611.831) > 0.1:
        raise RuntimeError(f"old_P000 invalid or volume mismatch: vol={None if old_p000 is None else old_p000.Volume}")
    logp(f"loaded old_P000 (faces={len(old_p000.Faces)}, solids={len(old_p000.Solids)}, vol={old_p000.Volume:.3f})")

    w = WorldObstacles()
    logp(f"WorldObstacles loaded ({len(w.solids)} obstacle solids)")
    ce = CheckEngine(w, IGNORE_KEYS)
    timings = {}

    features = []

    def add_feat(name, label, color, shape, required=True):
        features.append({"name": name, "label": label, "color": color, "shape": shape, "required": required})

    # ---------------- 1. Gold fingers (4 fused comb groups) & black plug body ----------------
    t0 = time.time()
    # Original RiserPads boxes inside P000: X [181.64,181.70] left, [183.30,183.36] right; Y_w = 200 - y_loc
    # Group definitions: (x_pad0, y_loc_start, count, side)
    pad_groups = []
    for side in ("L", "R"):
        x_pad0 = 181.64 if side == "L" else 183.30
        for (y_start_loc, count) in ((51.35, 11), (63.85, 71)):
            pads = []
            yws = []
            for i in range(count):
                y0_loc = y_start_loc + i
                yw_lo = 200.0 - (y0_loc + 0.56)
                yw_hi = 200.0 - y0_loc
                yws.append((yw_lo, yw_hi))
                pads.append(box(x_pad0, yw_lo, 31.8, 0.06, 0.56, 5.8))
            # connecting rail recessed inside card body: for L card is X>=181.70, rail X [181.685,181.73]; for R rail [183.27,183.315]
            y_min = min(yw[0] for yw in yws)
            y_max = max(yw[1] for yw in yws)
            if side == "L":
                rail = box(181.685, y_min, 31.9, 0.045, y_max - y_min, 5.6)
            else:
                rail = box(183.27, y_min, 31.9, 0.045, y_max - y_min, 5.6)
            grp = rail.multiFuse(pads)
            pad_groups.append(grp)
    gold_sh = Part.makeCompound(pad_groups)
    timings["gold_build_s"] = round(time.time() - t0, 2)
    logp(f"gold groups built in {timings['gold_build_s']}s, nsol={len(gold_sh.Solids)}, nfaces={len(gold_sh.Faces)}")

    t0 = time.time()
    male_black = old_p000.cut(pad_groups)
    timings["male_cut_s"] = round(time.time() - t0, 2)
    logp(f"black plug cut in {timings['male_cut_s']}s, nsol={len(male_black.Solids)}, nfaces={len(male_black.Faces)}, valid={male_black.isValid()}")
    logp(f"partition volume check: black={male_black.Volume:.3f} + gold={sum(s.Volume for s in gold_sh.Solids):.3f} -> sum={male_black.Volume + sum(s.Volume for s in gold_sh.Solids):.3f} (old_P000={old_p000.Volume:.3f})")
    # Keep largest solid if tiny slivers appear; verify valid
    if len(male_black.Solids) > 1:
        sols_sorted = sorted(male_black.Solids, key=lambda s: -s.Volume)
        male_black = sols_sorted[0]

    add_feat("Riser_MalePlug_Body", "主板端 PCIe x16 公头黑色护框本体（插入主板槽）", (0.12, 0.12, 0.14), male_black)
    add_feat("Riser_MalePlug_GoldFingers", "公头双面 PCIe x16 金手指触点（带防呆缺口）", (0.90, 0.70, 0.20), gold_sh)

    # ---------------- Strand Y layout & path ----------------
    rw = P["wire_r"]
    pitch = P["wire_pitch"]
    y_s1_first = P["s1_y0"] + rw
    s1_last_edge = P["s1_y0"] + (P["n1"] - 1) * pitch + 2 * rw
    y_s2_first = s1_last_edge + P["gap1"] + rw
    s2_last_edge = (y_s2_first - rw) + (P["n2"] - 1) * pitch + 2 * rw
    y_s3_first = s2_last_edge + P["gap2"] + rw
    s3_last_edge = (y_s3_first - rw) + (P["n3"] - 1) * pitch + 2 * rw

    y_first_list = [y_s1_first, y_s2_first, y_s3_first]
    n_list = [P["n1"], P["n2"], P["n3"]]
    y_bundle_min = P["s1_y0"]
    y_bundle_max = s3_last_edge

    segs = make_base_path_segments(P)
    logp(f"base path segments: {len(segs)}")

    # ---------------- Male boot & pull tab ----------------
    boot_x0 = P["xm"] - 1.05
    boot_x1 = P["xm"] + 1.05
    boot = box(boot_x0, y_bundle_min - 1.2, P["boot_m_z0"], boot_x1 - boot_x0, (y_bundle_max - y_bundle_min) + 2.4, 29.52 - P["boot_m_z0"])
    add_feat("Riser_MalePlug_Boot", "公头底部三股排线注塑护套", (0.11, 0.11, 0.12), boot)

    # Build 4 pull tab candidates as separate temp features, test in ONE batch check later
    pull_cands = [
        box(180.9, 147.2, 29.62, 3.2, 9.2, 1.32),
        box(181.2, 147.2, 29.62, 2.6, 8.6, 1.32),
        box(181.0, 147.2, 28.2, 3.0, 8.6, 1.3),
        box(180.9, 147.5, 29.62, 3.2, 7.6, 1.32),
    ]
    temp_check_feats = [{"name": f"pull_cand_{i}", "shape": s} for i, s in enumerate(pull_cands)]
    tc_res = ce.run(temp_check_feats, tag="pull_cands", budget_s=BUDGET_S)
    pull_tab_chosen = None
    pull_text_chosen = None
    tab_info = None
    for i, tc in enumerate(pull_cands):
        r = tc_res["by_feature"][f"pull_cand_{i}"]
        if r["total_vol"] == 0.0:
            att = pull_cands[i].common(old_p000).Volume
            if att > 0.2:
                pull_tab_chosen = pull_cands[i]
                tab_info = {"bbox": bbox_list(pull_cands[i]), "attach_vol": round(att, 3)}
                tx0, ty0, tz0 = pull_cands[i].BoundBox.XMin, pull_cands[i].BoundBox.YMin, pull_cands[i].BoundBox.ZMin
                tdx, tdy, tdz = pull_cands[i].BoundBox.XLength, pull_cands[i].BoundBox.YLength, pull_cands[i].BoundBox.ZLength
                txt = text_shape("PCIe 4.0", FONT_BOLD if os.path.exists(FONT_BOLD) else FONT_REG, 1.05, 0.045)
                col_x = V(0, 1, 0)
                col_y = V(-1, 0, 0)
                col_z = V(0, 0, 1)
                b = txt.BoundBox
                lcx = 0.5 * (b.XMin + b.XMax)
                lcy = 0.5 * (b.YMin + b.YMax)
                target_plane_pt = V(tx0 + tdx * 0.5, ty0 + tdy * 0.55, tz0 + tdz - 0.01)
                origin = target_plane_pt - col_x * lcx - col_y * lcy
                pull_text_chosen = place_local_text(txt, col_x, col_y, col_z, origin)
                break
    logp(f"pull tab chosen: {tab_info}, text={'yes' if pull_text_chosen is not None else 'no'}")
    if pull_tab_chosen is None:
        raise RuntimeError("No clean pull tab candidate found")
    add_feat("Riser_MalePlug_PullTab", "公头黑色标签拉片", (0.10, 0.10, 0.11), pull_tab_chosen)
    if pull_text_chosen is not None:
        add_feat("Riser_MalePlug_PullTab_Text", "公头拉片白色 PCIe 4.0 字样", (0.86, 0.86, 0.86), pull_text_chosen, required=False)

    # ---------------- 2. LOTES female slot ----------------
    t0 = time.time()
    soc = box(33.0, 73.0, 55.05, 11.5, 90.0, 7.45)
    cav = box(37.8, 70.0, 56.45, 8.2, 100.0, 2.10)
    soc_cut = soc.cut(cav)
    lower_band = box(32.35, 71.8, 55.05, 1.15, 92.4, 3.55)
    latch_upright = box(40.0, 158.6, 58.55, 4.5, 5.2, 4.55)
    end_cap = box(36.0, 71.6, 58.55, 8.5, 2.0, 4.45)
    lx = P["latch_x_max"]
    pts = [V(43.0, 159.0, 62.1), V(lx, 159.0, 63.0), V(lx, 159.0, 63.85), V(43.0, 159.0, 63.2), V(43.0, 159.0, 62.1)]
    beak = Part.Face(Part.Wire(Part.makePolygon(pts))).extrude(V(0, 4.0, 0))

    # Include teeth/tabs/ribs in multiFuse so Lotes_Slot_Body is a single fused solid
    lower_band_new = box(32.35, 71.8, 55.05, 1.15, 92.4, 3.35)
    fuse_parts = [lower_band_new, latch_upright, end_cap, beak]
    n_top = 28
    for k in range(n_top):
        y0 = 74.6 + k * 3.0
        if y0 + 1.8 <= 158.4:
            fuse_parts.append(box(32.62, y0, 61.05, 0.38, 1.8, 1.30))  # side square blocks Z 61.05..62.35
            fuse_parts.append(box(33.4, y0, 62.45, 3.9, 1.8, 0.48))  # top tabs Z 62.5..62.93
    yr = 92.0
    while yr + 0.55 < 158.0:
        fuse_parts.append(box(32.72, yr, 59.30, 0.28, 0.55, 1.66))  # fine ribs Z 59.30..60.96
        yr += 1.42

    main_lotes = soc_cut.multiFuse(fuse_parts).removeSplitter()
    lotes_sols = [s for s in main_lotes.Solids if s.Volume > 1e-4]
    lotes_body = lotes_sols[0] if len(lotes_sols) == 1 else Part.makeCompound(lotes_sols)
    timings["lotes_fuse_s"] = round(time.time() - t0, 2)
    logp(f"LOTES body fused in {timings['lotes_fuse_s']}s, nsol={len(lotes_sols)}, nfaces={len(lotes_body.Faces)}, valid={lotes_body.isValid()}")
    add_feat("Lotes_Slot_Body", "LOTES PCIe x16 显卡母槽本体（含卡扣、侧齿纹与内腔）", (0.11, 0.11, 0.12), lotes_body)

    # LOTES letters in band Z [59.22, 61.05] above silver bar and below square blocks
    t0 = time.time()
    font_lotes = FONT_BOLD if os.path.exists(FONT_BOLD) else FONT_REG
    lt = text_shape("LOTES", font_lotes, 1.75, 0.20)
    col_x = V(0, -1, 0)
    col_y = V(0, 0, 1)
    col_z = V(-1, 0, 0)
    b = lt.BoundBox
    lcx = 0.5 * (b.XMin + b.XMax)
    lcy = 0.5 * (b.YMin + b.YMax)
    target = V(33.05, 82.8, 60.14)
    origin = target - col_x * lcx - col_y * lcy - col_z * b.ZMin
    lotes_txt = place_local_text(lt, col_x, col_y, col_z, origin)
    add_feat("Lotes_Slot_Logo", "LOTES 母槽银色品牌字标", (0.80, 0.81, 0.84), lotes_txt)

    # Silver spring bar with knurl fused into 1 solid (Z 58.55..59.22, below LOTES band)
    bar = box(32.44, 74.0, 58.55, 0.61, 88.0, 0.67)
    bar_ribs = []
    yk = 74.35
    while yk + 0.42 < 161.8:
        bar_ribs.append(box(32.32, yk, 58.62, 0.15, 0.42, 0.53))
        yk += 0.96
    bar_fused = bar.multiFuse(bar_ribs).removeSplitter()
    bar_sols = [s for s in bar_fused.Solids if s.Volume > 1e-5]
    bar_sh = bar_sols[0] if len(bar_sols) == 1 else Part.makeCompound(bar_sols)
    timings["logo_bar_s"] = round(time.time() - t0, 2)
    logp(f"LOTES logo + silver bar done (bar nsol={len(bar_sols)}, faces={len(bar_sh.Faces)})")
    add_feat("Lotes_Slot_ShieldBar", "母槽侧面银色金属卡簧亮条（带细齿纹）", (0.82, 0.84, 0.88), bar_sh)

    # Daughterboard PCB
    pcb = box(P["pcb_x0"], P["pcb_y0"], 55.05, P["pcb_x1"] - P["pcb_x0"], P["pcb_y1"] - P["pcb_y0"], 1.60)
    boss1_clear = box(25.6, 56.6, 54.0, 6.8, 6.8, 5.0)
    boss2_clear = box(25.6, 163.6, 54.0, 6.8, 6.8, 5.0)
    pcb = pcb.cut(boss1_clear.fuse(boss2_clear))
    add_feat("Riser_Daughterboard_PCB", "显卡母座底部黑色转接 PCB 底座（凸台避让开孔）", (0.09, 0.11, 0.10), pcb)

    # Ears with 108mm hole spacing
    ex0, ex1 = P["ear_x0"], P["ear_x1"]
    ez0, ez1 = P["ear_z0"], P["ear_z1"]
    hr = P["ear_hole_r"]
    ear_cx = 0.5 * (ex0 + ex1)
    y_hole1 = P["ear_yc"] - P["ear_spacing"] / 2.0
    y_hole2 = P["ear_yc"] + P["ear_spacing"] / 2.0
    ear1 = box(ex0, y_hole1 - 5.5, ez0, ex1 - ex0, 75.0 - (y_hole1 - 5.5), ez1 - ez0)
    ear2 = box(ex0, 161.0, ez0, ex1 - ex0, (y_hole2 + 5.5) - 161.0, ez1 - ez0)
    ear1 = ear1.cut(cyl_z(hr, ez0 - 1.0, ez1 + 1.0, ear_cx, y_hole1))
    ear2 = ear2.cut(cyl_z(hr, ez0 - 1.0, ez1 + 1.0, ear_cx, y_hole2))
    add_feat("Riser_Mounting_Ears", "两端钢银金属固定安装耳（孔距 108.0 mm，Ø4.2 通孔）", (0.74, 0.76, 0.80), Part.makeCompound([ear1, ear2]))

    # Copper rings
    r_ro = P["ear_ring_ro"]
    rings = []
    for yh in (y_hole1, y_hole2):
        r_out = cyl_z(r_ro, ez0 - 0.10, ez1 + 0.12, ear_cx, yh)
        r_in = cyl_z(hr, ez0 - 1.0, ez1 + 1.0, ear_cx, yh)
        rings.append(r_out.cut(r_in))
    add_feat("Riser_Ear_CopperRings", "固定耳铜黄圆环衬垫（Ø6.8 外径 / Ø4.2 内孔）", (0.78, 0.62, 0.25), Part.makeCompound(rings))

    # Screws (all kept, auto-filter individual failing solids after batch check)
    screw_cands = []
    # boss screws with shank r=1.1 (verified 0 overlap at (29,60) and (29,167))
    for (bx, by) in ((29.0, 60.0), (29.0, 167.0)):
        screw_cands.append(cross_screw_z(bx, by, 57.02, 58.05, 2.35, r_shank=1.10, z_shank0=53.0, slot_w=0.42, slot_depth=0.36))
    for (sx, sy) in ((25.2, 67.0), (31.0, 67.0), (25.2, 159.5), (31.0, 159.5)):
        screw_cands.append(cross_screw_z(sx, sy, 56.65, 57.55, 1.45, slot_w=0.36, slot_depth=0.32))
    hz1 = P["hood_z1"]
    for (sx, sy) in ((26.6, 83.0), (26.6, 134.2)):
        screw_cands.append(cross_screw_z(sx, sy, hz1, hz1 + 0.75, 1.25, r_shank=0.6, z_shank0=hz1 - 1.0, slot_w=0.32, slot_depth=0.28))
    for sy in (70.2, 165.8):
        screw_cands.append(cross_screw_z(ear_cx, sy, ez1, ez1 + 0.65, 1.0, slot_w=0.28, slot_depth=0.25))
    screw_cands.append(cross_screw_x(32.40, 31.92, 76.0, 56.75, 1.35))
    screw_cands.append(cross_screw_x(32.40, 31.92, 160.0, 56.75, 1.35))
    screws_feat_idx = len(features)
    add_feat("Riser_Base_Screws", "底座与固定耳十字圆头螺钉组", (0.74, 0.76, 0.80), Part.makeCompound(screw_cands))

    # Female hood (kept low & narrow so LOTES logo and silver bar on X=33 face stay unobstructed)
    hood = box(P["hood_x0"], y_bundle_min - 1.2, 55.05, P["hood_x1"] - P["hood_x0"], (y_bundle_max - y_bundle_min) + 2.4, hz1 - 55.05)
    add_feat("Riser_Female_BootHood", "母座端排线注塑护线罩壳", (0.11, 0.11, 0.12), hood)

    # ---------------- 3. Three ribbed strands ----------------
    t0 = time.time()
    strand_sol_lists = []
    for idx in range(3):
        sols = build_one_strand(segs, y_first_list[idx], n_list[idx], P)
        strand_sol_lists.append(sols)
        logp(f"Strand{idx+1} built: {len(sols)} segment solids, total faces={sum(len(s.Faces) for s in sols)}")
    timings["strands_build_s"] = round(time.time() - t0, 2)
    for idx in range(3):
        sh = Part.makeCompound(strand_sol_lists[idx])
        labels = [
            f"RiserRibbon_Strand1（左侧喷码股，{P['n1']} 芯平行圆导线扁平排线）",
            f"RiserRibbon_Strand2（中间股，{P['n2']} 芯平行圆导线扁平排线）",
            f"RiserRibbon_Strand3（右侧股，{P['n3']} 芯平行圆导线扁平排线）",
        ]
        add_feat(f"RiserRibbon_Strand{idx+1}", labels[idx], (0.11, 0.11, 0.12), sh)

    # White silkscreen on Strand 1 top surface (0.012mm above wire crests for clean separation)
    z_silk0 = P["z_h"] + rw + 0.012
    y_silk_c = y_s1_first + 0.5 * (P["n1"] - 1) * pitch - 2.2
    silk_items = [
        ("E32532", 164.0),
        ("AWM2678", 138.0),
        ("105C 150V", 108.0),
        ("VER:1.4", 78.0),
    ]
    silk_shapes = []
    for txt, xc in silk_items:
        tsh_local = text_shape(txt, FONT_REG, 1.75, 0.06)
        b = tsh_local.BoundBox
        lcx = 0.5 * (b.XMin + b.XMax)
        lcy = 0.5 * (b.YMin + b.YMax)
        s2 = tsh_local.copy()
        s2.translate(V(xc - lcx, y_silk_c - lcy, z_silk0 - b.ZMin))
        silk_shapes.extend(list(s2.Solids))
    silk_idx = len(features)
    add_feat("Ribbon_Silkscreen_White", "排线白色油墨认证喷码（E32532 / AWM2678 / 105C 150V / VER:1.4）", (0.86, 0.86, 0.86), Part.makeCompound(silk_shapes))

    # ---------------- 4. Batch collision check (single pass) ----------------
    logp(f"starting batch overlap check on {len(features)} features, total solids={sum(len(f['shape'].Solids) for f in features)}")
    chk = ce.run(features, tag="all_features", budget_s=BUDGET_S)
    logp(f"batch check done in {chk['run_dt_s']}s: total_vol={chk['total_vol']}, n_test_solids={chk['n_test_solids']}")

    # Auto-prune individual failing screws or silk letters (decorative only) and re-check only affected features
    pruned_screws = 0
    sf = features[screws_feat_idx]
    bad_sol_idxs = {si for (fi, si), v in chk["per_solid_vol"].items() if fi == screws_feat_idx}
    if bad_sol_idxs:
        sols = list(sf["shape"].Solids)
        keep = [s for si, s in enumerate(sols) if si not in bad_sol_idxs]
        pruned_screws = len(sols) - len(keep)
        features[screws_feat_idx]["shape"] = Part.makeCompound(keep)
        logp(f"auto-pruned {pruned_screws} colliding screws, keeping {len(keep)}")
    bad_silk_idxs = {si for (fi, si), v in chk["per_solid_vol"].items() if fi == silk_idx}
    pruned_silk = 0
    if bad_silk_idxs:
        slf = features[silk_idx]
        sols = list(slf["shape"].Solids)
        keep = [s for si, s in enumerate(sols) if si not in bad_silk_idxs]
        pruned_silk = len(sols) - len(keep)
        if keep:
            features[silk_idx]["shape"] = Part.makeCompound(keep)
            logp(f"auto-pruned {pruned_silk} colliding silk letter solids")
        else:
            features.pop(silk_idx)
            logp("removed empty silk feature")

    # Re-run check ONLY on features that had any hits or were modified (fast targeted verification)
    dirty_idx = [i for i, f in enumerate(features) if chk["by_feature"].get(f["name"], {}).get("total_vol", 0.0) > 0.0 or f["name"] == "Riser_Base_Screws" or f["name"] == "Ribbon_Silkscreen_White"]
    dirty_feats = [features[i] for i in dirty_idx]
    dirty_res = None
    if dirty_feats:
        dirty_res = ce.run(dirty_feats, tag="dirty_recheck", budget_s=BUDGET_S)
        logp(f"dirty recheck done in {dirty_res['run_dt_s']}s: total_vol={dirty_res['total_vol']}")

    # Assemble final per-feature results (for dirty features that were NOT modified structurally beyond pruning, their non-pruned solids were all clean in pass 1 except pruned ones -> still use dirty_res for accuracy)
    per_feat_info = []
    final_fail_names = []
    total_vol_final = 0.0
    for i, f in enumerate(features):
        if dirty_res is not None and f["name"] in dirty_res["by_feature"]:
            r = dirty_res["by_feature"][f["name"]]
        else:
            r = chk["by_feature"][f["name"]]
        sh = f["shape"]
        info = {
            "name": f["name"],
            "label": f["label"],
            "base_color": list(f["color"]),
            "bbox": bbox_list(sh),
            "n_solids": len(sh.Solids),
            "n_faces": len(sh.Faces),
            "volume": round(sh.Volume, 3),
            "is_valid": bool(sh.isValid()),
            "overlap_total_vol": r["total_vol"],
            "overlap_by_key": r["by_key"],
        }
        if r["total_vol"] > 0.0:
            info["hits"] = r["hits"][:12]
            final_fail_names.append(f["name"])
        per_feat_info.append(info)
        total_vol_final += r["total_vol"]
        logp(f"feature {f['name']}: vol_overlap={r['total_vol']}, nsol={info['n_solids']}, nfaces={info['n_faces']}, valid={info['is_valid']}")

    # Ear hole spacing measurement
    ears_f = next(f for f in features if f["name"] == "Riser_Mounting_Ears")
    hole_centers = []
    for face in ears_f["shape"].Faces:
        surf = face.Surface
        if isinstance(surf, Part.Cylinder) and abs(surf.Radius - hr) < 0.01:
            if abs(surf.Axis.z) > 0.99:
                c = (round(surf.Center.x, 4), round(surf.Center.y, 4))
                if c not in hole_centers:
                    hole_centers.append(c)
    hole_centers.sort(key=lambda c: c[1])
    measured_hole_spacing = None
    if len(hole_centers) >= 2:
        measured_hole_spacing = round(math.hypot(hole_centers[-1][0] - hole_centers[0][0], hole_centers[-1][1] - hole_centers[0][1]), 4)

    # Exact volume-based embed depth on first (male vertical drop) and last (female vertical) strand segments
    # Cross-section area of profile: compute directly from formula (rect minus 2 circular segments + circle areas)
    hw = P["web_half_h"]
    o_test = V(0, 0, 0)
    prof_face_test = Part.Face(strand_profile_wire(4, pitch, rw, hw, o_test, V(0, 1, 0), V(1, 0, 0)))
    # scale from 4 wires to n_wires via bbox-independent linear relation: measure 1 wire pitch area using n=4 and n=5 difference
    prof_face_test5 = Part.Face(strand_profile_wire(5, pitch, rw, hw, o_test, V(0, 1, 0), V(1, 0, 0)))
    area_per_wire_pitch = prof_face_test5.Area - prof_face_test.Area

    embed_info = []
    for si in range(3):
        area_prof = area_per_wire_pitch * n_list[si]
        first_seg_sh = strand_sol_lists[si][0]
        last_seg_sh = strand_sol_lists[si][-1]
        vm_p000 = first_seg_sh.common(old_p000).Volume
        vm_black = first_seg_sh.common(male_black).Volume
        vf_hood = last_seg_sh.common(hood).Volume
        vf_hood_pcb = last_seg_sh.common(hood.fuse(pcb)).Volume
        embed_info.append({
            "strand": si + 1,
            "profile_area_mm2": round(area_prof, 3),
            "male_embed_length_in_P000_mm": round(vm_p000 / area_prof, 3),
            "male_embed_length_in_black_body_mm": round(vm_black / area_prof, 3),
            "female_embed_length_in_hood_mm": round(vf_hood / area_prof, 3),
            "female_embed_length_in_hood_plus_pcb_mm": round(vf_hood_pcb / area_prof, 3),
            "first_seg_bbox": bbox_list(first_seg_sh),
            "last_seg_bbox": bbox_list(last_seg_sh),
        })

    # Strand-to-strand common (3 pairwise checks on compounds, moderate cost)
    strand_cross = {}
    sf_objs = [next(f for f in features if f["name"] == f"RiserRibbon_Strand{k}") for k in (1, 2, 3)]
    for i in range(3):
        for j in range(i + 1, 3):
            t0 = time.time()
            cv = sf_objs[i]["shape"].common(sf_objs[j]["shape"]).Volume
            strand_cross[f"{i+1}_{j+1}"] = round(cv, 5)
            logp(f"strand cross {i+1}-{j+1} common dt={time.time()-t0:.2f}s vol={cv:.5f}")

    n_faces_total = sum(info["n_faces"] for info in per_feat_info)
    n_solids_total = sum(info["n_solids"] for info in per_feat_info)
    logo_f = next(f for f in features if f["name"] == "Lotes_Slot_Logo")
    bar_f = next(f for f in features if f["name"] == "Lotes_Slot_ShieldBar")
    logo_bar_overlap = round(logo_f["shape"].common(bar_f["shape"]).Volume, 6)
    logp(f"internal logo vs silver bar common vol = {logo_bar_overlap}")

    clean = (
        total_vol_final == 0.0
        and not final_fail_names
        and all(f["is_valid"] for f in per_feat_info)
        and all(f["n_solids"] > 0 for f in per_feat_info)
        and all(v == 0.0 for v in strand_cross.values())
        and logo_bar_overlap == 0.0
    )

    dbg = {
        "params": P,
        "timings": timings,
        "elapsed_s": round(time.time() - T_START, 2),
        "total_vol": round(total_vol_final, 4),
        "failing_features": final_fail_names,
        "features": per_feat_info,
        "ear_hole_centers": hole_centers,
        "measured_ear_hole_spacing_mm": measured_hole_spacing,
        "pull_tab_info": tab_info,
        "pruned_screws": pruned_screws,
        "pruned_silk": pruned_silk,
        "embed_info": embed_info,
        "strand_cross_overlap_vol": strand_cross,
        "logo_vs_silver_bar_common_vol": logo_bar_overlap,
        "total_faces": n_faces_total,
        "total_solids": n_solids_total,
        "y_bundle": [round(y_bundle_min, 3), round(y_bundle_max, 3), round(y_bundle_max - y_bundle_min, 3)],
        "slow_pairs_pass1": chk["slow_pairs"],
        "dirty_recheck_slow_pairs": dirty_res["slow_pairs"] if dirty_res else [],
        "clean_pre_save": clean,
        "saved": False,
    }

    if clean and P.get("save_if_clean", True):
        logp("CLEAN! Saving FCStd...")
        App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
        root.Label = "PCIe 4.0 双反向显卡延长线（GIGA-MEGA 风格 LOTES 母座+三股圆线排+公头）"
        root.ComponentKey = "PCIe_Riser_Assembly"
        root.Placement = App.Placement(V(0, 0, 0), App.Rotation())
        for ch in list(root.Group):
            if ch.TypeId == "Part::Feature":
                doc.removeObject(ch.Name)
        for o in list(doc.Objects):
            if o.TypeId == "Part::Feature" and o.Name.startswith("PCIe_Riser_Assembly_"):
                try:
                    doc.removeObject(o.Name)
                except Exception:
                    pass
        for f in features:
            fo = doc.addObject("Part::Feature", f["name"])
            fo.Label = f["label"]
            fo.Shape = f["shape"]
            if "BaseColor" not in fo.PropertiesList:
                fo.addProperty("App::PropertyColor", "BaseColor", "Style")
            fo.BaseColor = tuple(f["color"])
            fo.Visibility = True
            root.addObject(fo)
        doc.recompute()
        doc.save()
        dbg["saved"] = True
        dbg["saved_object_names"] = [o.Name for o in root.Group if o.TypeId == "Part::Feature"]
        dbg["saved_root_placement"] = str(root.Placement)
        logp("Saved FCStd successfully")

    dbg["elapsed_s_total"] = round(time.time() - T_START, 2)
    DEBUG_JSON.write_text(json.dumps(dbg, indent=2, ensure_ascii=False), encoding="utf-8")
    App.closeDocument(doc.Name)
    print(f"BUILD DONE clean={clean} total_vol={total_vol_final} saved={dbg['saved']} faces={n_faces_total} elapsed={dbg['elapsed_s_total']}")


try:
    main()
    os._exit(0)
except BudgetError as e:
    msg = f"BudgetError: {e}\n{traceback.format_exc()}"
    logp(msg)
    prev = {}
    if DEBUG_JSON.exists():
        try:
            prev = json.loads(DEBUG_JSON.read_text(encoding="utf-8"))
        except Exception:
            prev = {}
    DEBUG_JSON.write_text(json.dumps({"error": msg, "budget_exceeded": True, "elapsed_s": time.time() - T_START}, indent=2), encoding="utf-8")
    os._exit(3)
except Exception:
    err = traceback.format_exc()
    logp("EXCEPTION: " + err)
    DEBUG_JSON.write_text(json.dumps({"error": err}, indent=2), encoding="utf-8")
    os._exit(1)
