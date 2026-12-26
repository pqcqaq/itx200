import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import json, numpy as np
from cs_util import load_rel

c = json.load(open('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/cooler_study/o03_calib.json'))
m, b = c['m'], c['b']
im = load_rel('official/official_03.jpg')
g = np.asarray(im.convert('L'), dtype=float)

print(f"m={m:.5f}, b={b:.3f}; x for X=0: {b - 45.13*m:.3f}")
print("\nLeft shroud rows (no bracket above y~465):")
for y in [405, 420, 435, 450, 460]:
    print(f"y={y}: " + " ".join(f"{x}:{int(g[y,x])}" for x in range(182, 214)))

print("\nRight shroud rows:")
for y in [405, 450, 550, 650]:
    print(f"y={y}: " + " ".join(f"{x}:{int(g[y,x])}" for x in range(968, 990)))

print("\nShroud top vertical profiles (y=376..392) at clean x:")
for x in [220, 240, 910, 950, 965]:
    print(f"x={x}: " + " ".join(f"{y}:{int(g[y,x])}" for y in range(376, 393)))

print("\nShroud bottom vertical profiles (y=838..925) at clean x:")
for x in [240, 310, 910, 950]:
    print(f"x={x}: " + " ".join(f"{y}:{int(g[y,x])}" for y in range(838, 925, 1)))
