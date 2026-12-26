from PIL import Image, ImageDraw
import numpy as np
from pathlib import Path
from numpy.lib.stride_tricks import sliding_window_view

base = Path('references/pcie_riser')

def mm_grid_overlay(im, mid, u, w_up, sx, sy, x_range, y_range, out, crop_box, x_step=10, y_step=5):
    vis = im.copy().convert('RGB')
    d = ImageDraw.Draw(vis)
    x0, x1 = x_range
    y0, y1 = y_range
    for xmm in range(x0, x1 + 1, x_step):
        col = (255, 0, 0) if xmm == 0 else (0, 190, 0)
        pA = mid + u * (xmm * sx) + w_up * (y0 * sy)
        pB = mid + u * (xmm * sx) + w_up * (y1 * sy)
        d.line([tuple(pA), tuple(pB)], fill=col, width=1)
        # label at top with white box
        lx, ly = pB
        d.rectangle([lx - 12, ly - 16, lx + 14, ly - 2], fill='white')
        d.text((lx - 11, ly - 15), str(xmm), fill=(200, 0, 0) if xmm == 0 else (0, 110, 0))
    for ymm in range(y0, y1 + 1, y_step):
        pA = mid + u * (x0 * sx) + w_up * (ymm * sy)
        pB = mid + u * (x1 * sx) + w_up * (ymm * sy)
        d.line([tuple(pA), tuple(pB)], fill=(0, 140, 255), width=1)
        lx, ly = pB
        d.rectangle([lx + 2, ly - 7, lx + 30, ly + 7], fill='white')
        d.text((lx + 3, ly - 6), str(ymm), fill=(0, 90, 200))
    vis.crop(crop_box).save(base / out)

# ---------------- IT07 ----------------
it_im = Image.open(base / '_amzimg_it_ds_07.jpg')
it_rgb = np.array(it_im.convert('RGB')).astype(float)
R, G, B = it_rgb[:, :, 0], it_rgb[:, :, 1], it_rgb[:, :, 2]
gold = (R - B > 45) & (R > 110) & (R < 245)
mask = gold.copy()
mask[:1120] = False; mask[1340:] = False; mask[:, :150] = False; mask[:, 1020:] = False
ys, xs = np.where(mask)
cL = np.array([xs[xs < 450].mean(), ys[xs < 450].mean()])
cR = np.array([xs[xs > 800].mean(), ys[xs > 800].mean()])
d108 = np.linalg.norm(cR - cL); u = (cR - cL) / d108; w_up = np.array([u[1], -u[0]]); mid = (cL + cR) / 2
sx = d108 / 108.0
print('IT07 sx=', round(sx, 3), 'u_ang=', round(float(np.degrees(np.arctan2(u[1], u[0]))), 2))
# Estimate sy (vertical scale perpendicular to u) from 30mm dim: find 30 dim line length in px via Hough on left region
# 30 dim ticks visible in _bg_it07_bot: top tick near (228,1088), bottom tick near (190,1208)? Measure line from Hough in box (175,1075,245,1225)
gray = it_rgb.mean(axis=2)

def hough_line(gray, box, amin, amax, astep=0.25, thr=100):
    x0, y0, x1, y1 = box
    yy, xx = np.where(gray[y0:y1, x0:x1] < thr)
    xx = xx + x0; yy = yy + y0
    best = None
    for ang in np.arange(amin, amax + 1e-6, astep):
        th = np.radians(ang)
        rho = -xx * np.sin(th) + yy * np.cos(th)
        rmin = np.floor(rho.min())
        b = np.round(rho - rmin).astype(int)
        c = np.bincount(b)
        i = int(np.argmax(c))
        if best is None or c[i] > best[0]:
            best = (int(c[i]), ang, rmin + i)
    sc, ang, r = best
    th = np.radians(ang)
    rho = -xx * np.sin(th) + yy * np.cos(th)
    inl = np.abs(rho - r) < 2.5
    xi = xx[inl].astype(float); yi = yy[inl].astype(float)
    s = xi * np.cos(th) + yi * np.sin(th)
    s0, s1 = s.min(), s.max()
    p1 = np.array([s0 * np.cos(th) - r * np.sin(th), s0 * np.sin(th) + r * np.cos(th)])
    p2 = np.array([s1 * np.cos(th) - r * np.sin(th), s1 * np.sin(th) + r * np.cos(th)])
    return ang, sc, p1, p2, np.linalg.norm(p2 - p1)

