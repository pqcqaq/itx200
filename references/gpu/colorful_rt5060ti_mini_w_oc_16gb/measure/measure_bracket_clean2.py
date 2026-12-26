import json
import numpy as np
from PIL import Image, ImageDraw

im_p = Image.open('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/ithome_black/it_021.jpg').convert('RGB')
g = np.asarray(im_p.convert('L'), dtype=np.float64)
arr = np.asarray(im_p)

uz = np.array([-0.2506, 0.9681])
uz /= np.linalg.norm(uz)
uy = np.array([0.9348, -0.3551])
uy /= np.linalg.norm(uy)

approx_c = [(398, 366), (554, 309), (700, 254), (838, 200)]
ys_models = [25.50, 47.56, 68.68, 89.67]
zc_nom = [8.8, 9.2, 9.2, 9.2]

# Direct measured white<->dark transitions from vertical intensity profiles on bracket face:
# (top px at lower Z -> sgn=-1 z_min, bottom px at higher Z -> sgn=+1 z_max)
px_obs = [
    (402.0, 340.8), (392.0, 395.8),
    (552.0, 285.8), (548.0, 335.2),
    (696.0, 232.2), (694.0, 280.3),
    (836.0, 180.6), (836.0, 227.0),
]
obs_side = [-1.0, 1.0] * 4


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


def model_dst(z_min, z_max):
    dst = []
    for idx, sgn in enumerate(obs_side):
        i = idx // 2
        zz = z_max if sgn > 0 else z_min
        zz = zz + (zc_nom[i] - 9.2)
        dst.append((ys_models[i], zz))
    return dst


def err_of(params):
    z_min, z_max = params
    if z_max - z_min < 3.0 or z_max - z_min > 12.0:
        return 1e9
    dst = model_dst(z_min, z_max)
    H = solve_H(px_obs, dst)
    e = 0.0
    for s, d in zip(px_obs, dst):
        v = H @ np.array([s[0], s[1], 1.0])
        e += (v[0] / v[2] - d[0]) ** 2 + (v[1] / v[2] - d[1]) ** 2
    return e


params = [6.6, 11.4]
best_e = err_of(params)
step = 0.4
for it in range(40):
    improved = False
    for k in range(2):
        for sgn in (-1, 1):
            cand = list(params)
            cand[k] += sgn * step
            e = err_of(cand)
            if e < best_e:
                best_e, params = e, cand
                improved = True
    if not improved:
        step *= 0.5

dst = model_dst(*params)
H = solve_H(px_obs, dst)
Hi = np.linalg.inv(H)


def to_mm(x, y):
    v = H @ np.array([x, y, 1.0])
    return np.array([v[0] / v[2], v[1] / v[2]])


reproj = [float(np.linalg.norm(to_mm(s[0], s[1]) - np.array(d))) for s, d in zip(px_obs, dst)]
print("z_min, z_max of cutout centers band:", [round(x, 3) for x in params])
print("RMS err mm:", round(float(np.sqrt(np.mean(np.square(reproj)))), 4), "max:", round(max(reproj), 4))
for s, p in zip(px_obs, [to_mm(x, y) for x, y in px_obs]):
    print(f"  px({s[0]:.1f},{s[1]:.1f}) -> (Y={p[0]:.2f}, Z={p[1]:.2f})")

# Sample model (Y, Z) grid and detect vents & screws & white plate bounds cleanly in model space
Ys = np.arange(-20.0, 124.0, 0.2)
Zs = np.arange(0.0, 40.0, 0.2)
YY, ZZ = np.meshgrid(Ys, Zs)
P = np.stack([YY.ravel(), ZZ.ravel(), np.ones(YY.size)])
pp = Hi @ P
px = np.clip(np.round(pp[0] / pp[2]).astype(int).reshape(YY.shape), 0, im_p.size[0] - 1)
py = np.clip(np.round(pp[1] / pp[2]).astype(int).reshape(YY.shape), 0, im_p.size[1] - 1)
rect = arr[py, px]
grect = rect.mean(axis=2)
rect_im = Image.fromarray(rect).resize((rect.shape[1] * 2, rect.shape[0] * 2), Image.BICUBIC)
d = ImageDraw.Draw(rect_im)
for Y in range(-20, 125, 10):
    xp = (Y - (-20.0)) * 10
    d.line([(xp, 0), (xp, rect_im.height)], fill=(255, 0, 0) if Y % 50 == 0 else (255, 170, 170), width=1)
    d.text((xp + 2, 2), str(Y), fill=(200, 0, 0))
for Z in range(0, 40, 5):
    yp = (Z - 0.0) * 10
    d.line([(0, yp), (rect_im.width, yp)], fill=(0, 110, 255) if Z % 10 == 0 else (140, 190, 255), width=1)
    d.text((2, yp + 2), str(Z), fill=(0, 40, 220))

# Find crosshead screw centers in rectified image: dark cross blobs (<100) surrounded by bright ring (>200) in radius 1.5..2.8mm
# Compute mean in inner r<0.9mm and mean in ring r 2.0..3.0mm on (Y,Z) grid
screw_cands = []
for yi in range(len(Zs)):
    for xi in range(len(Ys)):
        Y, Z = Ys[xi], Zs[yi]
        if Z < 10.0 or Z > 27.0 or Y < 12.0 or Y > 116.0:
            continue
        y0, y1 = max(0, yi - 14), min(len(Zs), yi + 15)
        x0, x1 = max(0, xi - 14), min(len(Ys), xi + 15)
        sub = grect[y0:y1, x0:x1]
        yyg, xxg = np.mgrid[y0:y1, x0:x1]
        rr = np.sqrt(((xxg - xi) * 0.2) ** 2 + ((yyg - yi) * 0.2) ** 2)
        rin = sub[rr < 0.85].mean()
        rring = sub[(rr > 1.9) & (rr < 2.7)].mean()
        if rin < 105 and rring > 205:
            screw_cands.append((rring - rin, Y, Z, rin, rring))
# non-max suppression within 3mm
screw_cands.sort(reverse=True)
picked = []
for sc in screw_cands:
    if all(np.hypot(sc[1] - p[0], sc[2] - p[1]) > 3.5 for p in picked):
        picked.append((sc[1], sc[2], round(sc[0], 1)))
picked.sort()
print("Detected screw centers (Y, Z, contrast):", [(round(a, 2), round(b, 2), c) for a, b, c in picked])
for Y, Z, _ in picked:
    sx, sy = (Y - (-20.0)) * 10, Z * 10
    d.ellipse([sx - 10, sy - 10, sx + 10, sy + 10], outline=(0, 230, 230), width=3)

rect_im.save('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/bracket_clean2_rectified.png')
np.save('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/H_bracket_clean2.npy', H)
json.dump({"cutout_z_min": round(params[0], 3), "cutout_z_max": round(params[1], 3), "screws_yz": [[round(a, 2), round(b, 2)] for a, b, _ in picked]}, open('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/bracket_clean2.json', 'w'), indent=2)
