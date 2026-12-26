from PIL import Image, ImageDraw, ImageFont
import numpy as np
from pathlib import Path

base = Path('references/pcie_riser')
FONT = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 15)

# ============ 1. 180-deg SKU top front view (same male cover & pull tab geometry) ============
im = Image.open(base / '_jdsku_10105762601424_sq.jpg').convert('RGB')
a = np.array(im).astype(float)
R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
gray = a.mean(axis=2)

# Save top assembly with pixel ruler ticks (original coords) to locate bands
def ruler_crop(img, box, step=20, out='_r.png'):
    x0, y0, x1, y1 = box
    c = img.crop(box).convert('RGB')
    pad = 60
    cv = Image.new('RGB', (c.width + pad + 20, c.height + pad + 10), 'white')
    cv.paste(c, (pad, pad))
    d = ImageDraw.Draw(cv)
    for x in range(x0 - (x0 % step) + step, x1, step):
        px = pad + (x - x0)
        d.line([(px, pad - 10), (px, pad)], fill='red', width=2)
        d.text((px - 12, 8), str(x), fill='red', font=FONT)
    for y in range(y0 - (y0 % step) + step, y1, step):
        py = pad + (y - y0)
        d.line([(pad - 10, py), (pad, py)], fill='blue', width=2)
        d.text((4, py - 8), str(y), fill='blue', font=FONT)
    cv.save(base / out)

ruler_crop(im, (170, 100, 720, 240), 20, '_top180_ruler.png')

# Gold fingers are bright gold/yellowish or bright silver-gold: inspect color along row bands y=115..155
# Print horizontal profile statistics in top region to find finger row y range
for y in range(105, 165, 5):
    row = a[y, 230:630]
    bright = row.mean(axis=1)
    print(f'y={y}: mean bright in x230..630 = {bright.mean():.1f}, std = {bright.std():.1f}, frac>150 = {(bright>150).mean():.2f}')

# Find gold finger pitch & positions along clean finger row (choose y with max std of brightness in x=330..600 major segment)
best_y = max(range(110, 155), key=lambda y: gray[y, 330:600].std())
print('best finger contrast y =', best_y, 'std =', round(float(gray[best_y, 330:600].std()), 1))
# Average profile over a small vertical band inside fingers (+-3px)
prof = gray[best_y - 3:best_y + 4, 220:640].mean(axis=0)
# Find local peaks of brightness (gold fingers bright) and fit 1mm pitch via autocorrelation
p = prof - prof.mean()
ac = np.correlate(p, p, mode='full')[len(p) - 1:]
ac /= ac[0]
# pitch expected ~4 px (from earlier visual strip 238..620 length 382px for ~80 pitches -> ~4.6 px/mm!)
for lag in range(3, 12):
    print(f'ac lag {lag} ({lag}px): {ac[lag]:.3f}')
# Find fine peak around best lag in 3..9
lo, hi = 3, 10
lag = lo + int(np.argmax(ac[lo:hi]))
y0, y1, y2 = ac[lag - 1], ac[lag], ac[lag + 1]
den = y0 - 2 * y1 + y2
dl = 0.5 * (y0 - y2) / den if abs(den) > 1e-9 else 0.0
pitch_px = lag + dl
print('Estimated pitch px per 1mm =', round(pitch_px, 3))

# Find finger centers via brightness peaks above threshold in major section x=310..620
rowv = prof
# find local maxima with spacing ~pitch_px
from numpy import where
maxima = []
for i in range(2, len(rowv) - 2):
    if rowv[i] > rowv[i - 1] and rowv[i] >= rowv[i + 1] and rowv[i] > 120:
        maxima.append(220 + i)
# cluster maxima closer than 0.5*pitch_px
clusters = []
for x in maxima:
    if clusters and x - clusters[-1][-1] < 0.5 * pitch_px:
        clusters[-1].append(x)
    else:
        clusters.append([x])
mc = [float(np.mean(c)) for c in clusters]
print('Detected bright finger peaks count:', len(mc), 'first 15:', [round(v, 1) for v in mc[:15]], 'last 10:', [round(v, 1) for v in mc[-10:]])

# Use FFT phase to get exact pitch & phase from major segment x in [mc_major_start .. 620]
# Determine key notch position by finding gap in finger centers: expected pin1 at x_left_center, 11 pins then notch then pin12..82
# Let's print all mc positions with gaps > 1.5*pitch_px
if len(mc) > 10:
    groups = []
    for x in mc:
        if groups and x - groups[-1][-1] < 1.8 * pitch_px:
            groups[-1].append(x)
        else:
            groups.append([x])
    for gi, g in enumerate(groups):
        print(f'finger group {gi}: count={len(g)}, x {g[0]:.2f}..{g[-1]:.2f}, span_px={g[-1]-g[0]:.1f}, pitch_fit={(g[-1]-g[0])/max(1,len(g)-1):.3f}')