# 30 dim vertical line around x=215..240, angle ~100 deg (direction of dim line from top-left to bottom-left? In image 30 line goes from (232,1090) down-left to (200,1215) -> dx=-32, dy=125 -> angle atan2(125,-32)=104 deg)
a30 = hough_line(gray, (180, 1080, 245, 1225), 98, 112, 0.25, 100)
print('IT07 30 dim line (ang,score,p1,p2,len_px):', a30[0], a30[1], np.round(a30[2], 1), np.round(a30[3], 1), round(a30[4], 1))
# find tick lines perpendicular to 30 dim line (angle ~14 deg) crossing near p1 and p2
# Use intersection of 30 dim line direction with extension ticks: instead compute endpoints of solid long segment along line from cluster centers (use median instead of min/max to avoid outlier ticks)
th = np.radians(a30[0])
# project all dark pixels in box onto direction th and histogram clusters separated by >4px perpendicular to line? Keep only inliers near r, cluster along s where continuous
xx = np.arange(180, 245)
# sample directly along fitted line from t=-30..+180 around midpoint of p1,p2 and find where dark line is continuous
line_mid = (a30[2] + a30[3]) / 2
ts = np.arange(-150, 150, 0.25)
pts = line_mid[None, :] + ts[:, None] * np.array([np.cos(th), np.sin(th)])[None, :]
xi = np.clip(np.round(pts[:, 0]).astype(int), 0, gray.shape[1] - 1)
yi = np.clip(np.round(pts[:, 1]).astype(int), 0, gray.shape[0] - 1)
dv = gray[yi, xi] < 110
runs = []
st = None
for i, v in enumerate(dv):
    if v and st is None:
        st = i
    if (not v or i == len(dv) - 1) and st is not None:
        e = i if not v else i + 1
        runs.append((round(float(ts[st]), 1), round(float(ts[e - 1]), 1), round(float(ts[e - 1] - ts[st]), 1)))
        st = None
print('IT07 continuous dark runs along 30-dim line direction (t_px from mid):', [r for r in runs if r[2] > 5])

# Overlay grid assuming sy = sx first, inspect visually whether horizontal cyan lines parallel features (if perspective makes non-parallel, adjust)
mm_grid_overlay(it_im, mid, u, w_up, sx, sx, (-60, 60), (-15, 40), '_verify_it07_mm2.png', (150, 1040, 1040, 1420))

# Measure key positions directly by sampling along u direction (parallel to holes) at specific y offsets, print gray profile peaks (screws/edges)
# First print X coordinates of vertical feature edges in image along lines of constant X_mm -> just get from overlay.

# Ribbon 80 measurement fixed projection along u80:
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
p1 = np.array([518.9, 713.4]); p2 = np.array([914.5, 779.6])
u80 = (p2 - p1) / np.linalg.norm(p2 - p1)
len80 = np.linalg.norm(p2 - p1)
# To compare positions of bundles with 80 line, project point along direction perpendicular to 80 line to the 80 line:
# q(t) = p1 + t*u80; find t such that (p_point - q(t)) dot u_perp = 0 where u_perp = (0.158,-0.987) -> use vector from point to nearest point on 80 line:
def s_along_80(pt):
    # signed projection onto u80 of (pt - p1) after correcting perpendicular offset? Orthogonal projection is (pt-p1)@u80, but since line is sloped and point offset mostly perpendicular, orthogonal projection is exact coordinate along line!
    return float((np.asarray(pt, dtype=float) - p1) @ u80)
