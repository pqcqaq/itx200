import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, font, draw_annots

# ---------------- k_007 top side precise ----------------
imk = load("extra/_work/raw/kool_17826/k_007.jpg")
gk = np.asarray(imk.convert("L"), dtype=float)

# Use clean outer frame lines: measure left/right/top/bottom outer boundary of white shroud via 50% crossings in pure black bg
# left at x~329.5, right at x~1003, top at y~316.8, bottom at y~465.7
# Compute median crossing of threshold 115 (bg 0, white 230 -> mid 115):
def crossings_1d(prof, positions, rising, thr=115):
    res=[]
    for i in range(len(prof)-1):
        if rising and prof[i]<thr<=prof[i+1]:
            res.append(positions[i]+(thr-prof[i])/(prof[i+1]-prof[i]))
        elif (not rising) and prof[i]>=thr>prof[i+1]:
            res.append(positions[i]+(prof[i]-thr)/(prof[i]-prof[i+1]))
    return res

xl_list, xr_list, yt_list, yb_list = [], [], [], []
for y in list(range(321,335))+list(range(450,462)):
    xl_list += crossings_1d(gk[y, 322:338], np.arange(322,338), True)
    xr_list += crossings_1d(gk[y, 996:1012], np.arange(996,1012), False)
for x in range(340, 860, 3):
    yt_list += crossings_1d(gk[310:323, x], np.arange(310,323), True)
    yb_list += crossings_1d(gk[458:472, x], np.arange(458,472), False)
xl, xr = np.median(xl_list), np.median(xr_list)
yt, yb = np.median(yt_list), np.median(yb_list)
print(f"k_007 outer crossings: x_l={xl:.2f}, x_r={xr:.2f} (W={xr-xl:.2f}), y_t={yt:.2f}, y_b={yb:.2f} (Zspan={yb-yt:.2f})")
# Note: 50% crossing of outer anti-aliased edge sits ~0.5-1px inside true outer silhouette or on bright outer border. Use scale from average of sx and sz for isotropic check:
sx = (xr-xl)/180.0
sz39 = (yb-yt)/39.8
print(f"sx={sx:.4f}, sz(39.8)={sz39:.4f}, ratio={sz39/sx:.4f}")
s_iso = 0.5*(sx + sz39) # px per mm isotropic
# Set coordinate origin: X=0 at x_sh_left_mm0 = xl (50% outer boundary -> slight inset ~0.3mm; keep consistent using xl as X=0 edge), Z=0 at yt (backplate outer edge).
# Note thickness then (yb-yt)/s_iso = 39.9mm; Z_front_outer = 39.8 nominal -> use Z = (py - yt)/sz39 so Z_front = 39.8 exact, and X = (px - xl)/sx so X_right = 180 exact! Report scales separately (0.6% diff negligible).
def k7_X(px): return (px - xl)/sx
def k7_Z(py): return (py - yt)/sz39

# Slots: average brightness y=346..388, segment pixels < 210 (bars >225, slot interior mostly 100-195)
band = gk[346:388, int(xl):int(xr)].mean(axis=0)
# smooth slightly (3px)
sm = np.convolve(band, np.ones(3)/3, mode='same')
xs_b = np.arange(int(xl), int(xr))
dark = sm < 208
slots=[]; in_s=False
for i,v in enumerate(dark):
    if v and not in_s: s0=xs_b[i]; in_s=True
    elif not v and in_s:
        if xs_b[i-1]-s0 >= 3:
            slots.append((int(s0), int(xs_b[i-1])))
        in_s=False
