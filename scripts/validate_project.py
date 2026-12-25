"""Read-only shape validation for FreeCAD documents in this project."""

import FreeCAD as App
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = sorted((ROOT / "cad").rglob("*.FCStd")) + sorted(
    (ROOT / "archive").rglob("*.FCStd")
)

if not DOCUMENTS:
    raise RuntimeError("No FreeCAD documents found under cad/ or archive/")

failed = False
for path in DOCUMENTS:
    doc = App.openDocument(str(path))
    shapes = [
        obj
        for obj in doc.Objects
        if hasattr(obj, "Shape") and not obj.Shape.isNull()
    ]
    invalid = [obj.Name for obj in shapes if not obj.Shape.isValid()]
    result = "FAIL" if invalid else "PASS"
    print(
        f"{result} {path.relative_to(ROOT)} "
        f"objects={len(doc.Objects)} shapes={len(shapes)}"
    )
    if invalid:
        print("  invalid:", ", ".join(invalid))
        failed = True

    if path.parent == ROOT / "cad" / "final":
        frame = doc.getObject("AssemblyFrame")
        if frame is None or not frame.Shape.isValid() or len(frame.Shape.Solids) != 1:
            print("  invalid: AssemblyFrame must be one valid solid")
            failed = True
    App.closeDocument(doc.Name)

if failed:
    raise SystemExit(1)
