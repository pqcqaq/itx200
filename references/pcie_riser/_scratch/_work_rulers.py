from PIL import Image, ImageDraw
import numpy as np
from pathlib import Path

base = Path('references/pcie_riser')

def ruler_overlay(im, mid, u, w_up, sx, sy, crop_box, out, x_min, x_max, y_min, y_max, x_step=10, y_step=5):
    x0, y0, x1, y1 = crop_box
    c = im.crop(crop_box).convert('RGB')
    left_pad, top_pad, right_pad, bot_pad = 20, 20, 60, 45
    canvas = Image.new('RGB', (left_pad + c.width + right_pad, top_pad + c.height + bot_pad), 'white')
    canvas.paste(c, (left_pad, top_pad))
    d = ImageDraw.Draw(canvas)
    # helper maps mm coords to canvas coords
    def to_can(xmm, ymm):
        p = mid + u * (xmm * sx) + w_up * (ymm * sy)
        return (left_pad + p[0] - x0, top_pad + p[1] - y0)
    for xmm in range(x_min, x_max + 1, 5):
        # draw minor tick for 5mm, line only for multiples of x_step
        p_bot = to_can(xmm, y_min)
        if xmm % x_step == 0:
            col = (255, 0, 0) if xmm == 0 else (0, 175, 0)
            p_top = to_can(xmm, y_max)
            d.line([p_top, p_bot], fill=col, width=1)
            d.line([p_bot, (p_bot[0], left_pad and (top_pad + c.height + 8))], fill=col, width=2)
            d.text((p_bot[0] - 10, top_pad + c.height + 12), str(xmm), fill=(200, 0, 0) if xmm == 0 else (0, 100, 0))
        else:
            d.line([p_bot, (p_bot[0], top_pad + c.height + 5)], fill=(120, 120, 120), width=1)
    for ymm in range(y_min, y_max + 1, y_step):
        pL = to_can(x_min, ymm)
        pR = to_can(x_max, ymm)
        d.line([pL, pR], fill=(0, 160, 235), width=1)
        d.line([pR, (left_pad + c.width + 6, pR[1])], fill=(0, 120, 200), width=2)
        d.text((left_pad + c.width + 8, pR[1] - 6), str(ymm), fill=(0, 90, 180))
    canvas.save(base / out)

# IT07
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
ruler_overlay(it_im, mid, u, w_up, sx, sx, (150, 1040, 1040, 1380), '_ruler_it07_bot.png', -70, 70, 10, -15, 40, 5)

# SM3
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
ruler_overlay(sm, smid, su, sw, ssx, ssx, (180, 580, 1340, 870), '_ruler_sm3_bot.png', -70, 70, 10, -20, 45, 5)

# IT07 80mm region ASCII profile along row y=730..745
gray = np.array(it_im.convert('L')).astype(float)
# Project x positions along u80 onto 80-dim axis in mm (p1=(518.9,713.4), u80 angle 9.5deg)
p1 = np.array([518.9, 713.4]); p2 = np.array([914.5, 779.6])
u80 = (p2 - p1) / np.linalg.norm(p2 - p1)
s80 = np.linalg.norm(p2 - p1) / 80.0
# sample along line parallel to 80 shifted up by 50 px perpendicular (into bundles) at s from -10 to 90 mm
u_perp = np.array([u80[1], -u80[0]])
ss_mm = np.arange(-12, 92, 0.5)
# compute local std along perpendicular direction at each point (window -6..+6 px perpendicular to 80)
vals = []
means = []
for smm in ss_mm:
    base_pt = p1 + (smm * s80) * u80 + 40.0 * u_perp
    perp_vals = []
    for d in np.linspace(-5, 5, 11):
        q = base_pt + d * u_perp
        x, y = int(round(q[0])), int(round(q[1]))
        perp_vals.append(gray[y, x])
    perp_vals = np.array(perp_vals)
    vals.append(perp_vals.std())
    means.append(perp_vals.mean())
vals = np.array(vals); means = np.array(means)
# print compact table every 1mm of std so we see bundle windows (high std = fine strand texture)
print('80-axis position mm -> texture std (every 1mm from -10 to 90):')
line1 = []
line2 = []
for smm, v, m in zip(ss_mm, vals, means):
    if abs(smm - round(smm)) < 0.1 and int(round(smm)) % 1 == 0 and int(round(smm)) % 2 == 0:
        line1.append(f'{int(round(smm)):3d}:{v:4.1f}')
print(' '.join(line1))

# Also ASCII map of 80 region along u80 at 1 char per 1mm (80 chars wide), rows offset perp 15..65px step 5px
print('ASCII texture std map (rows perp offset px, cols mm -10..90 step 2mm):')
hdr = '      ' + ''.join(f'{int(m):4d}' for m in np.arange(-10, 92, 4))
print(hdr)
for off in range(10, 75, 6):
    row = f'{off:3d}px '
    for smm in np.arange(-10, 92, 4):
        bp = p1 + (smm * s80) * u80 + off * u_perp
        pv = []
        for d in np.linspace(-5, 5, 9):
            q = bp + d * u_perp
            pv.append(gray[int(round(q[1])), int(round(q[0]))])
        s = np.std(pv)
        ch = '#' if s > 18 else ('+' if s > 10 else '.')
        row += ch + '   '
    print(row)
