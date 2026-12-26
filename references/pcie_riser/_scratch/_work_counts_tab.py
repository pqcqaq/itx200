import numpy as np
from pathlib import Path
from PIL import Image

base = Path('references/pcie_riser')

# ---- 1. Wire power spectrum & peak counts on HI1 clean band y=30..125 ----
hi = np.array(Image.open(base / '_smzdm_hi_1.jpg').convert('RGB')).astype(float)
hg = hi.mean(axis=2)
# intervals from strip: narrow R1 ~401..475.5, wide R2 ~491..644, wide R3 ~668..817
ribbons = [('R1_narrow', 403, 474), ('R2_wide', 493, 642), ('R3_wide', 670, 815)]
for name, x0, x1 in ribbons:
    # median over rows suppresses horizontal glints; use mean too
    seg_mean = hg[30:125, x0:x1].mean(axis=0).astype(float)
    seg_med = np.median(hg[30:125, x0:x1], axis=0).astype(float)
    for lab, seg in [('mean', seg_mean), ('median', seg_med)]:
        s = seg - np.convolve(seg, np.ones(9) / 9, mode='same')  # high-pass remove slow shading
        n = len(s)
        # zero-pad to 2048 for fine freq resolution with Hann window
        w = np.hanning(n)
        sw = (s - s.mean()) * w
        N = 4096
        F = np.abs(np.fft.rfft(sw, N)) ** 2
        freqs = np.fft.rfftfreq(N, d=1.0)  # cycles per px
        # periods in px from 2.0 to 20 px
        mask = (freqs > 1 / 20.0) & (freqs < 1 / 2.0)
        idxs = np.where(mask)[0]
        # top spectral peaks separated
        order = idxs[np.argsort(-F[idxs])]
        topk = []
        for k in order:
            per = 1.0 / freqs[k]
            if all(abs(per - p[0]) / p[0] > 0.12 for p in topk):
                topk.append((round(float(per), 2), round(float(F[k] / F[idxs].max()), 3)))
            if len(topk) >= 4:
                break
        # direct count of local maxima above mean+0.3std with min spacing 2px
        s0 = seg - seg.mean()
        loc = []
        for i in range(2, len(s0) - 2):
            if s0[i] >= s0[i - 1] and s0[i] > s0[i + 1] and s0[i] > 0.15 * np.std(s0):
                if not loc or i - loc[-1] >= 2:
                    loc.append(i)
                elif s0[i] > s0[loc[-1]]:
                    loc[-1] = i
        print(f'{name} [{x0},{x1}] w_px={x1-x0} ({lab}): FFT top periods (px, rel power)={topk}; local brightness peaks count={len(loc)} -> pitch est={ (x1-x0)/max(1,len(loc)):.2f}px')

# Narrow ribbon scale calibration: narrow width px = 474-403=71px interior, full ribbon 401..475.5 = 74.5px. Using narrow width 15.5mm -> s_loc = 74.5/15.5 = 4.81 px/mm; also try narrow=14.5mm -> 5.14 px/mm
for nw_mm in [14.5, 15.5]:
    sl = 74.5 / nw_mm
    print(f'If narrow ribbon width = {nw_mm}mm -> local scale {sl:.3f} px/mm: R2 width {(642-491)/sl:.2f}mm, R3 width {(817-668)/sl:.2f}mm')

# ---- 2. Exact pitch & outline of top180 cover & tab ----
im = np.array(Image.open(base / '_jdsku_10105762601424_sq.jpg').convert('RGB')).astype(float)
g = im.mean(axis=2)
# clean major gold finger row y=126..138, x=302..612
prof = g[126:139, 302:612].mean(axis=0).astype(float)
s = (prof - np.convolve(prof, np.ones(15) / 15, mode='same'))
s = s - s.mean()
N = 65536
F = np.abs(np.fft.rfft(s * np.hanning(len(s)), N))
freqs = np.fft.rfftfreq(N, d=1.0)
# find peak near period 4.5px (freq 0.2..0.25)
sel = (freqs > 0.18) & (freqs < 0.28)
k = np.where(sel)[0][np.argmax(F[sel])]
freq0 = freqs[k]
# parabolic interp on log spectrum
y0, y1, y2 = np.log(F[k - 1]), np.log(F[k]), np.log(F[k + 1])
dfr = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) * (freqs[1] - freqs[0])
pitch_px = 1.0 / (freq0 + dfr)
print(f'\nExact gold finger pitch = {pitch_px:.4f} px/mm (from FFT {pitch_px:.4f})')

