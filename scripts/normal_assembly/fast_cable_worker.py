import json
"""Worker for one PSU cable branch using fast_occ OverlapIndex (runs in freecadcmd)."""
import math
import os
import time
from pathlib import Path

import FreeCAD as App
import Part
import numpy as np

import part_spec as S
import build_psu_cables as B
import fast_occ

CACHE_DIR = Path("C:/Users/pqcmm/AppData/Local/Temp/itx200_cable_fast_cache")




def smooth_sharp_corners(pts, max_turn_deg=50.0, chamfer_len=7.0, passes=2):
    res = list(pts)
    cos_lim = math.cos(math.radians(max_turn_deg))
    for _ in range(passes):
        if len(res) < 3:
            return res
        out = [res[0]]
        for i in range(1, len(res) - 1):
            p_prev, p, p_next = out[-1], res[i], res[i + 1]
            v1 = [p_prev[k] - p[k] for k in range(3)]
            v2 = [p_next[k] - p[k] for k in range(3)]
            l1 = math.sqrt(sum(x*x for x in v1))
            l2 = math.sqrt(sum(x*x for x in v2))
            if l1 < 1e-4 or l2 < 1e-4:
                continue
            u1 = [x/l1 for x in v1]
            u2 = [x/l2 for x in v2]
            dot = max(-1.0, min(1.0, sum(u1[k]*u2[k] for k in range(3))))
            if dot < cos_lim:
                d = min(chamfer_len, 0.36 * l1, 0.36 * l2)
                a = [p[k] + u1[k]*d for k in range(3)]
                b = [p[k] + u2[k]*d for k in range(3)]
                out.append(tuple(a))
                out.append(tuple(b))
            else:
                out.append(tuple(res[i]))
        out.append(res[-1])
        res = out
    return res

def make_smooth_pipe(points, radius):
    if len(points) < 3:
        return None
    vecs = [App.Vector(*p) for p in points]
    bs = Part.BSplineCurve()
    bs.approximate(Points=vecs, DegMin=3, DegMax=3, Tolerance=1.8)
    edge = bs.toShape()
    w = Part.Wire([edge])
    p0 = edge.valueAt(edge.FirstParameter)
    tang = edge.tangentAt(edge.FirstParameter)
    prof = Part.Wire([Part.makeCircle(radius, p0, tang)])
    pipe = w.makePipeShell([prof], True, False)
    return pipe


def resample_polyline(pts, step=5.0):
    if len(pts) < 2:
        return pts
    # cumulative arc length
    cum = [0.0]
    for i in range(1, len(pts)):
        d = math.sqrt(sum((pts[i][j] - pts[i-1][j])**2 for j in range(3)))
        cum.append(cum[-1] + d)
    total = cum[-1]
    if total < 1e-3:
        return pts[:2]
    targets = []
    n_steps = max(2, int(math.ceil(total / step)))
    for k in range(n_steps + 1):
        targets.append(total * k / n_steps)
    # Keep exact endpoints fixed
    targets[0] = 0.0
    targets[-1] = total
    out = []
    idx = 0
    for t in targets:
        while idx < len(cum) - 2 and cum[idx + 1] < t:
            idx += 1
        seg = cum[idx + 1] - cum[idx]
        r = 0.0 if seg < 1e-9 else (t - cum[idx]) / seg
        p = [pts[idx][j] + r * (pts[idx + 1][j] - pts[idx][j]) for j in range(3)]
        out.append(tuple(p))
    return out


