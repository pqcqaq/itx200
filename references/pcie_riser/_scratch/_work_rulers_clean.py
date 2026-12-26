from PIL import Image, ImageDraw, ImageFont
import numpy as np
from pathlib import Path

base = Path('references/pcie_riser')
FONT = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 16)

def make_ruler(im, mid, u, w_up, sx, sy, mm_box, out, x_step=10, y_step=5):
    xmin, xmax, ymin, ymax = mm_box
    corners = [mid + u*(x*sx) + w_up*(y*sy) for x in (xmin, xmax) for y in (ymin, ymax)]
    cx0 = int(min(p[0] for p in corners)) - 10
    cx1 = int(max(p[0] for p in corners)) + 10
    cy0 = int(min(p[1] for p in corners)) - 10
    cy1 = int(max(p[1] for p in corners)) + 10
    c = im.crop((cx0, cy0, cx1, cy1)).convert('RGB')
    lp, tp, rp, bp = 20, 20, 85, 45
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
            ytop = max(tp, ptop[1]); ybot = min(tp + c.height, pbot[1])
            col = (235, 0, 0) if xmm == 0 else (0, 165, 0)
            d.line([(ptop[0], ytop), (ptop[0], ybot)], fill=col, width=1)
            # dashed extension to bottom margin: draw small tick at bottom border
            by = tp + c.height + 8
            d.line([(ptop[0], by - 6), (ptop[0], by)], fill=col, width=2)
            txt = str(xmm)
            tw = d.textlength(txt, font=FONT)
            d.text((ptop[0] - tw/2, by + 4), txt, fill=col, font=FONT)
    for ymm in range(ymin, ymax + 1):
        if ymm % y_step == 0:
            pL = toc(xmin, ymm); pR = toc(xmax, ymm)
            if (tp <= pL[1] <= tp + c.height):
                xL = max(lp, pL[0]); xR = min(lp + c.width, pR[0])
                d.line([(xL, pL[1]), (xR, pL[1])], fill=(0, 175, 235), width=1)
                # tick on far right border separated from text
                d.line([(lp + c.width, pL[1]), (lp + c.width + 4, pL[1])], fill=(0, 120, 200), width=2)
                txt = str(ymm)
                d.text((lp + c.width + 16, pL[1] - 9), txt, fill=(0, 80, 170), font=FONT)
    canvas.save(base / out)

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
make_ruler(it_im, mid, u, w_up, sx, sx, (-68, 68, -14, 38), '_ruler3_it07.png', 10, 5)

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
make_ruler(sm, smid, su, sw, ssx, ssx, (-68, 68, -22, 42), '_ruler3_sm3.png', 10, 5)
print('saved clean rulers')
