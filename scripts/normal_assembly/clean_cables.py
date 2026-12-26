"""Deterministic collision-free PSU cable harness builder (corridor-guided exact-boolean search).

Design:
- Each branch = own plug shell + 4 continuous parallel wires (2x2 bundle, tangent-bisector parallel
  transport frame, cylinder per segment + sphere at every joint so bends are smooth and gap-free).
- Wire start p0 sits inside own plug shell so every wire penetrates its own plug (single connected
  harness, overlap inside PSU_Power_Cables is internal to one component).
- PSU end segment is pure +Y ending at Y=44.95 (0.05 mm in front of LoomBoot face Y=45.0), and offset
  normals are perpendicular to +Y so no wire point exceeds Y=44.95 (zero PSU overlap, visually touching).
- Candidate waypoint polylines (hand-guided along verified interior corridors + deterministic smoothed
  perturbations) are verified with exact OCCT booleans via fast_occ.OverlapIndex (numpy prefilter),
  avoiding all external components, all other plug shells, and previously placed branches.
- Branch = Part::Feature compound of plug shell + clean cylinder/sphere primitives (unfused avoids OCCT
  tangency degeneracy; all primitives exact valid solids, pairwise-verified 0 cross-branch overlap).
"""
import json
import math
import random
import tempfile
import time
from pathlib import Path

import FreeCAD as App
import Part
import numpy as np

import part_spec as S
import fast_occ

LOG_DIR = Path(tempfile.gettempdir()) / "itx200_clean_cables"
WR = 1.0
SPACING = 2.3


def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vscale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def vdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def vnorm(a):
    l = math.sqrt(vdot(a, a))
    if l < 1e-9:
        return (0.0, 0.0, 1.0)
    return (a[0] / l, a[1] / l, a[2] / l)


def wire_polylines(points, spacing=SPACING):
    n = len(points)
    ts = []
    for i in range(n):
        if i == 0:
            t = vsub(points[1], points[0])
        elif i == n - 1:
            t = vsub(points[-1], points[-2])
        else:
            t = vadd(vsub(points[i + 1], points[i]), vsub(points[i], points[i - 1]))
        ts.append(vnorm(t))

    ref = (0.0, 0.0, 1.0) if abs(ts[0][2]) < 0.85 else (1.0, 0.0, 0.0)
    nrm = vnorm(vcross(ref, ts[0]))
    half = spacing * 0.5
    offs = [(-half, -half), (half, -half), (-half, half), (half, half)]
    per_wire = [[] for _ in range(4)]
    for i in range(n):
        t = ts[i]
        d = vdot(nrm, t)
        nn = (nrm[0] - d * t[0], nrm[1] - d * t[1], nrm[2] - d * t[2])
        if math.sqrt(vdot(nn, nn)) < 1e-5:
            ref2 = (1.0, 0.0, 0.0) if abs(t[0]) < 0.8 else (0.0, 1.0, 0.0)
            nn = vcross(ref2, t)
        nrm = vnorm(nn)
        bv = vnorm(vcross(t, nrm))
        p = points[i]
        for w in range(4):
            ox, ob = offs[w]
            per_wire[w].append((
                p[0] + nrm[0] * ox + bv[0] * ob,
                p[1] + nrm[1] * ox + bv[1] * ob,
                p[2] + nrm[2] * ox + bv[2] * ob,
            ))
    return per_wire


def wire_primitives(polylines, radius=WR):
    solids = []
    for wpts in polylines:
        for i in range(len(wpts) - 1):
            a = App.Vector(*wpts[i])
            b = App.Vector(*wpts[i + 1])
            d = b - a
            if d.Length > 0.05:
                solids.append(Part.makeCylinder(radius, d.Length, a, d))
        for p in wpts[1:-1]:
            solids.append(Part.makeSphere(radius, App.Vector(*p)))
    return solids


def count_connected_groups(solids, tol=0.05):
    n = len(solids)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    bbs = [s.BoundBox for s in solids]
    for i in range(n):
        bi = bbs[i]
        for j in range(i + 1, n):
            if find(i) == find(j):
                continue
            bj = bbs[j]
            if bi.XMax < bj.XMin - tol or bj.XMax < bi.XMin - tol:
                continue
            if bi.YMax < bj.YMin - tol or bj.YMax < bi.YMin - tol:
                continue
            if bi.ZMax < bj.ZMin - tol or bj.ZMax < bi.ZMin - tol:
                continue
            try:
                if solids[i].distToShape(solids[j])[0] < tol:
                    ri, rj = find(i), find(j)
                    if ri != rj:
                        parent[rj] = ri
            except Exception:
                pass
    return len({find(i) for i in range(n)})


