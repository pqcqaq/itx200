import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, font, draw_annots

# --- 1) official_03 finger lattice & shroud bridge ---
imo = load("official/official_03.jpg")
go = np.asarray(imo.convert("L"), dtype=float)
# finger gold rows y=900..912 (vertical stripe region from earlier o03_finger_left: stripes y=898..912)
prof = go[900:911, :].mean(axis=0)
# find gold x extent via R-B
arro = np.asarray(imo, dtype=float)
rb = arro[:,:,0]-arro[:,:,2]
cols_gold = np.where(rb[900:912, :].mean(axis=0) > 20)[0]
cols_gold = cols_gold[(cols_gold>350)&(cols_gold<800)]
print("o03 gold columns range:", cols_gold.min(), cols_gold.max())
# detect contact bright peaks in long segment x=455..750 with pitch ~4.31
# FFT on long segment
seg = prof[460:745]
hp = seg - np.convolve(seg, np.ones(21)/21, mode='same')
spec = np.abs(np.fft.rfft(hp*np.hanning(len(hp)), n=32768))
freqs = np.fft.rfftfreq(32768, d=1.0)
m = (freqs>0.19)&(freqs<0.28)
pk = np.argmax(spec*m)
p_o = 1.0/freqs[pk]
print(f"o03 long segment FFT pitch = {p_o:.5f} px (-> scale px/mm if 1.0mm pitch)")
# Refine via lattice min/maxima regression: contacts are bright peaks
ns = np.arange(int(np.ceil((455)/p_o)), int(np.floor(752/p_o)))
# find local phase near x=460
best=None
for ph in np.linspace(0,p_o,100,endpoint=False):
    xs = ph + np.arange(100,200)*p_o
    xs = xs[(xs>455)&(xs<752)]
    v = np.interp(xs, np.arange(len(prof)), prof)
    if best is None or np.sum(v)>best[0]: best=(np.sum(v), ph)
ph0 = best[1]
n_list = np.arange(int(np.ceil((455-ph0)/p_o)), int(np.floor((752-ph0)/p_o)))
centers=[]
for n in n_list:
    cx = ph0+n*p_o
    lo,hi = int(round(cx))-2, int(round(cx))+3
    sub = prof[lo:hi]
    k = int(np.argmax(sub))
    mx=lo+k
    centers.append(mx)
centers=np.array(centers, dtype=float)
po, bo = np.polyfit(n_list, centers, 1)
res = centers - (po*np.array(n_list)+bo)
print(f"o03 refined finger pitch = {po:.4f} px/mm, n_contact_centers={len(centers)}, x_first_in_fit={centers[0]:.2f}, x_last={centers[-1]:.2f}, rms={np.std(res):.3f}px")

# Find exact gold segment edges from R-B profile along x at y=900..910:
rbprof = rb[901:910, :].mean(axis=0)
xs_gold = np.where(rbprof > 25)[0]
xs_gold = xs_gold[(xs_gold>340)&(xs_gold<800)]
# group contiguous runs (allow gap <=2px inside contacts)
groups=[]; s=xs_gold[0]; p=xs_gold[0]
for x in xs_gold[1:]:
    if x-p<=3: p=x
    else:
        groups.append((s,p)); s=x; p=x
groups.append((s,p))
print("o03 gold contact outer runs (R-B>25, gap<=3):", groups)
# Finger vertical extent (bottom Y=0): gold bottom row at x=480..700 via threshold transition to white bg
bot_ys=[]
for x in range(470, 735, 3):
    col = go[905:928, x]
    for i in range(len(col)-1):
        if col[i]>100 and col[i+1]<100: # gold ~170 -> dark bevel ~50? earlier row 918:918.5 dark 35 -> background 167 -> gold has dark bottom edge line at 918 then bg!
            pass
    # find last row where gold R-B > 25
    yy = np.where(rb[905:930, x] > 25)[0] + 905
    if len(yy): bot_ys.append(yy.max()+0.5)
print("o03 gold bottom max y median:", np.median(bot_ys), "min/max:", min(bot_ys), max(bot_ys))

# Shroud bounds from step02: left x≈197.5, right x≈978.5, top y≈387.5, bottom dark line y≈869.0
# Refine shroud left/right using outer grey line transitions: left edge at x≈197.5 (bright vertical strip 198-200), right edge x≈978.5
# Measure exact via gradient on clean y ranges y=420..840:
lxs=[]; rxs=[]
for y in range(420,840,5):
    # right edge: white panel -> grey line at 977 -> bright bg at 979
    # left edge: bg -> white frame at ~198
    lxs.append(190 + np.argmax(np.diff(go[y,190:208])) + 0.5)
    rxs.append(972 + np.argmin(np.diff(go[y,972:986])) + 0.5)