# Find ribbon bundle boundaries right along a line parallel to 80 passing through ribbon middle (offset from p1 by (0, -40) i.e. perpendicular up toward bundles)
# Compute local scale from 80 = len80 px per 80mm -> s80_mm = len80/80 px/mm
s80_px_per_mm = len80 / 80.0
print('IT07 local scale at 80 region px/mm =', round(s80_px_per_mm, 4))
# Sample texture std along line parallel to 80 through y_mid corresponding to bundles (e.g. q(s) + offset_perp where offset_perp = 40 px toward bundles)
u_perp = np.array([u80[1], -u80[0]]) # points up-right perpendicular to 80 line
for off_px in [20, 40, 60]:
    ss = np.arange(-30, 430, 0.5)
    pts = p1[None, :] + ss[:, None] * u80[None, :] + off_px * u_perp[None, :]
    xi = np.round(pts[:, 0]).astype(int); yi = np.round(pts[:, 1]).astype(int)
    # compute std over window along perpendicular +-4px to capture ribbon stripes
    vals = []
    for k in range(len(pts)):
        x, y = xi[k], yi[k]
        strip = gray[y - 6:y + 7, x]
        vals.append(strip.std())
    vals = np.array(vals)
    # smooth over 5px
    smv = np.convolve(vals, np.ones(5) / 5, mode='same')
    on = smv > 14
    rb_runs = []
    st = None
    for i, v in enumerate(on):
        if v and st is None:
            st = i
        if (not v or i == len(on) - 1) and st is not None:
            e = i if not v else i + 1
            if ss[e - 1] - ss[st] > 8:
                rb_runs.append((round(float(ss[st] / s80_px_per_mm), 2), round(float(ss[e - 1] / s80_px_per_mm), 2), round(float((ss[e - 1] - ss[st]) / s80_px_per_mm), 2)))
            st = None
    print(f'IT07 ribbon intervals along 80-axis at perp offset {off_px}px (mm rel to 80 left endpoint):', rb_runs)

# ---------------- SM3 upright fixed right mask ----------------
sm = Image.open(base / '_smzdm_hi_3.jpg').rotate(-90, expand=True)
sm_rgb = np.array(sm.convert('RGB')).astype(float)
rR, rG, rB = sm_rgb[:, :, 0], sm_rgb[:, :, 1], sm_rgb[:, :, 2]
sg = (rR - rB > 45) & (rR > 80)
mL = sg.copy(); mL[:680] = False; mL[830:] = False; mL[:, :150] = False; mL[:, 360:] = False
mR = sg.copy(); mR[:680] = False; mR[830:] = False; mR[:, :1200] = False; mR[:, 1360:] = False
yL, xL = np.where(mL); yR, xR = np.where(mR)
print('SM3 gold pixel counts L,R:', len(xL), len(xR))
scL = np.array([xL.mean(), yL.mean()]); scR = np.array([xR.mean(), yR.mean()])
sd = np.linalg.norm(scR - scL); su = (scR - scL) / sd; sw = np.array([su[1], -su[0]])
smid = (scL + scR) / 2; ssx = sd / 108.0
print('SM3 scL,scR', np.round(scL, 1), np.round(scR, 1), 'd108 px', round(sd, 1), 'px/mm', round(ssx, 3), 'u_ang', round(float(np.degrees(np.arctan2(su[1], su[0]))), 2))
# Find white hole interiors inside each gold pad to get exact hole centers
for name, c in [('L', scL), ('R', scR)]:
    x0, y0 = int(c[0] - 25), int(c[1] - 25)
    sub = sm_rgb[y0:y0 + 50, x0:x0 + 50]
    # hole interior is silver/gray metal screw? Look at sm3 holes: holes are bright silver (screw? no holes empty showing fabric behind or metal ring). Print crop mean values & find darkest circle or brightest center
    # Find dark central hole region inside gold ring: pixels with gray < 110 surrounded by gold? In sm3 holes show dark gray interior with white highlight
    # Save small crop info
    gy = sub.mean(axis=2)
    print(f'SM3 {name} pad 50x50 gray min/max/mean', round(float(gy.min()), 1), round(float(gy.max()), 1), round(float(gy.mean()), 1))

# Overlay mm grid with sy = ssx (and also sy estimate from LOTES 89mm body to verify!)
mm_grid_overlay(sm, smid, su, sw, ssx, ssx, (-65, 65), (-25, 45), '_verify_sm3_mm2.png', (170, 570, 1360, 900), 10, 5)

# Compute scale sy from LOTES body height? Instead measure X extents along lines parallel to u (so sy cancels!) and measure vertical positions in px/ssx:
smg = sm_rgb.mean(axis=2)
def sm_samp_x(x_arr, ymm, sy=None):
    if sy is None: sy = ssx
    pts = smid[None, :] + np.asarray(x_arr)[:, None] / ssx * su[None, :] + ymm / sy * sw[None, :]
    xi = np.clip(np.round(pts[:, 0]).astype(int), 0, sm_rgb.shape[1] - 1)
    yi = np.clip(np.round(pts[:, 1]).astype(int), 0, sm_rgb.shape[0] - 1)
    return smg[yi, xi]

xarr = np.arange(-70, 70, 0.2)
for ymm in [-20, -15, -10, -5, 0, 5, 10, 15, 20, 25, 30, 35]:
    vals = sm_samp_x(xarr, ymm)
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
