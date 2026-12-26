import sys
sys.dont_write_bytecode = True
import os
import json
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FCSTD = os.path.join(REPO, "cad", "components", "verified_parts", "PSU_FLEX_500W.FCStd")
OUT = os.path.join(HERE, "fix_labels_result.json")


def main():
    import FreeCAD as App

    L1 = "IEC 60320 C14 \u6807\u51c6\u54c1\u5b57\u63d2\u5ea7\u62a4\u6846"
    L2 = "IEC C14 \u6807\u51c6\u4e09\u63d2\u811a\uff08L/N/E\uff09"

    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    doc = App.openDocument(FCSTD)
    fb = doc.getObject("IEC_C14_Shroud_Body")
    fbl = doc.getObject("IEC_C14_Blades_3")
    assert fb is not None and fbl is not None
    fb.Label = L1
    fbl.Label = L2
    doc.recompute()
    assert fb.Label == L1 and fbl.Label == L2
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("CreateBackupFiles", False)
    doc.save()
    App.closeDocument(doc.Name)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"ok": True, "labels_ascii": [L1.encode("unicode_escape").decode("ascii"), L2.encode("unicode_escape").decode("ascii")]}, f, indent=2)
    os._exit(0)


try:
    main()
except Exception:
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"ok": False, "error": traceback.format_exc()}, f, indent=2)
    os._exit(1)
