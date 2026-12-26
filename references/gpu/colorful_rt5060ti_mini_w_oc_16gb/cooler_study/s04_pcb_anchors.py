import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json
import numpy as np
from PIL import Image, ImageDraw
from collections import deque

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
CS = os.path.join(BASE, "cooler_study")
im = Image.open(os.path.join(BASE, "expreview_w_1000/img_07.jpg")).convert("RGB")
arr = np.asarray(im, dtype=float)
g = np.asarray(im.convert("L"), dtype=float)
R, G, B = arr[:,:,0], arr[:,:,1], arr[:,:,2]

S = 4.2154
def to_mm(x, y):
    return ((x - 347.23) / S + 45.13, (597.0 - y) / S)
def to_px(X, Y):
    return ((X - 45.13) * S + 347.23, 597.0 - Y * S)

def find_blobs(mask, min_area=20):
    H, W = mask.shape
    vis = np.zeros_like(mask, dtype=bool)
    out = []
    ys, xs = np.where(mask)
    for y0, x0 in zip(ys, xs):
        if vis[y0, x0]:
            continue
        q = deque([(x0, y0)])
        vis[y0, x0] = True
        pts = []
        while q:
            x, y = q.popleft()
            pts.append((x, y))
            for nx, ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                if 0 <= nx < W and 0 <= ny < H and mask[ny, nx] and not vis[ny, nx]:
                    vis[ny, nx] = True
                    q.append((nx, ny))
        if len(pts) >= min_area:
            p = np.array(pts)
            out.append((p[:,0].mean(), p[:,1].mean(), p[:,0].min(), p[:,1].min(), p[:,0].max(), p[:,1].max(), len(pts)))
    return out

# 1. Orange mounting rings on PCB
omask = (R > 125) & (R - B > 45) & (R - G > 22)
blobs = find_blobs(omask, 50)
print("=== Orange PCB mounting rings ===")
pcb_mounts = []
for b in sorted(blobs, key=lambda b: (round(b[1]/50), b[0])):
    cx, cy = (b[2]+b[4])/2.0, (b[3]+b[5])/2.0
    X, Y = to_mm(cx, cy)
    print(f"px bbox=({b[2]},{b[3]})..({b[4]},{b[5]}) center_px=({cx:.2f},{cy:.2f}) -> X={X:.2f}, Y={Y:.2f}, area={b[6]}")
    pcb_mounts.append((round(X,2), round(Y,2)))

# 2. Four black GPU spring holes: find darkest compact blob near expected (71.6/119.6, 84/36)
print("\n=== GPU spring holes (dark hole center) ===")
holes = []
for Xe in [71.6, 119.6]:
    for Ye in [84.0, 36.0]:
        xc0, yc0 = to_px(Xe, Ye)
        x0, x1, y0, y1 = int(xc0-14), int(xc0+14), int(yc0-14), int(yc0+14)
        sub = g[y0:y1, x0:x1]
        thr = np.percentile(sub, 12)
        m = sub <= thr
        bs = find_blobs(m, 10)
        # pick blob closest to center
        best = min(bs, key=lambda b: (b[0]+x0-xc0)**2 + (b[1]+y0-yc0)**2)
        cx, cy = x0+best[0], y0+best[1]
        X, Y = to_mm(cx, cy)
        print(f"near ({Xe},{Ye}): center_px=({cx:.2f},{cy:.2f}) -> X={X:.2f}, Y={Y:.2f}, inner_diam~{np.sqrt(best[6]/np.pi)*2/S:.2f}mm")
        holes.append((round(X,2), round(Y,2)))
