import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

base = Path('references/pcie_riser')
FONT = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 14)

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
    return out[r:r + H, r:r + W]

# ============ 1. SM3 screw X positions & ear inner diameters ============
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
H, W = gray.shape
yy, xx = np.mgrid[0:H, 0:W]
Xm = ((xx - mid[0]) * u[0] + (yy - mid[1]) * u[1]) / s
Ym = ((xx - mid[0]) * w[0] + (yy - mid[1]) * w[1]) / s

# Bar band in sm3: from Y profile bar was between Y=-9.5 and Y=-2 -> use interior Y in [-8.5, -4.5] (avoid bottom edge at -9.5 and silver row near 0)
dog_dark = gauss_blur(gray, 7.0) - gauss_blur(gray, 2.5)
xs_mm = np.arange(-60, 60.5, 0.5)
prof_screw = np.zeros(len(xs_mm))
for i, xm in enumerate(xs_mm):
    sel = (np.abs(Xm - xm) < 0.6) & (Ym > -8.5) & (Ym < -4.0)
    prof_screw[i] = dog_dark[sel].mean() if sel.any() else 0
# detrend slowly varying background with wide gaussian over x (sigma=10mm -> 20 bins)
prof_dt = prof_screw - gauss_blur(prof_screw[:, None], 12.0)[:, 0]
# find top peaks separated by >=6mm
order = np.argsort(-prof_dt)
peaks_x = []
for i in order:
    xm = xs_mm[i]
    if all(abs(xm - px) >= 6.0 for px in peaks_x):
        peaks_x.append(round(float(xm), 1))
    if len(peaks_x) >= 8:
        break
print('SM3 screw dark-blob 1D peaks X_mm (rel hole midpoint):', sorted(peaks_x))

# Bar left/right X extent along X at bar center Y=-6.5mm (dark neutral pixels)
for ymm in [-7.5, -6.5, -5.5]:
    vals = []
    for xm in np.arange(-65, 65, 0.25):
        sel = (np.abs(Xm - xm) < 0.3) & (np.abs(Ym - ymm) < 0.6)
        vals.append(gray[sel].mean() if sel.any() else 255)
    vals = np.array(vals)
    xxm = np.arange(-65, 65, 0.25)
    on = vals < 80
    runs = []; st = None
    for i, v in enumerate(on):
        if v and st is None: st = i
        if (not v or i == len(on) - 1) and st is not None:
            e = i if not v else i + 1
            if xxm[e - 1] - xxm[st] > 3: runs.append((round(float(xxm[st]), 1), round(float(xxm[e - 1]), 1), round(float(xxm[e - 1] - xxm[st]), 1)))
            st = None
    print(f'SM3 bar dark X runs at Y={ymm}mm:', runs)

# Ear inner hole diameter from radial gold occupancy around optimized ring center
for name, m, c in [('L', mL, cL), ('R', mR, cR)]:
    ys2, xs2 = np.where(m)
    gx0, gx1 = xs2.min() - 2, xs2.max() + 3
    gy0, gy1 = ys2.min() - 2, ys2.max() + 3
    sub_full = m[gy0:gy1, gx0:gx1]
    yy2, xx2 = np.mgrid[gy0:gy1, gx0:gx1]
    best = None
    for ccx in np.linspace(xs2.mean() - 8, xs2.mean() + 8, 33):
        for ccy in np.linspace(ys2.mean() - 8, ys2.mean() + 8, 33):
            rr = np.sqrt((xx2 - ccx) ** 2 + (yy2 - ccy) ** 2) / s
            inner_gold = sub_full[rr < 1.4].mean() if (rr < 1.4).any() else 0
            ring_gold = sub_full[(rr > 2.2) & (rr < 3.2)].mean() if ((rr > 2.2) & (rr < 3.2)).any() else 0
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
    Xc = ((np.array([ccx, ccy]) - mid) @ u) / s
    print(f'SM3 {name} gold pad hole-opt center X_mm={Xc:.2f} rel mid; radial gold occupancy (r_mm:frac):')
    print('  ' + ' '.join(prof_g))

# ============ 2. IT07 screw X positions along front bar (official render) ============
it_im = Image.open(base / '_amzimg_it_ds_07.jpg')
it_rgb = np.array(it_im.convert('RGB')).astype(float)
iR, iG, iB = it_rgb[:, :, 0], it_rgb[:, :, 1], it_rgb[:, :, 2]
igold = (iR - iB > 45) & (iR > 110) & (iR < 245)
imk = igold.copy(); imk[:1120] = False; imk[1340:] = False; imk[:, :150] = False; imk[:, 1020:] = False
iys, ixs = np.where(imk)
icL = np.array([ixs[ixs < 450].mean(), iys[ixs < 450].mean()])
icR = np.array([ixs[ixs > 800].mean(), iys[ixs > 800].mean()])
id108 = np.linalg.norm(icR - icL); iu = (icR - icL) / id108; iw = np.array([iu[1], -iu[0]]); imid = (icL + icR) / 2; isx = id108 / 108.0
igray = it_rgb.mean(axis=2)
IH, IW = igray.shape
iyy, ixx = np.mgrid[0:IH, 0:IW]
iXm = ((ixx - imid[0]) * iu[0] + (iyy - imid[1]) * iu[1]) / isx
iYm = ((ixx - imid[0]) * iw[0] + (iyy - imid[1]) * iw[1]) / isx
# print mean brightness at X=-15 and X=0 and X=15 along iYm from -15 to +25 in 1mm bins to find bar band
for xq in [-20, 0, 20]:
    line = []
    for yq in range(-12, 26, 2):
        sel = (np.abs(iXm - xq) < 1.0) & (np.abs(iYm - yq) < 0.8)
        line.append(f'{yq}:{igray[sel].mean():.0f}')
    print(f'IT07 vertical profile X={xq} (Y_mm(sy=sx):gray):', ' '.join(line))

