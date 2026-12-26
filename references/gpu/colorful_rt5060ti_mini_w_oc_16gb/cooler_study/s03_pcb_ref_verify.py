import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
CS = os.path.join(BASE, "cooler_study")
os.makedirs(os.path.join(CS, "verify"), exist_ok=True)

FONT = r"C:\Windows\Fonts\arial.ttf"
def font(sz=14):
    return ImageFont.truetype(FONT, sz)

im = Image.open(os.path.join(BASE, "expreview_w_1000/img_07.jpg")).convert("RGB")
arr = np.asarray(im, dtype=float)
g = np.asarray(im.convert("L"), dtype=float)

S = 4.2154
def mm_to_px(X, Y):
    x = (X - 45.13) * S + 347.23
    y = 597.0 - Y * S
    return (x, y)
def px_to_mm(x, y):
    return ((x - 347.23) / S + 45.13, (597.0 - y) / S)

# Check PCB left edge and top edge precisely
for y in [100, 120, 150, 540, 560]:
    seg = g[y, 148:168]
    print(f"left edge y={y}: " + " ".join(f"{148+i}:{v:.0f}" for i, v in enumerate(seg)))
# PCB right main edge (avoid cutout): scan rows y=160..400
for y in [150, 250, 350, 450]:
    seg = g[y, 830:865]
    print(f"right region y={y}: " + " ".join(f"{830+i}:{v:.0f}" for i, v in enumerate(seg)))

# Draw mm grid overlay on 2x image
sc = 2
out = im.resize((im.width*sc, im.height*sc), Image.Resampling.LANCZOS)
d = ImageDraw.Draw(out)
f = font(15)
for X in range(-10, 190, 10):
    x0, y0 = mm_to_px(X, 0)
    x1, y1 = mm_to_px(X, 130)
    col = (255, 60, 60) if X % 50 == 0 else (0, 200, 255)
    d.line([(x0*sc, y0*sc), (x1*sc, y1*sc)], fill=col, width=1)
    d.text((x0*sc+2, 8*sc), f"X={X}", fill=(255, 255, 0), font=f)
for Y in range(0, 140, 10):
    x0, y0 = mm_to_px(-5, Y)
    x1, y1 = mm_to_px(180, Y)
    col = (255, 60, 60) if Y % 50 == 0 else (0, 200, 255)
    d.line([(x0*sc, y0*sc), (x1*sc, y1*sc)], fill=col, width=1)
    d.text((4, y0*sc-8), f"{Y}", fill=(255, 255, 0), font=f)

# Expected reference boxes from prompt
def draw_box_mm(x0, y0, x1, y1, col, label):
    p0 = mm_to_px(x0, y1)
    p1 = mm_to_px(x1, y0)
    d.rectangle([p0[0]*sc, p0[1]*sc, p1[0]*sc, p1[1]*sc], outline=col, width=2)
    d.text((p0[0]*sc, p0[1]*sc-18), label, fill=col, font=f)

# M3/M4: X=86.7, 104.0, Y=88.5, size 12.3 x 14.3
for Xc, name in [(86.7, "M3"), (104.0, "M4")]:
    draw_box_mm(Xc-6.15, 88.5-7.15, Xc+6.15, 88.5+7.15, (0,255,0), name)
for Yc, name in [(67.3, "M1"), (50.4, "M2")]:
    draw_box_mm(123.2-7.15, Yc-6.15, 123.2+7.15, Yc+6.15, (0,255,0), name)
for Yc in [88.25, 79.71, 71.17, 62.51, 53.97]:
    draw_box_mm(44.6-4.5, Yc-4.5, 44.6+4.5, Yc+4.5, (255,128,0), "R10")
# 48x48 holes around 95.6, 60.0
for sx in (-24, 24):
    for sy in (-24, 24):
        cx, cy = mm_to_px(95.6+sx, 60.0+sy)
        d.ellipse([(cx-3)*sc, (cy-3)*sc, (cx+3)*sc, (cy+3)*sc], outline=(255,0,255), width=3)

out.crop((100*sc//2*2//2, 70*sc, 900*sc, 620*sc)).save(os.path.join(CS, "verify", "pcb_mm_grid_check.png"))
# Actually crop exact:
out.crop((100*sc, 70*sc, 900*sc, 620*sc)).save(os.path.join(CS, "verify", "pcb_mm_grid_check.png"))

# Measure 4 orange spring screw rings precisely around expected positions
R, Gc, B = arr[:,:,0], arr[:,:,1], arr[:,:,2]
orange = (R > 140) & (R - B > 55) & (Gc > 80)
for sx in (-24, 24):
    for sy in (-24, 24):
        Xe, Ye = 95.6+sx, 60.0+sy
        xpe, ype = mm_to_px(Xe, Ye)
        x0, x1 = int(xpe-18), int(xpe+18)
        y0, y1 = int(ype-18), int(ype+18)
        sub = orange[y0:y1, x0:x1]
        ys, xs = np.where(sub)
        # ring center = mean of min/max bbox (more robust to uneven lighting than centroid)
        xc = x0 + (xs.min()+xs.max())/2.0
        yc = y0 + (ys.min()+ys.max())/2.0
        # inner hole dark center: find dark pixels inside ring bbox
        Xm, Ym = px_to_mm(xc, yc)
        print(f"Spring hole near ({Xe:.1f},{Ye:.1f}): px=({xc:.2f},{yc:.2f}) -> mm=({Xm:.2f},{Ym:.2f}), bbox px w={xs.max()-xs.min()+1}")

# 8pin housing bbox in img_07 (around x_px 760..835, y_px 100..175)
sub = g[90:180, 755:845]
print("8pin region gray percentiles:", np.percentile(sub, [10,25,50,75,90]))
