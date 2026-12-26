import sys
sys.dont_write_bytecode = True

import os
import json
import traceback

OUT = r"C:/Users/pqcmm/AppData/Local/Temp/p035_overlap.json"
FCSTD = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/cad/components/verified_parts/Mainboard_X570.FCStd"


def main():
    import FreeCAD as App
    import Part

    doc = App.openDocument(FCSTD)
    world_pl = App.Placement(App.Vector(20.5, 23.9, 43.4), App.Rotation(0, 0, 0, 1))

    def tw(sh):
        c = sh.copy()
        c.Placement = world_pl.multiply(c.Placement)
        return c

    p35 = doc.getObject("Mainboard_X570_P035")
    p35w = tw(p35.Shape)
    p35_solids_info = []
    for idx, s in enumerate(p35w.Solids):
        b = s.BoundBox
        p35_solids_info.append({"idx": idx, "bbox": [round(b.XMin, 3), round(b.YMin, 3), round(b.ZMin, 3), round(b.XMax, 3), round(b.YMax, 3), round(b.ZMax, 3)], "vol": round(s.Volume, 4)})

    overlaps = []
    for slot_name in ("DIMM_Contacts_Slot1", "DIMM_Contacts_Slot2"):
        fw = tw(doc.getObject(slot_name).Shape)
        for s_idx, cs in enumerate(fw.Solids):
            cb = cs.BoundBox
            for ps_idx, ps in enumerate(p35w.Solids):
                pb = ps.BoundBox
                if min(cb.XMax, pb.XMax) - max(cb.XMin, pb.XMin) <= 1e-5:
                    continue
                if min(cb.YMax, pb.YMax) - max(cb.YMin, pb.YMin) <= 1e-5:
                    continue
                if min(cb.ZMax, pb.ZMax) - max(cb.ZMin, pb.ZMin) <= 1e-5:
                    continue
                c = cs.common(ps)
                if c and not c.isNull() and c.Solids:
                    v = sum(x.Volume for x in c.Solids)
                    if v > 1e-7:
                        b = c.BoundBox
                        xc = (cb.XMin + cb.XMax) * 0.5
                        approx_i = round((xc - 34.225) / 0.85)
                        overlaps.append({
                            "feature": slot_name,
                            "contact_solid_idx": s_idx,
                            "approx_i": approx_i,
                            "xc_world": round(xc, 4),
                            "contact_y": [round(cb.YMin, 3), round(cb.YMax, 3)],
                            "p35_solid_idx": ps_idx,
                            "vol_mm3": round(v, 6),
                            "intersection_bbox": [round(b.XMin, 4), round(b.YMin, 4), round(b.ZMin, 4), round(b.XMax, 4), round(b.YMax, 4), round(b.ZMax, 4)],
                        })

    out = {"p35_solids": p35_solids_info, "n_overlapping_contacts": len(overlaps), "total_vol": round(sum(o["vol_mm3"] for o in overlaps), 6), "overlaps": overlaps}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    App.closeDocument(doc.Name)
    sys.stdout.flush()
    os._exit(0)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"error": traceback.format_exc()}, f, ensure_ascii=False, indent=2)
    sys.stdout.flush()
    os._exit(1)