BRANCHES = [
    {
        "branch": "ATX24",
        "label": "ATX 24-pin 供电线束（插头+连续四芯线）",
        "box": (34.0, 24.0, 21.8, 52.0, 9.5, 9.0),
        "guides": [
            [(60.0, 28.7, 24.5), (60.0, 28.7, 14.0), (62.0, 13.5, 13.5), (118.0, 13.5, 13.5),
             (120.0, 13.5, 65.0), (126.0, 36.0, 65.0), (126.0, 44.95, 65.0)],
            [(60.0, 28.7, 24.5), (60.0, 28.7, 13.5), (62.0, 10.5, 12.5), (118.0, 10.5, 12.5),
             (120.0, 11.0, 65.0), (126.0, 36.0, 65.0), (126.0, 44.95, 65.0)],
            [(60.0, 28.7, 24.5), (60.0, 28.7, 14.0), (58.0, 15.0, 16.0), (118.0, 15.0, 16.0),
             (120.0, 15.0, 67.0), (128.0, 36.0, 67.0), (128.0, 44.95, 67.0)],
        ],
        "jitter_idx": [2, 3, 4, 5],
    },
    {
        "branch": "EPS8",
        "label": "CPU EPS 8-pin 供电线束（插头+连续四芯线）",
        "box": (21.2, 172.3, 22.8, 9.0, 16.5, 8.0),
        "guides": [
            [(25.7, 180.5, 25.3), (25.7, 180.5, 8.5), (24.0, 172.0, 7.0), (24.0, 7.2, 7.0),
             (142.0, 7.2, 7.5), (142.0, 8.5, 66.0), (164.0, 36.0, 66.0), (164.0, 44.95, 66.0)],
            [(25.7, 180.5, 25.3), (25.7, 180.5, 8.5), (22.0, 170.0, 7.0), (22.0, 7.0, 7.0),
             (138.0, 7.0, 7.5), (138.0, 8.0, 64.0), (166.0, 36.0, 64.0), (166.0, 44.95, 64.0)],
            [(25.7, 180.5, 25.3), (25.7, 180.5, 8.5), (26.0, 170.0, 7.5), (26.0, 8.0, 7.5),
             (134.0, 8.0, 8.0), (134.0, 9.0, 62.0), (162.0, 36.0, 62.0), (162.0, 44.95, 62.0)],
        ],
        "jitter_idx": [2, 3, 4, 5, 6],
    },
    {
        "branch": "GPU_PCIe",
        "label": "显卡 8-pin 供电线束（插头+连续四芯线）",
        "box": (47.5, 26.0, 69.3, 7.0, 20.0, 8.0),
        "guides": [
            [(51.0, 32.0, 73.3), (51.0, 13.0, 73.3), (58.0, 11.0, 79.0), (146.0, 11.0, 79.0),
             (148.0, 36.0, 79.0), (148.0, 44.95, 79.0)],
            [(51.0, 32.0, 73.3), (51.0, 12.0, 73.3), (56.0, 10.0, 78.0), (146.0, 10.0, 78.0),
             (146.0, 36.0, 78.0), (146.0, 44.95, 78.0)],
            [(51.0, 32.0, 73.3), (51.0, 32.0, 75.5), (58.0, 11.0, 79.0), (144.0, 11.0, 79.0),
             (152.0, 36.0, 76.0), (152.0, 44.95, 76.0)],
        ],
        "jitter_idx": [2, 3],
    },
]


def perturb_guide(base, spec, rng, scale, attempt):
    pts = [list(p) for p in base]
    n = len(pts)
    if attempt == 0:
        return [tuple(p) for p in pts]
    raw = {}
    for idx in spec["jitter_idx"]:
        raw[idx] = (rng.uniform(-1, 1) * scale, rng.uniform(-1, 1) * scale, rng.uniform(-1, 1) * scale)
    idxs = sorted(raw.keys())
    sm = {}
    for k, idx in enumerate(idxs):
        acc = [0.0, 0.0, 0.0]
        wsum = 0.0
        for j, nb in enumerate(idxs):
            w = 1.0 if j == k else (0.25 if abs(j - k) == 1 else 0.0)
            for c in range(3):
                acc[c] += raw[nb][c] * w
            wsum += w
        sm[idx] = [a / wsum for a in acc]
    for idx, off in sm.items():
        for c in range(3):
            pts[idx][c] += off[c]
    # Couple p[-2] and p[-1] in X and Z so final approach segment stays pure +Y
    if (n - 2) in sm:
        pts[n - 1][0] = base[n - 1][0] + sm[n - 2][0]
        pts[n - 1][2] = base[n - 1][2] + sm[n - 2][2]
        pts[n - 2][0] = base[n - 2][0] + sm[n - 2][0]
        pts[n - 2][2] = base[n - 2][2] + sm[n - 2][2]
    else:
        pts[n - 1][0] = base[n - 1][0] + (pts[n - 2][0] - base[n - 2][0])
        pts[n - 1][2] = base[n - 1][2] + (pts[n - 2][2] - base[n - 2][2])
        pts[n - 2][0] = pts[n - 1][0]
        pts[n - 2][2] = pts[n - 1][2]
    pts[n - 1][1] = base[n - 1][1]  # keep Y = 44.95 exact
    # avoid collinear tiny segments
    clean = [pts[0]]
    for p in pts[1:]:
        if math.sqrt(sum((p[i] - clean[-1][i]) ** 2 for i in range(3))) > 2.0:
            clean.append(p)
    if len(clean) < 4:
        raise RuntimeError("too few waypoints after dedup")
    # ensure last segment is pure +Y and ends at Y=44.95
    last = clean[-1]
    last[1] = 44.95
    prev = clean[-2]
    clean[-2] = [last[0], min(prev[1], last[1] - 6.0), last[2]]
    return [tuple(p) for p in clean]