# Use Y band of front bar visually from _ruler3_it07: bar lies between Y_mm -7 and +2 (with sy=sx grid)
dog_it = gauss_blur(igray, 4.5) - gauss_blur(igray, 1.5)
ixs_mm = np.arange(-60, 60.5, 0.5)
p_it = np.zeros(len(ixs_mm))
for i, xm in enumerate(ixs_mm):
    sel = (np.abs(iXm - xm) < 0.4) & (iYm > -6.5) & (iYm < -1.0)
    p_it[i] = dog_it[sel].mean() if sel.any() else 0
p_it_dt = p_it - np.convolve(p_it, np.ones(25) / 25, mode='same')
order = np.argsort(-p_it_dt)
it_pk = []
for i in order:
    xm = float(ixs_mm[i])
    if all(abs(xm - px) >= 6.0 for px in it_pk):
        it_pk.append(round(xm, 1))
    if len(it_pk) >= 8:
        break
print('IT07 front-bar dark-blob peaks X_mm (sy=sx):', sorted(it_pk))

# ============ 3. HI1 wire pitch on clean top band ============
hi = np.array(Image.open(base / '_smzdm_hi_1.jpg').convert('RGB')).astype(float)
hg = hi.mean(axis=2)
print('\nHI1 top band y30..125 brightness every 5px (x:val):')
print(' '.join(f'{x}:{hg[30:125, x].mean():.0f}' for x in range(375, 845, 5)))

# Compute autocorrelation across full span 395..815 and list fundamental peaks
seg = hg[30:125, 395:815].mean(axis=0).astype(float)
seg -= seg.mean()
ac = np.correlate(seg, seg, mode='full')[len(seg) - 1:]
ac /= ac[0]
pks = []
for l in range(2, min(40, len(ac) - 2)):
    if ac[l] >= ac[l - 1] and ac[l] >= ac[l + 1]:
        pks.append((l, round(float(ac[l]), 3)))
print('HI1 whole-span autocorr top peaks (lag_px, ac):', sorted(pks, key=lambda p: -p[1])[:10])

# Narrow ribbon left interval estimate from brightness edges: print every 2px x=395..500
print('HI1 narrow region every 2px:', ' '.join(f'{x}:{hg[30:125, x].mean():.0f}' for x in range(395, 505, 2)))

# Clean stretched strip with bottom-only ticks
c = Image.open(base / '_smzdm_hi_1.jpg').crop((385, 20, 830, 135))
c = c.resize((c.width * 3, c.height * 2), Image.Resampling.LANCZOS)
cv = Image.new('RGB', (c.width + 40, c.height + 50), 'white')
cv.paste(c, (20, 20))
d = ImageDraw.Draw(cv)
x0 = 385
for xx in range(390, 830, 10):
    px = 20 + (xx - x0) * 3
    d.line([(px, cv.height - 28), (px, cv.height - 22)], fill='red', width=2)
    if xx % 20 == 0:
        tw = d.textlength(str(xx), font=FONT)
        d.text((px - tw / 2, cv.height - 20), str(xx), fill='black', font=FONT)
cv.save(base / '_hi1_clean_wires_strip.png')

# ============ 4. Clean pull tab & cover zoom ============
src = Image.open(base / '_jdsku_10105762601424_sq.jpg').convert('RGB')
box = (190, 110, 700, 230)
sc = 2.5
c = src.crop(box).resize((int((box[2] - box[0]) * sc), int((box[3] - box[1]) * sc)), Image.Resampling.LANCZOS)
cv = Image.new('RGB', (c.width + 80, c.height + 105), 'white')
cv.paste(c, (60, 60))
d = ImageDraw.Draw(cv)
for xx in range(200, 700, 20):
    px = 60 + (xx - box[0]) * sc
    d.line([(px, 48), (px, 60)], fill='red', width=2)
    yy_txt = 6 if (xx // 20) % 2 == 0 else 25
    tw = d.textlength(str(xx), font=FONT)
    d.text((px - tw / 2, yy_txt), str(xx), fill='red', font=FONT)
    d.text((px - tw / 2, cv.height - 22), str(xx), fill='red', font=FONT)
for yy0 in range(120, 230, 10):
    py = 60 + (yy0 - box[1]) * sc
    d.line([(48, py), (60, py)], fill='blue', width=2)
    d.text((12, py - 8), str(yy0), fill='blue', font=FONT)
cv.save(base / '_top180_clean_zoom.png')
print('done')
