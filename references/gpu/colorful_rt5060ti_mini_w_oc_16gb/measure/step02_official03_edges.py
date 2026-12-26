import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from imgutil import load, grid_crop, draw_annots

im = load("official/official_03.jpg")
g = np.asarray(im.convert("L"), dtype=float)

def row_edges(y0, y1, xa, xb, label, n=12):
    prof = g[y0:y1, xa:xb].mean(axis=1)
    grad = np.diff(prof)
    idx = np.argsort(np.abs(grad))[::-1][:n]
    idx = sorted(idx)
    print(f"ROW {label} x=[{xa},{xb}] y=[{y0},{y1}]")
    for i in idx:
        print(f"  y={y0+i} -> {y0+i+1}: val {prof[i]:.1f}->{prof[i+1]:.1f}, diff={grad[i]:+.1f}")

def col_edges(x0, x1, ya, yb, label, n=12):
    prof = g[ya:yb, x0:x1].mean(axis=0)
    grad = np.diff(prof)
    idx = np.argsort(np.abs(grad))[::-1][:n]
    idx = sorted(idx)
    print(f"COL {label} y=[{ya},{yb}] x=[{x0},{x1}]")
    for i in idx:
        print(f"  x={x0+i} -> {x0+i+1}: val {prof[i]:.1f}->{prof[i+1]:.1f}, diff={grad[i]:+.1f}")

row_edges(370, 410, 230, 350, "shroud top left")
row_edges(370, 410, 850, 960, "shroud top right")
row_edges(845, 890, 270, 340, "shroud bottom left")
row_edges(845, 890, 850, 960, "shroud bottom right")
row_edges(865, 935, 410, 730, "fingers rows")
col_edges(175, 215, 400, 850, "shroud left edge")
col_edges(965, 995, 400, 850, "shroud right edge")
col_edges(175, 215, 905, 980, "bracket below shroud")
col_edges(335, 410, 885, 915, "finger left segment")
col_edges(400, 450, 885, 915, "finger notch")

# pitch via autocorrelation on finger strip
strip = g[890:912, 410:730].mean(axis=0)
strip = strip - strip.mean()
for lag in range(3, 8):
    c = np.correlate(strip[:-lag], strip[lag:], 'valid')[0] if False else np.sum(strip[:-lag]*strip[lag:])
    print("lag", lag, "corr", c)
# FFT dominant frequency
spec = np.abs(np.fft.rfft(strip * np.hanning(len(strip))))
freqs = np.fft.rfftfreq(len(strip))
k = np.argmax(spec[5:]) + 5
print("dominant period px:", 1/freqs[k], "all top periods:", [(round(1/freqs[i],4), round(spec[i],1)) for i in np.argsort(spec)[::-1][1:8]])

grid_crop("official/official_03.jpg", (170, 375, 230, 425), 5, 10, "o03_tl.png")
grid_crop("official/official_03.jpg", (950, 375, 995, 425), 5, 10, "o03_tr.png")
grid_crop("official/official_03.jpg", (170, 845, 230, 1005), 3, 10, "o03_bl_bracket.png")
grid_crop("official/official_03.jpg", (950, 845, 995, 895), 5, 10, "o03_br.png")
grid_crop("official/official_03.jpg", (335, 865, 460, 930), 5, 10, "o03_finger_left.png")
grid_crop("official/official_03.jpg", (730, 865, 835, 930), 5, 10, "o03_finger_right.png")
