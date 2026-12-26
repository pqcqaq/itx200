import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json
import numpy as np
from PIL import Image

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
OUT = os.path.join(BASE, "cooler_study")

def vec(im, w=160, h=107):
    a = np.asarray(im.convert("L").resize((w, h), Image.Resampling.BILINEAR), dtype=float)
    a -= a.mean()
    n = np.linalg.norm(a)
    return a / n if n > 0 else a

cands = []
for i in range(41):
    p = os.path.join(BASE, "extra/_work/exp_real_w", f"expw_{i:02d}.jpg")
    if os.path.exists(p):
        cands.append((f"exp_real_w/expw_{i:02d}.jpg", p, vec(Image.open(p))))
for i in range(39):
    p = os.path.join(BASE, "expreview_w", f"orig_{i:02d}.jpg")
    if os.path.exists(p):
        cands.append((f"expreview_w/orig_{i:02d}.jpg", p, vec(Image.open(p))))

mapping = {}
for j in range(39):
    pi = os.path.join(BASE, "expreview_w_1000", f"img_{j:02d}.jpg")
    im = Image.open(pi)
    v = vec(im)
    scores = [(float(np.sum(v * cv)), rel, path) for rel, path, cv in cands]
    scores.sort(reverse=True)
    best_s, best_rel, best_p = scores[0]
    hi = Image.open(best_p)
    mapping[f"img_{j:02d}"] = {
        "img1000_size": list(im.size),
        "hires_rel": best_rel,
        "hires_size": list(hi.size),
        "corr": round(best_s, 5),
        "scale_x": hi.size[0] / im.size[0],
        "scale_y": hi.size[1] / im.size[1],
    }
    print(f"img_{j:02d} {im.size} -> {best_rel} {hi.size} corr={best_s:.4f} sx={hi.size[0]/im.size[0]:.4f}")

with open(os.path.join(OUT, "hires_map.json"), "w", encoding="utf-8") as f:
    json.dump(mapping, f, ensure_ascii=False, indent=2)
