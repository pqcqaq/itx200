import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, numpy as np
from PIL import Image
from cs_util import load_rel, draw_mm_view, fit_finger_peaks

im = load_rel("USER")
g = np.asarray(im.convert("L"), dtype=float)
arr = np.asarray(im, dtype=float)

print("y 806..820 stats on tongue x=530..690:")
for y in range(806, 821):
    print(f"y={y}: mean={g[y,530:690].mean():.1f}, std={g[y,530:690].std():.1f}")

# Finger bottom line per column: max y where gold strip g > 90 within y=799..822 (below it PCB is darker ~40-60)
yb_list, xb_list = [], []
for x in list(range(455, 488)) + list(range(510, 760)):
    col = g[799:822, x]
    # find last y where g > 95 before dropping
    idx = np.where(col > 95)[0]
    if len(idx):
        # take contiguous from top of gold
        last = idx[0]
        for k in idx:
            if k - last <= 2:
                last = k
        # subpixel crossing between last and last+1 at threshold 100
        y0 = 799 + last
        frac = (g[y0, x] - 100) / max(1.0, (g[y0, x] - g[y0+1, x]))
        yb_list.append(y0 + frac)
        xb_list.append(x)
yb_list = np.array(yb_list); xb_list = np.array(xb_list)
mb, bb_y = np.polyfit(xb_list, yb_list, 1)
print(f"USER gold bottom line: y = {mb:.6f}*x + {bb_y:.3f}, median={np.median(yb_list):.2f}, p5..p95={np.percentile(yb_list,[5,95]).round(2).tolist()}")

# Gold tongue left and right extents at y=803..809
goldm = (arr[:,:,0] - arr[:,:,2] > 12) & (g > 90) & (g < 185)
row_gold = goldm[802:809, :].mean(axis=0) > 0.5
xs_t = np.where(row_gold[430:790])[0] + 430
# contiguous segments
segs = []
s = xs_t[0]; prev = xs_t[0]
for x in xs_t[1:]:
    if x > prev + 2:
        segs.append((s, prev)); s = x
    prev = x
segs.append((s, prev))
print("USER gold horizontal segments (y 802..809):", segs)

# Lattice fit on gold strip y=803..808
best = None
for pitch in np.linspace(3.75, 3.83, 33):
    for x1 in np.linspace(450, 456, 25):
        m, b, rms, xs, ns = fit_finger_peaks(g, (803, 808), x1, pitch, win=2)
        if best is None or rms < best[0]:
            best = (rms, m, b, xs, ns)
rms, m, b, xs, ns = best
print(f"Lattice fit: pitch={m:.5f}, b(pin1 center)={b:.3f}, rms={rms:.3f}px")
print(f"Tongue left from pin1-0.65mm: {b - 0.65*m:.2f} (measured seg1 left={segs[0][0]}), tongue right from pin1+83.65mm: {b + 83.65*m:.2f} (measured last seg right={segs[-1][1]})")
# Also scale from tongue total span 84.30 mm:
t_left = segs[0][0] - 0.5
t_right = segs[-1][1] + 0.5
m_span = (t_right - t_left) / 84.30
print(f"Scale from tongue outer span ({t_left}..{t_right} = {t_right-t_left:.1f}px / 84.30mm) = {m_span:.5f} px/mm")
print(f"Pin1 center predicted by span scale: x = {t_left + 0.65*m_span:.2f} vs lattice b={b:.2f}")

# Use combined best scale and pin1 anchor: user convention says X_pin1 = 45.13 and tongue left X=44.48 (distance 0.65mm), tongue right X=128.78.
# Use scale m_avg = average of lattice m and m_span (they should be very close)
m_use = 0.5*(m + m_span)
# Choose x_pin1 so that tongue left edge t_left maps exactly to X=44.48 AND pin1 close to b: X(t_left)=44.48 => x_pin1_at_X45.13 = t_left + 0.65*m_use
x_pin1_use = t_left + 0.65*m_use
print(f"Using m_use={m_use:.5f}, x_pin1 (X=45.13)={x_pin1_use:.3f}; X=0 at x={x_pin1_use - 45.13*m_use:.3f}; tongue right X -> {44.48 + (t_right-t_left)/m_use:.2f}")

# Y=0 at gold finger bottom: use value at x_pin1 from fitted line (nearly constant)
y0_use = float(np.median(yb_list))
# check tilt: mb slope
print(f"y0_use={y0_use:.3f}, slope dy/dx={mb:.5f} ({np.degrees(np.arctan(mb)):.3f} deg)")

def x_to_mm(x): return (x - x_pin1_use)/m_use + 45.13
def y_to_mm(y): return (y0_use - y)/m_use
def mm_to_x(X): return x_pin1_use + (X - 45.13)*m_use
def mm_to_y(Y): return y0_use - Y*m_use

# Shroud clean edges (avoid yellow badge on right: use y ranges where badge absent, badge is roughly y 290..530 x>965)
# Top edge: horizontal gradient from white bg 255 to shroud ~225 around y=338..342 for x in 300..900
top_ys = []
for x in range(300, 900, 5):
    seg = g[330:350, x]
    # first crossing below 248
    for i in range(len(seg)):
        if seg[i] < 248:
            top_ys.append(330+i)
            break
print("Shroud top y candidates median:", np.median(top_ys), "p10,p90:", np.percentile(top_ys,[10,90]), "-> Y =", y_to_mm(np.median(top_ys)))

# Bottom edge of white shroud: around y=780..788 at x=280..440 and 780..960? Check profiles:
for x in [275, 300, 420, 500, 700, 900, 960]:
    print(f"col x={x} (X={x_to_mm(x):.1f}) y=775..795 gray:", [int(g[y, x]) for y in range(775, 796)])

# Left & right outer shroud edges at clean y ranges
for y in [345, 360, 550, 700, 770]:
    row = g[y, 240:1000]
    # find transition from bg 255 to shroud <248 on left in x 250..280
    lseg = g[y, 250:280]
    lx = next((250+i for i, v in enumerate(lseg) if v < 248), None)
    # right in x 960..995
    rseg = g[y, 960:1000]
    rx = next((960+i for i, v in enumerate(rseg) if v < 248), None)
    print(f"row y={y} (Y={y_to_mm(y):.1f}): left edge x={lx} (X={x_to_mm(lx) if lx else None:.2f}), right edge x={rx} (X={x_to_mm(rx) if rx else None:.2f}), span={(rx-lx)/m_use if lx and rx else 0:.2f}mm")

def extra(d, tr, f):
    p0, p1 = tr(mm_to_x(0), mm_to_y(-15)), tr(mm_to_x(0), mm_to_y(150))
    d.line([p0, p1], fill=(255,0,0), width=3)
    p0, p1 = tr(mm_to_x(-20), mm_to_y(0)), tr(mm_to_x(190), mm_to_y(0))
    d.line([p0, p1], fill=(255,0,0), width=3)

draw_mm_view("USER", "verify/user_mm_grid2.png", x_to_mm, y_to_mm, mm_to_x, mm_to_y,
             x_range=(-15, 195), y_range=(-10, 145), step=5, scale=1.4, crop=(180, 320, 1005, 860), extra=extra)

import json
json.dump({"m_use": m_use, "x_pin1_use": x_pin1_use, "y0_use": y0_use, "slope_y": float(mb)},
          open("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/cooler_study/user_calib.json", "w"), indent=2)
