import json
import math
import numpy as np
from PIL import Image, ImageDraw

im_p = Image.open('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/ithome_black/it_021.jpg').convert('RGB')
g = np.asarray(im_p.convert('L'), dtype=np.float64)

# Image directions of model +Y and +Z on the bracket plane:
# +Y along port-to-port direction; +Z along bracket straight side edge direction (measured below).
# Measure bracket left straight side edge x(y) for y in 385..475 (left edge of main plate, avoiding fork tabs):
pts_edge = []
for y in range(388, 475, 3):
    row = g[y, 180:300]
    # find rightmost sustained white (>205) region's left boundary near x=220..265
    # transition from darker background/PCB (<170) to white (>205)
    for x in range(10, len(row) - 12):
        if row[x - 1] < 175 and row[x:x + 10].mean() > 205:
            pts_edge.append((x + 180, y))
            break
e_arr = np.array(pts_edge)
m_edge = np.polyfit(e_arr[:, 1], e_arr[:, 0], 1)  # x = m*y + b
uz = np.array([m_edge[0], 1.0])
uz /= np.linalg.norm(uz)
if uz[1] < 0:
    uz = -uz
uy = np.array([846.2 - 407.1, 201.5 - 368.3], dtype=float)
uy /= np.linalg.norm(uy)
print("uy img dir:", np.round(uy, 4), "uz img dir:", np.round(uz, 4))

# Port approximate centers (from shell middle): average of top/bot white-edge midpoints
# Use rough centers near port cavity middles:
approx_c = [(398, 366), (554, 309), (700, 254), (838, 200)]
ys_models = [25.50, 47.56, 68.68, 89.67]

obs = []  # list of (port_idx, side) where side 0=+uy(right/Y+), 1=-uy(left/Y-), 2=+uz(bot/Z+), 3=-uz(top/Z-)
px_obs = []
for i, (cx, cy) in enumerate(approx_c):
    for side, dvec in [(0, uy), (1, -uy), (2, uz), (3, -uz)]:
        # step outward t in pixels 10..90; find first t where next 24 px along ray stay mean > 195 (wide flat plate)
        found = None
        for t in np.arange(8.0, 95.0, 0.5):
            ts = np.arange(t, t + 24.0, 1.5)
            xs = np.round(cx + dvec[0] * ts).astype(int)
            ys = np.round(cy + dvec[1] * ts).astype(int)
            vals = g[ys, xs]
            if vals.mean() > 200 and (vals > 185).mean() > 0.92:
                # walk back to exact transition where brightness crosses 175 from inside
                found = (cx + dvec[0] * t, cy + dvec[1] * t)
                break
        if found is None:
            found = (cx + dvec[0] * 40.0, cy + dvec[1] * 40.0)
        obs.append((i, side))
        px_obs.append(found)

for (i, side), p in zip(obs, px_obs):
    print(f"Port {i} side {side} edge px: ({p[0]:.1f}, {p[1]:.1f})")


def norm_T(pts):
    pts = np.asarray(pts, dtype=np.float64)
    c = pts.mean(axis=0)
    d = np.sqrt(((pts - c) ** 2).sum(axis=1)).mean()
    s = np.sqrt(2.0) / d
    return np.array([[s, 0.0, -s * c[0]], [0.0, s, -s * c[1]], [0.0, 0.0, 1.0]])


def solve_H(src, dst):
    Ts, Td = norm_T(src), norm_T(dst)
    s_n = [(Ts @ np.array([x, y, 1.0]))[:2] for x, y in src]
    d_n = [(Td @ np.array([u, v, 1.0]))[:2] for u, v in dst]
    A, rhs = [], []
    for (x, y), (u, v) in zip(s_n, d_n):
        A.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y])
        rhs.append(u)
        A.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y])
        rhs.append(v)
    sol = np.linalg.lstsq(np.asarray(A), np.asarray(rhs), rcond=None)[0]
    Hn = np.array([[sol[0], sol[1], sol[2]], [sol[3], sol[4], sol[5]], [sol[6], sol[7], 1.0]])
    H = np.linalg.inv(Td) @ Hn @ Ts
    return H / H[2, 2]


# Unknown hole params: z_top (all ports bracket cutout top Z), z_bot (all ports bottom Z), w_dp, w_hdmi
# Model point for (port i, side): center (ym_i, z_mid) offset by +-w_i/2 along Y or +-h/2 along Z.
# Model Z centers of ports slightly differ HDMI 8.8 vs DP 9.2 -> offset z_mid_port = z_mid + (zc_nom_i - 9.2)
zc_nom = [8.8, 9.2, 9.2, 9.2]


