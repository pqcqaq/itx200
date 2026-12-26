"""Standalone parallel per-branch cable routing module (importable in freecadcmd)."""
import hashlib
import math
import os
import tempfile
import time
from pathlib import Path

import FreeCAD as App
import Part
import numpy as np

import part_spec as S
import build_psu_cables as B

BRANCH_CACHE_DIR = Path(tempfile.gettempdir()) / "itx200_cable_branch_cache"


def get_base_grid_and_obstacles():
    obs_entries = B.load_world_obstacles(exclude_cables=True)
    all_base_shapes = [sh for _, shs in obs_entries for sh in shs]
    sig_src = "|".join(f"{p.name}:{p.stat().st_size}:{int(p.stat().st_mtime)}" for p in sorted(S.COMP_DIR.glob("*.FCStd")) if p.stem != S.CABLE_COMPONENT_KEY)
    sig = hashlib.md5(sig_src.encode()).hexdigest()[:16]
    cache_file = Path(tempfile.gettempdir()) / f"itx200_cable_occ_base_{B.NX}_{B.NY}_{B.NZ}_{sig}.npy"
    if cache_file.exists():
        occ_base = np.load(str(cache_file))
    else:
        occ_base = np.zeros((B.NZ, B.NY, B.NX), dtype=bool)
        T_base = B.tessellate_to_triangles(all_base_shapes)
        B.rasterize_triangles_to_grid(T_base, occ_base)
        tmp_np = str(cache_file) + f".tmp{os.getpid()}.npy"
        np.save(tmp_np, occ_base)
        os.replace(tmp_np, str(cache_file))
    return obs_entries, occ_base


def pair_overlap_solid_sum(sa_sh, sb_sh):
    ba = sa_sh.BoundBox
    bb = sb_sh.BoundBox
    if min(ba.XMax, bb.XMax) - max(ba.XMin, bb.XMin) <= 0.001 or min(ba.YMax, bb.YMax) - max(ba.YMin, bb.YMin) <= 0.001 or min(ba.ZMax, bb.ZMax) - max(ba.ZMin, bb.ZMin) <= 0.001:
        return 0.0
    tot = 0.0
    for a in sa_sh.Solids:
        sba = a.BoundBox
        for b in sb_sh.Solids:
            sbb = b.BoundBox
            if min(sba.XMax, sbb.XMax) - max(sba.XMin, sbb.XMin) <= 0.02 or min(sba.YMax, sbb.YMax) - max(sba.YMin, sbb.YMin) <= 0.02 or min(sba.ZMax, sbb.ZMax) - max(sba.ZMin, sbb.ZMin) <= 0.02:
                continue
            c = a.common(b)
            if not c.isNull() and c.Volume > 0.01:
                tot += c.Volume
    return tot


def find_lead_point_fast(occ_blocked, occ_raw, anchor_pt, seed_pt, combined_obs, spacing, radius, max_radius=30.0):
    sc = B.world_to_cell(seed_pt)
    r_cells = int(math.ceil(max_radius / B.RES))
    cands = []
    nx, ny, nz = occ_blocked.shape[2], occ_blocked.shape[1], occ_blocked.shape[0]
    for dx in range(-r_cells, r_cells + 1):
        for dy in range(-r_cells, r_cells + 1):
            for dz in range(-r_cells, r_cells + 1):
                c = (sc[0] + dx, sc[1] + dy, sc[2] + dz)
                if not (0 <= c[0] < nx and 0 <= c[1] < ny and 0 <= c[2] < nz):
                    continue
                if occ_blocked[c[2], c[1], c[0]]:
                    continue
                pw = B.cell_to_world(c)
                d = math.sqrt(sum((pw[i] - anchor_pt[i])**2 for i in range(3)))
                if d < 2.5 or d > max_radius:
                    continue
                dist_pen = math.sqrt(sum((pw[i] - seed_pt[i])**2 for i in range(3)))
                cands.append((d + 0.5 * dist_pen, c, pw))
    cands.sort(key=lambda x: x[0])
    exact_tests = 0
    for _, c, pw in cands[:300]:
        if not B.segment_clear(anchor_pt, pw, occ_raw, skip_start_mm=0.5, skip_end_mm=0.5):
            continue
        wires_pts = B.parallel_offsets([anchor_pt, pw], spacing, 4)
        seg_shapes = []
        for wp in wires_pts:
            a = App.Vector(*wp[0])
            b = App.Vector(*wp[1])
            dvec = b - a
            ln = dvec.Length
            if ln < 0.5:
                continue
            seg_shapes.append(Part.makeCylinder(radius, ln, a, dvec))
        ok = True
        exact_tests += 1
        for s in seg_shapes:
            sb = s.BoundBox
            for key, shs in combined_obs:
                hit = False
                for sh in shs:
                    ob = sh.BoundBox
                    if min(sb.XMax, ob.XMax) - max(sb.XMin, ob.XMin) <= 0.001 or min(sb.YMax, ob.YMax) - max(sb.YMin, ob.YMin) <= 0.001 or min(sb.ZMax, ob.ZMax) - max(sb.ZMin, ob.ZMin) <= 0.001:
                        continue
                    cc = s.common(sh)
                    if not cc.isNull() and cc.Volume > 0.01:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            return c, pw, exact_tests
    raise RuntimeError(f"No collision-free lead point near {seed_pt} within {max_radius} mm (exact_tests={exact_tests})")


