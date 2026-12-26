"""Parallel overlap worker for freecadcmd (reads env OV_WORK, WORKER_ID, NWORKERS)."""
import json
import os
import time
from pathlib import Path

import FreeCAD as App

work = Path(os.environ["OV_WORK"])
wid = int(os.environ.get("WORKER_ID", "0"))
nw = int(os.environ.get("NWORKERS", "4"))

jobs = json.loads((work / "jobs.json").read_text(encoding="utf-8"))
extra_path = work / "extra_jobs.json"

doc = App.openDocument(str(work / "flat_world.FCStd"))
name_to_feat = {o.Name: o for o in doc.Objects if o.TypeId == "Part::Feature"}

# Cache solids per (feature_name) and index by solid index directly via Shape.Solids
solids_cache = {}
def get_solid(feat_name, sidx):
    key = (feat_name, sidx)
    if key not in solids_cache:
        solids_cache[key] = name_to_feat[feat_name].Shape.Solids[sidx]
    return solids_cache[key]

# Map component pair order: items store si/sj indices within ka/kb solids list — better map directly by solid index within component
# Instead store component solids list per component lazily to index si/sj exactly as prepare did
comp_solids = {}
for o in doc.Objects:
    if o.TypeId == "Part::Feature" and "ComponentKey" in o.PropertiesList:
        ck = o.ComponentKey
        if ck not in comp_solids:
            comp_solids[ck] = []
        # Preserve exact solid order from prepare: group by feature in document order? Rebuild from groups to keep deterministic order!
comp_solids = {}
for g in doc.Objects:
    if g.TypeId == "App::DocumentObjectGroup" and "ComponentKey" in g.PropertiesList:
        ck = g.ComponentKey
        arr = []
        for ch in g.Group:
            if ch.TypeId == "Part::Feature":
                arr.extend(ch.Shape.Solids)
        comp_solids[ck] = arr

def run_jobs(jlist):
    hb = work / f"hb_{wid}.json"
    for job in jlist:
        jid = job["job_id"]
        rpath = work / "res" / f"job_{jid:06d}.json"
        if rpath.exists():
            continue
        hb.write_text(json.dumps({"wid": wid, "job_id": jid, "ts": time.time(), "state": "start"}), encoding="utf-8")
        tot = 0.0
        sub = []
        for it in job["items"]:
            sa = comp_solids[it["ka"]][it["si"]]
            sb = comp_solids[it["kb"]][it["sj"]]
            try:
                c = sa.common(sb)
                v = c.Volume if (not c.isNull()) else 0.0
                if v < 0.05:
                    v = 0.0
            except Exception:
                v = -1.0  # error marker
            tot += max(0.0, v)
            sub.append({**it, "v": round(v, 3)})
        out = {"job_id": jid, "vol_mm3": round(tot, 3), "sub": sub}
        tmp = work / "res" / f"job_{jid:06d}.tmp"
        tmp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        os.replace(str(tmp), str(rpath))
        hb.write_text(json.dumps({"wid": wid, "job_id": jid, "ts": time.time(), "state": "done"}), encoding="utf-8")

run_jobs([j for j in jobs if j["job_id"] % nw == wid])
if extra_path.exists():
    extra = json.loads(extra_path.read_text(encoding="utf-8"))
    run_jobs([j for j in extra if j["job_id"] % nw == wid])

(work / f"worker_done_{wid}.flag").write_text("done", encoding="utf-8")
