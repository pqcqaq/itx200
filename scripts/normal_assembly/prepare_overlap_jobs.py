"""Prepare flat world-shape snapshot and candidate cross-component solid-pair jobs."""
import json
import os
import shutil
from pathlib import Path

import FreeCAD as App
import Part
import numpy as np

import part_spec as S


def main():
    work = Path(os.environ["OV_WORK"])
    work.mkdir(parents=True, exist_ok=True)
    (work / "res").mkdir(exist_ok=True)

    manifest = json.loads((S.REPORT_DIR / "component_extraction_manifest.json").read_text(encoding="utf-8"))
    entries = list(manifest["components"])
    cable_file = S.COMP_DIR / f"{S.CABLE_COMPONENT_KEY}.FCStd"
    if cable_file.exists() and not any(e["key"] == S.CABLE_COMPONENT_KEY for e in entries):
        entries.append({"key": S.CABLE_COMPONENT_KEY, "file": f"{S.CABLE_COMPONENT_KEY}.FCStd"})
    skip_keys = {k for k in os.environ.get("OV_SKIP_COMPONENTS", "").split(",") if k}
    if skip_keys:
        entries = [e for e in entries if e["key"] not in skip_keys]

    for name in list(App.listDocuments().keys()):
        try:
            App.closeDocument(name)
        except Exception:
            pass

    doc = App.newDocument("FlatOverlapSnapshot")
    comp_meta = {}
    comp_shapes = {}

    for e in entries:
        key = e["key"]
        cpath = S.COMP_DIR / e["file"]
        cdoc = App.openDocument(str(cpath))
        croot = cdoc.getObject("ComponentRoot")
        t, q = S.placement_tuple_for_key(key)
        G = App.Placement(App.Vector(*S.MASTER_ORIENTATION_T), App.Rotation(*S.MASTER_ORIENTATION_Q))
        pl = G.multiply(App.Placement(App.Vector(*t), App.Rotation(*q)))
        grp = doc.addObject("App::DocumentObjectGroup", f"G_{key}")
        grp.addProperty("App::PropertyString", "ComponentKey", "Meta")
        grp.ComponentKey = key

        feats = []
        shapes = []
        solids_all = []
        feat_for_solid = []
        for idx, ch in enumerate(croot.Group):
            if ch.TypeId != "Part::Feature":
                continue
            if ch.Shape.isNull() or len(ch.Shape.Solids) == 0:
                continue
            s = ch.Shape.copy()
            s.Placement = pl.multiply(s.Placement)
            f = doc.addObject("Part::Feature", f"{key}_{idx:04d}")
            f.Label = ch.Label
            f.Shape = s
            f.addProperty("App::PropertyString", "ComponentKey", "Meta")
            f.ComponentKey = key
            grp.addObject(f)
            feats.append((f.Name, ch.Label))
            shapes.append(s)
            for sol in s.Solids:
                solids_all.append(sol)
                feat_for_solid.append((f.Name, ch.Label))
        comp_meta[key] = {"n_features": len(feats), "n_solids": len(solids_all), "feats": feats}
        comp_shapes[key] = (solids_all, feat_for_solid)
        App.closeDocument(cdoc.Name)

    doc.saveAs(str(work / "flat_world.FCStd"))

    # Candidate solid pairs across different components using numpy bbox prefilter
    keys = list(comp_shapes.keys())
    arr_by_key = {}
    for k in keys:
        sols = comp_shapes[k][0]
        arr = np.empty((len(sols), 6))
        for i, s in enumerate(sols):
            b = s.BoundBox
            arr[i] = (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)
        arr_by_key[k] = arr

    tasks = []
    pair_bstat = {}
    CHUNK = 256
    for i in range(len(keys)):
        ka = keys[i]
        arrA = arr_by_key[ka]
        for j in range(i + 1, len(keys)):
            kb = keys[j]
            arrB = arr_by_key[kb]
            cnt_pair = 0
            for r0 in range(0, len(arrA), CHUNK):
                subA = arrA[r0:r0+CHUNK]
                mask = (
                    (np.minimum(subA[:, 3:4], arrB[:, 3].reshape(1, -1)) - np.maximum(subA[:, 0:1], arrB[:, 0].reshape(1, -1)) > 0.02)
                    & (np.minimum(subA[:, 4:5], arrB[:, 4].reshape(1, -1)) - np.maximum(subA[:, 1:2], arrB[:, 1].reshape(1, -1)) > 0.02)
                    & (np.minimum(subA[:, 5:6], arrB[:, 5].reshape(1, -1)) - np.maximum(subA[:, 2:3], arrB[:, 2].reshape(1, -1)) > 0.02)
                )
                ii, jj = np.nonzero(mask)
                for a_i, b_j in zip(ii.tolist(), jj.tolist()):
                    si = r0 + a_i
                    fa_name, fa_lab = comp_shapes[ka][1][si]
                    fb_name, fb_lab = comp_shapes[kb][1][b_j]
                    tasks.append({"ka": ka, "kb": kb, "si": si, "sj": b_j, "fa": fa_name, "fb": fb_name, "la": fa_lab, "lb": fb_lab})
                    cnt_pair += 1
            if cnt_pair:
                pair_bstat[f"{ka} | {kb}"] = cnt_pair

    # Group into small atomic jobs of <= 4 solid-pair checks
    jobs = []
    for k in range(0, len(tasks), 4):
        jobs.append({"job_id": len(jobs), "items": tasks[k:k+4]})

    (work / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    (work / "comp_meta.json").write_text(json.dumps(comp_meta, ensure_ascii=False), encoding="utf-8")
    summary = {"total_solid_pair_checks": len(tasks), "total_jobs": len(jobs), "bbox_candidate_by_comp_pair": pair_bstat, "n_solids_by_comp": {k: comp_meta[k]["n_solids"] for k in keys}}
    (work / "prep_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PREP DONE:", json.dumps({k: summary[k] for k in ("total_solid_pair_checks", "total_jobs")}))
    return summary
