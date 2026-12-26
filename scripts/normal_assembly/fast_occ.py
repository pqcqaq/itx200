"""Fast solid-level numpy-prefiltered exact overlap checking for cable routing.

Pre-splits large complex single solids (like chassis honeycomb frame) into local spatial pieces
with tight bounding boxes, caches them in a temporary FCStd, and tests wire segment solids via
vectorized numpy bbox overlap before invoking OCCT common only on genuine candidates.
"""
import json
from pathlib import Path

import FreeCAD as App
import Part
import numpy as np

import part_spec as S

WORK_INDEX_DIR = Path("C:/Users/pqcmm/AppData/Local/Temp/itx200_cable_index")
INDEX_FCSTD = WORK_INDEX_DIR / "obstacle_pieces.FCStd"
INDEX_META = WORK_INDEX_DIR / "obstacle_pieces_meta.json"
EXTRA_INDEX_FCSTD = WORK_INDEX_DIR / "extra_pieces.FCStd"


def world_shapes_from_components(exclude_cables=True):
    entries = []
    for p in sorted(S.COMP_DIR.glob("*.FCStd")):
        key = p.stem
        if exclude_cables and key == S.CABLE_COMPONENT_KEY:
            continue
        t, q = S.placement_tuple_for_key(key)
        pl = App.Placement(App.Vector(*t), App.Rotation(*q))
        doc = App.openDocument(str(p))
        croot = doc.getObject("ComponentRoot")
        shapes = []
        for ch in croot.Group:
            if ch.TypeId == "Part::Feature" and not ch.Shape.isNull() and len(ch.Shape.Faces) > 0:
                s = ch.Shape.copy()
                s.Placement = pl.multiply(s.Placement)
                shapes.append((ch.Name, ch.Label, s))
        entries.append((key, shapes))
        App.closeDocument(doc.Name)
    return entries


def build_index_cache():
    WORK_INDEX_DIR.mkdir(parents=True, exist_ok=True)
    import os
    if INDEX_FCSTD.exists() and (WORK_INDEX_DIR / 'occ_base.npy').exists() and INDEX_META.exists() and os.environ.get('FORCE_INDEX', '0') != '1':
        print('Reusing cached obstacle index', flush=True)
        return str(INDEX_FCSTD)
    entries = world_shapes_from_components(exclude_cables=True)

    doc = App.newDocument("ObstaclePiecesCache")
    meta = []
    piece_records = []  # list of (comp_key, src_name, label, shape)

    for comp_key, shapes in entries:
        for src_name, lab, sh in shapes:
            # Split large complex single-solid shapes (e.g. chassis honeycomb) into spatial cells
            b = sh.BoundBox
            if len(sh.Faces) > 400 and len(sh.Solids) <= 3 and (b.XLength > 80 or b.ZLength > 60):
                # grid 5 x 5 x 8 cells over shape bbox
                nx_g, ny_g, nz_g = 5, 5, 8
                dx = b.XLength / nx_g
                dy = b.YLength / ny_g
                dz = b.ZLength / nz_g
                cell_count = 0
                for ix in range(nx_g):
                    for iy in range(ny_g):
                        for iz in range(nz_g):
                            box = Part.makeBox(dx + 0.02, dy + 0.02, dz + 0.02, App.Vector(b.XMin + ix*dx - 0.01, b.YMin + iy*dy - 0.01, b.ZMin + iz*dz - 0.01))
                            # quick bbox overlap check
                            piece = sh.common(box)
                            if not piece.isNull() and len(piece.Solids) > 0 and piece.Volume > 0.001:
                                for sol in piece.Solids:
                                    piece_records.append((comp_key, src_name, lab, sol))
                                    cell_count += 1
                print(f"Split complex shape {src_name} into {cell_count} local solids", flush=True)
            else:
                for sol in sh.Solids:
                    piece_records.append((comp_key, src_name, lab, sol))

    feats = []
    for idx, (ck, sn, lab, sol) in enumerate(piece_records):
        f = doc.addObject("Part::Feature", f"P{idx:05d}")
        f.Shape = sol
        f.addProperty("App::PropertyString", "CompKey", "Meta")
        f.CompKey = ck
        f.addProperty("App::PropertyString", "SrcName", "Meta")
        f.SrcName = sn
        feats.append(f)
        meta.append({"comp_key": ck, "src_name": sn, "label": lab, "feat_name": f.Name})

    doc.recompute()
    doc.saveAs(str(INDEX_FCSTD))

    # Also build base voxel grid directly from solid pieces (tessellate pieces once)
    import build_psu_cables as B
    occ_base = np.zeros((B.NZ, B.NY, B.NX), dtype=bool)
    shapes_only = [r[3] for r in piece_records]
    T = B.tessellate_to_triangles(shapes_only, tol=0.8)
    B.rasterize_triangles_to_grid(T, occ_base)
    np.save(str(WORK_INDEX_DIR / "occ_base.npy"), occ_base)

    INDEX_META.write_text(json.dumps({"meta": meta, "n_pieces": len(piece_records)}), encoding="utf-8")
    print(f"INDEX BUILT: {len(piece_records)} pieces saved", flush=True)
    return str(INDEX_FCSTD)