def model_pts(params):
    z_top, z_bot, w_dp, w_hdmi = params
    zm = 0.5 * (z_top + z_bot)
    h = z_top - z_bot
    dst = []
    for i, side in obs:
        ym = ys_models[i] + (zc_nom[i] - 9.2) * 0.0  # Y independent of z offset
        w = w_hdmi if i == 0 else w_dp
        zz = zm + (zc_nom[i] - 9.2)
        if side == 0:
            dst.append((ym + w * 0.5, zz))
        elif side == 1:
            dst.append((ym - w * 0.5, zz))
        elif side == 2:
            dst.append((ym, zz + h * 0.5))
        else:
            dst.append((ym, zz - h * 0.5))
    return dst


params = [11.8, 6.6, 13.0, 11.8]


def residual_norm(p):
    dst = model_pts(p)
    H = solve_H(px_obs, dst)
    err = 0.0
    for s, d in zip(px_obs, dst):
        v = H @ np.array([s[0], s[1], 1.0])
        err += (v[0] / v[2] - d[0]) ** 2 + (v[1] / v[2] - d[1]) ** 2
    return err


best_e = residual_norm(params)
steps = [0.4, 0.4, 0.4, 0.4]
for it in range(25):
    improved = False
    for k in range(4):
        for sgn in (-1, 1):
            cand = list(params)
            cand[k] += sgn * steps[k]
            if cand[0] - cand[1] < 3.5 or cand[2] < 8 or cand[3] < 7:
                continue
            e = residual_norm(cand)
            if e < best_e:
                best_e, params = e, cand
                improved = True
    if not improved:
        steps = [s * 0.5 for s in steps]

dst = model_pts(params)
H = solve_H(px_obs, dst)
Hi = np.linalg.inv(H)
reproj = []
for s, d in zip(px_obs, dst):
    v = H @ np.array([s[0], s[1], 1.0])
    reproj.append(np.hypot(v[0] / v[2] - d[0], v[1] / v[2] - d[1]))
print("Optimized hole params [z_top, z_bot, w_dp, w_hdmi]:", [round(x, 3) for x in params])
print("RMS reproj err mm:", round(float(np.sqrt(np.mean(np.square(reproj)))), 3), "max:", round(max(reproj), 3))


def to_mm(x, y):
    v = H @ np.array([x, y, 1.0])
    return np.array([v[0] / v[2], v[1] / v[2]])


# Map the 6 screw pixel centers read from zoom25 image
screw_px = [(425, 412), (575, 344), (714, 292), (845, 242), (948, 213), (1033, 288)]
screws_mm = [to_mm(x, y) for x, y in screw_px]
print("6 screws model (Y, Z):")
for s, p in zip(screw_px, screws_mm):
    print(f"  px{s} -> Y={p[0]:.2f}, Z={p[1]:.2f}")

# Sample model (Y, Z) grid directly using Hi
Ys = np.arange(-18.0, 122.0, 0.2)
Zs = np.arange(0.0, 40.0, 0.2)
YY, ZZ = np.meshgrid(Ys, Zs)
P = np.stack([YY.ravel(), ZZ.ravel(), np.ones(YY.size)])
pp = Hi @ P
px = np.clip(np.round(pp[0] / pp[2]).astype(int).reshape(YY.shape), 0, im_p.size[0] - 1)
py = np.clip(np.round(pp[1] / pp[2]).astype(int).reshape(YY.shape), 0, im_p.size[1] - 1)
arr = np.asarray(im_p)
rect = arr[py, px]
grect = rect.mean(axis=2)
rect_im = Image.fromarray(rect).resize((rect.shape[1] * 2, rect.shape[0] * 2), Image.BICUBIC)
d = ImageDraw.Draw(rect_im)
for Y in range(-10, 125, 10):
    xp = (Y - (-18.0)) * 10
    d.line([(xp, 0), (xp, rect_im.height)], fill=(255, 0, 0) if Y % 50 == 0 else (255, 170, 170), width=1)
    d.text((xp + 2, 2), str(Y), fill=(200, 0, 0))
for Z in range(0, 40, 5):
    yp = (Z - 0.0) * 10
    d.line([(0, yp), (rect_im.width, yp)], fill=(0, 110, 255) if Z % 10 == 0 else (140, 190, 255), width=1)
    d.text((2, yp + 2), str(Z), fill=(0, 40, 220))
# Mark screws as cyan circles
for p in screws_mm:
    sx = (p[0] - (-18.0)) * 10
    sy = (p[1] - 0.0) * 10
    d.ellipse([sx - 8, sy - 8, sx + 8, sy + 8], outline=(0, 230, 230), width=2)
rect_im.save('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/bracket_selfcal_rectified.png')
np.save('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/H_bracket_selfcal.npy', H)
json.dump({
    "hole_params": [round(x, 3) for x in params],
    "screws_yz_px_fit": [[round(float(p[0]), 2), round(float(p[1]), 2)] for p in screws_mm],
}, open('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/bracket_selfcal.json', 'w'), indent=2)
