import json
import numpy as np
from PIL import Image, ImageDraw

im_p = Image.open('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/ithome_black/it_021.jpg').convert('RGB')
g = np.asarray(im_p.convert('L'), dtype=float)

wins = [(335, 475, 325, 412), (485, 630, 258, 350), (630, 775, 202, 295), (772, 912, 152, 245)]
ys_models = [25.50, 47.56, 68.68, 89.67]
zc_models = [8.8, 9.2, 9.2, 9.2]
oh = 4.5

src_pts = []
dst_pts = []
for (x0, x1, y0, y1), ym, zc in zip(wins, ys_models, zc_models):
    sub = g[y0:y1, x0:x1] < 60
    yy, xx = np.where(sub)
    xs_a = xx + x0
    ys_a = yy + y0
    ymin, ymax = np.percentile(ys_a, 1), np.percentile(ys_a, 99)
    top_sel = ys_a <= ymin + 3.0
    bot_sel = ys_a >= ymax - 3.0
    x_top = float(xs_a[top_sel].mean())
    y_top = float(ys_a[top_sel].mean())
    x_bot = float(xs_a[bot_sel].mean())
    y_bot = float(ys_a[bot_sel].mean())
    src_pts.extend([(x_top, y_top), (x_bot, y_bot)])
    dst_pts.extend([(ym, zc - oh * 0.5), (ym, zc + oh * 0.5)])
    print(f"Port Y={ym}: top px ({x_top:.1f},{y_top:.1f}) bot px ({x_bot:.1f},{y_bot:.1f})")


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
A = []
rhs = []
for (x, y), (u, v) in zip(s_n, d_n):
    A.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y])
    rhs.append(u)
    A.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y])
    rhs.append(v)
M = np.asarray(A, dtype=np.float64)
sol, _, rank, sv = np.linalg.lstsq(M, np.asarray(rhs, dtype=np.float64), rcond=None)
print("Normalized DLT rank:", rank, "cond:", round(float(sv[0] / sv[-1]), 1))
Hn = np.array([[sol[0], sol[1], sol[2]], [sol[3], sol[4], sol[5]], [sol[6], sol[7], 1.0]])
H = np.linalg.inv(Td) @ Hn @ Ts
H = H / H[2, 2]
Hi = np.linalg.inv(H)


def to_mm(x, y):
    w = H @ np.array([x, y, 1.0], dtype=np.float64)
    return np.array([w[0] / w[2], w[1] / w[2]])


def to_px(Y, Z):
    w = Hi @ np.array([Y, Z, 1.0], dtype=np.float64)
    return w[0] / w[2], w[1] / w[2]


print("Reproj max err mm:", max(float(np.linalg.norm(to_mm(x, y) - np.array(t))) for (x, y), t in zip(src_pts, dst_pts)))
Ys = np.arange(-18.0, 122.0, 0.25)
Zs = np.arange(-2.0, 42.0, 0.25)
YY, ZZ = np.meshgrid(Ys, Zs)
P = np.stack([YY.ravel(), ZZ.ravel(), np.ones(YY.size)])
pp = Hi @ P
pxf = pp[0] / pp[2]
pyf = pp[1] / pp[2]
print("px range:", round(float(pxf.min()), 1), round(float(pxf.max()), 1), "py range:", round(float(pyf.min()), 1), round(float(pyf.max()), 1))
px = np.clip(np.round(pxf).astype(int).reshape(YY.shape), 0, im_p.size[0] - 1)
py = np.clip(np.round(pyf).astype(int).reshape(YY.shape), 0, im_p.size[1] - 1)
arr = np.asarray(im_p)
rect = arr[py, px]
rect_im = Image.fromarray(rect).resize((rect.shape[1] * 2, rect.shape[0] * 2), Image.BICUBIC)
d = ImageDraw.Draw(rect_im)
for Y in range(-10, 125, 10):
    xp = (Y - (-18.0)) * 8
    d.line([(xp, 0), (xp, rect_im.height)], fill=(255, 0, 0) if Y % 50 == 0 else (255, 160, 160), width=1)
    d.text((xp + 2, 2), str(Y), fill=(200, 0, 0))
for Z in range(0, 45, 5):
    yp = (Z - (-2.0)) * 8
    d.line([(0, yp), (rect_im.width, yp)], fill=(0, 100, 255) if Z % 10 == 0 else (140, 190, 255), width=1)
    d.text((2, yp + 2), str(Z), fill=(0, 40, 220))
rect_im.save('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/bracket_it21_rectified.png')
np.save('references/gpu/colorful_rt5060ti_mini_w_oc_16gb/trace/H_bracket_it21.npy', H)