print(f"o03 shroud left edge mean x={np.mean(lxs):.2f}, right outer line mean x={np.mean(rxs):.2f}, top outer line y=388.0, bottom outer line y=869.0")
x_sh_l, x_sh_r = np.mean(lxs), np.mean(rxs)
scale_o_x = (x_sh_r - x_sh_l)/180.0
print(f"o03 shroud width px={x_sh_r-x_sh_l:.2f} -> scale_x from 180mm = {scale_o_x:.4f} px/mm (compare finger pitch {po:.4f})")

# Bridge X: global X=0 at shroud left outer edge, so any pixel x on front plane has X_mm = (x - x_sh_l)/scale_o_x
# Finger gold outer left/right in global X:
g_left_outer = groups[0][0]
# rightmost gold group end: last group end (excluding small noise groups beyond RoHS?) print groups already
g_right_outer = groups[-1][1]
print(f"o03 gold outer span X_global: left {((g_left_outer-x_sh_l)/scale_o_x):.2f} mm, right {((g_right_outer-x_sh_l)/scale_o_x):.2f} mm, span {(g_right_outer-g_left_outer)/scale_o_x:.2f} mm")

# --- 2) k_007 orthographic top view ---
im7 = load("extra/_work/raw/kool_17826/k_007.jpg")
g7 = np.asarray(im7.convert("L"), dtype=float)
# Pure black bg (<10), white shroud >180, metal bracket grey ~100-200
# Shroud white rectangle bounds: search region x=325..1020, y=305..475 where brightness >180
mask_w = g7 > 180
# shroud outer top & bottom lines from clean white frame rows: use column median across x=340..860 (avoid 8pin dark region x>865)
col_top = []
col_bot = []
for x in range(340, 860, 2):
    ys = np.where(g7[305:480, x] > 180)[0] + 305
    if len(ys) > 50:
        col_top.append(ys.min()); col_bot.append(ys.max())
print(f"\nk_007 white shroud top y median={np.median(col_top):.1f}, bottom y median={np.median(col_bot):.1f}")
# horizontal left/right bounds from rows y=320..340 and y=450..462 (solid frame strips above/below slots & text):
row_l = []
row_r = []
for y in list(range(320,335)) + list(range(452,462)):
    xs = np.where(g7[y, 320:1030] > 180)[0] + 320
    if len(xs)>100:
        row_l.append(xs.min()); row_r.append(xs.max())
x7_l, x7_r = np.median(row_l), np.median(row_r)
y7_t, y7_b = np.median(col_top), np.median(col_bot)
print(f"k_007 shroud outer bounds: x=[{x7_l:.1f}, {x7_r:.1f}] (W={x7_r-x7_l:.1f}px), y=[{y7_t:.1f}, {y7_b:.1f}] (H_Z={y7_b-y7_t:.1f}px)")
# refine with subpixel 50% crossings at half brightness (~120) between black bg (~0) and white (~230):
def cross50(vals, positions, rising=True):
    for i in range(len(vals)-1):
        if (vals[i]<120 and vals[i+1]>=120) if rising else (vals[i]>=120 and vals[i+1]<120):
            return positions[i] + (120-vals[i])/(vals[i+1]-vals[i])
    return None
xs_l2=[]; xs_r2=[]
for y in list(range(321,333))+list(range(453,461)):
    xs_l2.append(cross50(g7[y, 320:340], np.arange(320,340), True))
    xs_r2.append(cross50(g7[y, 995:1015], np.arange(995,1015), False))
ys_t2=[]; ys_b2=[]
for x in range(340, 860, 2):
    ys_t2.append(cross50(g7[308:325, x], np.arange(308,325), True))
    ys_b2.append(cross50(g7[458:476, x], np.arange(458,476), False))
