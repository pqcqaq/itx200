"""Generate collision-free PSU power cable harness component via 3D voxel A* routing.

Runs headless in freecadcmd. Reads already built component FCStd files (placed at their
assembly datum translations) as obstacles. Uses exact Z-slice parity rasterization on a
2 mm voxel grid, clearance dilation, 6-connected A*, line-of-sight smoothing, Bezier corner
rounding, parallel-transport multi-conductor offsets, and final exact OCCT common checks.
"""
import heapq
import json
import math
import time
from pathlib import Path

import FreeCAD as App
import Part
import numpy as np

import part_spec as S

# Grid setup (2 mm voxels covering whole case and margin)
X0, Y0, Z0 = -4.0, -6.0, -4.0
RES = 2.0
NX, NY, NZ = 106, 110, 56  # X up to 208, Y up to 214, Z up to 108

PLUGS = [
    {
        "branch": "ATX24",
        "plug_label": "ATX 24-pin 主板插头壳（贴合 ATX 插座底口）",
        "box": (34.0, 24.0, 21.8, 52.0, 9.5, 9.0),
        "start_pt": (60.0, 28.7, 21.62),
        "start_pre": (60.0, 28.7, 15.0),
        "end_pre": (130.0, 33.0, 70.0),
        "end_pt": (130.0, 44.2, 70.0),
        "colors": [(0.06, 0.06, 0.07), (0.88, 0.66, 0.12), (0.78, 0.12, 0.1), (0.06, 0.06, 0.07)],
        "a_star_dilate": 3,
    },
    {
        "branch": "EPS8",
        "plug_label": "CPU EPS 8-pin 插头壳（贴合 EPS 插座底口）",
        "box": (21.2, 172.3, 22.8, 9.0, 16.5, 8.0),
        "start_pt": (25.7, 180.5, 22.62),
        "start_pre": (25.7, 180.5, 16.6),
        "end_pre": (168.0, 33.0, 78.0),
        "end_pt": (168.0, 44.2, 78.0),
        "colors": [(0.88, 0.66, 0.12), (0.06, 0.06, 0.07), (0.88, 0.66, 0.12), (0.06, 0.06, 0.07)],
        "a_star_dilate": 3,
    },
    {
        "branch": "GPU_PCIe",
        "plug_label": "显卡 8-pin 供电插头壳（贴合显卡 Aux 插座顶口）",
        "box": (47.5, 26.0, 69.3, 7.0, 20.0, 8.0),
        "start_pt": (51.0, 36.0, 77.48),
        "start_pre": (51.0, 36.0, 83.5),
        "end_pre": (148.0, 33.0, 74.0),
        "end_pt": (148.0, 44.2, 74.0),
        "colors": [(0.88, 0.66, 0.12), (0.06, 0.06, 0.07), (0.06, 0.06, 0.07), (0.88, 0.66, 0.12)],
        "a_star_dilate": 3,
    },
]

WIRE_RADIUS = 0.80
WIRE_SPACING = 2.35  # center spacing; 2.35 - 2*0.80 = 0.75 mm clear gap between wires


def load_world_obstacles(exclude_cables=True):
    entries = []
    for p in sorted(S.COMP_DIR.glob("*.FCStd")):
        key = p.stem
        if exclude_cables and key == S.CABLE_COMPONENT_KEY:
            continue
        doc = App.openDocument(str(p))
        croot = doc.getObject("ComponentRoot")
        # Find datum translation: native entries from spec or 0
        t = [0.0, 0.0, 0.0]
        for s in S.NATIVE_COMPONENTS:
            if s["key"] == key:
                t = s["datum"]
                break
        pl = App.Placement(App.Vector(*t), App.Rotation())
        shapes = []
        for ch in croot.Group:
            if ch.TypeId == "Part::Feature" and not ch.Shape.isNull() and ch.Shape.Volume > 0:
                s = ch.Shape.copy()
                s.Placement = pl.multiply(s.Placement)
                shapes.append(s)
        entries.append((key, shapes))
        App.closeDocument(doc.Name)
    return entries