def run_one_branch():
    b_idx = int(os.environ["BRANCH_IDX"])
    spec = B.PLUGS[b_idx]
    branch = spec["branch"]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    log_p = CACHE_DIR / f"{branch}.log"
    log_p.write_text("", encoding="utf-8")

    def log(msg):
        with open(log_p, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")

    t0 = time.time()
    idx_obj = fast_occ.OverlapIndex()
    log(f"opened index ({len(idx_obj.solids)} obstacle pieces) in {time.time()-t0:.1f}s")

    occ_base = idx_obj.occ_base.copy()
    plug_shapes = []
    for sp in B.PLUGS:
        bx, by, bz, dx, dy, dz = sp["box"]
        plug_shapes.append(Part.makeBox(dx, dy, dz, App.Vector(bx, by, bz)))
    T_plugs = B.tessellate_to_triangles(plug_shapes, tol=0.8)
    occ_all_static = occ_base.copy()
    B.rasterize_triangles_to_grid(T_plugs, occ_all_static)

    bx, by, bz, dx, dy, dz = spec["box"]
    own_plug = plug_shapes[b_idx]
    plug_hits = idx_obj.check_shapes([own_plug])["by_comp"]
    if plug_hits:
        raise RuntimeError(f"Plug {branch} overlaps base obstacles: {plug_hits}")
    log("own plug clean vs base obstacles")

    occ_all = occ_all_static.copy()
    # Restrict centerline interior path to safe interior box (convex hull keeps curves & leads inside, margins absorb wire offsets)
    xmin_c = int(math.floor((7.0 - B.X0) / B.RES)); xmax_c = int(math.ceil((192.0 - B.X0) / B.RES))
    ymin_c = int(math.floor((7.0 - B.Y0) / B.RES)); ymax_c = int(math.ceil((190.0 - B.Y0) / B.RES))
    zmin_c = int(math.floor((6.0 - B.Z0) / B.RES)); zmax_c = int(math.ceil((92.0 - B.Z0) / B.RES))
    occ_all[:, :, :max(0, xmin_c)] = True
    occ_all[:, :, min(B.NX, xmax_c):] = True
    occ_all[:, :max(0, ymin_c), :] = True
    occ_all[:, min(B.NY, ymax_c):, :] = True
    occ_all[:max(0, zmin_c), :, :] = True
    occ_all[min(B.NZ, zmax_c):, :, :] = True
    extra_wire_groups = {}

    # Include previously selected blocker branches (for cross-branch deconfliction)
    extra_branch_env = os.environ.get("EXTRA_BLOCKER_BRANCHES", "")
    if extra_branch_env:
        bl_shapes = []
        for bn in extra_branch_env.split(","):
            fp = CACHE_DIR / f"{bn}_branch.FCStd"
            if fp.exists():
                d = App.openDocument(str(fp))
                for ch in d.getObject("ComponentRoot").Group:
                    if ch.TypeId == "Part::Feature":
                        bl_shapes.append(ch.Shape.copy())
                App.closeDocument(d.Name)
        if bl_shapes:
            extra_wire_groups["BLOCKER_BRANCH_WIRES"] = bl_shapes
            T_bl = B.tessellate_to_triangles(bl_shapes, tol=0.8)
            B.rasterize_triangles_to_grid(T_bl, occ_all)
            log(f"included blocker branches {extra_branch_env}")

    avoid_mask = np.zeros_like(occ_all, dtype=bool)
    last_hits = None
    sib_vol = 0.0

    def block_box(bbox):
        for x in (bbox[0], 0.5 * (bbox[0] + bbox[3]), bbox[3]):
            pass
        i0 = max(0, int(math.floor((bbox[0] - B.X0) / B.RES)))
        i1 = min(B.NX - 1, int(math.floor((bbox[3] - B.X0) / B.RES)))
        j0 = max(0, int(math.floor((bbox[1] - B.Y0) / B.RES)))
        j1 = min(B.NY - 1, int(math.floor((bbox[4] - B.Y0) / B.RES)))
        k0 = max(0, int(math.floor((bbox[2] - B.Z0) / B.RES)))
        k1 = min(B.NZ - 1, int(math.floor((bbox[5] - B.Z0) / B.RES)))
        if i1 >= i0 and j1 >= j0 and k1 >= k0:
            avoid_mask[k0:k1+1, j0:j1+1, i0:i1+1] = True

    def block_ball(center, rad_mm=8.0):
        r_c = int(math.ceil(rad_mm / B.RES))
        cc = B.world_to_cell(center)
        for dx in range(-r_c, r_c + 1):
            for dy in range(-r_c, r_c + 1):
                for dz in range(-r_c, r_c + 1):
                    if dx*dx + dy*dy + dz*dz <= (r_c + 0.5)**2:
                        x, y, z = cc[0]+dx, cc[1]+dy, cc[2]+dz
                        if 0 <= x < B.NX and 0 <= y < B.NY and 0 <= z < B.NZ:
                            avoid_mask[z, y, x] = True

    for attempt in range(20):
        ta = time.time()
        occ_work = occ_all | avoid_mask
        occ_blocked = B.dilate_grid(occ_work, 3)

        def pick_axis_lead(anchor_pt, axis_u, seed_pt, vary_axes):
            ul = math.sqrt(sum(v*v for v in axis_u))
            u = [v/ul for v in axis_u]
            (c1_idx, d1_list), (c2_idx, d2_list) = vary_axes
            cands = []
            for dd in [6.0, 8.0, 10.0, 12.0, 15.0, 18.0, 22.0]:
                for d1 in d1_list:
                    for d2 in d2_list:
                        a_pt = list(anchor_pt)
                        a_pt[c1_idx] += d1
                        a_pt[c2_idx] += d2
                        pw = [a_pt[i] + u[i]*dd for i in range(3)]
                        c = B.world_to_cell(pw)
                        if not (0 <= c[0] < B.NX and 0 <= c[1] < B.NY and 0 <= c[2] < B.NZ):
                            continue
                        if occ_blocked[c[2], c[1], c[0]] or occ_work[c[2], c[1], c[0]]:
                            continue
                        cands.append((dd + 0.35*abs(d1) + 0.35*abs(d2), a_pt, c, tuple(pw)))
            cands.sort(key=lambda x: x[0])
            for _, a_pt, c, pw in cands:
                if not B.segment_clear(a_pt, pw, occ_work, skip_start_mm=2.2, skip_end_mm=0.5):
                    continue
                wpts = B.parallel_offsets([a_pt, pw], 2.9, 4)
                cyls = []
                for wp in wpts:
                    pa, pb = App.Vector(*wp[0]), App.Vector(*wp[1])
                    dv = pb - pa
                    if dv.Length > 0.4:
                        cyls.append(Part.makeCylinder(0.56, dv.Length, pa, dv))
                res = idx_obj.check_shapes(cyls, extra_solid_groups={**extra_wire_groups})
                if not res["by_comp"]:
                    return c, pw, a_pt
            raise RuntimeError("no axis lead point")

        lead_dir_map = {"ATX24": (0, 0, -1), "EPS8": (0, 0, -1), "GPU_PCIe": (0, 0, 1)}
        su = lead_dir_map.get(branch, (0, 0, -1))
        sp0 = list(spec["start_pt"])
        sp0[2] += 0.22 if su[2] > 0 else -0.22
        ep0 = (spec["end_pt"][0], 43.5, spec["end_pt"][2])
        try:
            rot = attempt % 5
            d1_base = [-4, -2, 0, 2, 4]
            d2_base = [-8, -4, 0, 4, 8]
            s_cell, s_w, s_anchor = pick_axis_lead(tuple(sp0), su, spec["start_pre"], ((0, tuple(d1_base[rot:] + d1_base[:rot])), (1, tuple(d2_base[::-1] if attempt % 2 else d2_base))))
            g_cell, g_w, g_pw_anchor = pick_axis_lead(ep0, (0, -1, 0), spec["end_pre"], ((0, (-8, -4, -2, 0, 2, 4, 8)), (2, (-6, -3, 0, 3, 6))))
            grid_path = B.astar_6(occ_blocked, s_cell, g_cell)
        except Exception as e:
            log(f"attempt {attempt+1} lead/A* fail: {e}")
            continue

        interior = B.simplify_path([B.cell_to_world(c) for c in grid_path], occ_blocked)
        s_w_exact = B.cell_to_world(s_cell)
        g_w_exact = B.cell_to_world(g_cell)
        # Strict pure-axis lead points: s_anchor -> lead_s_point along u, and lead_g_point -> anchor_end along +Y
        lead_s_point = (s_w[0], s_w[1], s_w[2])  # exact axis point on ray from s_anchor along u (a_pt + u*dd) -- note s_w returned by pick_axis_lead IS pw exact axis point
        # anchor_s uses same lateral a_pt coordinates as s_anchor so segment s_anchor->s_w is exactly along axis u (s_w returned by pick_axis_lead equals a_pt+u*dd and s_anchor is a_pt)
        anchor_s = tuple(s_anchor)
        anchor_end_pt = (g_w[0], 44.95, g_w[2])
        ctrl = [anchor_s, lead_s_point] + interior[1:-1] + [g_w_exact, anchor_end_pt]
        # Note interior[1:-1] excludes grid endpoints; ensure straight connection lead_s_point -> interior[1]
        # For pure-axis end segment ensure point before anchor_end is g_w (pure axis): build explicitly
        mid_only = interior[1:-1]
        clean_ctrl = [anchor_s, lead_s_point]
        for p in mid_only:
            if math.sqrt(sum((p[i]-clean_ctrl[-1][i])**2 for i in range(3))) > 2.5:
                clean_ctrl.append(tuple(p))
        clean_ctrl.extend([g_w, anchor_end_pt])
        dedup = [clean_ctrl[0]]
        for pt in clean_ctrl[1:]:
            if math.sqrt(sum((pt[i]-dedup[-1][i])**2 for i in range(3))) > 2.5:
                dedup.append(pt)
        # Smooth sharp corners via truncation (keeps endpoints fixed, points stay on original segments so end axis rays preserved)
        centerline = smooth_sharp_corners(dedup, max_turn_deg=48.0, chamfer_len=7.0, passes=2)
        centerline = resample_polyline(centerline, step=4.0)

        wr_now = max(0.46, 0.58 - 0.015 * attempt)
        wires_pts = B.parallel_offsets(centerline, 2.85, 4)
        wire_shapes = [B.build_wire_compound(w, wr_now) for w in wires_pts]
        if len(wire_shapes) != 4 or any(wsh.isNull() or wsh.Volume < 10.0 for wsh in wire_shapes):
            log(f"attempt {attempt+1} wire build empty")
            continue

        res = idx_obj.check_shapes(wire_shapes, extra_solid_groups={**extra_wire_groups})
        hits = res["by_comp"]
        sib_hits = []
        # Fast sibling check via solid-level numpy-prefilter in pairs
        for wi in range(4):
            for wj in range(wi+1, 4):
                # Use index.check_shapes on wire wi against group of wire wj? extra_solid_groups only aggregates by group name; do direct loop on solids with bbox filter vectorized via numpy
                import numpy as _np
                sA = wire_shapes[wi].Solids
                sB = wire_shapes[wj].Solids
                arrA = _np.array([[x.BoundBox.XMin, x.BoundBox.YMin, x.BoundBox.ZMin, x.BoundBox.XMax, x.BoundBox.YMax, x.BoundBox.ZMax] for x in sA])
                arrB = _np.array([[x.BoundBox.XMin, x.BoundBox.YMin, x.BoundBox.ZMin, x.BoundBox.XMax, x.BoundBox.YMax, x.BoundBox.ZMax] for x in sB])
                mask = (( _np.minimum(arrA[:,3:4], arrB[:,3].reshape(1,-1)) - _np.maximum(arrA[:,0:1], arrB[:,0].reshape(1,-1)) > 0.02 )
                         & (_np.minimum(arrA[:,4:5], arrB[:,4].reshape(1,-1)) - _np.maximum(arrA[:,1:2], arrB[:,1].reshape(1,-1)) > 0.02)
                         & (_np.minimum(arrA[:,5:6], arrB[:,5].reshape(1,-1)) - _np.maximum(arrA[:,2:3], arrB[:,2].reshape(1,-1)) > 0.02))
                ii, jj = _np.nonzero(mask)
                v = 0.0
                for a_i, b_j in zip(ii.tolist(), jj.tolist()):
                    c = sA[a_i].common(sB[b_j])
                    if not c.isNull() and c.Volume > 0.01:
                        v += c.Volume
                if v > 0.01:
                    sib_hits.append((wi, wj, v))
        sib_vol = sum(x[2] for x in sib_hits)

        env_bad = []
        for wi, wsh in enumerate(wire_shapes):
            wb = wsh.BoundBox
            if wb.ZMin < 2.0 or wb.ZMax > 97.0 or wb.XMin < 2.0 or wb.XMax > 198.0 or wb.YMin < 2.0 or wb.YMax > 198.5:
                env_bad.append((wi, round(wb.ZMin,1), round(wb.ZMax,1)))

        log(f"attempt {attempt+1} CHAMFER verify in {time.time()-ta:.1f}s: ext={hits} sib={round(sib_vol,2)} pts={res['points'][:4]}")

        if len(wire_shapes) == 4 and not hits and not env_bad:
            branch_comp = Part.makeCompound([own_plug] + wire_shapes)
            if branch_comp.isNull() or not branch_comp.isValid():
                log(f"attempt {attempt+1} branch compound invalid")
                continue
            doc = App.newDocument(f"FastBranch_{branch}")
            root = doc.addObject("App::Part", "ComponentRoot")
            pf = doc.addObject("Part::Feature", f"{branch}_CableHarness")
            pf.Label = f"{spec['branch']} 完整连续供电线束（含注塑插头，与外部零干涉）"
            pf.Shape = branch_comp
            pf.addProperty("App::PropertyColor", "BaseColor", "Style")
            pf.BaseColor = tuple(spec["colors"][1])
            root.addObject(pf)
            doc.recompute()
            out_p = CACHE_DIR / f"{branch}_branch.FCStd"
            doc.saveAs(str(out_p))
            log(f"SUCCESS continuous harness (single Part::Feature, no cut) saved {out_p} total {time.time()-t0:.1f}s")
            App.closeDocument(doc.Name)
            return {"branch": branch, "ok": True}

        last_hits = hits
        for h in hits:
            # Block expanded overlap region for obstacle components and other-branch blockers; skip own-plug only via region far from own plug anchor
            own_k = {'ATX24': 'PLUG_ATX', 'EPS8': 'PLUG_EPS', 'GPU_PCIe': 'PLUG_GPU'}[branch]
            if h[0] == own_k:
                continue
            # Block overlap bboxes associated with this component or general region boxes not near own plug face
        # Use hit_boxes filtered to exclude tiny boxes sitting exactly on own plug face (within 1.2mm Z of own plug bottom/top and inside own plug XY)
        zb_min, zb_max = spec["box"][2], spec["box"][2] + spec["box"][5]
        x0p, y0p, _, dxp, dyp, _ = spec["box"]
        for hb in res["hit_boxes"]:
            cx = 0.5 * (hb[0] + hb[3]); cy = 0.5 * (hb[1] + hb[4]); cz = 0.5 * (hb[2] + hb[5])
            near_own_plug_face = (x0p - 2 <= cx <= x0p + dxp + 2) and (y0p - 2 <= cy <= y0p + dyp + 2) and (zb_min - 2.5 <= cz <= zb_max + 2.5)
            if not near_own_plug_face:
                block_box(hb)
        for wi, zmn, zmx in env_bad:
            if zmx > 97.0:
                block_ball((60.0, 90.0, 92.0), rad_mm=25.0)
            if zmn < 2.0:
                block_ball((60.0, 90.0, 4.0), rad_mm=20.0)

    raise RuntimeError(f"Branch {branch} failed all attempts; last hits={last_hits}, sib={sib_vol}")


def merge_fast_branches():
    B.PLUGS  # touch
    all_branch_shapes = []
    for sp in B.PLUGS:
        bname = sp["branch"]
        p = CACHE_DIR / f"{bname}_branch.FCStd"
        if not p.exists():
            raise RuntimeError(f"Missing fast branch {p}")
        d = App.openDocument(str(p))
        shs = [(ch.Name, ch.Label, ch.Shape.copy(), tuple(ch.BaseColor)) for ch in d.getObject("ComponentRoot").Group if ch.TypeId == "Part::Feature"]
        all_branch_shapes.append((bname, shs))
        App.closeDocument(d.Name)

    cross_hits = []
    for i in range(len(all_branch_shapes)):
        for j in range(i+1, len(all_branch_shapes)):
            ka, fa = all_branch_shapes[i]
            kb, fb = all_branch_shapes[j]
            for na, la, sha, _ in fa:
                for nb, lb, shb, _ in fb:
                    v = B.pair_overlap_solid_sum(sha, shb) if hasattr(B, "pair_overlap_solid_sum") else 0.0
                    if v == 0.0:
                        # compute inline
                        for a in sha.Solids:
                            sba = a.BoundBox
                            for b in shb.Solids:
                                sbb = b.BoundBox
                                if min(sba.XMax, sbb.XMax) - max(sba.XMin, sbb.XMin) <= 0.02 or min(sba.YMax, sbb.YMax) - max(sba.YMin, sbb.YMin) <= 0.02 or min(sba.ZMax, sbb.ZMax) - max(sba.ZMin, sbb.ZMin) <= 0.02:
                                    continue
                                c = a.common(b)
                                if not c.isNull() and c.Volume > 0.01:
                                    v += c.Volume
                    if v > 0.05:
                        cross_hits.append({"a_branch": ka, "b_branch": kb, "a_obj": na, "b_obj": nb, "vol_mm3": round(v, 2)})

    for name in list(App.listDocuments().keys()):
        try:
            App.closeDocument(name)
        except Exception:
            pass
    key = S.CABLE_COMPONENT_KEY
    doc = App.newDocument(key)
    doc.Label = S.CABLE_COMPONENT_LABEL
    root = doc.addObject("App::Part", "ComponentRoot")
    root.Label = S.CABLE_COMPONENT_LABEL
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = key
    root.addProperty("App::PropertyString", "RoutingMethod", "Spec")
    root.RoutingMethod = "Parallel 3D voxel A* per branch (obstacle slab index + numpy prefilter + exact solid common=0), parallel-transport 4-wire bundles."

    idx = 0
    for bname, shs in all_branch_shapes:
        for src_name, lab, sh, col in shs:
            f = doc.addObject("Part::Feature", f"{key}_F{idx:03d}")
            f.Label = lab
            f.Shape = sh
            f.addProperty("App::PropertyColor", "BaseColor", "Style")
            f.BaseColor = col
            root.addObject(f)
            idx += 1

    doc.recompute()
    out_path = S.COMP_DIR / f"{key}.FCStd"
    doc.saveAs(str(out_path))
    rep = {"file": str(out_path), "features": idx, "cross_branch_overlaps": cross_hits}
    S.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (S.REPORT_DIR / "cable_routing_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FAST MERGE RESULT:", json.dumps(rep, ensure_ascii=False), flush=True)
    return rep
