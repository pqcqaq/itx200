import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os
import math
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEASURE = os.path.join(ROOT, "measure")
USER_IMG = r"C:\Users\pqcmm\.kimi-code\sessions\wm_9080c345-8183-468e-8903-edf219774a53\session_903422be-09e1-4e17-9cda-42ba1e6857f0\media\f_410b2b86-65e0-4fa4-973f-5221dc2a292b.jpg"

def load(rel):
    if rel == "USER":
        return Image.open(USER_IMG).convert("RGB")
    return Image.open(os.path.join(ROOT, rel)).convert("RGB")

def font(size=16):
    for p in [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\consola.ttf"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def grid_crop(rel, box, scale=3, step=20, out=None, grid=True):
    im = load(rel)
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    crop = im.crop((x0, y0, x1, y1))
    w, h = crop.size
    out_im = Image.new("RGB", (w * scale + 70, h * scale + 50), (245, 245, 245))
    out_im.paste(crop.resize((w * scale, h * scale), Image.Resampling.NEAREST), (60, 35))
    d = ImageDraw.Draw(out_im)
    f = font(13)
    if grid:
        for x in range((x0 // step) * step, x1 + 1, step):
            if x < x0:
                continue
            px = 60 + (x - x0) * scale
            major = (x % (step * 5) == 0)
            d.line([(px, 35), (px, 35 + h * scale)], fill=(0, 170, 255) if major else (120, 215, 255), width=1)
            d.line([(px, 25), (px, 35)], fill=(0, 0, 0), width=1)
            if major or step >= 20:
                d.text((px - 14, 6 if major else 15), str(x), fill=(0, 0, 0), font=f)
        for y in range((y0 // step) * step, y1 + 1, step):
            if y < y0:
                continue
            py = 35 + (y - y0) * scale
            major = (y % (step * 5) == 0)
            d.line([(60, py), (60 + w * scale, py)], fill=(0, 170, 255) if major else (120, 215, 255), width=1)
            d.line([(50, py), (60, py)], fill=(0, 0, 0), width=1)
            d.text((2, py - 8), str(y), fill=(0, 0, 0), font=f)
    d.rectangle((60, 35, 60 + w * scale - 1, 35 + h * scale - 1), outline=(0, 0, 0), width=2)
    out_im.save(os.path.join(MEASURE, out))
    return out_im

def clean_crop(rel, box, scale=3, out=None):
    im = load(rel)
    crop = im.crop(tuple(int(round(v)) for v in box))
    w, h = crop.size
    crop = crop.resize((w * scale, h * scale), Image.Resampling.LANCZOS)
    crop.save(os.path.join(MEASURE, out))
    return crop

def draw_annots(rel, out, points=(), lines=(), boxes=(), circles=(), labels=(), scale=1.0, crop=None, width=2):
    im = load(rel)
    if crop is not None:
        im = im.crop(crop)
        ox, oy = crop[0], crop[1]
    else:
        ox, oy = 0, 0
    if scale != 1.0:
        im = im.resize((int(round(im.width * scale)), int(round(im.height * scale))), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(im)
    f = font(max(12, int(14 * min(scale, 2.0))))
    def tr(x, y):
        return ((x - ox) * scale, (y - oy) * scale)
    for x1, y1, x2, y2, color in lines:
        d.line([tr(x1, y1), tr(x2, y2)], fill=color, width=width)
    for x0, y0, x1, y1, color in boxes:
        d.rectangle([tr(x0, y0), tr(x1, y1)], outline=color, width=width)
    for x, y, r, color in circles:
        cx, cy = tr(x, y)
        rr = r * scale
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=color, width=width)
    for x, y, color in points:
        cx, cy = tr(x, y)
        r = 4 * min(scale, 2)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color, outline=(0, 0, 0))
        d.line([(cx - 9, cy), (cx + 9, cy)], fill=color, width=1)
        d.line([(cx, cy - 9), (cx, cy + 9)], fill=color, width=1)
    for x, y, text, color in labels:
        tx, ty = tr(x, y)
        bbox = d.textbbox((tx, ty), text, font=f)
        d.rectangle((bbox[0] - 2, bbox[1] - 2, bbox[2] + 2, bbox[3] + 2), fill=(255, 255, 220))
        d.text((tx, ty), text, fill=color, font=f)
    im.save(os.path.join(MEASURE, out))
    return im

def homography(src, dst):
    A = []
    b = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        b.append(v)
    h = np.linalg.solve(np.array(A, dtype=float), np.array(b, dtype=float))
    H = np.array([[h[0], h[1], h[2]], [h[3], h[4], h[5]], [h[6], h[7], 1.0]])
    return H

def apply_h(H, pts):
    arr = np.array([[x, y, 1.0] for x, y in pts], dtype=float).T
    res = H @ arr
    return [(float(res[0, i] / res[2, i]), float(res[1, i] / res[2, i])) for i in range(res.shape[1])]

def fit_rect_points(H, x_range, y_range, nx=5, ny=5):
    pts = []
    for i in range(nx):
        for j in range(ny):
            x = x_range[0] + (x_range[1] - x_range[0]) * i / (nx - 1)
            y = y_range[0] + (y_range[1] - y_range[0]) * j / (ny - 1)
            pts.append((x, y))
    return apply_h(H, pts)
