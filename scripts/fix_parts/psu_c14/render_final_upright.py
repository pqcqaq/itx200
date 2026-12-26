import sys
sys.dont_write_bytecode = True
import os
import json
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(HERE, "final_upright_mesh.json")


def tess(s, tol=0.1):
    vs, ts = s.tessellate(tol)
    return {"verts": [[round(v.x, 4), round(v.y, 4), round(v.z, 4)] for v in vs], "tris": [[int(a), int(b), int(c)] for a, b, c in ts]}


def main():
    import FreeCAD as App
    import Part

    doc = App.openDocument(os.path.join(REPO, "cad", "components", "verified_parts", "PSU_FLEX_500W.FCStd"))
    fb = doc.getObject("IEC_C14_Shroud_Body")
    fbl = doc.getObject("IEC_C14_Blades_3")
    p000 = doc.getObject("PSU_FLEX_500W_P000")
    p015 = doc.getObject("PSU_FLEX_500W_P015")

    clip = Part.makeBox(60.0, 24.0, 50.0, App.Vector(150.0, 176.0, 50.0))
    p000_rear = p000.Shape.common(Part.makeBox(90.0, 6.0, 45.0, App.Vector(110.0, 190.0, 54.0)))
    p015_local = p015.Shape.common(clip)

    groups = [
        {"name": "shroud_body", "color": [42, 42, 46], "mesh": tess(fb.Shape)},
        {"name": "blades", "color": [215, 220, 228], "mesh": tess(fbl.Shape, 0.06)},
        {"name": "p000_rear", "color": [105, 110, 118], "mesh": tess(p000_rear)},
        {"name": "psu_screws", "color": [140, 144, 150], "mesh": tess(p015_local)},
    ]

    wdoc = App.openDocument(r"C:/Users/pqcmm/AppData/Local/Temp/itx200_normal_overlap/flat_world.FCStd")
    cf_clip = Part.makeBox(54.0, 10.0, 46.0, App.Vector(153.0, 194.0, 53.0))
    cf_verts, cf_tris = [], []
    for o in wdoc.Objects:
        if o.TypeId == "Part::Feature" and getattr(o, "ComponentKey", None) == "Case_Frame":
            if o.Shape and not o.Shape.isNull():
                sc = o.Shape.common(cf_clip)
                if not sc.isNull() and sc.Solids:
                    m = tess(sc, 0.15)
                    off = len(cf_verts)
                    cf_verts.extend(m["verts"])
                    cf_tris.extend([[a + off, b + off, c + off] for a, b, c in m["tris"]])
    groups.append({"name": "case_frame", "color": [72, 76, 84], "mesh": {"verts": cf_verts, "tris": cf_tris}})

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"groups": groups}, f)
    os._exit(0)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"error": traceback.format_exc()}, f)
    os._exit(1)