xs_l2 = [v for v in xs_l2 if v is not None]
xs_r2 = [v for v in xs_r2 if v is not None]
ys_t2 = [v for v in ys_t2 if v is not None]
ys_b2 = [v for v in ys_b2 if v is not None]
print("non-None counts:", len(xs_l2), len(xs_r2), len(ys_t2), len(ys_b2))
x7_l, x7_r = (np.median(xs_l2) if xs_l2 else 330.0), (np.median(xs_r2) if xs_r2 else 1002.5)
y7_t, y7_b = (np.median(ys_t2) if ys_t2 else 316.5), (np.median(ys_b2) if ys_b2 else 465.5)
print(f"k_007 refined 50% crossings: x=[{x7_l:.2f},{x7_r:.2f}] W={x7_r-x7_l:.2f}px; y=[{y7_t:.2f},{y7_b:.2f}] Zspan={y7_b-y7_t:.2f}px")

# Z convention: Z=0 at backplate outer surface (top of k_007 image = y7_t? Need verify backplate sheet metal outer surface: top of white frame at y7_t is backplate-side shroud edge; backplate outer sheet might be at y~315..317).
# Scale X from shroud length 180 mm: sx = (x7_r - x7_l)/180.0
sx = (x7_r - x7_l)/180.0
print(f"k_007 scale sx = {sx:.4f} px/mm -> thickness (y7_b-y7_t)/sx = {(y7_b-y7_t)/sx:.2f} mm (cross-check Z scale isotropic!)")
sz = (y7_b - y7_t)/39.8 # px per mm in Z using 39.8mm
print(f"k_007 Z scale from 39.8mm = {sz:.4f} px/mm (vs sx={sx:.4f}, ratio sz/sx={sz/sx:.4f})")

# Convert helpers for k_007: X_mm = (px - x7_l)/sx (shroud left=0, right=180); Z_mm = (py - y7_t)/sz (backplate side y7_t -> Z=0, front side y7_b -> Z=39.8)
def k7_XY(px, py):
    return ((px - x7_l)/sx, (py - y7_t)/sz)

# Bracket metal on left of shroud in k_007: examine grey metal pixels (>35) left of x7_l for y in 315..460
b_left_all = []
b_top_y = []
b_bot_y = []
for y in range(310, 470):
    row = g7[y, 270:335]
    xs = np.where(row > 35)[0] + 270
    if len(xs)>2:
        b_left_all.append((y, xs.min()))
# metal outer leftmost x in ear region vs main plate face x:
ear_ys = [y for y,x in b_left_all if x < 305]
main_plate_xs = [x for y,x in b_left_all if 305 <= x <= 325]
print("k_007 bracket metal leftmost x overall min:", min(x for _,x in b_left_all), "at y:", [y for y,x in b_left_all if x==min(xx for _,xx in b_left_all)][:5])
print("k_007 bracket left x by y sample:", [(y, int(min(x for yy,x in b_left_all if yy==y))) for y in range(315,465,10) if any(yy==y for yy,_ in b_left_all)])
# bracket metal top/bottom y extents at x=305 (left of shroud, inside bracket tab):
col_bm = g7[305:475, 305]
ys_bm = np.where(col_bm > 40)[0]+305
print(f"k_007 bracket metal at x=305 y extent (>40): {ys_bm.min()}..{ys_bm.max()} -> Z span {(ys_bm.min()-y7_t)/sz:.2f}..{(ys_bm.max()-y7_t)/sz:.2f} mm")

# Grille slots on top side: dark slots between white vertical bars in band y=342..382 (above MINI/text letters which start ~398)
# Average brightness over y=345..380 -> slots are dark (<100) separated by bright white bars (>200)
band_g = g7[345:380, int(x7_l):int(x7_r)].mean(axis=0)
xs_band = np.arange(int(x7_l), int(x7_r))
dark = band_g < 110
slots=[]; in_s=False
for i,v in enumerate(dark):
    if v and not in_s: s0=xs_band[i]; in_s=True
    elif not v and in_s:
        if xs_band[i-1]-s0 >= 2:
            slots.append((int(s0), int(xs_band[i-1])))
        in_s=False
print(f"\nk_007 top grille dark slot runs in y=345..380 (count={len(slots)}):")
for s,e in slots:
    xc = 0.5*(s+e)
    print(f"  px [{s},{e}] w={e-s+1}px -> X_global [{ (s-x7_l)/sx:.2f}, {(e-x7_l)/sx:.2f} ] mm (width {(e-s+1)/sx:.2f} mm, center {(xc-x7_l)/sx:.2f} mm)")
# Slot y range (Z span of open grille): at center of a slot (e.g. x=400) find dark/grey opening y bounds vs solid white frame
col_slot = g7[315:395, 400]
# slot interior has fins (grey ~80-180) vs solid white frame (>225) -> print profile
print("k_007 slot col x=400 y=315..394 L:", [(y, int(g7[y,400])) for y in range(315,395,3)])