def tessellate_to_triangles(shapes, tol=0.6):
    tris = []
    for sh in shapes:
        try:
            verts, faces = sh.tessellate(tol)
        except Exception:
            continue
        if not verts or not faces:
            continue
        va = np.array([(v.x, v.y, v.z) for v in verts], dtype=np.float64)
        fa = np.array(faces, dtype=np.int64)
        tris.append(va[fa])
    if not tris:
        return np.zeros((0, 3, 3))
    T = np.concatenate(tris, axis=0)
    # Filter triangles inside grid XY/Z bbox neighborhood
    xmn, xmx = T[:, :, 0].min(axis=1), T[:, :, 0].max(axis=1)
    ymn, ymx = T[:, :, 1].min(axis=1), T[:, :, 1].max(axis=1)
    zmn, zmx = T[:, :, 2].min(axis=1), T[:, :, 2].max(axis=1)
    keep = (xmx >= X0) & (xmn <= X0 + NX * RES) & (ymx >= Y0) & (ymn <= Y0 + NY * RES) & (zmx >= Z0) & (zmn <= Z0 + NZ * RES)
    return T[keep]


def rasterize_triangles_to_grid(T, occ):
    """Exact Z-plane cross-section scanline parity rasterization from mesh triangles (fast numpy)."""
    if len(T) == 0:
        return
    zmn = T[:, :, 2].min(axis=1)
    zmx = T[:, :, 2].max(axis=1)
    for z_idx in range(NZ):
        zc = Z0 + z_idx * RES + 0.731  # non-integer offset avoids exact planar faces
        m = (zmn < zc) & (zmx > zc)
        idx = np.nonzero(m)[0]
        if len(idx) == 0:
            continue
        sub = T[idx]  # (K, 3, 3)
        segs_a = []
        segs_b = []
        for e in range(3):
            p1 = sub[:, e, :]
            p2 = sub[:, (e + 1) % 3, :]
            em = ((p1[:, 2] < zc) & (p2[:, 2] > zc)) | ((p2[:, 2] < zc) & (p1[:, 2] > zc))
            t = (zc - p1[em, 2]) / (p2[em, 2] - p1[em, 2])
            pts_xy = p1[em, :2] + t[:, None] * (p2[em, :2] - p1[em, :2])
            segs_a.append(pts_xy)
        # Each straddling triangle produces exactly 2 intersection edges; pair them per triangle
        all_edge_pts = []
        for e in range(3):
            p1 = sub[:, e, :]
            p2 = sub[:, (e + 1) % 3, :]
            em = ((p1[:, 2] < zc) & (p2[:, 2] > zc)) | ((p2[:, 2] < zc) & (p1[:, 2] > zc))
            all_edge_pts.append((np.nonzero(em)[0], p1[em, :2] + ((zc - p1[em, 2]) / (p2[em, 2] - p1[em, 2]))[:, None] * (p2[em, :2] - p1[em, :2])))
        # Build mapping from triangle local position to points
        tri_ids = np.concatenate([a[0] for a in all_edge_pts])
        xy_pts = np.concatenate([a[1] for a in all_edge_pts], axis=0)
        order = np.argsort(tri_ids)
        tri_ids_s = tri_ids[order]
        xy_s = xy_pts[order]
        # Two points per triangle id in consecutive pairs
        sa = xy_s[0::2]
        sb = xy_s[1::2]
        layer_mask = occ[z_idx]
        ya = sa[:, 1]
        yb = sb[:, 1]
        xa = sa[:, 0]
        xb = sb[:, 0]
        for j in range(NY):
            yc = Y0 + (j + 0.5) * RES
            sm = ((ya <= yc) & (yb > yc)) | ((yb <= yc) & (ya > yc))
            if not np.any(sm):
                continue
            ysa, ysb = ya[sm], yb[sm]
            xsa, xsb = xa[sm], xb[sm]
            xs = xsa + (yc - ysa) * (xsb - xsa) / (ysb - ysa)
            xs.sort()
            if len(xs) < 2:
                continue
            xa_l = xs[0::2]
            xb_l = xs[1::2]
            n_pairs = min(len(xa_l), len(xb_l))
            for q in range(n_pairs):
                ia = int(math.ceil((xa_l[q] - X0) / RES - 0.5))
                ib = int(math.ceil((xb_l[q] - X0) / RES - 0.5))
                ia = max(0, min(NX, ia))
                ib = max(0, min(NX, ib))
                if ib > ia:
                    layer_mask[j, ia:ib] = ~layer_mask[j, ia:ib]


