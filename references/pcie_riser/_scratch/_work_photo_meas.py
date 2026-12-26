from PIL import Image, ImageDraw
import numpy as np
from pathlib import Path
from numpy.lib.stride_tricks import sliding_window_view

base = Path('references/pcie_riser')

# ============ 1. GIGA-MEGA official it07 ============
it_im = Image.open(base / '_amzimg_it_ds_07.jpg')
it_rgb = np.array(it_im.convert('RGB')).astype(float)
R, G, B = it_rgb[:, :, 0], it_rgb[:, :, 1], it_rgb[:, :, 2]
gold = (R - B > 45) & (R > 110) & (R < 245)
mask = gold.copy()
mask[:1120] = False
mask[1340:] = False
mask[:, :150] = False
mask[:, 1020:] = False
ys, xs = np.where(mask)
lg = xs < 450
rg = xs > 800
cL = np.array([xs[lg].mean(), ys[lg].mean()])
cR = np.array([xs[rg].mean(), ys[rg].mean()])
d108 = np.linalg.norm(cR - cL)
u = (cR - cL) / d108
w_up = np.array([u[1], -u[0]])
mid = (cL + cR) / 2
sx = d108 / 108.0
print('IT07 cL,cR', np.round(cL, 1), np.round(cR, 1), 'd108 px', round(d108, 2), 'px/mm', round(sx, 4), 'u_angle_deg', round(float(np.degrees(np.arctan2(u[1], u[0]))), 2))

# Find white hole interiors inside gold pads
for name, c in [('L', cL), ('R', cR)]:
    x0, y0 = int(c[0] - 18), int(c[1] - 22)
    sub = it_rgb[y0:y0 + 44, x0:x0 + 36]
    wh = sub.min(axis=2) > 195
    yy, xx = np.where(wh)
    if len(xx) > 0:
        ch = np.array([xx.mean() + x0, yy.mean() + y0])
        xm = (ch - mid) @ u / sx
        ym = (ch - mid) @ w_up / sx
        print(f'IT07 {name} white hole center px', np.round(ch, 1), 'rel mm X,Y_up=', round(float(xm), 2), round(float(ym), 2), 'npx', len(xx))

gray = it_rgb.mean(axis=2)

def it_sample(x_arr, ymm, sy=None):
    if sy is None:
        sy = sx
    pts = mid[None, :] + np.asarray(x_arr)[:, None] / sx * u[None, :] + ymm / sy * w_up[None, :]
    xi = np.clip(np.round(pts[:, 0]).astype(int), 0, it_rgb.shape[1] - 1)
    yi = np.clip(np.round(pts[:, 1]).astype(int), 0, it_rgb.shape[0] - 1)
    return gray[yi, xi]

xarr = np.arange(-70, 70, 0.2)
for ymm in [-8, -4, 0, 4, 8, 12, 16, 20, 24, 28, 32]:
    vals = it_sample(xarr, ymm)
    dark = vals < 100
    runs = []
    st = None
    for i, v in enumerate(dark):
        if v and st is None:
            st = i
        if (not v or i == len(dark) - 1) and st is not None:
            e = i if not v else i + 1
            if xarr[e - 1] - xarr[st] >= 1.5:
                runs.append((round(float(xarr[st]), 1), round(float(xarr[e - 1]), 1), round(float(xarr[e - 1] - xarr[st]), 1)))
            st = None
    print(f'IT07 Y_up={ymm:3d}mm dark runs (X mm from hole mid):', runs)

# Draw mm grid overlay on it07 bottom and verify visually
vis = it_im.copy().convert('RGB')
d = ImageDraw.Draw(vis)
for xmm in range(-60, 61, 5):
    col = (255, 0, 0) if xmm == 0 else ((0, 170, 0) if xmm % 10 == 0 else (255, 190, 0))
    pA = mid + u * (xmm * sx) + w_up * (-15 * sx)
    pB = mid + u * (xmm * sx) + w_up * (38 * sx)
    d.line([tuple(pA), tuple(pB)], fill=col, width=1)
    if xmm % 10 == 0:
        d.text(tuple(pB), str(xmm), fill=col)
for ymm in [-10, -5, 0, 5, 10, 15, 20, 25, 30, 35]:
    pA = mid + u * (-65 * sx) + w_up * (ymm * sx)
    pB = mid + u * (65 * sx) + w_up * (ymm * sx)
    d.line([tuple(pA), tuple(pB)], fill=(0, 140, 255), width=1)
    d.text(tuple(pB), str(ymm), fill=(0, 140, 255))
vis.crop((140, 1040, 1040, 1400)).save(base / '_verify_it07_mm.png')