# Measure gold finger vertical length (finger bright segment height along column of a finger peak) to verify sy == sx
if len(mc) > 20:
    xf = int(round(mc[len(mc)//2]))
    col = gray[105:170, xf]
    on = col > 135
    ys_on = np.where(on)[0] + 105
    if len(ys_on):
        print(f'finger column x={xf} bright y range {ys_on.min()}..{ys_on.max()} height_px={ys_on.max()-ys_on.min()+1} -> ratio to 1mm pitch = {(ys_on.max()-ys_on.min()+1)/pitch_px:.2f}')

# Measure black protective cover & pull tab outlines via dark mask in top assembly box (x=180..710, y=120..230)
# Cover is dark gray (~80-110) with border. Print vertical/horizontal bounding runs at key rows
for y in [125, 135, 150, 170, 185, 200, 210, 220]:
    xs = np.where(gray[y, 170:720] < 130)[0] + 170
    runs = []
    if len(xs):
        st = pr = int(xs[0])
        for x in xs[1:]:
            x = int(x)
            if x == pr + 1:
                pr = x
            else:
                if pr - st + 1 >= 3:
                    runs.append((st, pr))
                st = pr = x
        if pr - st + 1 >= 3:
            runs.append((st, pr))
    print(f'top dark(<130) x runs at y={y}:', runs)

# Save pull tab closeup ruler crop
ruler_crop(im, (560, 110, 710, 230), 10, '_tab180_ruler.png')

# ============ 2. Wire strips on _smzdm_hi_1.jpg (flat ribbons closeup) ============
b = np.array(Image.open(base / '_smzdm_hi_1.jpg').convert('RGB')).astype(float)
bg = b.mean(axis=2)
# find ribbon intervals horizontally at y=60..250 in _smzdm_hi_1: narrow printed ribbon on left (~x 370..470), wide ribbons right
# background fabric is blue: B-R > 20 & brightness > 45; ribbon black/gray has lower blue or dark
bR, bG, bB = b[:, :, 0], b[:, :, 1], b[:, :, 2]
fab = ((bB - bR) > 18) & (bg > 45)
fab_frac = fab[60:260, :].mean(axis=0)
on = fab_frac > 0.5
# print non-fabric runs > 30px within x=300..880
nong = ~on
runs = []; st = None
for i in range(300, 880):
    v = nong[i]
    if v and st is None:
        st = i
    if (not v or i == 879) and st is not None:
        e = i if not v else i + 1
        if e - st > 30:
            runs.append((st, e - 1, e - st))
        st = None
print('\nHI1 ribbon intervals x (px):', runs)
# Use known narrow ribbon width ~15.6mm to calibrate local px/mm on HI1 (ribbon is flat & parallel to camera in HI1)
if runs:
    # choose leftmost run as narrow ribbon (check its width px vs others)
    nr = runs[0]
    s_loc = nr[2] / 15.6
    print('HI1 narrow ribbon width px =', nr[2], '-> local scale s_loc =', round(s_loc, 3), 'px/mm (assuming narrow width 15.6mm from bottom slot calibration)')
    for idx, (x0, x1, wpx) in enumerate(runs):
        # compute mean brightness profile across x averaged over clean y band avoiding white print where possible (use rows y=20..60 above print or use median across y to reject bright text pixels!)
        band = bg[80:240, x0:x1 + 1]
        # median across rows rejects isolated white text letters? Text vertical lines persist; use 20th percentile? Better use mean after removing bright outliers per column? Just use band mean and also check strip image visually
        prof = band.mean(axis=0)
        prof = prof - prof.mean()
        ac = np.correlate(prof, prof, mode='full')[len(prof) - 1:]
        ac /= ac[0]
        peaks = []
        for l in range(3, min(30, len(ac) - 2)):
            if ac[l] >= ac[l - 1] and ac[l] >= ac[l + 1]:
                peaks.append((l, round(float(ac[l]), 3)))
        peaks.sort(key=lambda p: -p[1])
        top = []
        for l, sc in peaks:
            if all(abs(l - t[0]) > 1.5 for t in top):
                y0, y1, y2 = ac[l - 1], ac[l], ac[l + 1]
                den = y0 - 2 * y1 + y2
                dl = 0.5 * (y0 - y2) / den if abs(den) > 1e-9 else 0.0
                lp = l + dl
                top.append((round(lp, 2), round(lp / s_loc, 3), round(sc, 3)))
            if len(top) >= 4:
                break
        print(f'HI1 ribbon {idx} x={x0}..{x1} w_px={wpx} (w_mm_est={wpx/s_loc:.2f}mm): top pitch peaks (px, mm_est, ac) = {top}')
        # create 3x stretched strip for visual wire counting
        c = Image.open(base / '_smzdm_hi_1.jpg').crop((x0, 60, x1 + 1, 240))
        c = c.resize((c.width * 3, c.height * 2), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(c)
        for xx in range(x0 - (x0 % 10) + 10, x1, 10):
            px = (xx - x0) * 3
            d.line([(px, c.height - 16), (px, c.height)], fill='red', width=2)
            d.text((px - 10, c.height - 34), str(xx), fill='red', font=FONT)
        c.save(base / f'_hi1_wire_r{idx}.png')