def dilate_grid(occ, cells):
    out = occ.copy()
    for _ in range(cells):
        grown = out.copy()
        # 6-neighbor + face-adjacent diagonal dilation (keeps clearance compact)
        grown[1:, :, :] |= out[:-1, :, :]
        grown[:-1, :, :] |= out[1:, :, :]
        grown[:, 1:, :] |= out[:, :-1, :]
        grown[:, :-1, :] |= out[:, 1:, :]
        grown[:, :, 1:] |= out[:, :, :-1]
        grown[:, :, :-1] |= out[:, :, 1:]
        # add diagonal neighbors in same XY plane for rounded clearance
        grown[1:, 1:, :] |= out[:-1, :-1, :]
        grown[:-1, :-1, :] |= out[1:, 1:, :]
        grown[1:, :-1, :] |= out[:-1, 1:, :]
        grown[:-1, 1:, :] |= out[1:, :-1, :]
        out = grown
    return out


def world_to_cell(p):
    return (
        int(math.floor((p[0] - X0) / RES)),
        int(math.floor((p[1] - Y0) / RES)),
        int(math.floor((p[2] - Z0) / RES)),
    )


def cell_to_world(c):
    return (X0 + (c[0] + 0.5) * RES, Y0 + (c[1] + 0.5) * RES, Z0 + (c[2] + 0.5) * RES)


