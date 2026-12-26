from PIL import Image, ImageDraw, ImageFont
import numpy as np
from pathlib import Path

base = Path('references/pcie_riser')
FONT = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 16)
FONT_S = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 14)

def make_ruler(im, mid, u, w_up, sx, sy, mm_box, out, x_step=10, y_step=5):
    # mm_box = (xmin_mm, xmax_mm, ymin_mm, ymax_mm) region in mm to show
    xmin, xmax, ymin, ymax = mm_box
    # compute pixel bbox of mm rectangle corners with margin 40px
    corners = [mid + u*(x*sx) + w_up*(y*sy) for x in (xmin, xmax) for y in (ymin, ymax)]
    cx0 = int(min(p[0] for p in corners)) - 10
    cx1 = int(max(p[0] for p in corners)) + 10
    cy0 = int(min(p[1] for p in corners)) - 10
    cy1 = int(max(p[1] for p in corners)) + 10
    c = im.crop((cx0, cy0, cx1, cy1)).convert('RGB')
    lp, tp, rp, bp = 30, 30, 75, 50
    canvas = Image.new('RGB', (lp + c.width + rp, tp + c.height + bp), 'white')
    canvas.paste(c, (lp, tp))
    d = ImageDraw.Draw(canvas)
    def toc(xmm, ymm):
        p = mid + u*(xmm*sx) + w_up*(ymm*sy)
        return (lp + p[0] - cx0, tp + p[1] - cy0)
    for xmm in range(xmin, xmax + 1):
        if xmm % x_step == 0:
            ptop = toc(xmm, ymax)
            pbot = toc(xmm, ymin)
            # clip line to canvas vertical span
            ytop = max(tp, ptop[1]); ybot = min(tp + c.height, pbot[1])
            col = (230, 0, 0) if xmm == 0 else (0, 170, 0)
            d.line([(ptop[0], ytop), (ptop[0], ybot)], fill=col, width=1)
            # label in bottom margin with vertical tick from object bottom of mm range (clamped)
            ly = tp + c.height + 4
            d.line([(ptop[0], ly - 4), (ptop[0], ly)], fill=col, width=2)
            txt = str(xmm)
            tw = d.textlength(txt, font=FONT)
            d.text((ptop[0] - tw/2, ly + 4), txt, fill=col, font=FONT)
    for ymm in range(ymin, ymax + 1):
        if ymm % y_step == 0:
            pL = toc(xmin, ymm); pR = toc(xmax, ymm)
            xL = max(lp, pL[0]); xR = min(lp + c.width, pR[0])
            if xL < xR and (tp <= pL[1] <= tp + c.height):
                d.line([(xL, pL[1]), (xR, pR[1])], fill=(0, 165, 230), width=1)
                d.line([(lp + c.width + 2, pL[1]), (lp + c.width + 8, pL[1])], fill=(0, 120, 200), width=2)
                d.text((lp + c.width + 10, pL[1] - 9), str(ymm), fill=(0, 90, 180), font=FONT)
    canvas.save(base / out)

# Build pixel grids for coordinate conversion
def coord_maps(shape, mid, u, w_up, sx, sy):
    H, W = shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    dx = xx - mid[0]; dy = yy - mid[1]
    X = (dx*u[0] + dy*u[1]) / sx
    Y = (dx*w_up[0] + dy*w_up[1]) / sy
    return X, Y

# ---------- IT07 ----------
it_im = Image.open(base / '_amzimg_it_ds_07.jpg')
it_rgb = np.array(it_im.convert('RGB')).astype(float)
R, G, B = it_rgb[:, :, 0], it_rgb[:, :, 1], it_rgb[:, :, 2]
gold = (R - B > 45) & (R > 110) & (R < 245)
mask = gold.copy(); mask[:1120] = False; mask[1340:] = False; mask[:, :150] = False; mask[:, 1020:] = False
ys, xs = np.where(mask)
cL = np.array([xs[xs < 450].mean(), ys[xs < 450].mean()])
cR = np.array([xs[xs > 800].mean(), ys[xs > 800].mean()])
d108 = np.linalg.norm(cR - cL); u = (cR - cL) / d108; w_up = np.array([u[1], -u[0]]); mid = (cL + cR) / 2
sx = d108 / 108.0
# Determine sy: for render orthographic-ish, sy should be ~sx adjusted by perspective. Check LOTES body X length measured along u (independent of sy!) and along Y.
# Sample along X at fixed Y_up with sy=sx and check lengths; also estimate perspective scale gradient along Y by comparing width of slot top bar vs bottom bar along X!
X, Y = coord_maps(it_rgb.shape, mid, u, w_up, sx, sx)
gray = it_rgb.mean(axis=2)
neutral = (B - R < 18)
# LOTES body: find left/right X extent of black body above black front bar. Let's compute for rows Y in [10..35] the X min/max where dark & neutral sustained
print('=== IT07 (sx = %.3f px/mm) X extents of dark neutral features at Y_up (mm, sy=sx assumed) ===' % sx)
for ymm in [-10, -5, 0, 5, 10, 15, 20, 25, 30, 35]:
    sel = (np.abs(Y - ymm) < 1.0) & (X > -70) & (X < 70) & (gray < 90) & neutral
    xv = X[sel]
    # histogram X in 0.5mm bins -> find continuous occupied fraction per bin
    bins = np.arange(-70, 70.5, 1.0)
    occ = []
    for b in bins:
        m = (X >= b) & (X < b + 1) & (np.abs(Y - ymm) < 1.0)
        if m.sum() > 0:
            occ.append((b + 0.5, float(((gray[m] < 100) & neutral[m]).mean())))
    # runs of bins with occ > 0.6
    on = [v > 0.6 for _, v in occ]
    runs = []
    st = None
    for i, v in enumerate(on):
        if v and st is None: st = i
        if (not v or i == len(on) - 1) and st is not None:
            e = i if not v else i + 1
            if bins[e - 1] - bins[st] >= 2.0:
                runs.append((round(float(bins[st]), 1), round(float(bins[e - 1]), 1)))
            st = None
    print(f'  Y~{ymm:3d}mm runs X: {runs}')

