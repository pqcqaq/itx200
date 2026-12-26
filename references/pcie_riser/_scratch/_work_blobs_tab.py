import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

base = Path('references/pcie_riser')
FONT = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 14)

# LoG blob detection via FFT convolution (pure numpy)
def log_blobs(gray, sigma_px=5.0, ksize=41, thresh_abs=2.0, min_dist_px=25):
    # construct LoG kernel: -1/(pi*sigma^4) * (1 - r^2/(2*sigma^2)) * exp(-r^2/(2*sigma^2)) -> use standard Laplacian of Gaussian sign such that dark blobs on bright bg give positive or negative consistently
    c = ksize // 2
    yy, xx = np.mgrid[-c:c + 1, -c:c + 1]
    r2 = xx * xx + yy * yy
    s2 = sigma_px * sigma_px
    k = (r2 / (2 * s2) - 1.0) * np.exp(-r2 / (2 * s2)) / (s2)
    k -= k.mean()
    H, W = gray.shape
    nfft_h = 1 << (H + ksize).bit_length()
    nfft_w = 1 << (W + ksize).bit_length()
    G = np.fft.rfft2(gray, s=(nfft_h, nfft_w))
    K = np.fft.rfft2(k, s=(nfft_h, nfft_w))
    resp = np.fft.irfft2(G * K, s=(nfft_h, nfft_w))[:H, :W]
    # normalize by local mean contrast? Return response map and local extrema above threshold
    return resp, k

def find_peaks_in_map(mp, mask, sigma_resp=0.08, topn=30, min_dist_px=25):
    # local maxima of mp within mask via simple neighborhood shift max filter (window 2r+1)
    H, W = mp.shape
    r = min_dist_px // 2
    # dilate mp via shifts within radius r (approx square filter max)
    dil = mp.copy()
    for dy in range(-r, r + 1, 2):
        for dx in range(-r, r + 1, 2):
            sh = np.roll(np.roll(mp, dy, axis=0), dx, axis=1)
            dil = np.maximum(dil, sh)
    peaks = (mp == dil) & mask
    ys, xs = np.where(peaks)
    vals = mp[ys, xs]
    order = np.argsort(-vals)
    out = []
    for i in order:
        x, y, v = int(xs[i]), int(ys[i]), float(vals[i])
        if all((x - ox) ** 2 + (y - oy) ** 2 >= min_dist_px ** 2 for ox, oy, _ in out):
            out.append((x, y, round(v, 2)))
        if len(out) >= topn:
            break
    return out

# 1. SM3 screw heads on bottom black bar
sm = Image.open(base / '_smzdm_hi_3.jpg').rotate(-90, expand=True)
a = np.array(sm.convert('RGB')).astype(float)
R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
gold = (R - B > 45) & (R > 80)
mL = gold.copy(); mL[:680] = False; mL[830:] = False; mL[:, :150] = False; mL[:, 360:] = False
mR = gold.copy(); mR[:680] = False; mR[830:] = False; mR[:, :1200] = False; mR[:, 1360:] = False
yL, xL = np.where(mL); yR, xR = np.where(mR)
cL = np.array([xL.mean(), yL.mean()]); cR = np.array([xR.mean(), yR.mean()])
d108 = np.linalg.norm(cR - cL); u = (cR - cL) / d108; w = np.array([u[1], -u[0]]); mid = (cL + cR) / 2; s = d108 / 108.0

gray = a.mean(axis=2)
# Black bar region in pixel box (from ruler: x 290..1180, y 740..840): restrict mask to polygon around bar (Y_mm in [-10.5, -3.5], X_mm in [-53,53])
H, W = gray.shape
yy, xx = np.mgrid[0:H, 0:W]
Xm = ((xx - mid[0]) * u[0] + (yy - mid[1]) * u[1]) / s
Ym = ((xx - mid[0]) * w[0] + (yy - mid[1]) * w[1]) / s

# For dark screw heads on gray bar: compute DoG (Difference of Gaussians via Gaussian blur FFT) -> dark small blobs give strong negative response; take -DoG maxima
def gauss_blur(im, sig):
    H, W = im.shape
    r = int(4 * sig) + 1
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    k = np.exp(-(xx * xx + yy * yy) / (2 * sig * sig))
    k /= k.sum()
    nh = 1 << (H + 2 * r + 2).bit_length()
    nw = 1 << (W + 2 * r + 2).bit_length()
    G = np.fft.rfft2(im, s=(nh, nw))
    K = np.fft.rfft2(k, s=(nh, nw))
    out = np.fft.irfft2(G * K, s=(nh, nw))
    # crop centered offset r
    return out[r:r + H, r:r + W]