# exclude 8pin region x>860
slots_main = [s for s in slots if s[0] < 860]
slots_other = [s for s in slots if s[0] >= 860]
print(f"\nk_007 slots main bank count = {len(slots_main)}, other count = {len(slots_other)} {slots_other}")
centers_px = np.array([0.5*(a+b) for a,b in slots_main])
print("slot center px diffs:", np.round(np.diff(centers_px),2))
print(f"slot pitch mean px = {np.mean(np.diff(centers_px)):.3f} ({np.mean(np.diff(centers_px))/sx:.3f} mm), pitch std px = {np.std(np.diff(centers_px)):.3f}")
print("slot X positions & widths (mm global):")
slot_info_mm = []
for a,b in slots_main:
    Xa, Xb = k7_X(a), k7_X(b)
    slot_info_mm.append((round(Xa,2), round(Xb,2), round((Xa+Xb)/2,2), round(Xb-Xa,2)))
print(slot_info_mm)
# Slot Z extent: use several slot centers, find opening top/bottom where brightness drops below white frame (>215 frame, interior <205) in y=332..398
z_starts, z_ends = [], []
for a,b in slots_main[:10] + slots_main[-5:]:
    xc = int(round(0.5*(a+b)))
    col = gk[332:400, xc]
    # find contiguous non-white (<205) interior
    ys = np.where(col < 205)[0] + 332
    # filter main run containing center
    if len(ys):
        z_starts.append(ys.min()); z_ends.append(ys.max())
print(f"slot Z pixel opening y median=[{np.median(z_starts):.1f}, {np.median(z_ends):.1f}] -> Z mm = [{k7_Z(np.median(z_starts)):.2f}, {k7_Z(np.median(z_ends)):.2f}] (height {k7_Z(np.median(z_ends))-k7_Z(np.median(z_starts)):.2f} mm)")

# MINI frame outer border (dark thin rounded rect outline): find horizontal top/bottom border lines and vertical left/right border lines around x=360..498,y=400..444
# Use gradient/minima of L: top border near y=404-406, bottom near y=439-440, left border near x=364-366, right near x=491-493
prof_my = gk[398:446, 375:480].mean(axis=1)
y_mini_top = 398 + int(np.argmin(prof_my[:12])) # darkest min in first 12 (404-406)
y_mini_bot = 398 + 30 + int(np.argmin(prof_my[30:]))
prof_mx = gk[412:435, 358:500].mean(axis=0)
x_mini_l = 358 + int(np.argmin(prof_mx[:15]))
x_mini_r = 358 + 125 + int(np.argmin(prof_mx[125:]))
print(f"\nMINI box border px: x=[{x_mini_l},{x_mini_r}], y=[{y_mini_top},{y_mini_bot}] -> X=[{k7_X(x_mini_l):.2f},{k7_X(x_mini_r):.2f}] (W={k7_X(x_mini_r)-k7_X(x_mini_l):.2f}mm), Z=[{k7_Z(y_mini_top):.2f},{k7_Z(y_mini_bot):.2f}] (H={k7_Z(y_mini_bot)-k7_Z(y_mini_top):.2f}mm)")
# MINI letters inner ink: bright grey letters (~170-190) on light box (~210)? Use border boxes visually: letters span x~374..483, y~413..437
# measure via local variance in rows/cols inside box: letters create std high
inner_std_x = np.std(gk[y_mini_top+4:y_mini_bot-3, x_mini_l+3:x_mini_r-2], axis=0)
xs_ink = np.where(inner_std_x > 12)[0] + x_mini_l + 3
inner_std_y = np.std(gk[y_mini_top+3:y_mini_bot-2, x_mini_l+8:x_mini_r-8], axis=1)
ys_ink = np.where(inner_std_y > 12)[0] + y_mini_top + 3
print(f"MINI letters approx px x=[{xs_ink.min()},{xs_ink.max()}], y=[{ys_ink.min()},{ys_ink.max()}] -> X=[{k7_X(xs_ink.min()):.2f},{k7_X(xs_ink.max()):.2f}], Z=[{k7_Z(ys_ink.min()):.2f},{k7_Z(ys_ink.max()):.2f}]")