def run_one_branch():
    b_idx = int(os.environ["BRANCH_IDX"])
    spec = B.PLUGS[b_idx]
    branch = spec["branch"]
    BRANCH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    log_file = BRANCH_CACHE_DIR / f"{branch}.log"
    log_file.write_text("", encoding="utf-8")

    def blog(msg):
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")

    blog(f"start branch {branch}")
    obs_entries, occ_base = get_base_grid_and_obstacles()
    plug_shapes = []
    for sp in B.PLUGS:
        bx, by, bz, dx, dy, dz = sp["box"]
        plug_shapes.append(Part.makeBox(dx, dy, dz, App.Vector(bx, by, bz)))
    T_plugs = B.tessellate_to_triangles(plug_shapes, tol=0.6)

    occ_all = occ_base.copy()
    B.rasterize_triangles_to_grid(T_plugs, occ_all)

    bx, by, bz, dx, dy, dz = spec["box"]
    plug_shape = plug_shapes[b_idx]
    plug_hits = B.shape_overlap_list(plug_shape, obs_entries)
    if plug_hits:
        raise RuntimeError(f"Plug {branch} hits base obstacles: {plug_hits[:5]}")
    blog("plug verified clean")

    extra_obs_entries = list(obs_entries)
    extra_env = os.environ.get("EXTRA_BLOCKER_BRANCHES", "")
    if extra_env:
        ex_shapes = []
        for eb in extra_env.split(","):
            ep = BRANCH_CACHE_DIR / f"{eb}_branch.FCStd"
            if ep.exists():
                edoc = App.openDocument(str(ep))
                for ch in edoc.getObject("ComponentRoot").Group:
                    if ch.TypeId == "Part::Feature" and "Plug" not in ch.Name:
                        ex_shapes.append(ch.Shape.copy())
                App.closeDocument(edoc.Name)
        if ex_shapes:
            extra_obs_entries.append(("OTHER_BRANCHES", ex_shapes))
            T_extra_block = B.tessellate_to_triangles(ex_shapes, tol=0.6)
            B.rasterize_triangles_to_grid(T_extra_block, occ_all)
            blog(f"added extra blocker branches: {extra_env}")

    combined_obs = extra_obs_entries + [("PLUG_BODIES", plug_shapes)]

    for attempt in range(8):
        t_a = time.time()
        dil = spec["a_star_dilate"] + (attempt // 2)
        occ_blocked = B.dilate_grid(occ_all, dil)
        try:
            s_cell, s_w, ns_e = find_lead_point_fast(occ_blocked, occ_all, spec["start_pt"], spec["start_pre"], combined_obs, B.WIRE_SPACING, B.WIRE_RADIUS, max_radius=28.0 + 3*attempt)
            g_cell, g_w, ng_e = find_lead_point_fast(occ_blocked, occ_all, spec["end_pt"], spec["end_pre"], combined_obs, B.WIRE_SPACING, B.WIRE_RADIUS, max_radius=28.0 + 3*attempt)
            blog(f"attempt {attempt+1} leads found in {time.time()-t_a:.1f}s (exact_tests={ns_e},{ng_e})")
            grid_path = B.astar_6(occ_blocked, s_cell, g_cell)
            blog(f"attempt {attempt+1} A* path cells={len(grid_path)}")
        except RuntimeError as e:
            blog(f"attempt {attempt+1} lead/A* error: {e}")
            continue

        interior = B.simplify_path([B.cell_to_world(c) for c in grid_path], occ_blocked)
        s_w_exact = B.cell_to_world(s_cell)
        g_w_exact = B.cell_to_world(g_cell)
        full_ctrl = [spec["start_pt"], s_w_exact] + interior[1:-1] + [g_w_exact, spec["end_pt"]]
        dedup = [full_ctrl[0]]
        for p in full_ctrl[1:]:
            if math.sqrt(sum((p[i]-dedup[-1][i])**2 for i in range(3))) > 0.3:
                dedup.append(p)
        centerline = B.bezier_round_corners(dedup, radius=8.0 + attempt, samples=5)
        wires_pts = B.parallel_offsets(centerline, B.WIRE_SPACING, 4)
        wire_shapes = [B.build_wire_compound(w, B.WIRE_RADIUS) for w in wires_pts]

        rem_hits = []
        for wi, wsh in enumerate(wire_shapes):
            for h in B.shape_overlap_list(wsh, combined_obs):
                rem_hits.append((wi,) + h)
        if not rem_hits:
            for wi in range(len(wire_shapes)):
                for wj in range(wi+1, len(wire_shapes)):
                    vsib = 0.0
                    sA = wire_shapes[wi].Solids
                    sB = wire_shapes[wj].Solids
                    for sa in sA[::3]:
                        sba = sa.BoundBox
                        for sb_ in sB:
                            sbb = sb_.BoundBox
                            if min(sba.XMax, sbb.XMax) - max(sba.XMin, sbb.XMin) <= 0.02 or min(sba.YMax, sbb.YMax) - max(sba.YMin, sbb.YMin) <= 0.02 or min(sba.ZMax, sbb.ZMax) - max(sba.ZMin, sbb.ZMin) <= 0.02:
                                continue
                            c = sa.common(sb_)
                            if not c.isNull() and c.Volume > 0.01:
                                vsib += c.Volume
                    if vsib > 0.01:
                        rem_hits.append(("siblings", wi, wj, round(vsib, 2)))

        blog(f"attempt {attempt+1} verified in {time.time()-t_a:.1f}s, hits={len(rem_hits)} {str(rem_hits[:3]) if rem_hits else ''}")
        if not rem_hits:
            doc = App.newDocument(f"Branch_{branch}")
            root = doc.addObject("App::Part", "ComponentRoot")
            pf = doc.addObject("Part::Feature", f"{branch}_Plug")
            pf.Label = spec["plug_label"]
            pf.Shape = plug_shape
            pf.addProperty("App::PropertyColor", "BaseColor", "Style")
            pf.BaseColor = (0.08, 0.08, 0.09)
            root.addObject(pf)
            for wi, wsh in enumerate(wire_shapes):
                wf = doc.addObject("Part::Feature", f"{branch}_Wire{wi+1}")
                wf.Label = f"{branch} 供电导线 {wi+1}"
                wf.Shape = wsh
                wf.addProperty("App::PropertyColor", "BaseColor", "Style")
                wf.BaseColor = tuple(spec["colors"][wi])
                root.addObject(wf)
            doc.recompute()
            out_p = BRANCH_CACHE_DIR / f"{branch}_branch.FCStd"
            doc.saveAs(str(out_p))
            blog(f"SUCCESS saved {out_p}")
            App.closeDocument(doc.Name)
            return {"branch": branch, "ok": True, "attempt": attempt + 1}

    blog("FAILED all attempts")
    raise RuntimeError(f"Branch {branch} failed after 8 attempts")


def merge_branches():
    BRANCH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    all_branch_shapes = []
    for sp in B.PLUGS:
        p = BRANCH_CACHE_DIR / f"{sp['branch']}_branch.FCStd"
        if not p.exists():
            raise RuntimeError(f"Missing branch cache {p}")
        d = App.openDocument(str(p))
        shs = [(ch.Name, ch.Label, ch.Shape.copy(), tuple(ch.BaseColor) if "BaseColor" in ch.PropertiesList else (0.2, 0.2, 0.2)) for ch in d.getObject("ComponentRoot").Group if ch.TypeId == "Part::Feature"]
        all_branch_shapes.append((sp["branch"], shs))
        App.closeDocument(d.Name)

    cross_hits = []
    for i in range(len(all_branch_shapes)):
        for j in range(i+1, len(all_branch_shapes)):
            ka, fa = all_branch_shapes[i]
            kb, fb = all_branch_shapes[j]
            for na, la, sha, _ in fa:
                for nb, lb, shb, _ in fb:
                    v = pair_overlap_solid_sum(sha, shb)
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
    root.RoutingMethod = "Parallel 3D voxel A* per branch with clearance dilation, parallel-transport 4-wire bundles, exact solid-level OCCT common verification."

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
    invalid = [f.Name for f in root.Group if f.Shape.isNull() or not f.Shape.isValid() or len(f.Shape.Solids) == 0]
    if invalid:
        raise RuntimeError(f"Merged cable invalid: {invalid}")
    out_path = S.COMP_DIR / f"{key}.FCStd"
    doc.saveAs(str(out_path))

    rep = {"file": str(out_path), "features": idx, "invalid": invalid, "cross_branch_overlaps": cross_hits}
    S.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (S.REPORT_DIR / "cable_routing_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("MERGED CABLES:", json.dumps(rep, ensure_ascii=False), flush=True)
    return rep