dog_dark = gauss_blur(gray, 9.0) - gauss_blur(gray, 3.5)  # bright surround minus dark center? If center dark: blur_small low, blur_big high -> positive! yes positive peak at dark blob center
mask_bar = (Ym > -10.5) & (Ym < -3.0) & (Xm > -53) & (Xm < 53)
peaks = find_peaks_in_map(dog_dark, mask_bar, topn=25, min_dist_px=int(0.5 * s))
print('SM3 dark blob candidates on front bar (px_x, px_y, strength, X_mm, Y_mm):')
for x, y, v in peaks[:20]:
    print(f'  px({x},{y}) resp={v} -> X_mm={Xm[y,x]:.2f}, Y_mm={Ym[y,x]:.2f}')

# Also draw circles on bar image for top candidates to verify which correspond to screws
vis = sm.copy().convert('RGB')
d = ImageDraw.Draw(vis)
for i, (x, y, v) in enumerate(peaks[:12], 1):
    d.ellipse([x - 12, y - 12, x + 12, y + 12], outline=(255, 0, 0), width=2)
    d.text((x + 12, y - 8), str(i), fill=(255, 255, 0), font=FONT)
# crop bar
pts = [mid + u * (xmm * s) + w * (ymm * s) for xmm in (-62, 62) for ymm in (-14, 5)]
cx0, cy0 = int(min(p[0] for p in pts)), int(min(p[1] for p in pts))
cx1, cy1 = int(max(p[0] for p in pts)), int(max(p[1] for p in pts))
vis.crop((cx0, cy0, cx1, cy1)).save(base / '_sm3_bar_blobs_verify.png')

# Mounting hole inner diameter on gold pads: use gold ring inner boundary radius! Measure gold pixels radial distribution around hole center to find inner radius of gold ring (inner edge of plated ring) and outer radius.
# Estimate hole center from gold pad centroid refined: find hole interior bright/metal circle via template of ring: radial histogram of gold pixels vs radius r from gold centroid
for name, m, c in [('L', mL, cL), ('R', mR, cR)]:
    ys, xs = np.where(m)
    # optimize center by symmetry: centroid of ring pixels is close; compute radial profile of gold occupancy on grid around centroid
    # search center within +-6px maximizing gold ring coverage at r=3mm (avoid hole)
    best = None
    for dx in np.linspace(-5, 5, 21):
        for dy in np.linspace(-5, 5, 21):
            ccx, ccy = c[0] + dx, c[1] + dy
            # count non-gold hole pixels inside r_hole_est ~ 1.8mm*s and gold pixels in annulus 2.2..3.2mm
            r = np.sqrt((xx - ccx) ** 2 + (yy - ccy) ** 2) / s
            # gold occupancy in annulus 2.2..3.2mm and empty interior r<1.5mm (interior pixels in m mask count -> want LOW count in m inside r<1.6mm, HIGH count of gold at r 2.2..3.2)
            in_inner = ((m[ys, xs]) & (r < 1.5)).sum()  # all m pixels, compute separately below
    # simpler: build local subimage mask & compute radial fraction of gold per radius bin
    x0, y0 = int(c[0] - 40), int(c[1] - 40)
    subm = m[y0:y0 + 80, x0:x0 + 80]
    # gold is True in subm; ring is symmetric, compute centroid of subm (subm window 80px may clip outer gold - recompute full bbox window)
    ys2, xs2 = np.where(m)
    gx0, gx1 = xs2.min() - 2, xs2.max() + 3
    gy0, gy1 = ys2.min() - 2, ys2.max() + 3
    sub_full = m[gy0:gy1, gx0:gx1]
    yy2, xx2 = np.mgrid[gy0:gy1, gx0:gx1]
    # find center of inner hole by minimizing gold pixels inside inner circle radius 1.6mm*s (hole interior has little gold)
    best = None
    for ccx in np.linspace(xs2.mean() - 8, xs2.mean() + 8, 33):
        for ccy in np.linspace(ys2.mean() - 8, ys2.mean() + 8, 33):
            rr = np.sqrt((xx2 - ccx) ** 2 + (yy2 - ccy) ** 2) / s
            inner_gold = sub_full[rr < 1.5].mean() if (rr < 1.5).any() else 0
            ring_gold = sub_full[(rr > 2.2) & (rr < 3.4)].mean() if ((rr > 2.2) & (rr < 3.4)).any() else 0
            score = ring_gold - inner_gold
            if best is None or score > best[0]:
                best = (score, ccx, ccy)
    _, ccx, ccy = best
    rr = np.sqrt((xx2 - ccx) ** 2 + (yy2 - ccy) ** 2) / s
    prof_g = []
    for rmm in np.arange(0, 4.5, 0.25):
        sel = (rr >= rmm) & (rr < rmm + 0.25)
        frac = sub_full[sel].mean() if sel.any() else 0
        prof_g.append(f'{rmm+0.125:.2f}:{frac:.2f}')
    print(f'{name} gold radial occupancy vs radius mm (center {ccx:.1f},{ccy:.1f}, rel mid X_mm={((np.array([ccx,ccy])-mid)@u)/s:.2f}):')
    print('  ' + ' '.join(prof_g))

