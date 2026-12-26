import json
import numpy as np
from PIL import Image, ImageDraw

im_p = Image.open('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/ithome_black/it_021.jpg').convert('RGB')
g = np.asarray(im_p.convert('L'), dtype=np.float64)
arr = np.asarray(im_p)


def components(mask):
    Hh, Ww = mask.shape
    vis = np.zeros_like(mask, dtype=bool)
    out = []
    for yy in range(Hh):
        for xx in range(Ww):
            if mask[yy, xx] and not vis[yy, xx]:
                st = [(yy, xx)]
                vis[yy, xx] = True
                comp = []
                while st:
                    cy, cx = st.pop()
                    comp.append((cy, cx))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < Hh and 0 <= nx < Ww and mask[ny, nx] and not vis[ny, nx]:
                                vis[ny, nx] = True
                                st.append((ny, nx))
                out.append(comp)
    return out


wins = [(330, 480, 315, 425), (480, 635, 250, 360), (625, 780, 195, 305), (765, 920, 145, 255)]
exp_c = [(405, 365), (562, 305), (706, 250), (840, 195)]
ys_models = [25.50, 47.56, 68.68, 89.67]
zc_models = [8.8, 9.2, 9.2, 9.2]
oh = 4.5

src_pts = []
dst_pts = []
for (x0, x1, y0, y1), (ex, ey), ym, zc in zip(wins, exp_c, ys_models, zc_models):
    comps = components(g[y0:y1, x0:x1] < 62)
    best = None
    for comp in comps:
        if len(comp) < 300:
            continue
        a = np.array(comp)
        mx, my = x0 + a[:, 1].mean(), y0 + a[:, 0].mean()
        d = np.hypot(mx - ex, my - ey)
        if best is None or d < best[0]:
            best = (d, comp)
    comp = best[1]
    a = np.array(comp)
    pts = np.column_stack([x0 + a[:, 1], y0 + a[:, 0]]).astype(np.float64)
    mean = pts.mean(axis=0)
    _, _, vt = np.linalg.svd(pts - mean, full_matrices=False)
    minor = vt[1]  # short axis direction ~ Z axis in image
    if minor[1] < 0:
        minor = -minor  # minor points to +y_px (+Z)
    proj = (pts - mean) @ minor
    pmin, pmax = np.percentile(proj, 1), np.percentile(proj, 99)
    top_pts = pts[proj <= pmin + 3.0]
    bot_pts = pts[proj >= pmax - 3.0]
    xt, yt = top_pts.mean(axis=0)
    xb, yb = bot_pts.mean(axis=0)
    x_top, y_top = float(xt), float(yt)
    x_bot, y_bot = float(xb), float(yb)
    src_pts.extend([(x_top, y_top), (x_bot, y_bot)])
    dst_pts.extend([(ym, zc - oh * 0.5), (ym, zc + oh * 0.5)])
    print(f"Port Y={ym}: CC size={len(comp)}, top=({x_top:.1f},{y_top:.1f}), bot=({x_bot:.1f},{y_bot:.1f})")


def norm_T(pts):
    pts = np.asarray(pts, dtype=np.float64)
    c = pts.mean(axis=0)
    d = np.sqrt(((pts - c) ** 2).sum(axis=1)).mean()
    s = np.sqrt(2.0) / d
    return np.array([[s, 0.0, -s * c[0]], [0.0, s, -s * c[1]], [0.0, 0.0, 1.0]])


Ts = norm_T(src_pts)
Td = norm_T(dst_pts)
s_n = [(Ts @ np.array([x, y, 1.0]))[:2] for x, y in src_pts]
d_n = [(Td @ np.array([u, v, 1.0]))[:2] for u, v in dst_pts]
A, rhs = [], []
for (x, y), (u, v) in zip(s_n, d_n):
    A.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y])
    rhs.append(u)
    A.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y])
    rhs.append(v)
M = np.asarray(A, dtype=np.float64)
sol, _, _, sv = np.linalg.lstsq(M, np.asarray(rhs, dtype=np.float64), rcond=None)
Hn = np.array([[sol[0], sol[1], sol[2]], [sol[3], sol[4], sol[5]], [sol[6], sol[7], 1.0]])
H = np.linalg.inv(Td) @ Hn @ Ts
H /= H[2, 2]
Hi = np.linalg.inv(H)


def to_mm(x, y):
    w = H @ np.array([x, y, 1.0])
    return np.array([w[0] / w[2], w[1] / w[2]])


print("Max reproj err mm:", max(float(np.linalg.norm(to_mm(x, y) - np.array(t))) for (x, y), t in zip(src_pts, dst_pts)))

# Sample model (Y, Z) grid at 0.2mm resolution
Ys = np.arange(-18.0, 122.0, 0.2)
Zs = np.arange(-2.0, 42.0, 0.2)
YY, ZZ = np.meshgrid(Ys, Zs)
P = np.stack([YY.ravel(), ZZ.ravel(), np.ones(YY.size)])
pp = Hi @ P
px = np.clip(np.round(pp[0] / pp[2]).astype(int).reshape(YY.shape), 0, im_p.size[0] - 1)
py = np.clip(np.round(pp[1] / pp[2]).astype(int).reshape(YY.shape), 0, im_p.size[1] - 1)
rect = arr[py, px]
grect = rect.mean(axis=2)