def astar_6(occ, start_c, goal_c):
    nx, ny, nz = occ.shape[2], occ.shape[1], occ.shape[0]
    sx, sy, sz = start_c
    gx, gy, gz = goal_c
    if occ[sz, sy, sx]:
        raise RuntimeError(f"A* start cell {start_c} is inside dilated obstacle")
    if occ[gz, gy, gx]:
        raise RuntimeError(f"A* goal cell {goal_c} is inside dilated obstacle")

    def h(c):
        return math.sqrt((c[0]-gx)**2 + (c[1]-gy)**2 + (c[2]-gz)**2)

    dirs = [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
    open_heap = [(h(start_c), 0.0, start_c)]
    g_cost = {start_c: 0.0}
    came = {start_c: None}
    closed = set()
    expansions = 0
    while open_heap:
        _, g, cur = heapq.heappop(open_heap)
        if cur == goal_c:
            path = []
            while cur is not None:
                path.append(cur)
                cur = came[cur]
            path.reverse()
            return path
        if cur in closed:
            continue
        closed.add(cur)
        expansions += 1
        if expansions > 400000:
            break
        for dx, dy, dz in dirs:
            nb = (cur[0]+dx, cur[1]+dy, cur[2]+dz)
            if nb in closed:
                continue
            if not (0 <= nb[0] < nx and 0 <= nb[1] < ny and 0 <= nb[2] < nz):
                continue
            if occ[nb[2], nb[1], nb[0]]:
                continue
            ng = g + 1.0
            if ng < g_cost.get(nb, 1e18):
                g_cost[nb] = ng
                came[nb] = cur
                # tiny turn penalty via direction continuity not needed for 6-connected
                heapq.heappush(open_heap, (ng + h(nb), ng, nb))
    raise RuntimeError(f"A* failed to find path from {start_c} to {goal_c}")


def segment_clear(a, b, occ_free, skip_start_mm=0.0, skip_end_mm=0.0):
    dist = math.sqrt(sum((a[i]-b[i])**2 for i in range(3)))
    d0 = min(max(0.0, skip_start_mm), dist)
    d1 = max(d0, dist - max(0.0, skip_end_mm))
    if d1 <= d0:
        return True
    n = max(1, int(math.ceil((d1 - d0) / (0.5 * RES))))
    nx, ny, nz = occ_free.shape[2], occ_free.shape[1], occ_free.shape[0]
    for k in range(n + 1):
        d = d0 + (d1 - d0) * k / n
        t = d / dist
        p = (a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t, a[2] + (b[2]-a[2])*t)
        i, j, l = world_to_cell(p)
        if not (0 <= i < nx and 0 <= j < ny and 0 <= l < nz) or occ_free[l, j, i]:
            return False
    return True


def simplify_path(pts, occ_free):
    if len(pts) <= 2:
        return pts
    out = [pts[0]]
    i = 0
    while i < len(pts) - 1:
        j = len(pts) - 1
        while j > i + 1:
            if segment_clear(pts[i], pts[j], occ_free):
                break
            j -= 1
        out.append(pts[j])
        i = j
    return out


def bezier_round_corners(pts, radius=9.0, samples=6):
    if len(pts) <= 2:
        return pts
    curve_pts = [pts[0]]
    for idx in range(1, len(pts) - 1):
        p0, p, p2 = pts[idx-1], pts[idx], pts[idx+1]
        v1 = [p0[i]-p[i] for i in range(3)]
        v2 = [p2[i]-p[i] for i in range(3)]
        l1 = math.sqrt(sum(x*x for x in v1))
        l2 = math.sqrt(sum(x*x for x in v2))
        if l1 < 1e-4 or l2 < 1e-4:
            continue
        u1 = [x/l1 for x in v1]
        u2 = [x/l2 for x in v2]
        d = min(radius, 0.38 * l1, 0.38 * l2)
        t1 = [p[i] + u1[i]*d for i in range(3)]
        t2 = [p[i] + u2[i]*d for i in range(3)]
        curve_pts.append(t1)
        for s in range(1, samples):
            t = s / samples
            q = [(1-t)**2 * t1[i] + 2*(1-t)*t*p[i] + t**2 * t2[i] for i in range(3)]
            curve_pts.append(q)
        curve_pts.append(t2)
    curve_pts.append(pts[-1])
    # Deduplicate very close points
    clean = [curve_pts[0]]
    for p in curve_pts[1:]:
        if math.sqrt(sum((p[i]-clean[-1][i])**2 for i in range(3))) > 0.4:
            clean.append(p)
    return clean


def parallel_offsets(points, spacing, count=4):
    n = count
    half = (n - 1) * 0.5 * spacing
    offsets_along = [-half + i * spacing for i in range(n)]
    # Initial normal perpendicular to first tangent
    t0 = [points[1][i] - points[0][i] for i in range(3)]
    tl = math.sqrt(sum(x*x for x in t0))
    t0 = [x/tl for x in t0]
    # choose reference axis least parallel to t0
    ref = (0.0, 0.0, 1.0) if abs(t0[2]) < 0.85 else (1.0, 0.0, 0.0)
    nrm = [ref[1]*t0[2]-ref[2]*t0[1], ref[2]*t0[0]-ref[0]*t0[2], ref[0]*t0[1]-ref[1]*t0[0]]
    nl = math.sqrt(sum(x*x for x in nrm))
    nrm = [x/nl for x in nrm]

    per_wire = [[] for _ in range(n)]
    for idx, p in enumerate(points):
        if idx < len(points) - 1:
            t = [points[idx+1][i] - p[i] for i in range(3)]
        else:
            t = [p[i] - points[idx-1][i] for i in range(3)]
        tl = math.sqrt(sum(x*x for x in t))
        if tl < 1e-9:
            t = [0, 0, 1]
            tl = 1.0
        t = [x/tl for x in t]
        # parallel transport: remove component of nrm along t
        dot = sum(nrm[i]*t[i] for i in range(3))
        nrm = [nrm[i] - dot*t[i] for i in range(3)]
        nl = math.sqrt(sum(x*x for x in nrm))
        if nl < 1e-6:
            nrm = [1.0, 0.0, 0.0]
            nl = 1.0
        nrm = [x/nl for x in nrm]
        for w in range(n):
            o = offsets_along[w]
            per_wire[w].append((p[0] + nrm[0]*o, p[1] + nrm[1]*o, p[2] + nrm[2]*o))
    return per_wire


def build_wire_compound(pts, radius):
    solids = []
    for i in range(len(pts) - 1):
        a = App.Vector(*pts[i])
        b = App.Vector(*pts[i+1])
        d = b - a
        ln = d.Length
        if ln > 0.05:
            solids.append(Part.makeCylinder(radius, ln, a, d))
    for p in pts[1:-1]:
        solids.append(Part.makeSphere(radius, App.Vector(*p)))
    return Part.makeCompound(solids)


def find_lead_point(occ_blocked, occ_raw, anchor_pt, seed_pt, combined_obs, spacing, radius, max_radius=28.0):
    """Find a free dilated-grid cell near seed_pt such that straight 4-wire bundle from anchor_pt to cell center is exact-overlap-free.
    Uses fast numpy segment grid checks before any OCCT boolean."""
    sc = world_to_cell(seed_pt)
    r_cells = int(math.ceil(max_radius / RES))
    cands = []
    nx, ny, nz = occ_blocked.shape[2], occ_blocked.shape[1], occ_blocked.shape[0]
    for dx in range(-r_cells, r_cells + 1):
        for dy in range(-r_cells, r_cells + 1):
            for dz in range(-r_cells, r_cells + 1):
                c = (sc[0] + dx, sc[1] + dy, sc[2] + dz)
                if not (0 <= c[0] < nx and 0 <= c[1] < ny and 0 <= c[2] < nz):
                    continue
                if occ_blocked[c[2], c[1], c[0]] or occ_raw[c[2], c[1], c[0]]:
                    continue
                pw = cell_to_world(c)
                d = math.sqrt(sum((pw[i] - anchor_pt[i])**2 for i in range(3)))
                if d < 2.0 or d > max_radius:
                    continue
                dist_pen = math.sqrt(sum((pw[i] - seed_pt[i])**2 for i in range(3)))
                cands.append((d + 0.6 * dist_pen, c, pw))
    cands.sort(key=lambda x: x[0])
    # Prebuild wire offset templates in local direction: just build offset points directly via perpendicular to anchor->pw
    for _, c, pw in cands:
        # quick grid pre-screen on undilated true solids away from anchor boundary voxels; exact OCCT check below is authoritative
        if not segment_clear(anchor_pt, pw, occ_raw, skip_start_mm=2.5, skip_end_mm=1.0):
            continue
        wires_pts = parallel_offsets([anchor_pt, pw], spacing, 4)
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
            return c, pw
    raise RuntimeError(f"No collision-free lead point found near {seed_pt} within {max_radius} mm")


def shape_overlap_list(shape, obstacle_entries):
    sb = shape.BoundBox
    hits = []
    sols = shape.Solids
    sol_bbs = [(s.BoundBox) for s in sols]
    for key, shapes in obstacle_entries:
        for idx, sh in enumerate(shapes):
            ob = sh.BoundBox
            if min(sb.XMax, ob.XMax) - max(sb.XMin, ob.XMin) <= 0.001:
                continue
            if min(sb.YMax, ob.YMax) - max(sb.YMin, ob.YMin) <= 0.001:
                continue
            if min(sb.ZMax, ob.ZMax) - max(sb.ZMin, ob.ZMin) <= 0.001:
                continue
            vtot = 0.0
            for s, sbb in zip(sols, sol_bbs):
                if min(sbb.XMax, ob.XMax) - max(sbb.XMin, ob.XMin) <= 0.02:
                    continue
                if min(sbb.YMax, ob.YMax) - max(sbb.YMin, ob.YMin) <= 0.02:
                    continue
                if min(sbb.ZMax, ob.ZMax) - max(sbb.ZMin, ob.ZMin) <= 0.02:
                    continue
                c = s.common(sh)
                if not c.isNull() and c.Volume > 0.01:
                    vtot += c.Volume
            if vtot > 0.01:
                hits.append((key, idx, round(vtot, 3)))
    return hits


def main():
    t0 = time.time()
    obs_entries = load_world_obstacles(exclude_cables=True)
    all_base_shapes = [sh for _, shs in obs_entries for sh in shs]
    print(f"Loaded {len(obs_entries)} obstacle components, {len(all_base_shapes)} shapes", flush=True)

    # Plug bodies are part of our own cable component but treated as obstacles for wires of other branches
    plug_shapes = []
    for spec in PLUGS:
        bx, by, bz, dx, dy, dz = spec["box"]
        plug_shapes.append(Part.makeBox(dx, dy, dz, App.Vector(bx, by, bz)))

    # Base grid of external obstacles with disk cache in temp dir
    import tempfile, hashlib
    sig_src = "|".join(f"{p.name}:{p.stat().st_size}:{int(p.stat().st_mtime)}" for p in sorted(S.COMP_DIR.glob("*.FCStd")) if p.stem != S.CABLE_COMPONENT_KEY)
    sig = hashlib.md5(sig_src.encode()).hexdigest()[:16]
    cache_file = Path(tempfile.gettempdir()) / f"itx200_cable_occ_base_{NX}_{NY}_{NZ}_{sig}.npy"
    occ_base = np.zeros((NZ, NY, NX), dtype=bool)
    t_r = time.time()
    if cache_file.exists():
        occ_base = np.load(str(cache_file))
        print(f"Loaded cached base obstacle grid from {cache_file.name} in {time.time()-t_r:.2f}s", flush=True)
    else:
        T_base = tessellate_to_triangles(all_base_shapes)
        rasterize_triangles_to_grid(T_base, occ_base)
        np.save(str(cache_file), occ_base)
        print(f"Rasterized base obstacles ({len(T_base)} tris) in {time.time()-t_r:.1f}s and cached", flush=True)

    log_path = Path(tempfile.gettempdir()) / "itx200_cable_progress.log"
    def plog(msg):
        with open(log_path, "a", encoding="utf-8") as lf:
            lf.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
    log_path.write_text("", encoding="utf-8")
    plog("cable routing started")

    plug_shapes = [Part.makeBox(*s["box"][3:], App.Vector(*s["box"][:3])) for s in PLUGS]
    plug_shapes = []
    for spec in PLUGS:
        bx, by, bz, dx, dy, dz = spec["box"]
        plug_shapes.append(Part.makeBox(dx, dy, dz, App.Vector(bx, by, bz)))
    T_plugs = tessellate_to_triangles(plug_shapes)

    extra_branch_shapes = []

    built_features = []
    branch_reports = {}

    for b_idx, spec in enumerate(PLUGS):
        bx, by, bz, dx, dy, dz = spec["box"]
        plug_shape = plug_shapes[b_idx]
        plug_hits = shape_overlap_list(plug_shape, obs_entries)
        if plug_hits:
            raise RuntimeError(f"Plug {spec['branch']} intersects obstacles: {plug_hits[:5]}")

        occ_all = occ_base.copy()
        rasterize_triangles_to_grid(T_plugs, occ_all)
        T_extra = []
        if extra_branch_shapes:
            T_extra = tessellate_to_triangles(extra_branch_shapes)
            rasterize_triangles_to_grid(T_extra, occ_all)

        all_ok = False
        last_hits = None
        combined_obs = obs_entries + [("PREV_WIRES", extra_branch_shapes), ("PLUG_BODIES", plug_shapes), ("OWN_PLUG", [plug_shape])]
        for attempt in range(6):
            occ_blocked = dilate_grid(occ_all, spec["a_star_dilate"] + (attempt // 2))
            try:
                s_cell, s_w = find_lead_point(occ_blocked, occ_all, spec["start_pt"], spec["start_pre"], combined_obs, WIRE_SPACING, WIRE_RADIUS, max_radius=26.0 + 4*attempt)
                g_cell, g_w = find_lead_point(occ_blocked, occ_all, spec["end_pt"], spec["end_pre"], combined_obs, WIRE_SPACING, WIRE_RADIUS, max_radius=26.0 + 4*attempt)
                grid_path = astar_6(occ_blocked, s_cell, g_cell)
            except RuntimeError as e:
                last_hits = str(e)
                print(f"Branch {spec['branch']} attempt {attempt+1} lead/A* issue: {last_hits[:120]}", flush=True)
                continue
            interior = simplify_path([cell_to_world(c) for c in grid_path], occ_blocked)
            # Assemble [anchor_start, interior..., anchor_end] so first segment is [anchor_start, s_w] lead
            # Note interior[0] is cell center of s_cell == s_w (approx exact cell center from find_lead_point pw matches cell_to_world(s_cell))
            s_w_exact = cell_to_world(s_cell)
            g_w_exact = cell_to_world(g_cell)
            full_ctrl = [spec["start_pt"], s_w_exact] + interior[1:-1] + [g_w_exact, spec["end_pt"]]
            dedup = [full_ctrl[0]]
            for p in full_ctrl[1:]:
                if math.sqrt(sum((p[i]-dedup[-1][i])**2 for i in range(3))) > 0.3:
                    dedup.append(p)
            centerline = bezier_round_corners(dedup, radius=8.0 + attempt * 1.5, samples=6)
            wires_pts = parallel_offsets(centerline, WIRE_SPACING, 4)
            wire_shapes = [build_wire_compound(w, WIRE_RADIUS) for w in wires_pts]

            rem_hits = []
            for wi, wsh in enumerate(wire_shapes):
                for h in shape_overlap_list(wsh, combined_obs):
                    rem_hits.append((wi,) + h)
            # Sibling wires are parallel-transport offsets spaced 2.35 mm with radius 0.80 mm; still verify quickly on bbox-near segment pairs if needed
            for wi in range(len(wire_shapes)):
                for wj in range(wi+1, len(wire_shapes)):
                    # Fast exact check per solid with tight bbox overlap
                    vsib = 0.0
                    for sa in wire_shapes[wi].Solids:
                        sba = sa.BoundBox
                        for sb_ in wire_shapes[wj].Solids:
                            sbb = sb_.BoundBox
                            if min(sba.XMax, sbb.XMax) - max(sba.XMin, sbb.XMin) <= 0.01 or min(sba.YMax, sbb.YMax) - max(sba.YMin, sbb.YMin) <= 0.01 or min(sba.ZMax, sbb.ZMax) - max(sba.ZMin, sbb.ZMin) <= 0.01:
                                continue
                            c = sa.common(sb_)
                            if not c.isNull() and c.Volume > 0.01:
                                vsib += c.Volume
                    if vsib > 0.01:
                        rem_hits.append(("siblings", wi, wj, round(vsib, 3)))
            if not rem_hits:
                all_ok = True
                print(f"Branch {spec['branch']} attempt {attempt+1} verified 0 exact overlaps", flush=True)
                break
            last_hits = rem_hits[:8]
            print(f"Branch {spec['branch']} attempt {attempt+1} exact hits {len(rem_hits)} -> retrying", flush=True)
            plog(f"Branch {spec['branch']} attempt {attempt+1} exact hits {len(rem_hits)}: {last_hits[:3]}")

        if not all_ok:
            plog(f"Branch {spec['branch']} FAILED: {last_hits}")
            raise RuntimeError(f"Branch {spec['branch']} failed after 6 attempts; last hits: {last_hits}")
        plog(f"Branch {spec['branch']} OK, features built so far {len(built_features)}")

        built_features.append((f"Cable_{spec['branch']}_Plug", spec["plug_label"], plug_shape, (0.08, 0.08, 0.09)))
        for wi, wsh in enumerate(wire_shapes):
            built_features.append((f"Cable_{spec['branch']}_Wire{wi+1}", f"{spec['branch']} 供电线 导线 {wi+1}", wsh, spec["colors"][wi]))
            extra_branch_shapes.append(wsh)
        extra_branch_shapes.append(plug_shape)
        branch_reports[spec["branch"]] = {"n_wires": 4, "centerline_points": len(centerline), "verified_external_overlap": 0.0}
        print(f"ROUTED {spec['branch']} OK (centerline pts={len(centerline)})", flush=True)

    # Save component FCStd with root App::Part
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
    root.RoutingMethod = "3D Z-slice parity voxel A* (6-connected, 6mm clearance dilation), line-of-sight simplify, Bezier fillet, parallel-transport 4-wire bundles; exact OCCT common verification = 0 overlap."

    for idx, (nm, lab, sh, col) in enumerate(built_features):
        feat = doc.addObject("Part::Feature", f"{key}_F{idx:03d}")
        feat.Label = lab
        feat.Shape = sh
        if "BaseColor" not in feat.PropertiesList:
            feat.addProperty("App::PropertyColor", "BaseColor", "Style")
        feat.BaseColor = tuple(col)
        root.addObject(feat)

    doc.recompute()
    invalid = [f.Name for f in root.Group if f.Shape.isNull() or not f.Shape.isValid() or len(f.Shape.Solids) == 0]
    if invalid:
        raise RuntimeError(f"Cable component invalid features: {invalid}")
    out_path = S.COMP_DIR / f"{key}.FCStd"
    doc.saveAs(str(out_path))

    rep = {"built_seconds": round(time.time()-t0, 1), "features": len(built_features), "invalid": invalid, "branches": branch_reports, "file": str(out_path)}
    S.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (S.REPORT_DIR / "cable_routing_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("CABLE COMPONENT SAVED:", json.dumps(rep, ensure_ascii=False), flush=True)
    return rep