# GEFORCE RTX precise letter bounds using column/row variance (letters grey ~120-160 on white 235 -> threshold <195, exclude rib zone x>856 and MINI x<498):
tx_band = gk[400:443, 498:856]
tmask = tx_band < 195
xs_t = np.where(tmask.sum(axis=0) >= 3)[0] + 498
ys_t = np.where(tmask.sum(axis=1) >= 3)[0] + 400
print(f"GEFORCE RTX px x=[{xs_t.min()},{xs_t.max()}], y=[{ys_t.min()},{ys_t.max()}] -> X=[{k7_X(xs_t.min()):.2f},{k7_X(xs_t.max()):.2f}] (span {(xs_t.max()-xs_t.min())/sx:.2f}mm), Z=[{k7_Z(ys_t.min()):.2f},{k7_Z(ys_t.max()):.2f}] (height {(ys_t.max()-ys_t.min())/sz39:.2f}mm)")

# 8pin grey plastic face outer frame & 8 holes:
# From grid: grey face around x=880..947, y=339..377 -> find 8 local minima near lattice
# Refine hole positions: search each window 12x12 around expected centers (cols ~890.2, 906.0, 921.8, 937.6; rows ~350.5, 366.2)
hole_centers = []
for r in range(2):
    row_hs = []
    for c in range(4):
        # refine col/row iteratively via centroid of darkest pixels (<75) in 12x12 window
        cx0 = 890.2 + c*15.8
        cy0 = 350.5 + r*15.8
        for _ in range(3):
            x0,x1 = int(cx0)-7, int(cx0)+8
            y0,y1 = int(cy0)-7, int(cy0)+8
            patch = gk[y0:y1, x0:x1]
            yy,xx = np.mgrid[y0:y1, x0:x1]
            w = np.clip(85 - patch, 0, None)
            cx0 = np.sum(xx*w)/np.sum(w); cy0 = np.sum(yy*w)/np.sum(w)
        row_hs.append((cx0, cy0))
    hole_centers.append(row_hs)
print("\n8pin 8 hole centers (px -> global X,Z mm):")
for r in range(2):
    print(" row", r, [(round(hx,2), round(hy,2), round(k7_X(hx),2), round(k7_Z(hy),2)) for hx,hy in hole_centers[r]])
col_xs = [np.mean([hole_centers[r][c][0] for r in range(2)]) for c in range(4)]
row_ys = [np.mean([hole_centers[r][c][1] for c in range(4)]) for r in range(2)]
col_pitch_mm = np.mean(np.diff(col_xs))/sx
row_pitch_mm = np.mean(np.diff(row_ys))/sz39
print(f"8pin measured pitch: col pitch = {col_pitch_mm:.3f} mm (nominal 4.2), row pitch = {row_pitch_mm:.3f} mm (nominal 4.2)")
cx_8 = np.mean(col_xs); cy_8 = np.mean(row_ys)
print(f"8pin cavity grid center: X = {k7_X(cx_8):.2f} mm, Z = {k7_Z(cy_8):.2f} mm")

# Black recess box exact bounds in k_007: threshold dark <60 around x=865..960,y=315..388 -> bounding box of main connected region
rec_mask = gk[315:390, 865:962] < 65
yy,xx = np.where(rec_mask)
print(f"8pin black recess dark region px x=[{xx.min()+865},{xx.max()+865}], y=[{yy.min()+315},{yy.max()+315}] -> X=[{k7_X(xx.min()+865):.2f},{k7_X(xx.max()+865):.2f}], Z=[{k7_Z(yy.min()+315):.2f},{k7_Z(yy.max()+315):.2f}]")

# Grey socket frame bounds around holes: find grey plastic outer box via brightness >70 vs black recess <40 around x=875..952,y=335..380
grey_mask = (gk[335:382, 875:952] > 72) & (gk[335:382, 875:952] < 175)
# exclude gold strip at y<340 (gold has L~150) -> restrict y>=340
gm2 = (gk[340:380, 875:952] > 68)
yy,xx = np.where(gm2)
print(f"8pin grey face pixels (L 68.., y>=340) bbox px x=[{xx.min()+875},{xx.max()+875}], y=[{yy.min()+340},{yy.max()+340}]")

