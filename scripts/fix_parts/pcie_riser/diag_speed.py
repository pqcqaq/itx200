import sys
sys.dont_write_bytecode = True

import json
import math
import os
import time
import traceback
from pathlib import Path

WORK = Path(r"C:/Users/pqcmm/AppData/Local/Temp/pcie_riser_work")
OUT = WORK / "diag_speed.json"


def main():
    import FreeCAD as App
    import Part
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    from world_overlap_helper import WorldObstacles

    res = {}
    t0 = time.time()
    w = WorldObstacles()
    res["world_init_s"] = round(time.time() - t0, 3)
    res["n_obs_solids"] = len(w.solids)
    ig = {"PCIe_Riser_Assembly", "Memory_DDR4_Kit", "PSU_Power_Cables"}

    # Count candidate obstacles by bbox overlap for a given test shape
    def cand_count(s):
        b = s.BoundBox
        a = w.arr
        m = (a[:, 0] < b.XMax) & (a[:, 3] > b.XMin) & (a[:, 1] < b.YMax) & (a[:, 4] > b.YMin) & (a[:, 2] < b.ZMax) & (a[:, 5] > b.ZMin)
        import numpy as np
        m &= np.array([k not in ig for k in w.keys], dtype=bool)
        return int(m.sum())

    tests = {}
    tests["small_cyl_z50.8"] = Part.makeCylinder(0.34, 8.0, App.Vector(100, 90, 50.8), App.Vector(1, 0, 0))
    tests["long_cyl_158mm_z50.8"] = Part.makeCylinder(0.34, 158.0, App.Vector(33, 90, 50.8), App.Vector(1, 0, 0))
    tests["long_cyl_20mm_shaft"] = Part.makeCylinder(0.34, 20.0, App.Vector(194.5, 90, 27.0), App.Vector(0, 0, 1))
    tests["small_cyl_left_riser"] = Part.makeCylinder(0.34, 3.0, App.Vector(28.3, 90, 54.8), App.Vector(0, 0, 1))

    p0 = App.Vector(182.5, 90, 27.0)
    pm = App.Vector(186 - 3.5 * math.cos(math.pi / 4), 90, 27 - 3.5 * math.sin(math.pi / 4))
    p1 = App.Vector(186, 90, 23.5)
    edge = Part.Arc(p0, pm, p1).toShape()
    sp = Part.Wire([edge])
    prof = Part.Wire([Part.makeCircle(0.34, p0, App.Vector(0, 0, -1))])
    t0 = time.time()
    arc_pipe = sp.makePipeShell([prof], True, False)
    res["one_arc_pipe_build_s"] = round(time.time() - t0, 4)
    tests["arc_pipe_A1"] = arc_pipe

    # Time individual common calls for long_cyl candidates to find worst obstacles
    lc = tests["long_cyl_158mm_z50.8"]
    a = w.arr
    b = lc.BoundBox
    m = (a[:, 0] < b.XMax) & (a[:, 3] > b.XMin) & (a[:, 1] < b.YMax) & (a[:, 4] > b.YMin) & (a[:, 2] < b.ZMax) & (a[:, 5] > b.ZMin)
    import numpy as np
    m &= np.array([k not in ig for k in w.keys], dtype=bool)
    cand_idx = np.nonzero(m)[0].tolist()
    res["long_cyl_cand_count"] = len(cand_idx)
    per_cand = []
    t_all = time.time()
    for oi in cand_idx[:200]:
        t1 = time.time()
        c = lc.common(w.solids[oi])
        dt = time.time() - t1
        per_cand.append((round(dt, 4), w.keys[oi], w.labels[oi], len(w.solids[oi].Faces), round(sum(sol.Volume for sol in c.Solids), 4) if c.Solids else 0.0))
    per_cand.sort(reverse=True)
    res["long_cyl_common_first200_total_s"] = round(time.time() - t_all, 3)
    res["long_cyl_slowest_commons"] = per_cand[:15]

    for name, s in tests.items():
        t0 = time.time()
        r = w.check([s], ignore_keys=ig)
        res[f"check_{name}"] = {"dt_s": round(time.time() - t0, 3), "vol": r["total_vol"], "cand_est": cand_count(s)}

    # Test gold fingers common speed
    pads = []
    for side in ("L", "R"):
        for start, count in ((51.35, 11), (63.85, 71)):
            for i in range(count):
                y0_loc = start + i
                yw_lo = 200.0 - (y0_loc + 0.56) + 0.012
                yw_hi = 200.0 - y0_loc - 0.012
                if side == "L":
                    x0, x1 = 181.61, 181.71
                else:
                    x0, x1 = 183.29, 183.39
                pads.append(Part.makeBox(x1 - x0, yw_hi - yw_lo, 5.776, App.Vector(x0, yw_lo, 31.812)))
    gf = Part.makeCompound(pads)
    t0 = time.time()
    rg = w.check([gf], ignore_keys=ig)
    res["gold_check"] = {"dt_s": round(time.time() - t0, 3), "vol": rg["total_vol"], "by_key": rg["by_key"], "hits": rg["hits"][:3]}

    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")


try:
    main()
    os._exit(0)
except Exception:
    OUT.write_text(json.dumps({"error": traceback.format_exc()}, indent=2), encoding="utf-8")
    os._exit(1)
