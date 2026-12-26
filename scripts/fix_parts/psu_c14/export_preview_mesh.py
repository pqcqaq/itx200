import sys
sys.dont_write_bytecode = True
import os
import json
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_fix_kit")

OUT = os.path.join(HERE, "preview_mesh.json")


def tess(s, tol=0.15):
    vs, ts = s.tessellate(tol)
    verts = [[round(v.x, 4), round(v.y, 4), round(v.z, 4)] for v in vs]
    tris = [[int(a), int(b), int(c)] for a, b, c in ts]
    return {"verts": verts, "tris": tris}


def main():
    import FreeCAD as App
    import Part
    from c14_model import build_c14

    repo = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    fcstd = os.path.join(repo, "cad", "components", "verified_parts", "PSU_FLEX_500W.FCStd")
    doc = App.openDocument(fcstd)
    p000 = doc.getObject("PSU_FLEX_500W_P000")
    p015 = doc.getObject("PSU_FLEX_500W_P015")

    model = build_c14()
    body = model["body"]
    blades = model["blades_compound"]
    p000_new = p000.Shape.cut(model["mount_cut"]).removeSplitter()

    groups = [
        {"name": "shroud_body", "color": [40, 40, 44], "mesh": tess(body)},
        {"name": "blades", "color": [205, 210, 220], "mesh": tess(blades, 0.1)},
        {"name": "psu_shell", "color": [85, 88, 95], "mesh": tess(p000_new)},
        {"name": "psu_screws", "color": [130, 135, 140], "mesh": tess(p015.Shape)},
    ]

    # Add Case_Frame rear plate solids that intersect Y [190, 205] near IEC window for context views
    wdoc = App.openDocument(r"C:/Users/pqcmm/AppData/Local/Temp/itx200_normal_overlap/flat_world.FCStd")
    cf_tris = []
    cf_verts = []
    for o in wdoc.Objects:
        if o.TypeId == "Part::Feature" and getattr(o, "ComponentKey", None) == "Case_Frame":
            if o.Shape and not o.Shape.isNull():
                for sol in o.Shape.Solids:
                    b = sol.BoundBox
                    if b.YMax > 190 and b.XMax > 150 and b.XMin < 205 and b.ZMax > 45 and b.ZMin < 105:
                        m = tess(sol, 0.3)
                        off = len(cf_verts)
                        cf_verts.extend(m["verts"])
                        cf_tris.extend([[a + off, b_ + off, c + off] for a, b_, c in m["tris"]])
    groups.append({"name": "case_frame", "color": [55, 58, 64], "mesh": {"verts": cf_verts, "tris": cf_tris}})

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"groups": groups}, f)
    os._exit(0)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"error": traceback.format_exc()}, f)
    os._exit(1)
