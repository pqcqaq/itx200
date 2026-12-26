import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from collections import deque

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
im = Image.open(BASE + "/expreview_w_1000/img_07.jpg").convert("RGB")
arr = np.asarray(im).astype(float)
H, W, _ = arr.shape

s = 4.2154           # px per mm (from 1.000 mm PCIe pitch template)
x_pin1 = 347.23      # px of pin 1 center
y_card_bot = 597.0   # px of PCIe gold finger bottom edge (card bottom reference Y=0)

def to_mm(x_px, y_px):
    # u = X relative to pin1 center; v = Y above card bottom edge
    return ((x_px - x_pin1) / s, (y_card_bot - y_px) / s)

def to_px(u, v):
    return (x_pin1 + u * s, y_card_bot - v * s)

# 1. Find PCB outer boundary precisely at clean scanlines
# Left edge: scan from x=130 to 175, PCB is uniform dark ~ (45,55,58) vs carpet noisy
for y in [110, 530]:
    print(f"Left edge profile y={y}:", [(x, round(arr[y,x].mean(),1)) for x in range(148, 164)])
# Top edge: scan y=85..110 at x=450, 600, 700 (avoid caps)
for x in [250, 450, 680]:
    print(f"Top edge profile x={x}:", [(y, round(arr[y,x].mean(),1)) for y in range(88, 102)])
# Bottom main body line: scan x=330 (between mounting ear and gold tab), x=750 (between tab and right ear? avoid labels)
for x in [330, 600, 680]:
    print(f"Bottom body profile x={x}:", [(y, round(arr[y,x].mean(),1), round(arr[y,x,0]-arr[y,x,2],1)) for y in range(566, 590, 1)])

# 2. Connected components for orange mounting rings (R>170, R-B>80, G>100)
R, G, B = arr[:,:,0], arr[:,:,1], arr[:,:,2]
mask = (R > 160) & (R - B > 70) & (G > 95) & (G < 200)
visited = np.zeros((H, W), dtype=bool)
comps = []
for yy in range(85, 600):
    for xx in range(140, 870):
        if mask[yy, xx] and not visited[yy, xx]:
            q = deque([(xx, yy)])
            visited[yy, xx] = True
            pts = []
            while q:
                cx, cy = q.popleft()
                pts.append((cx, cy))
                for nx, ny in ((cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)):
                    if 140 <= nx < 870 and 85 <= ny < 600 and not visited[ny, nx] and mask[ny, nx]:
                        visited[ny, nx] = True
                        q.append((nx, ny))
            if len(pts) >= 40:
                xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                comps.append((sum(xs)/len(xs), sum(ys)/len(ys), min(xs), max(xs), min(ys), max(ys), len(pts)))
print("Orange rings found:", len(comps))
mount_holes = []
for c in sorted(comps, key=lambda c: (round(c[1]/20), c[0])):
    u, v = to_mm(c[0], c[1])
    w_mm = (c[3]-c[2]+1)/s; h_mm = (c[5]-c[4]+1)/s
    mount_holes.append((u, v, w_mm, h_mm, c[6]))
    print(f"  center px=({c[0]:.2f},{c[1]:.2f}) -> X_u={u:.2f} mm, Y_v={v:.2f} mm, ring outer ~ {w_mm:.2f} x {h_mm:.2f} mm")

# 3. GPU package substrate (teal square) & die (light silver inner square)
# Teal: B - R > 18 and B > 65 and G > R in region x 480..640, y 260..425
sub = (B - R > 18) & (B > 60) & (G > 50)
# restrict region
reg = np.zeros_like(sub); reg[260:425, 480:640] = True
sub = sub & reg
ys, xs = np.where(sub)
print(f"GPU substrate bbox px: x {xs.min()}..{xs.max()}, y {ys.min()}..{ys.max()}")
u_min, v_max = to_mm(xs.min(), ys.min())
u_max, v_min = to_mm(xs.max(), ys.max())
print(f"GPU substrate mm (u, v): X {u_min:.2f}..{u_max:.2f} (w={u_max-u_min:.2f}), Y {v_min:.2f}..{v_max:.2f} (h={v_max-v_min:.2f}), center=({(u_min+u_max)/2:.2f}, {(v_min+v_max)/2:.2f})")

# Die inside substrate: bright silver pixels mean > 150
sub_box = (xs.min(), ys.min(), xs.max(), ys.max())
inner = arr[ys.min():ys.max(), xs.min():xs.max()].mean(axis=2) > 145
iys, ixs = np.where(inner)
die_x0 = xs.min() + ixs.min(); die_x1 = xs.min() + ixs.max()
die_y0 = ys.min() + iys.min(); die_y1 = ys.min() + iys.max()
du0, dv1 = to_mm(die_x0, die_y0); du1, dv0 = to_mm(die_x1, die_y1)
print(f"GPU die bbox mm: X {du0:.2f}..{du1:.2f} (w={du1-du0:.2f}), Y {dv0:.2f}..{dv1:.2f} (h={dv1-dv0:.2f}), area~{(du1-du0)*(dv1-dv0):.1f} mm^2")

# 4. Draw verification overlay with corrected mm grid (s=4.2154 both axes, Y=0 at card bottom y_px=597)
out = im.resize((W*2, H*2), Image.Resampling.LANCZOS)
d = ImageDraw.Draw(out)
for u in range(-45, 130, 5):
    xx = (x_pin1 + u*s)*2
    col = (255, 70, 70) if u % 10 == 0 else (0, 180, 180)
    d.line([(xx, 175), (xx, 1200)], fill=col, width=1)
    if u % 10 == 0:
        d.text((xx+2, 176), f"u{u}", fill=(255, 255, 0))
for v in range(0, 130, 5):
    yy = (y_card_bot - v*s)*2
    col = (255, 70, 70) if v % 10 == 0 else (0, 180, 180)
    d.line([(300, yy), (1740, yy)], fill=col, width=1)
    if v % 10 == 0:
        d.text((1745, yy-6), f"{v}", fill=(255, 255, 0))

# Draw boxes around mount holes and GPU
for u, v, w, h, n in mount_holes:
    cx, cy = to_px(u, v)
    d.ellipse([ (cx-4)*2, (cy-4)*2, (cx+4)*2, (cy+4)*2 ], outline=(0, 255, 0), width=2)
d.rectangle([(xs.min()*2, ys.min()*2), (xs.max()*2, ys.max()*2)], outline=(255, 255, 0), width=3)
out.save(BASE + "/measure/pcb_corrected_grid.png")

# Save clean 2x full PCB without grid for crisp feature reading
im.crop((140, 85, 875, 605)).resize((1470, 1040), Image.Resampling.LANCZOS).save(BASE + "/measure/pcb_clean_2x.png")
