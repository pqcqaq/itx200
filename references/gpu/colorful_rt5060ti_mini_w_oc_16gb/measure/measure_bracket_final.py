import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path("references/gpu/colorful_rt5060ti_mini_w_oc_16gb")
OUT = ROOT / "measure" / "main_thread"
im_p = Image.open(ROOT / "ithome_black/it_021.jpg").convert("RGB")
arr = np.asarray(im_p).astype(np.float64)
H = np.load(OUT / "H_bracket_phys.npy")
Hi = np.linalg.inv(H)


def px_of(Y, Z):
    v = Hi @ np.array([Y, Z, 1.0])
    return float(v[0] / v[2]), float(v[1] / v[2])


# Verify H direction
w = H @ np.array([402.0, 340.8, 1.0])
print("H direction check (should be Y~25.5):", w[0] / w[2], w[1] / w[2])

# Sample grect on (Y, Z) grid via bilinear sampling of original image (smooth, accurate)
Ys = np.arange(-18.0, 122.0, 0.1)
Zs = np.arange(0.0, 40.0, 0.1)
YY, ZZ = np.meshgrid(Ys, Zs)  # shape (len(Zs), len(Ys))
P = np.stack([YY.ravel(), ZZ.ravel(), np.ones(YY.size)])
pp = Hi @ P
pxf = (pp[0] / pp[2]).reshape(YY.shape)
pyf = (pp[1] / pp[2]).reshape(YY.shape)
x0 = np.floor(pxf).astype(int)
y0 = np.floor(pyf).astype(int)
fx = pxf - x0
fy = pyf - y0
x0c = np.clip(x0, 0, im_p.size[0] - 2)
y0c = np.clip(y0, 0, im_p.size[1] - 2)
gray = arr[:, :, :].mean(axis=2)
grect = (
    gray[y0c, x0c] * (1 - fx) * (1 - fy)
    + gray[y0c, x0c + 1] * fx * (1 - fy)
    + gray[y0c + 1, x0c] * (1 - fx) * fy
    + gray[y0c + 1, x0c + 1] * fx * fy
)

# 1. Z straight edges of main plate: scan along Z at clean Y columns (no text/screws/holes: Y = 13.5? Y=15 is bridge before vents; use Y = 8, 15, 113? Y=15 has white from top to bottom except small slot; average over narrow Y strip Y in [11,15])
for Yband in [(10.0, 13.0), (36.0, 38.5), (105.5, 108.0)]:
    xi0, xi1 = int((Yband[0] - Ys[0]) / 0.1), int((Yband[1] - Ys[0]) / 0.1)
    prof = grect[:, xi0:xi1].mean(axis=1)
    s = f"Y {Yband}: "
    for z in np.arange(2.0, 39.5, 0.5):
        zi = int(round(z / 0.1))
        s += f"{z:.1f}:{prof[zi]:.0f} "
    print(s)

# 2. Screw centers via multi-angle cross contrast inside local 5x5mm window
dy = np.arange(-14, 15) * 0.1  # +-1.4mm
DZ, DY = np.meshgrid(dy, dy)  # rows = Z, cols = Y
cross_masks = []
for ang in np.arange(0, 180, 15):
    a = math.radians(ang)
    u = DY * math.cos(a) + DZ * math.sin(a)
    v = -DY * math.sin(a) + DZ * math.cos(a)
    cm = ((np.abs(u) < 1.25) & (np.abs(v) < 0.34)) | ((np.abs(v) < 1.25) & (np.abs(u) < 0.34))
    # require pixels around cross (head face) are bright so cross arms sit on bright disc:
    ring_head = (np.hypot(DY, DZ) > 0.9) & (np.hypot(DY, DZ) < 1.55) & ~cm
    cross_masks.append((cm, ring_head))

cands = []
for yi in range(int(11.5 / 0.1), int(31.0 / 0.1)):
    for xi in range(int(18.0 / 0.1), int(115.0 / 0.1)):
        sub = grect[yi - 14:yi + 15, xi - 14:xi + 15]
        best_local = -1e9
        for cm, rh in cross_masks:
            rg = sub[rh].mean()
            cg = sub[cm].mean()
            if rg > 195:
                score = rg - cg
                if score > best_local:
                    best_local = score
        if best_local > 0:
            cands.append((best_local, float(Ys[xi]), float(Zs[yi])))

cands.sort(reverse=True)
spick = []
for sc in cands:
    if all(math.hypot(sc[1] - p[0], sc[2] - p[1]) > 5.0 for p in spick):
        spick.append((round(sc[1], 2), round(sc[2], 2), round(sc[0], 1)))
    if len(spick) >= 6:
        break
spick.sort()
print("6 Screw centers (Y, Z, score):", spick)