# Texture std ribbon bundle detection in it07 mid-height
g2 = gray[650:820, 450:1020]
win = sliding_window_view(g2, (9, 9))
locstd = win.std(axis=(2, 3)).mean(axis=0)
xs_std = np.arange(454, 454 + len(locstd))
on = locstd > 12
runs = []
st = None
for i, v in enumerate(on):
    if v and st is None:
        st = i
    if (not v or i == len(on) - 1) and st is not None:
        e = i if not v else i + 1
        if xs_std[e - 1] - xs_std[st] >= 8:
            runs.append((int(xs_std[st]), int(xs_std[e - 1]), int(xs_std[e - 1] - xs_std[st])))
        st = None
print('IT07 ribbon texture intervals y650..820:', runs)
p1 = np.array([518.9, 713.4]); p2 = np.array([914.5, 779.6])
print('IT07 80 dim line endpoints', p1, p2, 'len px', round(float(np.linalg.norm(p2 - p1)), 1), 'angle deg', round(float(np.degrees(np.arctan2(p2[1]-p1[1], p2[0]-p1[0]))), 2))
# project texture bundle edges onto 80 line direction u80
u80 = (p2 - p1) / np.linalg.norm(p2 - p1)
s80_origin = p1 @ u80
for a, b, w in runs:
    # project center x at y~730 vertically/perpendicular to u80 to line of 80 dim
    # take point ((a+b)/2, 740), project its coordinate along u80 relative to p1 along perpendicular
    pt_mid = np.array([(a + b) / 2, 735.0])
    # distance along u80 from p1 projected along direction perpendicular to u80 (approx (0.16,-0.987))
    n80 = np.array([-u80[1], u80[0]])
    # point on 80 line corresponding to pt_mid: solve (pt_mid - q) dot n80 = 0 with q = p1 + t*u80
    t = ((pt_mid - p1) @ n80) / (u80 @ n80)
    s_rel_mm = (t) / (np.linalg.norm(p2 - p1) / 80.0)
    # bundle left/right edges similarly
    def proj_x(xp):
        p = np.array([xp, 735.0])
        tt = ((p - p1) @ n80) / (u80 @ n80)
        return tt / (np.linalg.norm(p2 - p1) / 80.0)
    print(f'  bundle px {a}..{b}: along 80-dim axis pos = {proj_x(a):.2f} .. {proj_x(b):.2f} mm (rel to 80 left tick)')

# Top 95 and 16 analysis: 95 line from (615.0,96.2)->(1181.2,178.3) len 572.1 px -> 5.969 px/mm if 95mm
# Measure ribbon bundle positions along 95 axis and top male body/card extents
q1 = np.array([615.0, 96.2]); q2 = np.array([1181.2, 178.3])
u95 = (q2 - q1) / np.linalg.norm(q2 - q1)
n95 = np.array([-u95[1], u95[0]])
s95 = np.linalg.norm(q2 - q1) / 95.0
# sample along line parallel to 95 at vertical offset corresponding to y around 230 (gold finger row / black cover)
# Find X positions along 95 direction of left/right black ear ends and pull tab tip
# Sample points p = q1 + t*u95 + offset*n95 for t_mm in [-10, 110], pick offset so line passes through black top cover (~y=210 at x=800)
# compute offset from q1 to point (800, 210) along n95
off = ((np.array([800.0, 210.0]) - q1) @ n95)
print('IT07 sample offset n95 px for y~210 line', round(off, 1), 'in 95-scale mm', round(off / s95, 2))
for off_mm in [8, 12, 16, 20, 24]:
    ts = np.arange(-10, 115, 0.2)
    pts = q1[None, :] + (ts[:, None] * s95) * u95[None, :] + (off_mm * s95) * n95[None, :]
    xi = np.clip(np.round(pts[:, 0]).astype(int), 0, it_rgb.shape[1] - 1)
    yi = np.clip(np.round(pts[:, 1]).astype(int), 0, it_rgb.shape[0] - 1)
    vals = gray[yi, xi]
    # dark runs (black cover)
    dark = vals < 95
    dr = []
    st = None
    for i, v in enumerate(dark):
        if v and st is None:
            st = i
        if (not v or i == len(dark) - 1) and st is not None:
            e = i if not v else i + 1
            if ts[e - 1] - ts[st] >= 1.5:
                dr.append((round(float(ts[st]), 1), round(float(ts[e - 1]), 1)))
            st = None
    print(f'IT07 top dark runs at n95={off_mm}mm:', dr)

# 16mm top-left vertical dim: measure pixel length of 16 dim line
d16 = find_len16 = None
# find hough in box (550,135,590,260) nearly vertical