# Smooth mean over 0.8mm (4 cells) to find solid openings vs white metal bridges
ii = np.pad(grect, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
r = 2


def bmean(yi, xi):
    return (ii[yi + r, xi + r] - ii[yi - r, xi + r] - ii[yi + r, xi - r] + ii[yi - r, xi - r]) / (4 * r * r)


# Vent mask in Z 10.5..23.5, Y 12..106 (below ports): mean brightness < 165
vents_info = []
yidx = np.where((Ys >= 10.0) & (Ys <= 106.0))[0]
zidx = np.where((Zs >= 10.8) & (Zs <= 23.5))[0]
assert grect.shape == (len(Zs), len(Ys)), grect.shape
vsub = np.zeros((len(Zs), len(Ys)), dtype=bool)
for yi in zidx:
    for xi in yidx:
        vsub[yi, xi] = bmean(yi, xi) < 162
comps_v = components(vsub)
for comp in comps_v:
    if len(comp) < 60:
        continue
    a = np.array(comp)
    zvals = Zs[a[:, 0]]
    yvals = Ys[a[:, 1]]
    z0, z1 = float(zvals.min()), float(zvals.max())
    y0, y1 = float(yvals.min()), float(yvals.max())
    vents_info.append({
        "y_center": round(0.5 * (y0 + y1), 2),
        "z_center": round(0.5 * (z0 + z1), 2),
        "w_y": round(y1 - y0, 2),
        "h_z": round(z1 - z0, 2),
    })
vents_info.sort(key=lambda d: d["y_center"])
print("Detected vent windows in (Y, Z):")
for v in vents_info:
    print(" ", v)

# Bracket white plate outer extents in Z (scan column mean brightness in Y bands clear of screws)
# White plate brightness > 200 (note shroud below is dark on this black card! Very clean contrast!)
white = grect > 200
for Yc in (-4.0, 5.0, 14.0, 107.0, 112.0):
    xi = int(round((Yc - Ys[0]) / 0.2))
    col = white[:, xi]
    ys_on = np.where(col)[0]
    # longest contiguous run of white along Z
    runs = []
    s = None
    for i, v in enumerate(col):
        if v and s is None:
            s = i
        if (not v or i == len(col) - 1) and s is not None:
            runs.append((s, i))
            s = None
    if runs:
        a0, b0 = max(runs, key=lambda rr: rr[1] - rr[0])
        print(f"White plate Z run at Y={Yc}: Z [{round(Zs[a0],2)}, {round(Zs[b0-1],2)}]")

# White plate Y extents at several Z rows
for Zc in (6.5, 15.0, 23.8, 25.0):
    yi = int(round((Zc - Zs[0]) / 0.2))
    row = white[yi, :]
    runs = []
    s = None
    for i, v in enumerate(row):
        if v and s is None:
            s = i
        if (not v or i == len(row) - 1) and s is not None:
            runs.append((s, i))
            s = None
    big = [(round(Ys[a0], 2), round(Ys[b0 - 1], 2)) for a0, b0 in runs if b0 - a0 > 20]
    print(f"White plate Y runs at Z={Zc}: {big}")

np.save('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/H_bracket_it21_clean.npy', H)
json.dump({"vents": vents_info}, open('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/bracket_vents_main.json', 'w'), indent=2)

rect_im = Image.fromarray(rect).resize((rect.shape[1] * 2, rect.shape[0] * 2), Image.BICUBIC)
d = ImageDraw.Draw(rect_im)
for Y in range(-10, 125, 10):
    xp = (Y - (-18.0)) * 10
    d.line([(xp, 0), (xp, rect_im.height)], fill=(255, 0, 0) if Y % 50 == 0 else (255, 170, 170), width=1)
    d.text((xp + 2, 2), str(Y), fill=(200, 0, 0))
for Z in range(0, 42, 5):
    yp = (Z - (-2.0)) * 10
    d.line([(0, yp), (rect_im.width, yp)], fill=(0, 110, 255) if Z % 10 == 0 else (140, 190, 255), width=1)
    d.text((2, yp + 2), str(Z), fill=(0, 40, 220))
# Draw detected vent boxes in red outlines
for v in vents_info:
    x0 = (v["y_center"] - v["w_y"] / 2 - Ys[0]) * 10
    x1 = (v["y_center"] + v["w_y"] / 2 - Ys[0]) * 10
    y0 = (v["z_center"] - v["h_z"] / 2 - Zs[0]) * 10
    y1 = (v["z_center"] + v["h_z"] / 2 - Zs[0]) * 10
    d.rectangle([x0, y0, x1, y1], outline=(255, 0, 0), width=2)
rect_im.save('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/bracket_it21_vent_check.png')
