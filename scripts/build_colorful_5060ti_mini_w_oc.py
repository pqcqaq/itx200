# -*- coding: utf-8 -*-
"""Entry wrapper to build the standalone Colorful iGame RTX 5060 Ti Mini W OC 16GB model.

Output: cad/components/Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB.FCStd

In FreeCAD GUI Python console:
    from pathlib import Path
    p = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/scripts/build_colorful_5060ti_mini_w_oc.py")
    exec(compile(p.read_bytes(), str(p), "exec"), {"__file__": str(p), "__name__": "__main__"})
"""

from pathlib import Path

_p = Path(__file__).resolve().parent / "colorful_5060ti_mini_w_oc" / "build_all.py"
exec(compile(_p.read_bytes(), str(_p), "exec"), {"__file__": str(_p), "__name__": "__main__"})