# Save clean annotated verification of k_007 topside features
boxes = [
    (xl, yt, xr, yb, (0,255,255)),
    (x_mini_l, y_mini_top, x_mini_r, y_mini_bot, (255,150,0)),
    (xs_t.min(), ys_t.min(), xs_t.max(), ys_t.max(), (200,100,255)),
]
for a,b in slots_main:
    boxes.append((a, 342, b, 392, (0,200,0)))
ann_lines = []
for r in range(2):
    for c in range(4):
        pass
pts = [(hx,hy,(255,0,0)) for r in range(2) for hx,hy in hole_centers[r]]
draw_annots("extra/_work/raw/kool_17826/k_007.jpg", "k007_topside_final_annot.png",
            boxes=boxes, points=pts, crop=(275,295,1030,485), scale=2.0, width=1,
            labels=[(x_mini_l, y_mini_top-12, "MINI frame", (200,100,0)),
                    (xs_t.min(), ys_t.min()-12, "GEFORCE RTX", (120,0,200))])

# ---------------- Bridge finger X in global coordinates via USER real photo & official_03 ----------------
# USER real photo shroud left/right/top/bottom deskewed:
imU = load("USER")
gU = np.asarray(imU.convert("L"), dtype=float)
arrU = np.asarray(imU, dtype=float)
# shroud outer edges from step24: left ~261.8, right ~980.5, top ~341.5, bottom ~784.8 -> measure top/bot lines and left/right lines robustly
# left outer edge: for y=355..770 avoid letters/windows by sampling near top/bottom solid margins? Left outer edge x~262 is outside window (window starts x~312) so clean all along y=350..775 except bracket strip x<261!
# At x<261 there is silver bracket vertical strip (~180-220) then white shroud (~226) -> outer edge is first bright white frame at x~262; find gradient from darker gap to white around x=260..264:
uxl = []
for y in range(350, 775, 5):
    seg = gU[y, 255:268]
    # shroud left outer edge transition from ~230 or dark line to 230 -> use template from y=370 row: at y=370 values x=255..279 had 253 until x=261 (250 at 261?), 230 at 262
    # find min of (gU[y,x] - 230)? Let's print mean edge position via argmin gradient in 258..266
    gr = np.diff(gU[y, 257:266])
    uxl.append(257 + int(np.argmin(gr)) + 0.5)
uxr = []
for y in range(350, 775, 5):
    gr = np.diff(gU[y, 972:985])
    uxr.append(972 + int(np.argmax(gr)) + 0.5) # white -> bright 255 bg has POSITIVE gradient! (shroud white is 225, bg is 255 -> rising gradient!)
print(f"\nUSER shroud left edge x median={np.median(uxl):.2f}, right edge x median (rising to 255 bg)={np.median(uxr):.2f}")
# Verify right edge values at y=370: earlier USER right row y=370 x=960..994 had bg ~192 (greyish? because background right side near yellow sticker? At y=750 values went to 253 at x=982). Use y=740..770 clean white bg:
uxr2 = []
for y in range(735, 770, 2):
    gr = np.diff(gU[y, 974:988])
    uxr2.append(974 + int(np.argmax(gr)) + 0.5)
print(f"USER right edge from clean lower rows = {np.median(uxr2):.2f}")

# USER gold fingers segmentation (R-B > 20, R > 90, y=786..824):
rbU = arrU[:,:,0] - arrU[:,:,2]
gold_mask = (rbU > 22) & (arrU[:,:,0] > 95)
gx_cols = []
for x in range(420, 800):
    cnt = gold_mask[786:823, x].sum()
    if cnt >= 8:
        gx_cols.append(x)
# group columns allowing small gaps <=2px
gx_groups=[]; s=gx_cols[0]; p=gx_cols[0]
for x in gx_cols[1:]:
    if x-p<=2: p=x
    else: gx_groups.append((s,p)); s=x; p=x
