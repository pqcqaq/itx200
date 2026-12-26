import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, numpy as np
from PIL import Image, ImageDraw
from cs_util import BASE, CS, load_rel, save_cs, font, draw_mm_view, fit_finger_peaks

im = load_rel("USER")
g = np.asarray(im.convert("L"), dtype=float)
arr = np.asarray(im, dtype=float)

# Inspect bottom of fingers y 795..815
for y in range(794, 814):
    print(f"y={y}: mean g[450..485]={g[y,450:485].mean():.1f}, g[520..700]={g[y,520:700].mean():.1f}, g[780..900]={g[y,780:900].mean():.1f}")

# horizontal profile across gold strip y=798..803
prof = g[798:803, :].mean(axis=0)
# FFT to get pitch estimate in finger region x=448..766
seg = prof[448:767] - prof[448:767].mean()
spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
freqs = np.fft.rfftfreq(len(seg))
topk = np.argsort(spec[5:])[::-1][:8] + 5
print("FFT dominant periods px:", [(round(1/freqs[k], 4), round(spec[k],1)) for k in topk])

# Fit lattice for pitch guesses around 3.75..3.85 and pin1 around 450..456
best = None
for pitch in np.linspace(3.70, 3.90, 41):
    for x1 in np.linspace(448, 456, 33):
        m, b, rms, xs, ns = fit_finger_peaks(g, (798, 803), x1, pitch, win=2)
        if best is None or rms < best[0]:
            best = (rms, m, b, xs, ns)
rms, m, b, xs, ns = best
print(f"Best finger lattice fit: pitch={m:.5f} px/mm, pin1 center x={b:.3f} px, RMS={rms:.3f} px ({rms/m:.3f} mm)")
# finger bottom y per column: crossing from <200 to >235 between y=796 and 815
ybs = []
for x in list(range(450, 490)) + list(range(505, 760)):
    col = g[795:816, x]
    for i in range(len(col)-1):
        if col[i] < 220 and col[i+1] >= 220:
            ybs.append(795 + i + (220-col[i])/(col[i+1]-col[i]))
            break
y_bot_mean = float(np.median(ybs))
print(f"USER finger bottom edge y median = {y_bot_mean:.2f}, spread={np.percentile(ybs,[5,95]).round(2).tolist()}")

# If pin1 center corresponds to X=45.13 and finger bottom to Y=0:
def x_to_mm(x): return (x - b)/m + 45.13
def y_to_mm(y): return (y_bot_mean - y)/m
def mm_to_x(X): return b + (X - 45.13)*m
def mm_to_y(Y): return y_bot_mean - Y*m

# Find PCB left edge X: expected x_px near x_to_mm(0)
x0_est = mm_to_x(0)
print("Expected x px for X=0:", x0_est)
for y in [360, 700, 760]:
    print(f"row y={y} x {x0_est-25:.0f}..{x0_est+25:.0f} gray:", [round(g[y, int(x)],0) for x in np.linspace(x0_est-25, x0_est+25, 26)])

# Find white shroud outer edges roughly by bright pixels (>225) in card region
white = g > 225
# vertical extent at x=450 (left window region? x=450 is inside left window? check)
for x in [270, 300, 350, 500, 600, 900, 970]:
    ys = np.where(white[300:830, x])[0] + 300
    # find longest contiguous run or first/last white
    if len(ys):
        print(f"col x={x} ({x_to_mm(x):.1f}mm): first white y={ys.min()} ({y_to_mm(ys.min()):.2f}mm), last white y={ys.max()} ({y_to_mm(ys.max()):.2f}mm)")
# horizontal extent at y=400, 550, 700 (avoid fan? fan is white too, outer silhouette still white against pure white bg? bg is (255,255,255) pure white!)
print("background gray at (50,50):", g[50, 50], "shroud gray sample (280,360):", g[360, 280])

# Since background is pure white 255 and shroud is ~240, use g < 252 threshold for silhouette!
sil = g < 250
for x in [270, 290, 350, 500, 600, 900, 970]:
    ys = np.where(sil[300:840, x])[0] + 300
    if len(ys):
        print(f"SIL col x={x} (X={x_to_mm(x):.1f}): y {ys.min()}..{ys.max()} -> Y {y_to_mm(ys.min()):.2f}..{y_to_mm(ys.max()):.2f}")
for y in [350, 360, 450, 600, 750, 775]:
    xs = np.where(sil[y, 180:1020])[0] + 180
    if len(xs):
        print(f"SIL row y={y} (Y={y_to_mm(y):.1f}): x {xs.min()}..{xs.max()} -> X {x_to_mm(xs.min()):.2f}..{x_to_mm(xs.max()):.2f}")

def extra(d, tr, f):
    # draw shroud box estimate and fan circle once measured; draw X=0,Y=0 lines thick red
    p0, p1 = tr(mm_to_x(0), mm_to_y(-10)), tr(mm_to_x(0), mm_to_y(145))
    d.line([p0, p1], fill=(255,0,0), width=3)
    p0, p1 = tr(mm_to_x(-20), mm_to_y(0)), tr(mm_to_x(190), mm_to_y(0))
    d.line([p0, p1], fill=(255,0,0), width=3)

draw_mm_view("USER", "verify/user_mm_grid.png", x_to_mm, y_to_mm, mm_to_x, mm_to_y,
             x_range=(-15, 195), y_range=(-10, 145), step=10, scale=1.3, crop=(150, 280, 1030, 900), extra=extra)