make_ruler(it_im, mid, u, w_up, sx, sx, (-68, 68, -14, 38), '_ruler2_it07.png', 10, 5)

# ---------- SM3 upright ----------
sm = Image.open(base / '_smzdm_hi_3.jpg').rotate(-90, expand=True)
sm_rgb = np.array(sm.convert('RGB')).astype(float)
rR, rG, rB = sm_rgb[:, :, 0], sm_rgb[:, :, 1], sm_rgb[:, :, 2]
sg = (rR - rB > 45) & (rR > 80)
mL = sg.copy(); mL[:680] = False; mL[830:] = False; mL[:, :150] = False; mL[:, 360:] = False
mR = sg.copy(); mR[:680] = False; mR[830:] = False; mR[:, :1200] = False; mR[:, 1360:] = False
yL, xL = np.where(mL); yR, xR = np.where(mR)
scL = np.array([xL.mean(), yL.mean()]); scR = np.array([xR.mean(), yR.mean()])
sd = np.linalg.norm(scR - scL); su = (scR - scL) / sd; sw = np.array([su[1], -su[0]])
smid = (scL + scR) / 2; ssx = sd / 108.0
print('\nSM3 ssx =', round(ssx, 3), 'su=', np.round(su, 4), 'sw=', np.round(sw, 4))
X, Y = coord_maps(sm_rgb.shape, smid, su, sw, ssx, ssx)
sgray = sm_rgb.mean(axis=2)
sneutral = (rB - rR < 22)  # exclude blue fabric

# Find LOTES black body left/right boundaries along X at various Y_up (use body dark + neutral occupancy > 0.6 per 1mm bin)
print('=== SM3 dark neutral X occupancy runs (Y_up in mm with sy=ssx) ===')
for ymm in [-20, -15, -10, -5, 0, 5, 10, 15, 20, 25, 30, 35, 40]:
    bins = np.arange(-70, 71, 1.0)
    occ = []
    for b in bins:
        m = (X >= b) & (X < b + 1) & (np.abs(Y - ymm) < 1.0)
        occ.append(float(((sgray[m] < 90) & sneutral[m]).mean()) if m.sum() > 0 else 0.0)
    on = [v > 0.55 for v in occ]
    runs = []
    st = None
    for i, v in enumerate(on):
        if v and st is None: st = i
        if (not v or i == len(on) - 1) and st is not None:
            e = i if not v else i + 1
            if bins[e - 1] - bins[st] >= 2.0:
                runs.append((round(float(bins[st]), 1), round(float(bins[e - 1]), 1)))
            st = None
    print(f'  Y~{ymm:3d}mm runs X: {runs}')

# Measure vertical profile at X=0 (center) in mm along Y_up: print mean brightness and color for Y from -30 to +50 every 1mm at X in [-1,1]
prof = []
for ymm in range(-30, 52):
    m = (np.abs(X) < 1.0) & (np.abs(Y - ymm) < 0.6)
    prof.append(f'{ymm}:{sgray[m].mean():.0f}/{(rB[m]-rR[m]).mean():.0f}')
print('SM3 center X=0 Y profile (Y_mm: gray/B-R):')
print(' '.join(prof))

make_ruler(sm, smid, su, sw, ssx, ssx, (-68, 68, -22, 42), '_ruler2_sm3.png', 10, 5)

# Screw centers on front bar: bar is in Y range around bottom (find from profile). Print 2D local bright spot map in bar Y band to locate screws.
# We'll print ASCII map of bar region X=-60..60 (2mm per char) vs Y=-20..15 (1mm per row) where '#' = dark (<60), '+' = mid (60-110), '.' = bright (>110)
print('\nSM3 bottom ASCII (X -60..60 step 2mm, Y rows -18..22 step 2mm):')
for ymm in range(-18, 23, 2):
    row = f'{ymm:3d} '
    for xmm in np.arange(-60, 61, 2):
        m = (np.abs(X - xmm) < 1.1) & (np.abs(Y - ymm) < 1.1)
        gm = sgray[m].mean()
        row += '#' if gm < 55 else ('+' if gm < 95 else '.')
    print(row)
