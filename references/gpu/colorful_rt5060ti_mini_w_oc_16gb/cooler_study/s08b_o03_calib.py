import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font

im = load_rel("official/official_03.jpg")
g = np.asarray(im.convert("L"), dtype=float)

# Clean profile over pure gold band y=898..911
prof = g[898:911, :].mean(axis=0)
seg = prof[397:750] - prof[397:750].mean()
# zero-padded FFT for fine pitch resolution
N = 32768
spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n=N))
freqs = np.fft.rfftfreq(N)
band = (freqs > 0.15) & (freqs < 0.35)
k = np.where(band)[0][np.argmax(spec[band])]
p_fft = 1.0 / freqs[k]
print(f"o03 fine FFT pitch = {p_fft:.5f} px (freq={freqs[k]:.6f})")

# Find all local maxima in prof with subpixel parabolic interpolation, spacing >= p_fft*0.7
xs_all = []
i = 395
while i < 765:
    if prof[i] > prof[i-1] and prof[i] >= prof[i+1] and prof[i] > 125:
        d0, d1, d2 = prof[i-1], prof[i], prof[i+1]
        den = d0 - 2*d1 + d2
        off = 0.5*(d0-d2)/den if abs(den)>1e-6 else 0.0
        xpeak = i + max(-0.5, min(0.5, off))
        if xs_all and xpeak - xs_all[-1] < p_fft*0.65:
            if prof[i] > prof[int(round(xs_all[-1]))]:
                xs_all[-1] = xpeak
        else:
            xs_all.append(xpeak)
    i += 1
xs_all = np.array(xs_all)
print(f"Found {len(xs_all)} local peaks from 395..765; first 20:", np.round(xs_all[:20], 2).tolist())
print("diffs first 20:", np.round(np.diff(xs_all[:20]), 2).tolist())

# Expected 82 contacts: 11 then notch gap (~3*p) then 71 -> 11 + 71 = 82 peaks, plus maybe spurious peaks from white bars
# Let's fit lattice directly by phase-locked template: maximize sum of prof at x = b + n*m for n in N_list
n_list = np.array(list(range(0, 11)) + list(range(13, 84)), dtype=float)
best = None
for m in np.linspace(p_fft*0.99, p_fft*1.01, 201):
    for b in np.linspace(xs_all[0]-1.0, xs_all[0]+1.5, 101):
        xpos = b + n_list*m
        # linear interpolation of prof at xpos
        vals = np.interp(xpos, np.arange(len(prof)), prof)
        score = vals.mean()
        if best is None or score > best[0]:
            best = (score, m, b)
score, m, b = best
# Now fit m,b by least squares on actual local maxima near b + n*m (within 0.3*m)
xs_fit, ns_fit = [], []
for n in n_list:
    cx = b + n*m
    lo, hi = int(np.floor(cx - 0.3*m)), int(np.ceil(cx + 0.3*m)) + 1
    k = lo + int(np.argmax(prof[lo:hi]))
    d0, d1, d2 = prof[k-1], prof[k], prof[k+1]
    den = d0 - 2*d1 + d2
    off = 0.5*(d0-d2)/den if abs(den)>1e-6 else 0.0
    xs_fit.append(k + max(-0.5, min(0.5, off)))
    ns_fit.append(n)
xs_fit = np.array(xs_fit); ns_fit = np.array(ns_fit)
A = np.vstack([ns_fit, np.ones_like(ns_fit)]).T
m, b = np.linalg.lstsq(A, xs_fit, rcond=None)[0]
res = xs_fit - (m*ns_fit + b)
print(f"o03 refined lattice: m={m:.5f} px/mm, b(pin1 center)={b:.3f}, RMS={res.std():.3f}px ({res.std()/m:.4f}mm), max abs={np.max(np.abs(res)):.3f}px")

# Finger bottom y at each x: crossing from gold (~158) to dark PCB bottom (~30) around y=913..914
ybs, xbs = [], []
for x in list(range(int(b)+2, int(b)+40)) + list(range(int(b)+50, int(b+82*m)-5)):
    col = g[906:920, x]
    # find first i where col[i] > 130 and min(col[i+1:i+4]) < 80
    for i in range(len(col)-3):
        if col[i] > 130 and col[i+1:i+4].min() < 85:
            # subpixel crossing at 110 between i and i+2
            j = i
            while j < i+3 and col[j] > 110:
                j += 1
            # interpolate between j-1 and j
            frac = (col[j-1] - 110) / max(1.0, col[j-1] - col[j])
            ybs.append(906 + j - 1 + frac)
            xbs.append(x)
            break