# Key notch edges: white pixels (gray>235) around x=285..300 at y=128..140
white_cols = []
for x in range(283, 302):
    m = g[126:140, x].mean()
    if m > 235:
        white_cols.append(x)
print('Key notch bright white columns (gray>235):', white_cols, '-> width_px', (white_cols[-1]-white_cols[0]+1) if white_cols else None, 'width_mm', ((white_cols[-1]-white_cols[0]+1)/pitch_px) if white_cols else None)

# Gold finger pad left/right extents: columns where gold bright pattern exists at y=126..140 vs background
# Use color/brightness oscillation or simply print mean & std per column x=230..305 and 605..625
for rng in [(230, 305), (605, 625)]:
    vals = []
    for x in range(rng[0], rng[1]):
        col = g[124:141, x]
        vals.append(f'{x}:{col.mean():.0f}/{col.std():.0f}')
    print(f'Column mean/std {rng}:', ' '.join(vals))

# Cover & pull tab dark outline: threshold gray<125 in box x=195..695, y=115..226
print('\nCover & tab top/bottom boundary by x (every 5px, or where top y changes >2px):')
xs_list = list(range(198, 690, 2))
bounds = []
for x in xs_list:
    ys = np.where(g[115:228, x] < 130)[0] + 115
    if len(ys):
        bounds.append((x, int(ys.min()), int(ys.max())))
# compress to segments where top_y and bot_y roughly constant (+-2px)
segs = []
for x, t, b in bounds:
    if segs and abs(t - segs[-1][2]) <= 2 and abs(b - segs[-1][3]) <= 2:
        segs[-1][1] = x; segs[-1][2] = min(segs[-1][2], t); segs[-1][3] = max(segs[-1][3], b)
    else:
        segs.append([x, x, t, b])
for s0 in segs:
    if s0[1] - s0[0] >= 4:
        print(f'  x {s0[0]}..{s0[1]}: y_top~{s0[2]}, y_bot~{s0[3]}')

# Screw centers on cover: dark hex nuts around (212,193) and (610,193) -> compute centroid of dark ring/border inside 34x34 boxes
for name, cx, cy in [('L_screw', 212, 193), ('R_screw', 610, 193)]:
    sub = g[cy - 17:cy + 18, cx - 17:cx + 18]
    # screw hex nut is darker than surrounding gray cover bar (~130); find dark pixels < 105 inside annulus radius 8..16px? Just centroid of pixels with gray<100 within r<16px
    yy, xx = np.mgrid[cy - 17:cy + 18, cx - 17:cx + 18]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    m = (sub < 105) & (rr < 15)
    if m.sum():
        mx, my = xx[m].mean(), yy[m].mean()
        print(f'{name} dark-nut centroid px = ({mx:.2f}, {my:.2f}), n={m.sum()}')

# Vertical scale check: cover main bar bottom y at x=400 and top cover body edge, gold finger pad length from top gold edge to bottom gold edge
# Finger tip bottom y: last bright gold row along finger columns
col_gold = g[115:155, 320:600]
# measure vertical extent of oscillating gold rows: average across x of brightness (fingers bright, PCB between darker)
row_m = col_gold.mean(axis=1)
for yy0 in range(115, 155, 2):
    print(f'y={yy0} row mean bright on gold x320..600 = {g[yy0,320:600].mean():.1f}')