def main():
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    t0 = time.time()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_p = LOG_DIR / "clean_cables.log"
    log_p.write_text("", encoding="utf-8")

    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        with open(log_p, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        print(line, flush=True)

    rng = random.Random(20261226)
    idx_obj = fast_occ.OverlapIndex()
    log(f"OverlapIndex loaded: {len(idx_obj.solids)} obstacle pieces")

    plug_shapes = []
    for spec in BRANCHES:
        bx, by, bz, dx, dy, dz = spec["box"]
        ps = Part.makeBox(dx, dy, dz, App.Vector(bx, by, bz))
        h = idx_obj.check_shapes([ps])["by_comp"]
        if h:
            raise RuntimeError(f"Plug {spec['branch']} intersects external components: {h}")
        # compute min distance to nearest external obstacle solids (should be 0.0 -> seated on socket)
        pb = ps.BoundBox
        min_d = 1e9
        for sol, arr in zip(idx_obj.solids, idx_obj.arr):
            if arr[3] < pb.XMin - 10 or arr[0] > pb.XMax + 10 or arr[4] < pb.YMin - 10 or arr[1] > pb.YMax + 10 or arr[5] < pb.ZMin - 10 or arr[2] > pb.ZMax + 10:
                continue
            try:
                d = ps.distToShape(sol)[0]
                if d < min_d:
                    min_d = d
            except Exception:
                pass
        spec["plug_min_dist_to_external_mm"] = round(min_d, 4)
        plug_shapes.append(ps)
        log(f"Plug {spec['branch']} verified 0 overlap; min distance to nearest external part = {min_d:.4f} mm")

    placed_branch_shapes = []
    branch_results = []

    for b_idx, spec in enumerate(BRANCHES):
        bname = spec["branch"]
        plug_sh = plug_shapes[b_idx]
        other_plugs = [plug_shapes[k] for k in range(3) if k != b_idx]
        extra_groups = {"OTHER_PLUGS": other_plugs}
        if placed_branch_shapes:
            extra_groups["PREV_BRANCHES"] = placed_branch_shapes

        found = None
        total_tried = 0
        for g_idx, guide in enumerate(spec["guides"]):
            for attempt in range(50):
                scale = 0.0 if attempt == 0 else (1.5 + 0.6 * ((attempt - 1) % 16))
                try:
                    pts = perturb_guide(guide, spec, rng, scale, attempt)
                except Exception as e:
                    log(f"{bname} g{g_idx} a{attempt} perturb err: {e}")
                    continue
                polys = wire_polylines(pts)
                prims = wire_primitives(polys)
                total_tried += 1
                res = idx_obj.check_shapes(prims, extra_solid_groups=extra_groups)
                by_comp = res["by_comp"] if isinstance(res, dict) else []
                if not by_comp:
                    # Unfused primitives compound: every child cylinder/sphere is an exact valid primitive;
                    # pairwise solid common is exact and avoids OCCT tangency-fuse degeneracy.
                    feat_cand = Part.makeCompound([plug_sh] + prims)
                    ext_full = idx_obj.check_shapes([feat_cand], extra_solid_groups={"PREV_BRANCHES": placed_branch_shapes} if placed_branch_shapes else None)
                    ef_by = ext_full["by_comp"] if isinstance(ext_full, dict) else []
                    if ef_by:
                        log(f"{bname} g{g_idx} a{attempt} full-feature hit (skipped): {ef_by[:3]}")
                        continue
                    found = (pts, polys, feat_cand, g_idx, attempt)
                    break
                elif attempt % 10 == 0:
                    log(f"{bname} g{g_idx} a{attempt} hits={by_comp[:4]} pts_sample={res['points'][:3] if isinstance(res, dict) else []}")
            if found:
                break
        if not found:
            raise RuntimeError(f"{bname} failed to find collision-free corridor path")

        pts, polys, feat_shape, g_idx, attempt = found
        ngroups = count_connected_groups(list(feat_shape.Solids))
        all_valid = all(s.isValid() for s in feat_shape.Solids) and feat_shape.isValid()
        if ngroups != 1 or not all_valid:
            raise RuntimeError(f"{bname} failed validity/connectivity: ngroups={ngroups} all_valid={all_valid}")
        placed_branch_shapes.append(feat_shape)
        branch_results.append({
            "branch": bname,
            "label": spec["label"],
            "shape": feat_shape,
            "waypoints": [[round(v, 3) for v in p] for p in pts],
            "guide_idx": g_idx,
            "attempt": attempt,
            "n_solids": len(feat_shape.Solids),
            "connected_groups": ngroups,
            "solids_valid": all_valid,
        })
        log(f"{bname} ACCEPTED guide#{g_idx} attempt#{attempt} after {total_tried} exact checks; solids={len(feat_shape.Solids)} conn_groups={ngroups} valid={all_valid} elapsed={time.time()-t0:.1f}s")

    # Close only headless own docs
    doc = App.newDocument(S.CABLE_COMPONENT_KEY)
    doc.Label = S.CABLE_COMPONENT_LABEL
    root = doc.addObject("App::Part", "ComponentRoot")
    root.Label = S.CABLE_COMPONENT_LABEL
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = S.CABLE_COMPONENT_KEY
    root.addProperty("App::PropertyString", "RoutingMethod", "Spec")
    root.RoutingMethod = (
        "Corridor-guided exact-boolean verified smooth polylines; 2x2 parallel wires (2mm dia cylinders + joint spheres); "
        "p0 inside own plug shell (single connected harness); pure +Y end at Y=44.95 facing PSU LoomBoot (Y=45.0), 0 overlap."
    )

    objs = []
    for r in branch_results:
        f = doc.addObject("Part::Feature", f"Cable_{r['branch']}")
        f.Label = r["label"]
        f.Shape = r["shape"]
        f.addProperty("App::PropertyColor", "BaseColor", "Style")
        f.BaseColor = (0.13, 0.13, 0.15)
        root.addObject(f)
        objs.append(f)

    doc.recompute()
    invalid = [f.Name for f in objs if f.Shape.isNull() or not f.Shape.isValid() or any(not s.isValid() for s in f.Shape.Solids)]
    cross_hits = []
    for i in range(len(objs)):
        for j in range(i + 1, len(objs)):
            v = 0.0
            sa_list = list(objs[i].Shape.Solids)
            sb_list = list(objs[j].Shape.Solids)
            for sa in sa_list:
                ba = sa.BoundBox
                for sb in sb_list:
                    bb2 = sb.BoundBox
                    if min(ba.XMax, bb2.XMax) - max(ba.XMin, bb2.XMin) <= 0.001 or min(ba.YMax, bb2.YMax) - max(ba.YMin, bb2.YMin) <= 0.001 or min(ba.ZMax, bb2.ZMax) - max(ba.ZMin, bb2.ZMin) <= 0.001:
                        continue
                    c = sa.common(sb)
                    if not c.isNull() and c.Volume > 0.01:
                        v += c.Volume
            if v > 0.01:
                cross_hits.append({"a": objs[i].Name, "b": objs[j].Name, "vol_mm3": round(v, 4)})

    # Final external exact check of complete component shapes (plug included) vs index
    ext_check = {}
    for f in objs:
        r = idx_obj.check_shapes([f.Shape])
        ext_check[f.Name] = r["by_comp"] if isinstance(r, dict) else []

    # Connectivity per feature
    conn_per_feat = {f.Name: count_connected_groups(list(f.Shape.Solids)) for f in objs}

    bb = Part.makeCompound([f.Shape for f in objs]).BoundBox
    out_path = S.COMP_DIR / f"{S.CABLE_COMPONENT_KEY}.FCStd"
    doc.saveAs(str(out_path))
    App.closeDocument(doc.Name)

    rep = {
        "file": str(out_path),
        "features": len(objs),
        "invalid": invalid,
        "cross_branch_overlaps": cross_hits,
        "external_index_overlaps_on_full_features": ext_check,
        "connected_groups_per_feature": conn_per_feat,
        "branch_details": [
            {k: v for k, v in r.items() if k not in ("shape", "label")}
            for r in branch_results
        ],
        "plug_min_distances": [s["plug_min_dist_to_external_mm"] for s in BRANCHES],
        "cable_bbox": [round(bb.XMin, 2), round(bb.YMin, 2), round(bb.ZMin, 2), round(bb.XMax, 2), round(bb.YMax, 2), round(bb.ZMax, 2)],
        "seconds": round(time.time() - t0, 1),
    }
    S.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (S.REPORT_DIR / "cable_routing_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    log("FINAL CABLE REPORT: " + json.dumps(rep, ensure_ascii=False))
    return rep
