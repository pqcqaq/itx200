import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw

p = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb/expreview_w_1000/img_07.jpg"
im = Image.open(p).convert("RGB")
arr = np.asarray(im).astype(float)
# Gold region rows: inspect mean color along y
for y in range(570, 605, 2):
    row = arr[y, 340:710]
    # yellowness R+B contrast / brightness
    gold = ((row[:,0] > 150) & (row[:,1] > 120) & (row[:,2] < 140)).sum()
    print(f"y={y}: gold_count={gold}, meanRGB={row.mean(axis=0).round(1)}")

# Compute yellowness profile across x at gold band
band = arr[582:593, :, :].mean(axis=0)
# Gold has high R and G, lower B -> score = (R - B)
score = band[:, 0] - band[:, 2]
xs = np.arange(len(score))
# Print segments where score > threshold in x 330..720
mask = score > 35
segs = []
in_s = False
for x in range(330, 725):
    if mask[x] and not in_s:
        s0 = x; in_s = True
    elif not mask[x] and in_s:
        segs.append((s0, x-1))
        in_s = False
if in_s: segs.append((s0, 724))
print("Gold segments (start,end,center,width):", len(segs))
for i, (a, b) in enumerate(segs):
    print(f"seg {i:2d}: {a}..{b} center={(a+b)/2:.2f} w={b-a+1}")

# Estimate pin pitch via FFT / autocorrelation of score in main segment after notch
seg_score = score[405:700]
# autocorrelation
s = seg_score - seg_score.mean()
ac = np.correlate(s, s, mode="full")[len(s)-1:]
# find peak near lag 7..15
lag = max(range(5, 18), key=lambda l: ac[l])
# refine subpixel lag by parabola
y0, y1, y2 = ac[lag-1], ac[lag], ac[lag+1]
frac = 0.5 * (y0 - y2) / (y0 - 2*y1 + y2)
pitch_px = lag + frac
print(f"Autocorr pitch: {pitch_px:.4f} px/mm")

# Peak centers by local maxima of smoothed score in 405..700 and 340..392
from scipy.ndimage import gaussian_filter1d
sm = gaussian_filter1d(score, 0.8)
peaks = []
for x in range(335, 705):
    if sm[x] > 40 and sm[x] >= sm[x-1] and sm[x] >= sm[x+1]:
        # refine centroid in window +-2
        w = sm[x-2:x+3] - np.min(sm[x-2:x+3])
        c = (np.arange(x-2, x+3) * w).sum() / max(w.sum(), 1e-9)
        if not peaks or abs(c - peaks[-1]) > 2.5:
            peaks.append(c)
peaks = np.array(peaks)
print("Detected peaks count:", len(peaks))
print("Peak positions:", np.round(peaks, 2).tolist())
# Assign pin numbers: find notch gap largest gap between consecutive peaks
diffs = np.diff(peaks)
gap_idx = int(np.argmax(diffs))
print(f"Largest gap after peak index {gap_idx} (0-based), gap={diffs[gap_idx]:.2f}px")
# First segment should be 11 pins (pins 1..11), then notch, then pins 12..82 (71 pins) -> total 82 pins
print("Peaks before gap:", gap_idx + 1, "after gap:", len(peaks) - (gap_idx + 1))
# Fit linear regression assuming first peak = pin 1
pin_nums = np.concatenate([np.arange(1, gap_idx + 2), np.arange(12, 12 + (len(peaks) - gap_idx - 1))]) if False else None
# simpler: pin numbers 1..len(peaks) + (1 extra after gap for notch width 3 pitches vs normal 1 -> diff ~3px)
pin_idx = []
cur = 1
for i in range(len(peaks)):
    pin_idx.append(cur)
    if i == gap_idx:
        cur += 2  # skip from 11 to 13? Actually KiCad has pad A11 at 10, A12 at 13 -> skip 2 numbers? A11 at x=10, A12 at x=13 => 3mm spacing -> skip 2 numbers (11,12 skipped? Let's see)
    else:
        cur += 1
pin_idx = np.array(pin_idx)
coef = np.polyfit(pin_idx, peaks, 1)
resid = peaks - np.polyval(coef, pin_idx)
print(f"Linear fit (assuming 2-index jump at notch): px_per_mm={coef[0]:.5f}, x(pin1)={coef[1]:.3f}, RMS resid={np.sqrt(np.mean(resid**2)):.4f}px, max abs={np.max(np.abs(resid)):.3f}px")

# Draw overlay with mm grid every 10mm to verify visually
out = im.copy()
d = ImageDraw.Draw(out)
x0 = coef[1]
pxmm = coef[0]
for m in range(0, 170, 5):
    xx = x0 + m * pxmm
    col = (255, 0, 0) if m % 10 == 0 else (0, 255, 255)
    d.line([(xx, 90), (xx, 605)], fill=col, width=1)
    if m % 10 == 0:
        d.text((xx+1, 92), str(m), fill=(255, 255, 0))
# Also draw horizontal grid lines every 5mm from top of gold fingers? Let's put y0 at gold finger bottom (find bottom of gold pads)
# Find vertical extent of gold at pin 20
x20 = int(round(coef[1] + 20*pxmm))
col_prof = arr[560:610, x20-1:x20+2, :].mean(axis=(1,2))
print("Column profile around gold at x=", x20)
for yy in range(560, 608):
    r, g, b = arr[yy, x20]
    if r > 120 and r - b > 30:
        pass
ys_gold = [yy for yy in range(560, 608) if arr[yy, x20][0] - arr[yy, x20][2] > 35]
print("Gold y span at pin20:", min(ys_gold), max(ys_gold))

out.crop((130, 80, 880, 620)).save("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/measure/pcb_mm_grid.png")
print("Saved pcb_mm_grid.png")
