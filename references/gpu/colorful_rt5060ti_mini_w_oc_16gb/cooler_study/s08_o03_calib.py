import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font, draw_mm_view, fit_finger_peaks

im = load_rel("official/official_03.jpg")
g = np.asarray(im.convert("L"), dtype=float)
arr = np.asarray(im, dtype=float)

# Check where gold strip ends vertically
for y in range(904, 920):
    print(f"o03 y={y}: mean x410..440={g[y,410:440].mean():.1f} std={g[y,410:440].std():.1f}, x500..700={g[y,500:700].mean():.1f} std={g[y,500:700].std():.1f}")

best = None
for p in np.linspace(4.25, 4.40, 61):
    for b0 in np.linspace(398, 404, 49):
        m, b, rms, xs, ns = fit_finger_peaks(g, (898, 907), b0, p, win=2)
        if best is None or rms < best[0]:
            best = (rms, m, b, xs, ns)
rms, m, b, xs, ns = best
print(f"o03 lattice best: m={m:.5f} px/mm, pin1 b={b:.3f} px, RMS={rms:.3f}px ({rms/m:.3f}mm)")

# Finger bottom y per column in x=396..440 and 460..755: gold mean ~162, below finger is bg/white? check crossing from >140 to <120
ybs, xbs = [], []
for x in list(range(397, 440)) + list(range(460, 755)):
    col = g[896:925, x]
    # find last y in contiguous gold band starting near 898..903 with g > 120
    idx = np.where(col > 120)[0]
    if len(idx) == 0: continue
    # take contiguous segment containing y=900 (i=4)
    # find segment bounds around i=4 if col[4]>120
    if col[4] <= 120: continue
    lo = 4
    while lo > 0 and col[lo-1] > 120: lo -= 1
    hi = 4
    while hi < len(col)-1 and col[hi+1] > 120: hi += 1
    # subpixel downward crossing between hi and hi+1
    y0 = 896 + hi
    frac = (g[y0, x] - 120) / max(1.0, g[y0, x] - g[y0+1, x])
    ybs.append(y0 + frac); xbs.append(x)
ybs = np.array(ybs); xbs = np.array(xbs)
mb_y, bb_y = np.polyfit(xbs, ybs, 1)
print(f"o03 finger bottom line: y = {mb_y:.6f}*x + {bb_y:.3f}, median={np.median(ybs):.2f}, std={ybs.std():.2f}, n={len(ybs)}")

# Tongue left & right edges on o03 at y=898..905
R, G, B = arr[:,:,0], arr[:,:,1], arr[:,:,2]
gold_o = (R - B > 25) & (g > 120)
rg = gold_o[898:905, :].mean(axis=0) > 0.5
xs_g = np.where(rg[370:800])[0] + 370
# segments
segs = []
s = xs_g[0]; prev = xs_g[0]
for x in xs_g[1:]:
    if x > prev + 3:
        segs.append((s, prev)); s = x
    prev = x
segs.append((s, prev))
print("o03 gold segments:", segs)
# Expected: tongue left X=44.48 (left edge of seg1), tongue right X=128.78 (right edge of last seg)
x_tl = segs[0][0] - 0.5
x_tr = segs[-1][1] + 0.5
m_span = (x_tr - x_tl) / 84.30
print(f"o03 tongue span {x_tl}..{x_tr} = {x_tr-x_tl:.1f}px -> m_span={m_span:.5f} px/mm (lattice m={m:.5f})")
# Use lattice m and b for X (pin1 center X=45.13): check tongue left X under (m,b):
print(f"Check with (m,b): tongue left X = {(x_tl - b)/m + 45.13:.2f} (expect 44.48), tongue right X = {(x_tr - b)/m + 45.13:.2f} (expect 128.78)")
# Fit combined (m, x_pin1) minimizing error on pin1 X=45.13 from lattice b AND tongue edges 44.48/128.78:
# weighted least squares on 3 linear observations
# obs1: b = x_pin1 (weight high from 82 contacts) -> x_pin1 = b
# obs2: x_tl = x_pin1 - 0.65*m
# obs3: x_tr = x_pin1 + 83.65*m
A = np.array([[0, 1], [-0.65, 1], [83.65, 1]], dtype=float)
y_obs = np.array([x_tl, x_tl, x_tr]) # wrong setup; build properly below
# unknowns (m, x_pin1): x_tl = x_pin1 - 0.65 m ; x_tr = x_pin1 + 83.65 m ; b = x_pin1
A = np.array([[-0.65, 1.0], [83.65, 1.0], [0.0, 1.0]])
y_obs = np.array([x_tl, x_tr, b])
sol, _, _, _ = np.linalg.lstsq(A, y_obs, rcond=None)
m_c, b_c = sol
print(f"Combined (tongue ends + pin1): m={m_c:.5f}, x_pin1={b_c:.3f}, predicted x_tl={b_c-0.65*m_c:.2f} (obs {x_tl}), x_tr={b_c+83.65*m_c:.2f} (obs {x_tr}), X of pin1 check")

# Use pure lattice (m, b) since 82 contacts RMS is tiny; compare both later
y0_o = mb_y * b + bb_y  # finger bottom at pin1 x position
print(f"y0 at pin1 = {y0_o:.3f} (Y=0 reference)")

def make_maps(mm_x, bb_x, yy0, slope_y=0.0):
    # allow slight tilt correction in Y: Y = (y0(x) - y)/mm_x
    def x_to_mm(x): return (x - bb_x)/mm_x + 45.13
    def y_to_mm_at(x, y): return (yy0 + slope_y*(x - bb_x) - y)/mm_x
    def mm_to_x(X): return bb_x + (X - 45.13)*mm_x
    def mm_to_y(Y): return yy0 - Y*mm_x  # approximate ignoring small slope for grid draw; use exact via closure below
    return x_to_mm, y_to_mm_at, mm_to_x, mm_to_y