# ============ 2. Buyer sm3 upright ============
sm = Image.open(base / '_smzdm_hi_3.jpg').rotate(-90, expand=True)
sm_rgb = np.array(sm.convert('RGB')).astype(float)
rR, rG, rB = sm_rgb[:, :, 0], sm_rgb[:, :, 1], sm_rgb[:, :, 2]
sg = (rR - rB > 45) & (rR > 80)
mL = sg.copy(); mL[:680] = False; mL[830:] = False; mL[:, :150] = False; mL[:, 360:] = False
mR = sg.copy(); mR[:680] = False; mR[830:] = False; mR[:, 1200:] = False; mR[:, 1360:] = False
yL, xL = np.where(mL); yR, xR = np.where(mR)
scL = np.array([xL.mean(), yL.mean()]); scR = np.array([xR.mean(), yR.mean()])
sd = np.linalg.norm(scR - scL); su = (scR - scL) / sd; sw = np.array([su[1], -su[0]])
smid = (scL + scR) / 2; ssx = sd / 108.0
print('\nSM3 scL,scR', np.round(scL, 1), np.round(scR, 1), 'd108 px', round(sd, 1), 'px/mm', round(ssx, 3), 'u_ang', round(float(np.degrees(np.arctan2(su[1], su[0]))), 2))

smg = sm_rgb.mean(axis=2)
def sm_samp(x_arr, ymm):
    pts = smid[None, :] + np.asarray(x_arr)[:, None] / ssx * su[None, :] + ymm / ssx * sw[None, :]
    xi = np.clip(np.round(pts[:, 0]).astype(int), 0, sm_rgb.shape[1] - 1)
    yi = np.clip(np.round(pts[:, 1]).astype(int), 0, sm_rgb.shape[0] - 1)
    return smg[yi, xi]

xarr = np.arange(-70, 70, 0.2)
for ymm in range(-22, 38, 4):
    vals = sm_samp(xarr, ymm)
    dark = vals < 75
    runs = []
    st = None
    for i, v in enumerate(dark):
        if v and st is None:
            st = i
        if (not v or i == len(dark) - 1) and st is not None:
            e = i if not v else i + 1
            if xarr[e - 1] - xarr[st] >= 2.0:
                runs.append((round(float(xarr[st]), 1), round(float(xarr[e - 1]), 1), round(float(xarr[e - 1] - xarr[st]), 1)))
            st = None
    print(f'SM3 Y_up={ymm:3d}mm dark runs:', runs)

# Ribbon bundles above slot in sm3 at image y=280..330 (use fabric distance)
fab = np.median(sm_rgb[250:450, 120:240], axis=(0, 1))
dist = np.sqrt(((sm_rgb[280:330, 250:1250] - fab) ** 2).sum(axis=2)).mean(axis=0)
xs_r = np.arange(250, 1250)
on = dist > 35
runs = []
st = None
for i, v in enumerate(on):
    if v and st is None:
        st = i
    if (not v or i == len(on) - 1) and st is not None:
        e = i if not v else i + 1
        if xs_r[e - 1] - xs_r[st] > 10:
            runs.append((int(xs_r[st]), int(xs_r[e - 1]), int(xs_r[e - 1] - xs_r[st])))
        st = None
print('SM3 ribbon bundles px at y280..330:', runs)
for idx, (a, b, w) in enumerate(runs[:4]):
    seg = sm_rgb[200:380, a:b].mean(axis=2).mean(axis=0)
    seg = seg - seg.mean()
    nfft = 1 << (4 * len(seg)).bit_length()
    F = np.fft.rfft(seg, nfft)
    ac = np.fft.irfft(F * np.conj(F), nfft)[:len(seg)]
    # autocorrelation in px, search lag 3..15 px
    lag = 3 + int(np.argmax(ac[3:15]))
    print(f'SM3 bundle {idx} width_px={b-a}, pitch_px={lag} (ac={ac[lag]/ac[0]:.2f}), strands/width={w/lag:.1f}')

# Draw mm grid overlay on sm3 bottom
svis = sm.copy().convert('RGB')
d = ImageDraw.Draw(svis)
for xmm in range(-60, 61, 5):
    col = (255, 0, 0) if xmm == 0 else ((0, 200, 0) if xmm % 10 == 0 else (255, 190, 0))
    pA = smid + su * (xmm * ssx) + sw * (-25 * ssx)
    pB = smid + su * (xmm * ssx) + sw * (42 * ssx)
    d.line([tuple(pA), tuple(pB)], fill=col, width=1)
    if xmm % 10 == 0:
        d.text(tuple(pB), str(xmm), fill=col)
for ymm in [-20, -15, -10, -5, 0, 5, 10, 15, 20, 25, 30, 35, 40]:
    pA = smid + su * (-65 * ssx) + sw * (ymm * ssx)
    pB = smid + su * (65 * ssx) + sw * (ymm * ssx)
    d.line([tuple(pA), tuple(pB)], fill=(0, 170, 255), width=1)
    d.text(tuple(pB), str(ymm), fill=(0, 170, 255))
svis.crop((170, 570, 1350, 900)).save(base / '_verify_sm3_mm.png')