gx_groups.append((s,p))
print("USER gold finger x groups (R-B>22, >=8 rows):", gx_groups)
# finger bottom y (max y of gold pixels per column in long segment):
fb_y = []
for x in range(gx_groups[-1][0]+5, gx_groups[-1][1]-5, 3):
    ys = np.where(gold_mask[790:825, x])[0]+790
    if len(ys): fb_y.append(ys.max())
print("USER finger bottom gold max y median:", np.median(fb_y))

# Shroud width in USER using clean left/right lines -> compute roll angle from top line:
utop=[]
for x in range(275, 950, 5):
    col = gU[334:348, x]
    gr = np.diff(col)
    utop.append((x, 334+int(np.argmin(gr))+0.5)) # white bg 255 -> darker line 193 negative gradient
utop=np.array(utop); mu, bu = np.polyfit(utop[:,0], utop[:,1], 1)
print(f"USER shroud top line slope={mu:.5f} (angle {np.degrees(np.arctan(mu)):.3f} deg), y@x=620 -> {mu*620+bu:.2f}")
# Shroud left/right distance along perpendicular to top line (true length direction X):
# Use left edge x and right edge x at same Y -> project distance onto unit X direction uX=(cos,sin):
angU = np.arctan(mu)
uX_U = np.array([np.cos(angU), np.sin(angU)])
# represent shroud left/right as lines x = al*y+bl etc:
alU = np.polyfit(np.arange(350,775,5), uxl, 1)[0]
# get left/right x at y=560 (mid height):
xlU_560 = np.polyval(np.polyfit(np.arange(350,775,5), uxl, 1), 560.0)
xrU_560 = np.median(uxr2)
Lpx_U = (np.array([xrU_560, 560.0]) - np.array([xlU_560, 560.0]))[0] # project along X later
# proper: line left x = mxl*y + bxl, line right x = mxr*y + bxr -> intersect with line through (0,341.5) parallel uX? Simpler compute perpendicular distance between two nearly parallel left/right lines:
mxl, bxl = np.polyfit(np.arange(350,775,5), uxl, 1)
xl_at_top = mxl*(mu*xlU_560+bu) + bxl
xr_at_top = mxl*0 # compute right line slope from uxr samples at y=350..775
mxr, bxr = np.polyfit(np.arange(350,775,5), uxr, 1)
# solve intersection of left/right lines with top line y=mu*x+bu:
xl_t = (mxl*bu+bxl)/(1-mxl*mu); yl_t = mu*xl_t+bu
xr_t = (mxr*bu+bxr)/(1-mxr*mu); yr_t = mu*xr_t+bu
W_U_px = np.hypot(xr_t-xl_t, yr_t-yl_t)
print(f"USER top-left corner=({xl_t:.2f},{yl_t:.2f}), top-right=({xr_t:.2f},{yr_t:.2f}), top edge length={W_U_px:.2f}px -> scale={W_U_px/180:.5f} px/mm")
# Project gold group left/right positions onto X direction relative to shroud left line (perpendicular to uX, i.e. along Y):
# For any pixel P, X_mm = dot(P - P_TL_left, uX_U) / (W_U_px/180) -- exact along X parallel lines!
P_TL_U = np.array([xl_t, yl_t])
scU = W_U_px/180.0
Xg_L_gold = np.dot(np.array([gx_groups[0][0], mu*gx_groups[0][0]+bu]) - P_TL_U, uX_U)/scU # project gold left corner up to top line along vertical? dot with uX directly uses P directly:
P_gl = np.array([gx_groups[0][0], mu*gx_groups[0][0]+bf29 if False else 800.0])
X_first_gold_outer = np.dot(np.array([gx_groups[0][0], 805.0]) - P_TL_U, uX_U)/scU
X_last_gold_outer = np.dot(np.array([gx_groups[-1][1], 805.0]) - P_TL_U, uX_U)/scU
print(f"USER gold outer X in global mm (X=0 at shroud left outer plane): left={X_first_gold_outer:.2f}, right={X_last_gold_outer:.2f}, outer span={(X_last_gold_outer-X_first_gold_outer):.2f} mm")
# First contact center is ~0.35mm inside left outer gold edge -> X_finger0 ≈ X_first_gold_outer + 0.35
X_f0_USER = X_first_gold_outer + 0.35
print(f"=> USER bridge: finger n=0 center X_f0 ≈ {X_f0_USER:.2f} mm")