xs_h = [h[0] for h in holes]; ys_h = [h[1] for h in holes]
print(f"Hole X mean left/right: {np.mean([h[0] for h in holes if h[0]<95.6]):.2f}, {np.mean([h[0] for h in holes if h[0]>95.6]):.2f}; span={max(xs_h)-min(xs_h):.2f}")
print(f"Hole Y mean bot/top: {np.mean([h[1] for h in holes if h[1]<60]):.2f}, {np.mean([h[1] for h in holes if h[1]>60]):.2f}; span={max(ys_h)-min(ys_h):.2f}")
print(f"Hole center X={0.25*sum(xs_h):.2f}, Y={0.25*sum(ys_h):.2f}")

# 3. GPU substrate & die
subm = (B - R > 18) & (B > 60) & (G > 50)
reg = np.zeros_like(subm); reg[260:425, 480:640] = True
ys, xs = np.where(subm & reg)
X0, Y1 = to_mm(xs.min(), ys.min()); X1, Y0 = to_mm(xs.max(), ys.max())
print(f"\nGPU substrate: X {X0:.2f}..{X1:.2f} (w={X1-X0:.2f}), Y {Y0:.2f}..{Y1:.2f} (h={Y1-Y0:.2f}), center=({(X0+X1)/2:.2f},{(Y0+Y1)/2:.2f})")
inner = g[ys.min():ys.max(), xs.min():xs.max()] > 145
iys, ixs = np.where(inner)
dx0 = xs.min()+ixs.min(); dx1 = xs.min()+ixs.max(); dy0 = ys.min()+iys.min(); dy1 = ys.min()+iys.max()
dX0, dY1 = to_mm(dx0, dy0); dX1, dY0 = to_mm(dx1, dy1)
print(f"GPU die: X {dX0:.2f}..{dX1:.2f} (w={dX1-dX0:.2f}), Y {dY0:.2f}..{dY1:.2f} (h={dY1-dY0:.2f}), center=({(dX0+dX1)/2:.2f},{(dY0+dY1)/2:.2f})")

# 4. VRAM chips: dark matte rectangles slightly darker than PCB or different texture; measure via local gradient box edges
def box_from_edges(xc_mm, yc_mm, hw_mm, hh_mm, name):
    xc, yc = to_px(xc_mm, yc_mm)
    hw, hh = hw_mm*S, hh_mm*S
    # scan horizontal profile averaged over central 50% height for left/right edges
    y0, y1 = int(yc-hh*0.5), int(yc+hh*0.5)
    x0, x1 = int(xc-hw*1.5), int(xc+hw*1.5)
    prof = g[y0:y1, x0:x1].mean(axis=1) if False else g[y0:y1, x0:x1].mean(axis=0)
    # chip body is smooth dark (~28-38), surround PCB slightly lighter/textured (~40-55) -> use variance (texture) and mean
    varp = g[y0:y1, x0:x1].var(axis=0)
    # print profile min/max around expected edges
    lx_exp, rx_exp = xc-hw, xc+hw
    # use gradient of smoothed prof
    k = np.ones(5)/5
    sp = np.convolve(prof, k, mode='same')
    gr = np.gradient(sp)
    li = int(lx_exp - x0)
    ri = int(rx_exp - x0)
    l_idx = li - 8 + int(np.argmax(gr[li-8:li+9]))  # PCB -> chip is darker: negative gradient!
    l_idx = li - 8 + int(np.argmin(gr[li-8:li+9]))
    r_idx = ri - 8 + int(np.argmax(gr[ri-8:ri+9]))
    xl, xr = x0+l_idx+0.5, x0+r_idx+0.5
    # vertical edges
    xx0, xx1 = int(xl+5), int(xr-5)
    vp = g[y0-25:y1+25, xx0:xx1].mean(axis=1)
    svp = np.convolve(vp, k, mode='same')
    vg = np.gradient(svp)
    ti = int(yc-hh) - (y0-25)
    bi = int(yc+hh) - (y0-25)
    t_idx = ti - 8 + int(np.argmin(vg[ti-8:ti+9]))
    b_idx = bi - 8 + int(np.argmax(vg[bi-8:bi+9]))
    yt, yb = (y0-25)+t_idx+0.5, (y0-25)+b_idx+0.5
    Xa, Ya_top = to_mm(xl, yt); Xb, Ya_bot = to_mm(xr, yb)
    print(f"{name}: X {Xa:.2f}..{Xb:.2f} (w={Xb-Xa:.2f}), Y {Ya_bot:.2f}..{Ya_top:.2f} (h={Ya_top-Ya_bot:.2f}), center=({(Xa+Xb)/2:.2f},{(Ya_bot+Ya_top)/2:.2f})")