ybs = np.array(ybs); xbs = np.array(xbs)
mb_y, bb_y = np.polyfit(xbs, ybs, 1)
print(f"o03 finger bottom line: y = {mb_y:.6f}*x + {bb_y:.3f}, n={len(ybs)}, std of residuals={(ybs-(mb_y*xbs+bb_y)).std():.3f}px")
print(f"y bottom at x=b: {mb_y*b+bb_y:.3f}, angle deg={np.degrees(np.arctan(mb_y)):.4f}")

# Rotate image by angle so finger bottom is horizontal; PIL rotate positive = CCW
# In image coords y down: if mb_y > 0, line goes down to the right -> rotate CW (negative angle in PIL? PIL positive is CCW in visual = CW in math? Let's test)
ang = np.degrees(np.arctan(mb_y))
y0_rot_center = mb_y*b + bb_y
for sgn in (1, -1):
    imt = im.rotate(sgn*ang, resample=Image.Resampling.BICUBIC, center=(b, y0_rot_center), fillcolor=(238,238,238))
    gt = np.asarray(imt.convert("L"), dtype=float)
    ya = np.median([ (lambda col: next(906+j for j in range(len(col)-2) if col[j]>120 and col[j+1:j+3].min()<85))(gt[900:925, int(xx)]) for xx in (b, b+150, b+300)])
    print(f"sgn={sgn}: median first>120 idx y at b..b+300 = {ya}")
# Choose sgn that makes y equal at b and b+300:
for sgn in (1, -1):
    imt = im.rotate(sgn*ang, resample=Image.Resampling.BICUBIC, center=(b, y0_rot_center), fillcolor=(238,238,238))
    gt = np.asarray(imt.convert("L"), dtype=float)
    def cross_y(xx):
        col = gt[900:925, int(xx)]
        for j in range(len(col)-3):
            if col[j] > 130 and col[j+1:j+3].min() < 85:
                return 900+j
    print(f"  sgn={sgn}: y@b={cross_y(b)}, y@b+200={cross_y(b+200)}, y@b+400={cross_y(b+400)}")

im_r = im.rotate(-ang, resample=Image.Resampling.BICUBIC, center=(b, y0_rot_center), fillcolor=(238,238,238))
gr = np.asarray(im_r.convert("L"), dtype=float)
# find exact y0 in rotated image at x=b using subpixel crossing
col = gr[900:925, int(round(b))]
for j in range(len(col)-3):
    if col[j] > 130 and col[j+1:j+3].min() < 85:
        jj = j
        while jj < j+3 and col[jj] > 110: jj += 1
        y0_r = 900 + jj - 1 + (col[jj-1]-110)/max(1.0, col[jj-1]-col[jj])
        break
print(f"Rotated y0 at b = {y0_r:.3f} (should be close to {y0_rot_center:.3f})")
# check Y of pin1 contacts: m unchanged by pure rotation
def x_to_mm(x): return (x - b)/m + 45.13
def y_to_mm(y): return (y0_r - y)/m
def mm_to_x(X): return b + (X - 45.13)*m
def mm_to_y(Y): return y0_r - Y*m

print("Check tongue left X (x~395.5):", x_to_mm(395.5), "right X (x~751.5):", x_to_mm(751.5))

save_cs(im_r, "o03_deskew.jpg", quality=96)

# Draw mm grid on deskewed top card
x0c, y0c, x1c, y1c = 160, 365, 1010, 950
sc = 1.6
crop = im_r.crop((x0c, y0c, x1c, y1c))
im_g = crop.resize((int(crop.width*sc), int(crop.height*sc)), Image.Resampling.LANCZOS)
d = ImageDraw.Draw(im_g)
fnt = font(13)
def tr(x, y): return ((x-x0c)*sc, (y-y0c)*sc)
for X in range(-20, 201, 5):
    major = (X % 10 == 0)
    colr = (255, 40, 40) if X % 50 == 0 else ((0, 220, 255) if major else (0, 150, 180))
    d.line([tr(mm_to_x(X), mm_to_y(-10)), tr(mm_to_x(X), mm_to_y(145))], fill=colr, width=2 if X%50==0 else 1)
    if major:
        d.text((tr(mm_to_x(X), mm_to_y(142))[0]-10, 4), f"{X}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
for Y in range(-10, 146, 5):
    major = (Y % 10 == 0)
    colr = (255, 40, 40) if Y == 0 else ((0, 220, 255) if major else (0, 150, 180))
    d.line([tr(mm_to_x(-15), mm_to_y(Y)), tr(mm_to_x(195), mm_to_y(Y))], fill=colr, width=2 if Y in (0,50,100) else 1)
    if major:
        d.text((2, tr(mm_to_x(-15), mm_to_y(Y))[1]-7), f"{Y}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
save_cs(im_g, "verify/o03_deskew_mm_grid.png")

json.dump({"m": float(m), "b": float(b), "y0_r": float(y0_r), "ang_deg": float(ang)},
          open("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/cooler_study/o03_calib.json", "w"), indent=2)
print("Saved o03_deskew.jpg and grid overlay.")
