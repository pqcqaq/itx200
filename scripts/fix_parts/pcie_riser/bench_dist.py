import sys
sys.dont_write_bytecode = True

import json
import os
import time
import traceback
from pathlib import Path

WORK = Path(r"C:/Users/pqcmm/AppData/Local/Temp/pcie_riser_work")
OUT = WORK / "bench_dist.json"


def main():
    import FreeCAD as App
    import Part
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles

    w = WorldObstacles()
    res = {}
    probe = Part.makeBox(0.68, 0.68, 0.68, App.Vector(100 - 0.34, 90 - 0.34, 50.8 - 0.34))
    b = probe.BoundBox
    a = w.arr
    m = (a[:, 0] < b.XMax) & (a[:, 3] > b.XMin) & (a[:, 1] < b.YMax) & (a[:, 4] > b.YMin) & (a[:, 2] < b.ZMax) & (a[:, 5] > b.ZMin)
    idxs = [i for i, v in enumerate(m) if v and w.keys[i] != "PCIe_Riser_Assembly"]
    res["cands_for_probe"] = []
    for oi in idxs:
        sol = w.solids[oi]
        sb = sol.BoundBox
        info = {"oi": oi, "key": w.keys[oi], "bbox": [round(v, 2) for v in (sb.XMin, sb.YMin, sb.ZMin, sb.XMax, sb.YMax, sb.ZMax)], "nfaces": len(sol.Faces)}
        t0 = time.time()
        d = probe.distToShape(sol)[0]
        info["dist_s"] = round(time.time() - t0, 4)
        info["dist"] = round(d, 5)
        t0 = time.time()
        c = probe.common(sol)
        info["common_s"] = round(time.time() - t0, 4)
        info["common_vol"] = round(sum(s.Volume for s in c.Solids), 5) if c.Solids else 0.0
        res["cands_for_probe"].append(info)

    # Test distToShape on a shape that DOES overlap a Case_Frame boss (29,60,56) vs Case_Frame obstacle
    probe2 = Part.makeCylinder(1.1, 5.0, App.Vector(29, 60, 53), App.Vector(0, 0, 1))
    b = probe2.BoundBox
    m = (a[:, 0] < b.XMax) & (a[:, 3] > b.XMin) & (a[:, 1] < b.YMax) & (a[:, 4] > b.YMin) & (a[:, 2] < b.ZMax) & (a[:, 5] > b.ZMin)
    idxs2 = [i for i, v in enumerate(m) if v and w.keys[i] != "PCIe_Riser_Assembly"]
    res["cands_for_boss_probe"] = []
    for oi in idxs2:
        sol = w.solids[oi]
        sb = sol.BoundBox
        t0 = time.time()
        d = probe2.distToShape(sol)[0]
        ds = time.time() - t0
        t0 = time.time()
        c = probe2.common(sol)
        cs = time.time() - t0
        vol = sum(s.Volume for s in c.Solids) if c.Solids else 0.0
        res["cands_for_boss_probe"].append({"key": w.keys[oi], "dist": round(d, 5), "dist_s": round(ds, 4), "common_s": round(cs, 4), "vol": round(vol, 4), "nfaces": len(sol.Faces)})

    # Also check hole inside boss at (29,60) and (29,167)
    for (bx, by) in ((29.0, 60.0), (29.0, 167.0), (29.0, 58.0)):
        p = Part.makeCylinder(1.1, 4.0, App.Vector(bx, by, 53.0), App.Vector(0, 0, 1))
        r = w.check([p], ignore_keys={"PCIe_Riser_Assembly", "Memory_DDR4_Kit", "PSU_Power_Cables"})
        res[f"hole_test_{bx}_{by}"] = {"vol": r["total_vol"], "by_key": r["by_key"], "hits": [{"other_label": h["other_label"], "other_bbox": h["other_bbox"], "point": h["point"]} for h in r["hits"][:3]]}

    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")


try:
    main()
    os._exit(0)
except Exception:
    OUT.write_text(json.dumps({"error": traceback.format_exc()}, indent=2), encoding="utf-8")
    os._exit(1)