# MINI ARGB frame & letters: find rounded rectangle border box around MINI (x~360..495, y~400..440)
# Measure dark border rectangle around MINI: scan row y=420 for dark outline pixels (<130) in x=350..505
row_m = g7[415:425, 350:505].mean(axis=0)
# MINI box outer frame edges via brightness minima in vertical direction at x=370..480 (top & bottom border of recessed box):
prof_my = g7[395:448, 380:480].mean(axis=1)
print("MINI box vertical profile y=395..447 (mean x=380..480):", [(395+i, round(v,1)) for i,v in enumerate(prof_my) if v<195 or i%5==0])
# GEFORCE RTX letters: grey/silver letters darker (~110-170) on white (~230) in band y=398..438, x=495..855
txt_band = g7[400:440, 495:860]
# letter pixels threshold <190 and local contrast (letters grey ~120-160, frame white ~230)
tmask = txt_band < 190
xs_t = np.where(tmask.any(axis=0))[0] + 495
ys_t = np.where(tmask.any(axis=1))[0] + 400
print(f"GEFORCE RTX letter ink bounds: x={xs_t.min()}..{xs_t.max()} (span {(xs_t.max()-xs_t.min())/sx:.2f} mm), y={ys_t.min()}..{ys_t.max()} (char height {(ys_t.max()-ys_t.min()+1)/sz:.2f} mm, Z range {(ys_t.min()-y7_t)/sz:.2f}..{(ys_t.max()-y7_t)/sz:.2f} mm)")
print(f"GEFORCE RTX global X range: {(xs_t.min()-x7_l)/sx:.2f}..{(xs_t.max()-x7_l)/sx:.2f} mm")

# 8pin socket grey face & 8 holes centers in k_007: region x=865..965, y=318..385
# 8 holes centers: hole interiors are black (<50) inside grey socket face (~90-110). Find dark connected blobs inside box x=878..952, y=335..375
hole_mask = (g7[335:375, 875:955] < 55)
# connected components simple flood fill
vis_h = np.zeros_like(hole_mask, bool)
holes = []
Hh, Ww = hole_mask.shape
for yy in range(Hh):
    for xx in range(Ww):
        if hole_mask[yy,xx] and not vis_h[yy,xx]:
            st=[(xx,yy)]; vis_h[yy,xx]=True; pts=[]
            while st:
                cx,cy=st.pop(); pts.append((cx+875,cy+335))
                for dx,dy in [(-1,0),(1,0),(0,-1),(0,1)]:
                    nx,ny=cx+dx,cy+dy
                    if 0<=nx<Ww and 0<=ny<Hh and hole_mask[ny,nx] and not vis_h[ny,nx]:
                        vis_h[ny,nx]=True; st.append((nx,ny))
            if 8 <= len(pts) <= 80:
                pts_a=np.array(pts)
                holes.append((pts_a[:,0].mean(), pts_a[:,1].mean(), len(pts)))
holes.sort(key=lambda h:(round(h[1]/8), h[0]))
print(f"\nk_007 detected 8pin cavity holes ({len(holes)}):")
for hx,hy,npix in holes:
    Xg, Zg = k7_XY(hx,hy)
    print(f"  px=({hx:.2f},{hy:.2f}) n={npix} -> global (X={Xg:.2f}, Z={Zg:.2f}) mm")

# Draw annotated verification image on k_007 (cropped around card and upscaled 2x)
pts_ann = []
for s,e in slots:
    pts_ann.append((0.5*(s+e), 360.0, (0,255,0)))
for hx,hy,_ in holes:
    pts_ann.append((hx,hy,(255,0,0)))
boxes_ann = [
    (x7_l, y7_t, x7_r, y7_b, (0,255,255)),
    (xs_t.min(), ys_t.min(), xs_t.max(), ys_t.max(), (255,200,0)),
]
labels_ann = [
    (x7_l+5, y7_t-2, "shroud L=180 (X=0..180)", (0,200,200)),
    (xs_t.min(), ys_t.min()-14, "GEFORCE RTX", (200,120,0)),
]
draw_annots("extra/_work/raw/kool_17826/k_007.jpg", "k007_annotated_verified.png",
            points=pts_ann, boxes=boxes_ann, labels=labels_ann, crop=(275,295,1030,485), scale=2.0, width=1)