print("\n=== VRAM boxes via edge gradients ===")
box_from_edges(86.7, 88.5, 6.15, 7.15, "M3")
box_from_edges(104.0, 88.5, 6.15, 7.15, "M4")
box_from_edges(123.2, 67.3, 7.15, 6.15, "M1")
box_from_edges(123.2, 50.4, 7.15, 6.15, "M2")

# 5. Inductors (grey molded bodies, brighter ~100-140 vs PCB ~40)
def grey_box(xc_mm, yc_mm, hw_mm, hh_mm, name, thr=75):
    xc, yc = to_px(xc_mm, yc_mm)
    x0, x1 = int(xc-hw_mm*S*1.5), int(xc+hw_mm*S*1.5)
    y0, y1 = int(yc-hh_mm*S*1.5), int(yc+hh_mm*S*1.5)
    m = g[y0:y1, x0:x1] > thr
    bs = find_blobs(m, 30)
    if not bs:
        print(name, "no grey blob"); return
    b = max(bs, key=lambda b: b[6])
    xl, xr = x0+b[2], x0+b[4]
    yt, yb = y0+b[3], y0+b[5]
    Xa, Yt = to_mm(xl, yt); Xb, Yb = to_mm(xr, yb)
    print(f"{name}: X {Xa:.2f}..{Xb:.2f} (w={Xb-Xa:.2f}), Y {Yb:.2f}..{Yt:.2f} (h={Yt-Yb:.2f}), center=({(Xa+Xb)/2:.2f},{(Yb+Yt)/2:.2f})")

print("\n=== Inductors (grey bodies) ===")
for Yc in [88.25, 79.71, 71.17, 62.51, 53.97]:
    grey_box(44.8, Yc, 5.0, 4.6, f"R10@{Yc}")
# find other grey inductors on PCB (area 400..1500 px^2, mean bright)
gm = (g > 85) & (g < 175)
reg = np.zeros_like(gm); reg[90:570, 160:860] = True
# exclude metal ports on far left x<225 and fingers y>575 and 8pin metal pins
reg[:, :228] = False; reg[575:, :] = False
bs = find_blobs(gm & reg, 400)
print("Candidate square inductor-like grey blobs:")
for b in bs:
    w_px, h_px = b[4]-b[2]+1, b[5]-b[3]+1
    if 0.6 < w_px/h_px < 1.6 and w_px < 110:
        cx, cy = (b[2]+b[4])/2.0, (b[3]+b[5])/2.0
        X, Y = to_mm(cx, cy)
        print(f"  center=({X:.2f},{Y:.2f}), w={w_px/S:.2f}, h={h_px/S:.2f} mm, meanI={g[b[3]:b[5],b[2]:b[4]].mean():.0f}")

# 8pin housing bbox
grey_box(156.5, 110.0, 10.0, 8.0, "8pin_housing_guess", thr=65)
sub = g[95:175, 765:860]
# print horizontal and vertical bounds where housing grey (R~G~B~75-100) is
for y in [105, 115, 125, 135, 145]:
    row = g[y, 760:862]
    print(f"8pin row y={y} ({to_mm(0,y)[1]:.1f}mm): " + " ".join(f"{x}:{g[y,x]:.0f}" for x in range(760, 862, 4)))
for x in [780, 800, 820, 840]:
    print(f"8pin col x={x} ({to_mm(x,0)[0]:.1f}mm): " + " ".join(f"{y}:{g[y,x]:.0f}" for y in range(95, 180, 4)))