# official_03 bridge:
imo = load("official/official_03.jpg")
go = np.asarray(imo.convert("L"), dtype=float)
# shroud left outer boundary & right outer boundary via 50% crossings between bg (~225) and white frame (~254) -- both bright! Use dark outer line centers:
# From o03_tl: left white frame bright line at x=198..200, left edge of shroud rectangle at x≈197.5; right grey line at x≈978.
# Use x_sh_l = 197.8, x_sh_r = 978.3 (verified from o03_tl/o03_tr grid crops)
x_sh_l_o, x_sh_r_o = 197.8, 978.3
sc_o = (x_sh_r_o - x_sh_l_o)/180.0
# gold outer left in o03 = 394 (R-B group start), outer left edge ~393.5 -> first contact center ≈ 395.4 (pad half width ~1.9px)
# fit first segment contact centers directly in x=393..442 with pitch po=4.3133:
prof_o = go[900:911, :].mean(axis=0)
best=None
for ph in np.linspace(0, 4.3133, 200, endpoint=False):
    xs = ph + np.arange(0,11)*4.3133 + 390
    xs = xs[(xs>393)&(xs<441)]
    v = np.interp(xs, np.arange(len(prof_o)), prof_o)
    if best is None or np.sum(v)>best[0]: best=(np.sum(v), ph%4.3133)
# simpler find max near expected 396 + k*4.3133:
xs_approx = 395.8 + np.arange(11)*4.3133
meas=[]
for cx in xs_approx:
    lo,hi = int(cx)-2,int(cx)+3
    meas.append(lo+int(np.argmax(prof_o[lo:hi])))
po11, bo11 = np.polyfit(np.arange(11), meas, 1)
print(f"o03 seg1 11 contacts fit: x(n=0) = {bo11:.2f}px, pitch={po11:.4f}px (n centers={np.round(meas,1)})")
X_f0_o03 = (bo11 - x_sh_l_o)/sc_o
print(f"o03 bridge: X_f0 (n=0 center) global = {X_f0_o03:.2f} mm (scale o03 shroud = {sc_o:.4f} px/mm)")

# img_07 PCB left outer edge pixel: measure column mean brightness step from carpet (L~30) to PCB (L~55) at clean y bands y=98..175 and y=525..535:
g7p = np.asarray(load("expreview_w_1000/img_07.jpg").convert("L"), dtype=float)
for yr in [(98,120),(120,175),(525,535)]:
    prof_l = g7p[yr[0]:yr[1], 148:170].mean(axis=0)
    gr = np.diff(prof_l)
    k = int(np.argmax(gr))
    print(f"img_07 PCB left edge y={yr}: steepest rise at x={148+k}..{149+k}, vals={[round(v,1) for v in prof_l[max(0,k-2):k+5]]}")
# also rightmost PCB top edge at x~858 (top-right step near 8pin) and PCB left edge at bottom ear:
# Print candidate PCB left X values for x_px=157,158,159 using USER bridge (X_f0_USER) and scale 4.2254 px/mm + rotation correction mb=-0.000847:
mb7 = -0.000847
for xpx in [157.0, 158.0, 159.0]:
    # X relative finger n=0 along PCB X axis:
    dX_mm = (xpx - 348.745)/4.22540 # rotation effect on x at y~300 is tiny (<0.3px)
    print(f"img_07 PCB left x_px={xpx}: offset from n=0 finger center = {dX_mm:.2f} mm -> global X (USER bridge) = {X_f0_USER + dX_mm:.2f} mm")