# For draw_mm_view which expects y_to_mm(y), mm_to_y(Y) independent of x, check slope magnitude first
print(f"slope in mm over 180mm width: {mb_y*180*m:.2f} px over {180*m:.0f}px")

# Let's deskew image first if slope is non-negligible so orthographic mm grid is exact!
from PIL import Image as PILImage
angle_deg = np.degrees(np.arctan(mb_y))
print(f"o03 finger bottom angle deg = {angle_deg:.4f}")
im_rot = im.rotate(angle_deg, resample=PILImage.Resampling.BICUBIC, center=(b, y0_o), fillcolor=(238,238,238))
g_rot = np.asarray(im_rot.convert("L"), dtype=float)
# after rotation by angle_deg around (b, y0_o) (PIL rotate positive = counter-clockwise): check new y of bottom line:
# easier: recompute bottom y in rotated image at b and b+300:
def bot_at(gg, x):
    col = gg[880:940, int(x)]
    # find crossing from gold (>120) to below (<100) after 890
    for i in range(15, len(col)-1):
        if col[i] > 115 and col[i+1] < 95:
            return 880 + i + (col[i]-105)/(col[i]-col[i+1])
    return None
y0r1 = bot_at(g_rot, b)
y0r2 = bot_at(g_rot, b+300)
print(f"after rotate {angle_deg:.4f} deg: y0(b)={y0r1}, y0(b+300)={y0r2}")
# Actually if original line has slope mb_y (y increases downward to right if mb_y>0), to make horizontal rotate clockwise by angle_deg -> PIL rotate(-angle_deg)? Let's test both signs quickly
for sgn in (1, -1):
    imt = im.rotate(sgn*angle_deg, resample=PILImage.Resampling.BICUBIC, center=(b, y0_o), fillcolor=(238,238,238))
    gt = np.asarray(imt.convert("L"), dtype=float)
    print(f"  sgn={sgn}: y0(b)={bot_at(gt,b):.3f}, y0(b+300)={bot_at(gt,b+300):.3f}")

im_r = im.rotate(-angle_deg, resample=PILImage.Resampling.BICUBIC, center=(b, y0_o), fillcolor=(238,238,238))
gr = np.asarray(im_r.convert("L"), dtype=float)
# Check slope of rotated
y_a, y_b2 = bot_at(gr, b), bot_at(gr, b+300)
print(f"chosen im_r: y0(b)={y_a:.3f}, y0(b+300)={y_b2:.3f}")

def x_to_mm(x): return (x - b)/m + 45.13
def y_to_mm(y): return (y0_o - y)/m
def mm_to_x(X): return b + (X - 45.13)*m
def mm_to_y(Y): return y0_o - Y*m

def extra(d, tr, f):
    d.line([tr(mm_to_x(0), mm_to_y(-20)), tr(mm_to_x(0), mm_to_y(150))], fill=(255,0,0), width=3)
    d.line([tr(mm_to_x(-20), mm_to_y(0)), tr(mm_to_x(195), mm_to_y(0))], fill=(255,0,0), width=3)

# Save deskewed crop with mm grid
# save deskewed full top card to cooler_study for reuse
save_cs(im_r, "o03_deskew.jpg", quality=96)
from cs_util import CS
# draw grid on im_r directly
im_g = im_r.crop((160, 360, 1010, 960))
sc = 1.5
im_g = im_g.resize((int(im_g.width*sc), int(im_g.height*sc)), PILImage.Resampling.LANCZOS)
d = ImageDraw.Draw(im_g)
fnt = font(13)
ox, oy = 160, 360
def tr(x, y): return ((x-ox)*sc, (y-oy)*sc)
for X in range(-20, 201, 5):
    major = (X % 10 == 0)
    col = (255, 40, 40) if X % 50 == 0 else ((0, 220, 255) if major else (0, 140, 170))
    d.line([tr(mm_to_x(X), mm_to_y(-10)), tr(mm_to_x(X), mm_to_y(145))], fill=col, width=1 if not major else 2)
    if major:
        d.text((tr(mm_to_x(X), mm_to_y(140))[0]-10, 4), f"{X}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
for Y in range(-10, 146, 5):
    major = (Y % 10 == 0)
    col = (255, 40, 40) if Y == 0 else ((0, 220, 255) if major else (0, 140, 170))
    d.line([tr(mm_to_x(-15), mm_to_y(Y)), tr(mm_to_x(195), mm_to_y(Y))], fill=col, width=1 if not major else 2)
    if major:
        d.text((2, tr(mm_to_x(-15), mm_to_y(Y))[1]-7), f"{Y}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
save_cs(im_g, "verify/o03_deskew_mm_grid.png")

# Measure shroud outer edges in deskewed image using clean gradients
# Print edge profiles in mm coordinates
for Xmm in [5, 20, 50, 150, 170, 174]:
    xp = int(round(mm_to_x(Xmm)))
    col = gr[360:920, xp]
    # top edge: transition to white shroud around y~385? print min gradient positions
    grad = np.diff(col)
    top_cands = [(360+i, round(grad[i],1), round(col[i],0), round(col[i+1],0)) for i in range(10, 60) if abs(grad[i]) > 8]
    print(f"X={Xmm} top region edges:", top_cands[:8])

json.dump({"m": float(m), "b": float(b), "y0_o": float(y0_o), "angle_deg": float(angle_deg)},
          open("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/cooler_study/o03_calib.json", "w"), indent=2)