# 3. Measure port cutouts & vent windows via explicit clean scanlines on grect
# Ports: along row Z = 9.2 (middle of port openings) find dark Y intervals where g < 120 (cutout interior), then for each find Z top/bottom at its center Y using threshold g < 150
row_z = int(round(9.2 / 0.1))
rprof = grect[row_z, :]
dark = rprof < 120
yruns = []
s = None
for i in range(int((14 - Ys[0]) / 0.1), int((105 - Ys[0]) / 0.1)):
    v = dark[i]
    if v and s is None:
        s = i
    if (not v or i == int((105 - Ys[0]) / 0.1) - 1) and s is not None:
        if Ys[i - 1] - Ys[s] > 6.0:
            yruns.append((Ys[s], Ys[i - 1]))
        s = None
ports = []
for ya, yb in yruns:
    # expand to outer white cut edge: walk left from ya until g > 215 sustained 5 samples
    xi_a = int(round((ya - Ys[0]) / 0.1))
    xi_b = int(round((yb - Ys[0]) / 0.1))
    # use 0.6mm vertical average profile to find cutout Z bounds at Y center
    ymid = 0.5 * (ya + yb)
    xic = int(round((ymid - Ys[0]) / 0.1))
    vprof = grect[:, xic - 3:xic + 4].mean(axis=1)
    zi_range = [i for i in range(int(4.0 / 0.1), int(14.0 / 0.1)) if vprof[i] < 165]
    z0, z1 = Zs[min(zi_range)], Zs[max(zi_range)]
    ports.append({"yc": round(0.5 * (ya + yb), 2), "zc": round(0.5 * (z0 + z1), 2), "w_y": round(yb - ya + 1.2, 2), "h_z": round(z1 - z0 + 0.5, 2), "dark_y": [round(ya, 2), round(yb, 2)], "z_range": [round(z0, 2), round(z1, 2)]})
print("Ports measured:", ports)

# Vents: measure white ribs along Y in vent main band Z in [22, 30] where mean brightness high (>205) vs vent (<120) - use threshold 180 on mean
band = grect[int(22.0 / 0.1):int(30.0 / 0.1), :].mean(axis=0)
vmask = (band < 170) & (Ys >= 15.0) & (Ys <= 107.0)
vruns = []
s = None
for i in range(len(Ys)):
    v = vmask[i]
    if v and s is None:
        s = i
    if (not v or i == len(vmask) - 1) and s is not None:
        if Ys[i - 1] - Ys[s] > 1.2:
            vruns.append((Ys[s], Ys[i - 1]))
        s = None
vents = []
for ya, yb in vruns:
    ymid = 0.5 * (ya + yb)
    xic = int(round((ymid - Ys[0]) / 0.1))
    vprof = grect[:, max(0, xic - 3):xic + 4].mean(axis=1)
    zi_range = [i for i in range(int(11.0 / 0.1), int(35.5 / 0.1)) if vprof[i] < 185]
    if not zi_range:
        continue
    # take longest contiguous run in zi_range to avoid screw dark cross above vent
    runs_z = []
    st = zi_range[0]
    prev = st
    for idx in zi_range[1:]:
        if idx - prev > 3:
            runs_z.append((st, prev))
            st = idx
        prev = idx
    runs_z.append((st, prev))
    rz0, rz1 = max(runs_z, key=lambda rr: rr[1] - rr[0])
    z0, z1 = Zs[rz0], Zs[rz1]
    vents.append({"yc": round(0.5 * (ya + yb), 2), "zc": round(0.5 * (z0 + z1), 2), "w_y": round(yb - ya + 0.6, 2), "h_z": round(z1 - z0 + 0.5, 2), "y_range": [round(ya, 2), round(yb, 2)], "z_range": [round(z0, 2), round(z1, 2)]})
print("Vents measured:")
for v in vents:
    print(" ", v)

# Draw verification overlay on ORIGINAL image using Hi (model -> pixel)
ov = im_p.copy()
d = ImageDraw.Draw(ov)


def px_pt(Y, Z):
    x, y = px_of(Y, Z)
    return (x, y)


for p in ports:
    pts = [px_pt(p["yc"] + sy * p["w_y"] / 2, p["zc"] + sz * p["h_z"] / 2) for sy, sz in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    d.polygon(pts, outline=(255, 30, 30), width=3)
for v in vents:
    pts = [px_pt(v["yc"] + sy * v["w_y"] / 2, v["zc"] + sz * v["h_z"] / 2) for sy, sz in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    d.polygon(pts, outline=(0, 230, 0), width=3)
for Y, Z, _ in spick:
    cx, cy = px_pt(Y, Z)
    d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], outline=(0, 140, 255), width=3)

ov.save(OUT / "it21_final_verify_overlay.jpg", quality=92)
json.dump({"ports": ports, "vents": vents, "screws_yz": [[s[0], s[1]] for s in spick]}, open(OUT / "bracket_final_measured.json", "w"), indent=2)
