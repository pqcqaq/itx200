import sys
sys.dont_write_bytecode = True

import json
import os
import time
import traceback
from pathlib import Path

WORK = Path(r"C:/Users/pqcmm/AppData/Local/Temp/pcie_riser_work")
RISER_FCSTD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/cad/components/verified_parts/PCIe_Riser_Assembly.FCStd"
FLAT_WORLD = r"C:/Users/pqcmm/AppData/Local/Temp/itx200_normal_overlap/flat_world.FCStd"


def tess_to_arrays(objs):
    import numpy as np
    all_v = []
    all_t = []
    all_c = []
    voff = 0
    stats = []
    for name, sh, col in objs:
        if sh is None or sh.isNull():
            continue
        verts, tris = sh.tessellate(0.10)
        if not verts or not tris:
            continue
        v_arr = np.array([[v.x, v.y, v.z] for v in verts], dtype=np.float32)
        t_arr = np.array(tris, dtype=np.int32) + voff
        voff += len(verts)
        c_arr = np.tile(np.array(col, dtype=np.float32), (len(tris), 1))
        all_v.append(v_arr)
        all_t.append(t_arr)
        all_c.append(c_arr)
        b = sh.BoundBox
        stats.append({"name": name, "ntris": len(tris), "bbox": [round(v, 3) for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)], "nsolids": len(sh.Solids)})
    import numpy as np
    return (
        np.vstack(all_v),
        np.vstack(all_t),
        np.vstack(all_c),
        stats,
    )


def main():
    import FreeCAD as App
    import Part
    import numpy as np

    doc = App.openDocument(RISER_FCSTD)
    root = doc.getObject("ComponentRoot")
    info = {"root_placement": str(root.Placement), "ComponentKey": root.ComponentKey, "features": []}
    objs = []
    strand_seg_detail = {}
    for o in root.Group:
        if o.TypeId != "Part::Feature":
            continue
        sh = o.Shape
        col = tuple(float(c) for c in o.BaseColor[:3])
        sh_render = sh
        if o.Name.startswith("RiserRibbon_Strand"):
            try:
                tf = time.time()
                fused = sh.multiFuse(list(sh.Solids)).removeSplitter()
                if fused is not None and not fused.isNull() and len(fused.Solids) >= 1:
                    sh_render = fused
                    print(f"preview fused {o.Name} -> {len(fused.Solids)} solids, {len(fused.Faces)} faces in {time.time()-tf:.2f}s")
            except Exception as e_f:
                print("preview fuse failed for", o.Name, e_f)
        objs.append((o.Name, sh_render, col))
        fi = {
            "Name": o.Name,
            "Label": o.Label,
            "TypeId": o.TypeId,
            "Visibility": bool(o.Visibility),
            "BaseColor": list(col),
            "isValid": bool(sh.isValid()),
            "nsolids": len(sh.Solids),
            "nfaces": len(sh.Faces),
            "bbox": [round(v, 4) for v in (sh.BoundBox.XMin, sh.BoundBox.YMin, sh.BoundBox.ZMin, sh.BoundBox.XMax, sh.BoundBox.YMax, sh.BoundBox.ZMax)],
            "Placement": str(o.Placement),
            "global_vs_local_delta": (o.getGlobalPlacement().Base - o.Placement.Base).Length,
        }
        try:
            ob = sh.optimalBoundingBox()
            fi["optimal_bbox"] = [round(v, 4) for v in (ob.XMin, ob.YMin, ob.ZMin, ob.XMax, ob.YMax, ob.ZMax)]
        except Exception:
            pass
        info["features"].append(fi)
        if o.Name.startswith("RiserRibbon_Strand"):
            strand_seg_detail[o.Name] = [
                {"bbox": [round(v, 3) for v in (s.BoundBox.XMin, s.BoundBox.YMin, s.BoundBox.ZMin, s.BoundBox.XMax, s.BoundBox.YMax, s.BoundBox.ZMax)], "nfaces": len(s.Faces), "vol": round(s.Volume, 2)}
                for s in sh.Solids
            ]
    info["old_P002_present"] = doc.getObject("PCIe_Riser_Assembly_P002") is not None
    info["old_P001_present"] = doc.getObject("PCIe_Riser_Assembly_P001") is not None
    info["strand_seg_detail"] = strand_seg_detail

    v, t, c, stats = tess_to_arrays(objs)
    info["riser_tris"] = len(t)
    info["riser_mesh_stats"] = stats
    np.savez_compressed(str(WORK / "riser_mesh.npz"), v=v, t=t, c=c)

    # Context: GPU PCB & gold fingers & motherboard PCIe slot parts
    fdoc = App.openDocument(FLAT_WORLD)
    ctx_objs = []
    for o in fdoc.Objects:
        if o.TypeId != "Part::Feature" or "ComponentKey" not in o.PropertiesList:
            continue
        ck = o.ComponentKey
        if ck == "GPU_Gigabyte_4060LP":
            # include PCB + gold fingers + bracket only (skip big heatsink shroud above for clear view? include PCB/goldfingers)
            if "P000" in o.Name or "GoldFingers" in o.Name or len(o.Shape.Solids) == 1 and o.Shape.BoundBox.ZMax < 58.5:
                ctx_objs.append((o.Name, o.Shape, (0.16, 0.32, 0.20)))
            elif o.Shape.BoundBox.ZMin < 59.0 and o.Shape.BoundBox.ZMax <= 58.4:
                ctx_objs.append((o.Name, o.Shape, (0.18, 0.35, 0.22)))
        elif ck == "Mainboard_X570":
            b = o.Shape.BoundBox
            if b.XMin > 170 and b.XMax < 195 and b.ZMin > 30 and b.ZMax < 45:
                ctx_objs.append((o.Name, o.Shape, (0.25, 0.25, 0.28)))
    # deduplicate context objects by name
    seen = set()
    uniq_ctx = []
    for nm, sh, col in ctx_objs:
        if nm in seen:
            continue
        seen.add(nm)
        uniq_ctx.append((nm, sh, col))
    cv, ct, cc, cstats = tess_to_arrays(uniq_ctx)
    np.savez_compressed(str(WORK / "ctx_mesh.npz"), v=cv, t=ct, c=cc)
    info["ctx_items"] = cstats
    info["ctx_tris"] = len(ct)

    (WORK / "mesh_export_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")


try:
    main()
    os._exit(0)
except Exception:
    (WORK / "mesh_export_info.json").write_text(json.dumps({"error": traceback.format_exc()}, indent=2), encoding="utf-8")
    os._exit(1)