class OverlapIndex:
    def __init__(self):
        doc = App.openDocument(str(INDEX_FCSTD))
        self.doc = doc
        self.comp_keys = []
        self.src_names = []
        self.solids = []
        self.arr = np.empty((0, 6))
        arr_list = []
        for f in sorted(doc.Objects, key=lambda o: o.Name):
            if f.TypeId != "Part::Feature":
                continue
            s = f.Shape.Solids[0] if len(f.Shape.Solids) == 1 else f.Shape
            bb = s.BoundBox
            arr_list.append([bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax])
            self.comp_keys.append(f.CompKey)
            self.src_names.append(f.SrcName)
            self.solids.append(s)
        self.arr = np.array(arr_list, dtype=np.float64)
        self.occ_base = np.load(str(WORK_INDEX_DIR / "occ_base.npy"))

    def check_shapes(self, shapes_to_check, extra_solid_groups=None):
        """shapes_to_check: list of Part::Feature or Part.Shape (world). Returns list of (comp_key, src_name, vol_mm3)."""
        hits = []
        # Collect test solids and their bboxes
        test_solids = []
        test_parent = []
        for pi, sh in enumerate(shapes_to_check):
            s = sh if isinstance(sh, Part.Shape) else sh.Shape
            for sol in s.Solids:
                test_solids.append(sol)
                test_parent.append(pi)
        if not test_solids:
            return hits
        arr_t = np.empty((len(test_solids), 6), dtype=np.float64)
        for i, s in enumerate(test_solids):
            b = s.BoundBox
            arr_t[i] = (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)

        arr_o = self.arr
        # numpy prefilter per obstacle chunk to cap memory (M_test x 512)
        pair_candidates = []
        chunk = 512
        for c0 in range(0, len(arr_o), chunk):
            sub_o = arr_o[c0:c0+chunk]
            mask = (
                (np.minimum(arr_t[:, 3:4], sub_o[:, 3].reshape(1, -1)) - np.maximum(arr_t[:, 0:1], sub_o[:, 0].reshape(1, -1)) > 0.02)
                & (np.minimum(arr_t[:, 4:5], sub_o[:, 4].reshape(1, -1)) - np.maximum(arr_t[:, 1:2], sub_o[:, 1].reshape(1, -1)) > 0.02)
                & (np.minimum(arr_t[:, 5:6], sub_o[:, 5].reshape(1, -1)) - np.maximum(arr_t[:, 2:3], sub_o[:, 2].reshape(1, -1)) > 0.02)
            )
            ti, oi = np.nonzero(mask)
            for t_i, o_rel in zip(ti.tolist(), oi.tolist()):
                pair_candidates.append((t_i, c0 + o_rel))

        vols_by_comp = {}
        details = {}
        hit_points = []
        hit_boxes = []
        for t_i, o_i in pair_candidates:
            c = test_solids[t_i].common(self.solids[o_i])
            if not c.isNull() and c.Volume > 0.01:
                ck = self.comp_keys[o_i]
                v = c.Volume
                vols_by_comp[ck] = vols_by_comp.get(ck, 0.0) + v
                key = (self.src_names[t_i] if t_i < len(self.src_names) else str(t_i), self.src_names[o_i])
                details[(ck, self.src_names[o_i])] = details.get((ck, self.src_names[o_i]), 0.0) + v
                for csol in c.Solids:
                    if csol.Volume > 0.005:
                        cb = csol.BoundBox
                        hit_points.append((round(cb.XMin + cb.XLength * 0.5, 2), round(cb.YMin + cb.YLength * 0.5, 2), round(cb.ZMin + cb.ZLength * 0.5, 2)))
                        hit_boxes.append([cb.XMin - 3.5, cb.YMin - 3.5, cb.ZMin - 3.5, cb.XMax + 3.5, cb.YMax + 3.5, cb.ZMax + 3.5])

        # Optional extra groups (e.g. other branch wires, plugs) -> same numpy prefilter per group
        if extra_solid_groups:
            for gname, gshapes in extra_solid_groups.items():
                g_sols = []
                for gs in gshapes:
                    s = gs if isinstance(gs, Part.Shape) else gs.Shape
                    g_sols.extend(s.Solids)
                if not g_sols:
                    continue
                arr_g = np.empty((len(g_sols), 6), dtype=np.float64)
                for i, s in enumerate(g_sols):
                    b = s.BoundBox
                    arr_g[i] = (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)
                mask = (
                    (np.minimum(arr_t[:, 3:4], arr_g[:, 3].reshape(1, -1)) - np.maximum(arr_t[:, 0:1], arr_g[:, 0].reshape(1, -1)) > 0.02)
                    & (np.minimum(arr_t[:, 4:5], arr_g[:, 4].reshape(1, -1)) - np.maximum(arr_t[:, 1:2], arr_g[:, 1].reshape(1, -1)) > 0.02)
                    & (np.minimum(arr_t[:, 5:6], arr_g[:, 5].reshape(1, -1)) - np.maximum(arr_t[:, 2:3], arr_g[:, 2].reshape(1, -1)) > 0.02)
                )
                ti, gi = np.nonzero(mask)
                gv = {}
                for t_i, g_i in zip(ti.tolist(), gi.tolist()):
                    c = test_solids[t_i].common(g_sols[g_i])
                    if not c.isNull() and c.Volume > 0.01:
                        gv[g_i] = gv.get(g_i, 0.0) + c.Volume
                        for csol in c.Solids:
                            if csol.Volume > 0.005:
                                cb = csol.BoundBox
                                hit_points.append((round(cb.XMin + cb.XLength * 0.5, 2), round(cb.YMin + cb.YLength * 0.5, 2), round(cb.ZMin + cb.ZLength * 0.5, 2)))
                        hit_boxes.append([cb.XMin - 3.5, cb.YMin - 3.5, cb.ZMin - 3.5, cb.XMax + 3.5, cb.YMax + 3.5, cb.ZMax + 3.5])
                if gv:
                    vols_by_comp[gname] = vols_by_comp.get(gname, 0.0) + sum(gv.values())

        out = [(k, "", round(v, 3)) for k, v in sorted(vols_by_comp.items())]
        return {"by_comp": out, "details": sorted([(v, k) for k, v in details.items()], reverse=True), "points": hit_points, "hit_boxes": hit_boxes}