# 2. Wire pitch on HI1 clean top band y=30..125 (no white print)
hi = np.array(Image.open(base / '_smzdm_hi_1.jpg').convert('RGB')).astype(float)
hg = hi.mean(axis=2)
# Find ribbon x boundaries using gradient/edges at top band mean profile x=360..850: print smoothed column mean every 4px
colprof = hg[30:125, 360:850].mean(axis=0)
xs_c = np.arange(360, 850)
# local std along vertical y=30..125 is low on uniform wires? Instead print mean brightness values every 5px to see plateaus
print('\nHI1 top band y30..125 column brightness (x: mean brightness, every 5px from 370 to 840):')
line = []
for x in range(370, 845, 5):
    line.append(f'{x}:{hg[30:125,x].mean():.0f}')
print(' '.join(line))

# Use known ribbon approximate intervals from strip visual: r1 ~399..477, r2 ~488..646, r3 ~666..812 (refine via autocorrelation each)
for name, x0, x1 in [('R1_narrow', 399, 477), ('R2_wide', 489, 646), ('R3_wide', 666, 812)]:
    seg = hg[30:125, x0:x1].mean(axis=0).astype(float)
    seg -= seg.mean()
    ac = np.correlate(seg, seg, mode='full')[len(seg) - 1:]
    ac /= ac[0]
    pks = []
    for l in range(2, min(28, len(ac) - 2)):
        if ac[l] >= ac[l - 1] and ac[l] >= ac[l + 1]:
            pks.append((l, round(float(ac[l]), 3)))
    pks.sort(key=lambda p: -p[1])
    top = []
    for l, sc in pks:
        if all(abs(l - t[0]) > 1.2 for t in top):
            y0, y1, y2 = ac[l - 1], ac[l], ac[l + 1]
            den = y0 - 2 * y1 + y2
            dl = 0.5 * (y0 - y2) / den if abs(den) > 1e-9 else 0.0
            lp = l + dl
            top.append((round(lp, 2), round(float(sc), 3)))
        if len(top) >= 4:
            break
    print(f'{name} x={x0}..{x1} w_px={x1-x0}: top pitch peaks (px, ac) = {top}')

# Save stretched clean top band of all 3 with non-overlapping coordinate labels below
c = Image.open(base / '_smzdm_hi_1.jpg').crop((385, 20, 830, 135))
c = c.resize((c.width * 3, c.height * 2), Image.Resampling.LANCZOS)
cv = Image.new('RGB', (c.width + 40, c.height + 50), 'white')
cv.paste(c, (20, 20))
d = ImageDraw.Draw(cv)
x0, x1 = 385, 830
for xx in range(390, 830, 10):
    px = 20 + (xx - x0) * 3
    d.line([(px, cv.height - 30), (px, cv.height - 22)], fill='red', width=2)
    if xx % 20 == 0:
        tw = d.textlength(str(xx), font=FONT)
        d.text((px - tw / 2, cv.height - 20), str(xx), fill='black', font=FONT)
cv.save(base / '_hi1_clean_wires_strip.png')

# 3. Clean pull tab & cover zoom with staggered labels to avoid overlap
src = Image.open(base / '_jdsku_10105762601424_sq.jpg').convert('RGB')
box = (190, 110, 700, 230)
sc = 2.5
c = src.crop(box).resize((int((box[2] - box[0]) * sc), int((box[3] - box[1]) * sc)), Image.Resampling.LANCZOS)
cv = Image.new('RGB', (c.width + 80, c.height + 95), 'white')
cv.paste(c, (60, 60))
d = ImageDraw.Draw(cv)
for xx in range(200, 700, 20):
    px = 60 + (xx - box[0]) * sc
    d.line([(px, 48), (px, 60)], fill='red', width=2)
    # stagger labels alternate y=8 and y=26
    yy_txt = 8 if (xx // 20) % 2 == 0 else 26
    tw = d.textlength(str(xx), font=FONT)
    d.text((px - tw / 2, yy_txt), str(xx), fill='red', font=FONT)
    d.text((px - tw / 2, cv.height - 22), str(xx), fill='red', font=FONT)
for yy0 in range(120, 230, 10):
    py = 60 + (yy0 - box[1]) * sc
    d.line([(48, py), (60, py)], fill='blue', width=2)
    d.text((14, py - 8), str(yy0), fill='blue', font=FONT)
    d.line([(60 + c.width, py), (60 + c.width + 12, py)], fill='blue', width=2)
cv.save(base / '_top180_clean_zoom.png')
print('saved clean zoom images')
