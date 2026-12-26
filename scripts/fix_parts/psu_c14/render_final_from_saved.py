import sys
sys.dont_write_bytecode = True
import os
import json
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(HERE, "final_mesh.json")


def tess(s, tol=0.12):
    vs, ts = s.tessellate(tol)
    verts = [[round(v.x, 4), round(v.y, 4), round(v.z, 4)] for v in vs]
    tris = [[int(a), int(b), int(c)] for a, b, c in ts]
    return {"verts": verts, "tris": tris}


def main():
    import FreeCAD as App
    import Part

    doc = App.openDocument(os.path.join(REPO, "cad", "components", "verified_parts", "PSU_FLEX_500W.FCStd"))
    fb = doc.getObject("IEC_C14_Shroud_Body")
    fbl = doc.getObject("IEC_C14_Blades_3")
    p000 = doc.getObject("PSU_FLEX_500W_P000")
    p015 = doc.getObject("PSU_FLEX_500W_P015")

    clip = Part.makeBox(60.0, 30.0, 52.0, App.Vector(150.0, 178.0, 48.0))
    p000_local = p000.Shape.common(clip)
    p015_local = p015.Shape.common(clip)

    groups = [
        {"name": "shroud_body", "color": [40, 40, 44], "mesh": tess(fb.Shape)},
        {"name": "blades", "color": [205, 210, 220], "mesh": tess(fbl.Shape, 0.08)},
        {"name": "psu_shell", "color": [85, 88, 95], "mesh": tess(p000_local)},
        {"name": "psu_screws", "color": [135, 138, 142], "mesh": tess(p015_local)},
    ]

    wdoc = App.openDocument(r"C:/Users/pqcmm/AppData/Local/Temp/itx200_normal_overlap/flat_world.FCStd")
    cf_verts, cf_tris = [], []
    for o in wdoc.Objects:
        if o.TypeId == "Part::Feature" and getattr(o, "ComponentKey", None) == "Case_Frame":
            if o.Shape and not o.Shape.isNull():
                for sol in o.Shape.Solids:
                    b = sol.BoundBox
                    if b.YMax < 190 or b.XMax < 155 or b.XMin > 205 or b.ZMax < 48 or b.ZMin > 105:
                        continue
                    sc = sol.common(clip)
                    if sc.isNull() or not sc.Solids:
                        continue
                    m = tess(sc, 0.25)
                    off = len(cf_verts)
                    cf_verts.extend(m["verts"])
                    cf_tris.extend([[a + off, b_ + off, c + off] for a, b_, c in m["tris"]])
    groups.append({"name": "case_frame", "color": [62, 66, 72], "mesh": {"verts": cf_verts, "tris": cf_tris}})

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"groups": groups}, f)
    os._exit(0)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"error": traceback.format_exc()}, f)
    os._exit(1)
