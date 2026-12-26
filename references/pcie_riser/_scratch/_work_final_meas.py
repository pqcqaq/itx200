import json, struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

base = Path('references/pcie_riser')
FONT = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 16)

sm = Image.open(base / '_smzdm_hi_3.jpg').rotate(-90, expand=True)
a = np.array(sm.convert('RGB')).astype(float)
R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
gold = (R - B > 45) & (R > 80)
mL = gold.copy(); mL[:680] = False; mL[830:] = False; mL[:, :150] = False; mL[:, 360:] = False
mR = gold.copy(); mR[:680] = False; mR[830:] = False; mR[:, :1200] = False; mR[:, 1360:] = False
yL, xL = np.where(mL); yR, xR = np.where(mR)
cL = np.array([xL.mean(), yL.mean()]); cR = np.array([xR.mean(), yR.mean()])
d108 = np.linalg.norm(cR - cL); u = (cR - cL) / d108; w = np.array([u[1], -u[0]]); mid = (cL + cR) / 2; s = d108 / 108.0

# Ribbon intervals measured cleanly before: (350,495), (525,778), (799,1060)
rb = [(350, 495), (525, 778), (799, 1060)]
print('SM3 ribbon widths at s (mm) and strand pitch via direct np.correlate:')
for idx, (x0, x1) in enumerate(rb):
    wmm = (np.array([x1 - x0, 0.0]) @ u) / s
    sub = a[160:440, x0 + 8:x1 - 8].mean(axis=2)
    prof = sub.mean(axis=0)
    prof = prof - prof.mean()
    ac = np.correlate(prof, prof, mode='full')[len(prof) - 1:]
    ac = ac / ac[0]
    # find peaks in lag range 4..20 px (approx 0.4..2.2mm)
    peaks = []
    for l in range(4, min(22, len(ac) - 2)):
        if ac[l] >= ac[l - 1] and ac[l] >= ac[l + 1]:
            peaks.append((l, round(float(ac[l]), 3)))
    peaks.sort(key=lambda p: -p[1])
    # convert top distinct peaks to mm assuming scale s
    top = []
    for l, sc in peaks:
        if all(abs(l - t[0]) > 2 for t in top):
            # subpixel refine
            y0, y1, y2 = ac[l - 1], ac[l], ac[l + 1]
            den = y0 - 2 * y1 + y2
            dl = 0.5 * (y0 - y2) / den if abs(den) > 1e-9 else 0.0
            lp = l + dl
            top.append((round(lp, 2), round(lp / s, 3), round(float(sc), 3)))
        if len(top) >= 3:
            break
    print(f'Ribbon {idx+1} px {x0}..{x1} width_mm={wmm:.2f}, top pitch peaks (px, mm_at_s, ac)={top}')
    if top:
        # strands estimate using strongest peak in physically plausible range (0.5..1.5mm -> px 4.6..14)
        cand = [t for t in top if 0.45 <= t[1] <= 1.6]
        use = cand[0] if cand else top[0]
        print(f'   using pitch {use[1]}mm -> est strands = {wmm/use[1]:.1f}')
    # save horizontally stretched strip at y=220..300 to count wires visually (3x horizontal upscale)
    strip = sm.crop((x0, 180, x1, 320))
    sw = (x1 - x0) * 4
    strip = strip.resize((sw, 560), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(strip)
    # draw ruler ticks along bottom every 10 original px
    for xx in range(x0 - (x0 % 10) + 10, x1, 10):
        px = (xx - x0) * 4
        d.line([(px, 540), (px, 560)], fill='red', width=2)
        d.text((px - 8, 518), str(xx), fill='red', font=FONT)
    d.text((6, 6), f'Ribbon {idx+1} original x {x0}..{x1} (4x horizontal stretch; ticks every 10 orig px)', fill='yellow', font=FONT)
    strip.save(base / f'_wire_strip_r{idx+1}.png')

# Bottom black bar 5mm ruler crop
def bar_ruler():
    # find pixel bbox of X in [-58,58], Y in [-14,2] mm
    pts = [mid + u * (xmm * s) + w * (ymm * s) for xmm in (-58, 58) for ymm in (-14, 2)]
    cx0, cy0 = int(min(p[0] for p in pts)) - 5, int(min(p[1] for p in pts)) - 5
    cx1, cy1 = int(max(p[0] for p in pts)) + 5, int(max(p[1] for p in pts)) + 5
    c = sm.crop((cx0, cy0, cx1, cy1)).convert('RGB')
    lp, tp, rp, bp = 20, 20, 20, 45
    cv = Image.new('RGB', (lp + c.width + rp, tp + c.height + bp), 'white')
    cv.paste(c, (lp, tp))
    d = ImageDraw.Draw(cv)
    for xmm in range(-55, 56, 5):
        p = mid + u * (xmm * s) + w * (-14 * s)
        px = lp + p[0] - cx0
        col = (255, 0, 0) if xmm == 0 else ((0, 180, 0) if xmm % 10 == 0 else (255, 170, 0))
        d.line([(px, tp), (px, tp + c.height)], fill=col, width=1)
        txt = str(xmm)
        tw = d.textlength(txt, font=FONT)
        d.text((px - tw / 2, tp + c.height + 8), txt, fill=col, font=FONT)
    cv.save(base / '_sm3_bar_5mm_ruler.png')
bar_ruler()

# Bottom PCB/ear outer extents from dark PCB under slot: print X min/max of non-fabric pixels at several Y_mm
H, W = R.shape
yy, xx = np.mgrid[0:H, 0:W]
Xm = ((xx - mid[0]) * u[0] + (yy - mid[1]) * u[1]) / s
Ym = ((xx - mid[0]) * w[0] + (yy - mid[1]) * w[1]) / s
gray = a.mean(axis=2)
# fabric chroma B-R>18 & bright>55 -> object is NOT fabric
is_obj = ~((B - R > 18) & (gray > 52))
for y0 in [-12, -10, -8, -6, -4, -2, 0, 2, 4, 6, 8]:
    sel = (np.abs(Ym - y0) < 1.0) & (Xm > -70) & (Xm < 70) & is_obj
    xv = Xm[sel]
    if len(xv) > 0:
        print(f'SM3 non-fabric object X range at Y={y0}mm: [{np.percentile(xv,0.5):.2f}, {np.percentile(xv,99.5):.2f}] mm (span={np.percentile(xv,99.5)-np.percentile(xv,0.5):.2f}mm)')

# ---------- 2. LOTES AAA-PCI-014 key position along X ----------
tmp = base / '_fc_tmp'
info = json.loads((tmp / 'TS_named.json').read_text(encoding='utf-8'))
raw = (tmp / 'TS_named.mesh').read_bytes()
pos = 0; nobj = struct.unpack_from('<I', raw, pos)[0]; pos += 4
body = []
for idx in range(nobj):
    llen = struct.unpack_from('<I', raw, pos)[0]; pos += 4
    lbl = raw[pos:pos + llen].decode('utf-8', errors='replace'); pos += llen
    nv, nt = struct.unpack_from('<II', raw, pos); pos += 8
    V = np.frombuffer(raw, dtype='<f4', count=nv * 3, offset=pos).reshape(nv, 3).astype(np.float64); pos += nv * 12
    T = np.frombuffer(raw, dtype='<u4', count=nt * 3, offset=pos).reshape(nt, 3).astype(np.int32); pos += nt * 12
    if 'Lotes' in lbl and 'AAA-PCI' in lbl and info[idx]['dims'][0] > 50:
        body.append(V[T])
Btris = np.vstack(body)

def z_solid_intervals(x0, y0):
    zs = []
    for tri in Btris:
        x1, y1 = tri[0, 0], tri[0, 1]; x2, y2 = tri[1, 0], tri[1, 1]; x3, y3 = tri[2, 0], tri[2, 1]
        den = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
        if abs(den) < 1e-12:
            continue
        l1 = ((y2 - y3) * (x0 - x3) + (x3 - x2) * (y0 - y3)) / den
        l2 = ((y3 - y1) * (x0 - x3) + (x1 - x3) * (y0 - y3)) / den
        l3 = 1 - l1 - l2
        if l1 >= -1e-6 and l2 >= -1e-6 and l3 >= -1e-6:
            zs.append(l1 * tri[0, 2] + l2 * tri[1, 2] + l3 * tri[2, 2])
    zs = sorted(zs)
    out = []
    for z in zs:
        if not out or abs(z - out[-1]) > 1e-3:
            out.append(z)
    iv = []
    for k in range(0, len(out) - 1, 2):
        if out[k + 1] - out[k] > 0.05:
            iv.append((round(out[k], 2), round(out[k + 1], 2)))
    return iv

print('\nLOTE key bridge scan at mouth Y=-51mm (normal cavity free band approx Z in [-1.4,0.1]):')
blocked_x = []
for x0 in np.arange(-44, 44.5, 1.0):
    iv = z_solid_intervals(x0, -51.0)
    solid_cav = [(a, b) for a, b in iv if b > -1.2 and a < 0.0]
    if solid_cav:
        blocked_x.append(round(float(x0), 1))
print('X positions (mm in TS coords, body spans -44.5..+44.5) where mouth cavity is blocked by key/rib:', blocked_x)
# Also find contact pin X positions from LOTE_PINS solids centers to locate pin 1..11 vs 12..82 relative to key bridge
pin_xs = sorted(set(round(o['center'][0], 2) for o in info if 'Lotes' in o['label'] and o['dims'][0] < 2))
print('LOTE pin solid center X values (first 30):', pin_xs[:30])
print('LOTE pin X min/max', min(pin_xs) if pin_xs else None, max(pin_xs) if pin_xs else None, 'count unique', len(pin_xs))

# ---------- 3. IT07 top 95 cover/tab/gold measurements ----------
it_im = Image.open(base / '_amzimg_it_ds_07.jpg')
it_rgb = np.array(it_im.convert('RGB')).astype(float)
g07 = it_rgb.mean(axis=2)
p1 = np.array([615.0, 96.2]); p2 = np.array([1181.2, 178.3])
u95 = (p2 - p1) / np.linalg.norm(p2 - p1); s95 = np.linalg.norm(p2 - p1) / 95.0
n95 = np.array([-u95[1], u95[0]])  # points down toward cover

print('\nIT07 top s95 px/mm =', round(s95, 4), 'u95 angle =', round(float(np.degrees(np.arctan2(u95[1], u95[0]))), 2))
for off_px in [80, 100, 115, 130, 145]:
    ss = np.arange(-20, 120, 0.2)
    pts = p1[None, :] + (ss[:, None] * s95) * u95[None, :] + off_px * n95[None, :]
    xi = np.clip(np.round(pts[:, 0]).astype(int), 0, g07.shape[1] - 1)
    yi = np.clip(np.round(pts[:, 1]).astype(int), 0, g07.shape[0] - 1)
    vals = g07[yi, xi]
    dark = vals < 90
    runs = []; st = None
    for i, v in enumerate(dark):
        if v and st is None:
            st = i
        if (not v or i == len(dark) - 1) and st is not None:
            e = i if not v else i + 1
            if ss[e - 1] - ss[st] >= 1.0:
                runs.append((round(float(ss[st]), 1), round(float(ss[e - 1]), 1)))
            st = None
    print(f'IT07 top dark runs at perp offset {off_px}px (mm rel to 95 left tick):', runs)

goldf = (it_rgb[:, :, 0] - it_rgb[:, :, 2] > 40) & (it_rgb[:, :, 0] > 130)
for off_px in [130, 145, 160, 175]:
    ss = np.arange(-20, 120, 0.2)
    pts = p1[None, :] + (ss[:, None] * s95) * u95[None, :] + off_px * n95[None, :]
    xi = np.clip(np.round(pts[:, 0]).astype(int), 0, g07.shape[1] - 1)
    yi = np.clip(np.round(pts[:, 1]).astype(int), 0, g07.shape[0] - 1)
    gm = goldf[yi, xi]
    idxs = np.where(gm)[0]
    runs = []
    if len(idxs):
        st = pr = idxs[0]
        for j in idxs[1:]:
            if j <= pr + 3:
                pr = j
            else:
                if ss[pr] - ss[st] > 1.0:
                    runs.append((round(float(ss[st]), 1), round(float(ss[pr]), 1)))
                st = pr = j
        if ss[pr] - ss[st] > 1.0:
            runs.append((round(float(ss[st]), 1), round(float(ss[pr]), 1)))
    print(f'IT07 gold finger runs at off {off_px}px (mm rel 95 left tick):', runs)
