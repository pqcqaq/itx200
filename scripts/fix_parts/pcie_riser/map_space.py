import sys
sys.dont_write_bytecode = True

import json
import os
import traceback
from pathlib import Path

WORK = Path(r"C:/Users/pqcmm/AppData/Local/Temp/pcie_riser_work")
OUT_JSON = WORK / "map_space.json"


def main():
    sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")
    import FreeCAD as App
    import Part
    from world_overlap_helper import WorldObstacles

    w = WorldObstacles()
    ignore = {"PCIe_Riser_Assembly", "PSU_Power_Cables", "Memory_DDR4_Kit"}
    obs_idx = [i for i, k in enumerate(w.keys) if k not in ignore]
    obs_solids = [w.solids[i] for i in obs_idx]

    def ascii_map_z(z0, z1, x0=18, x1=200, y0=40, y1=195, dx=2.0, dy=2.0):
        # Grid of small boxes; test occupancy per box using prefiltered obstacle bboxes
        import numpy as np
        nx = int(round((x1 - x0) / dx))
        ny = int(round((y1 - y0) / dy))
        arr_o = w.arr[obs_idx]
        grid = []
        # For speed, slice obstacle solids with slab once and compute free space via cut
        slab = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))
        cand = []
        for oi_local, i in enumerate(obs_idx):
            b = arr_o[oi_local]
            if b[3] < x0 or b[0] > x1 or b[4] < y0 or b[1] > y1 or b[5] < z0 or b[2] > z1:
                continue
            cand.append(obs_solids[oi_local])
        free = slab.cut(cand)
        # Sample center points in each free solid? Use isInside on compound (fast if few solids)
        free_solids = free.Solids
        lines = []
        # Header with X labels every 5 cells (10mm)
        hdr1 = "     " + "".join(str((int(x0 + ix * dx) // 10) % 10) if (int(x0 + ix * dx) % 10 == 0) else " " for ix in range(nx))
        lines.append(hdr1)
        for iy in range(ny - 1, -1, -1):
            yc = y0 + (iy + 0.5) * dy
            row = []
            for ix in range(nx):
                xc = x0 + (ix + 0.5) * dx
                pt = App.Vector(xc, yc, 0.5 * (z0 + z1))
                inside = False
                for fs in free_solids:
                    fb = fs.BoundBox
                    if fb.XMin <= xc <= fb.XMax and fb.YMin <= yc <= fb.YMax:
                        if fs.isInside(pt, 1e-4, True):
                            inside = True
                            break
                row.append("#" if inside else ".")
            lines.append(f"{int(yc):3d}  " + "".join(row))
        return lines

    def ascii_map_xz(y_center, x0=18, x1=200, z0=15, z1=66, dx=2.0, dz=1.0):
        import numpy as np
        nx = int(round((x1 - x0) / dx))
        nz = int(round((z1 - z0) / dz))
        slab = Part.makeBox(x1 - x0, 0.4, z1 - z0, App.Vector(x0, y_center - 0.2, z0))
        cand = []
        for i, osol in enumerate(obs_solids):
            b = w.arr[obs_idx[i]]
            if b[3] < x0 or b[0] > x1 or b[4] < y_center - 0.2 or b[1] > y_center + 0.2 or b[5] < z0 or b[2] > z1:
                continue
            cand.append(osol)
        free = slab.cut(cand)
        free_solids = free.Solids
        lines = [f"--- XZ slice at Y={y_center} (X 18..200 step {dx}, Z {z1}..{z0}) ---"]
        hdr = "     " + "".join("|" if int(x0 + ix * dx) % 10 == 0 else " " for ix in range(nx))
        lines.append(hdr)
        for iz in range(nz - 1, -1, -1):
            zc = z0 + (iz + 0.5) * dz
            row = []
            for ix in range(nx):
                xc = x0 + (ix + 0.5) * dx
                pt = App.Vector(xc, y_center, zc)
                inside = False
                for fs in free_solids:
                    fb = fs.BoundBox
                    if fb.XMin <= xc <= fb.XMax and fb.ZMin <= zc <= fb.ZMax:
                        if fs.isInside(pt, 1e-4, True):
                            inside = True
                            break
                row.append("#" if inside else ".")
            lines.append(f"{zc:4.1f} " + "".join(row))
        return lines

    res = {}
    res["z_slab_50.2_54.8"] = ascii_map_z(50.2, 54.8)
    res["z_slab_48.9_50.0"] = ascii_map_z(48.9, 50.0)
    res["z_slab_55.05_56.9"] = ascii_map_z(55.05, 56.9)
    res["z_slab_58.6_62.4"] = ascii_map_z(58.6, 62.4)
    res["z_slab_29.6_31.3"] = ascii_map_z(29.6, 31.3)
    res["z_slab_24.0_26.5"] = ascii_map_z(24.0, 26.5)
    for yc in (78.0, 88.0, 100.0, 112.0, 124.0, 136.0, 144.0):
        res[f"xz_Y{yc}"] = ascii_map_xz(yc)

    OUT_JSON.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")


try:
    main()
    os._exit(0)
except Exception:
    OUT_JSON.write_text(json.dumps({"error": traceback.format_exc()}, indent=2), encoding="utf-8")
    os._exit(1)
