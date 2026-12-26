import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, font

# ============ PART A: k_008 bracket 1D homography from img_07 receptacle Y positions ============
Y_img7 = np.array([89.443, 68.617, 47.554, 25.426]) # top->bottom receptacle centers above finger bottom

im8 = load("extra/_work/raw/kool_17826/k_008.jpg")
g8 = np.asarray(im8.convert("L"), dtype=float)
# pure dark band above port tongue: y=446..451, x=380..810
band = (g8[446:451, 380:810] < 60).mean(axis=0)
xs8 = np.arange(380, 810)
runs = []
in_r = False
for i,v in enumerate(band):
    if v > 0.6 and not in_r: x0 = xs8[i]; in_r=True
    elif v <= 0.6 and in_r:
        if xs8[i-1]-x0 > 25: runs.append((int(x0), int(xs8[i-1])))
        in_r=False
if in_r: runs.append((int(x0), int(xs8[-1])))
print("k_008 pure dark port bands (y=446..451):", runs)

# For each run find outer metal cutout left/right frame edge via sharp vertical gradients near ends averaged y=444..475
cut_x = []
cut_w = []
cut_xc = []
cut_y_bounds = []
for x0,x1 in runs:
    # inner dark center
    xc_in = 0.5*(x0+x1)
    # find outer frame boundary: use row averaged y=445..452 (top wall of port cutout is bright metal frame edge)
    prof = g8[445:452, x0-22:x1+22].mean(axis=0)
    # left outer frame edge = first sharp positive or negative? Just measure outer frame from full metal shell bright rim:
    # Outer cutout edge is around x0-8 and x1+8; find steepest gradient in [x0-18..x0+2] and [x1-2..x1+18]
    gl = np.diff(g8[445:475, x0-18:x0+3].mean(axis=0))
    gr = np.diff(g8[445:475, x1-2:x1+19].mean(axis=0))
    xl = x0-18 + int(np.argmax(np.abs(gl))) + 0.5
    xr = x1-2 + int(np.argmax(np.abs(gr))) + 0.5
    # simpler center from inner dark run midpoint (symmetric cutout) - use both compare
    cut_xc.append(xc_in)
    cut_x.append((xl,xr))
    cut_w.append(x1-x0+1)
    col = g8[435:485, int(round(xc_in))]
    # find main dark block containing y=448
    ys = [y for y in range(438,482) if g8[y,int(round(xc_in))] < 75]
    cut_y_bounds.append((min(ys), max(ys)))

cut_xc = np.array(cut_xc)
print("cutout inner centers x:", cut_xc, "diffs:", np.diff(cut_xc), "inner widths px:", cut_w, "y bounds:", cut_y_bounds)

# Note: inner dark band centers are receptacle inner opening centers -> correspond to receptacle Y centers!
xs_c = cut_xc
Ys = Y_img7
A = np.column_stack([xs_c, np.ones_like(xs_c), -Ys*xs_c])
a,b,c = np.linalg.lstsq(A, Ys, rcond=None)[0]
def x_to_Y(x):
    x = np.asarray(x, dtype=float)
    return (a*x+b)/(c*x+1.0)
pred = x_to_Y(xs_c)
print("homography pred vs Y_img7 residuals (mm):", np.round(pred-Ys, 3))
# Also linear fit comparison:
ml,bl = np.polyfit(xs_c, Ys, 1)
print("linear fit slope mm/px:", ml, "residuals (mm):", np.round(ml*xs_c+bl - Ys, 3))

# Measure bracket outer boundaries in k_008 from k008_full_grid visual + pixel profiles:
# Leftmost bracket metal plate outer face: vertical bright/chrome strip around x=365..370; shroud white left block x=287..366.
# Rightmost fork prong tips around x=950; main bracket right bend before prongs around x=904.
# Let's find exact x of fork tips from black background (<15) transitions at prong rows y=335..365 (upper prong) and y=435..465 (lower prong):
# In k008_full_grid: upper prong is y=330..375 with tip x~952, lower prong y=425..472 with tip x~952; notch between them y=375..425 goes left to x~898!
for yr, label in [((335,365),"upper prong"),((435,465),"lower prong"),((385,415),"fork notch valley")]:
    vals = g8[yr[0]:yr[1], 860:980].mean(axis=0)
    # bracket is >40 grey, background <15 black
    nonblack = np.where(vals > 35)[0] + 860
    # find contiguous main segment
    print(f"k_008 {label} y={yr}: nonblack x max={nonblack.max() if len(nonblack) else None}, min={nonblack.min() if len(nonblack) else None}")

# Left bracket plate edge at x~366 and shroud left edge x~287: find transitions on row y=390 and y=318:
for y in [318, 390, 495]:
    vals = g8[y, 270:400]
    print(f"k_008 row y={y} x=270..399 values step5:", [(270+i,int(vals[i])) for i in range(0,len(vals),5)])

# Key Y positions via x_to_Y (use x positions):
# find exact prong tip max x:
def rightmost_x(y0,y1):
    vals = g8[y0:y1, 860:980].mean(axis=0)
    idx = np.where(vals > 40)[0]
    return int(860 + idx.max()) if len(idx) else None
x_fork_tip = max(rightmost_x(338,362), rightmost_x(436,460))
x_fork_notch = int(860 + np.argmin(g8[390:410, 860:930].mean(axis=0))) # min brightness in notch -> leftmost valley? use nonblack min in notch
vals_notch = g8[390:410, 860:940].mean(axis=0)
x_notch_valley = int(860 + np.where(vals_notch > 35)[0].min())
print(f"x_fork_tip={x_fork_tip}, x_notch_valley={x_notch_valley}")

# Screws centers in k_008 from k008_full_grid (grid lines every 25 with labels): read cross centers via local bright ring centroid:
# Approx screw pixel positions from grid image:
# top-left screw at (405, 363), next row screws at (406, 425), (447, 426), (546, 425), (648, 425), (752, 425)? Let's detect cross dark slots inside bright rings automatically:
# Search small windows around visually identified centers and compute ring centroid via brightness moments in 21x21 patch.
approx_screws = [(405,364),(405,425),(447,426),(546,425),(648,425),(752,425)]
# Verify by checking local brightness peak & find center of dark cross or bright ring: use centroid of bright ring pixels >130 in 22x22 window around approx
screws = []
for ax,ay in approx_screws:
    patch = g8[ay-12:ay+13, ax-12:ax+13]
    yy,xx = np.mgrid[ay-12:ay+13, ax-12:ax+13]
    w = np.clip(patch - 70, 0, None) # ring brighter than bracket (~80-110)? bracket is ~100, ring ~150-200 -> threshold >130
    w = (patch > 125).astype(float)
    cx = np.sum(xx*w)/np.sum(w); cy = np.sum(yy*w)/np.sum(w)
    screws.append((round(float(cx),2), round(float(cy),2)))
print("detected screw centers (x,y) px:", screws)

# Windows (vent openings above ports) boundaries in k_008 from grid:
# Big window1 x~431..526, slot1 x~535..558, big window2 x~566..634? Let's read exact from vertical profile averaged over y=335..350 (top solid part of window? windows have fins inside, use top rim line y~326..336 or bottom edge y~425..432):
# Compute row y=333 brightness (just inside top of windows where background inside window is grey >100 or dark?) -> print segments where brightness differs from bracket grey (~105): bracket smooth grey has low local std, windows have fins high variance!
local_std = np.std(g8[335:415, :], axis=0) # vertical std inside window high due fins, low on solid bracket!
xs_w = np.arange(360, 850)
high_var = local_std[360:850] > 25
w_runs=[]; in_w=False
for i,v in enumerate(high_var):
    if v and not in_w: w0=xs_w[i]; in_w=True
    elif not v and in_w:
        if xs_w[i-1]-w0>4: w_runs.append((int(w0),int(xs_w[i-1])))
        in_w=False
print("k_008 high vertical variance x runs (finned windows) y=335..415:", w_runs)
# Also find window top/bottom y extents from horizontal std or brightness at window centers:
for (x0,x1) in w_runs:
    xc=int(0.5*(x0+x1))
    col = g8[315:440, x0:x1+1].mean(axis=1)
    # window interior vs bracket: find y range where local variance high
    vcol = np.std(g8[315:440, x0:x1+1], axis=1)
    ys = np.where(vcol > 20)[0] + 315
    print(f"  window x={x0}..{x1} center_x={0.5*(x0+x1):.1f}: y finned span ~{ys.min() if len(ys) else None}..{ys.max() if len(ys) else None}, center Y_mm={float(x_to_Y(0.5*(x0+x1))):.2f}, Y range {float(x_to_Y(x1)):.2f}..{float(x_to_Y(x0)):.2f}")

# Print Y_mm for key x's using linear fit (and homography):
def Y_of_x_lin(x): return ml*x+bl
print("\n=== Y (mm above finger bottom) from k_008 via port-receptacle calibration ===")
for name, xx in [
    ("shroud left block outer edge (x≈287)", 287.0),
    ("shroud block right / bracket top left edge (x≈366)", 366.0),
    ("bracket left chrome strip outer (x≈367)", 367.0),
    ("port1 cutout inner center", cut_xc[0]),
    ("port2 cutout inner center", cut_xc[1]),
    ("port3 cutout inner center", cut_xc[2]),
    ("port4 HDMI inner center", cut_xc[3]),
    ("bracket bottom main corner before fork (x≈905)", 905.0),
    ("fork notch valley x", float(x_notch_valley)),
    ("fork prong tips x", float(x_fork_tip)),
]:
    print(f"  {name}: Y_lin = {Y_of_x_lin(xx):.2f} mm, Y_homog = {float(x_to_Y(xx)):.2f} mm")
print(f"Bracket total span from shroud block edge 366? Compute span bracket top edge to fork tip:")
# Find exact silver bracket leftmost top edge x (bracket plate outer top end in Y): chrome strip at x=366..371, main flat silver starts at x≈372 -> inspect row y=390 values x=355..380:
print("row y=390 x=355..380 values:", [(x, int(g8[390,x])) for x in range(355,381)])
print("row y=495 x=280..830 values sample (bottom white shroud line):")
# find y of white bottom line across x: bright white >200 at y~487..492:
for x in [300, 450, 600, 750, 800]:
    col = g8[480:505, x]
    ys = np.where(col>180)[0]+480
    print(f"  x={x}: bright white y range {ys.min() if len(ys) else None}..{ys.max() if len(ys) else None}")

# Also measure y (Z direction) of bracket top/bottom plate edges & ports & screws in k_008:
# Bracket plate vertical (image y) extent: at x=850 (solid bracket right of windows, no ports) find y range of grey bracket (>40) between black bg:
col850 = g8[:, 850]
ys_b = np.where(col850 > 35)[0]
print("k_008 x=850 solid bracket y extent (>35):", ys_b.min(), ys_b.max(), "span px:", ys_b.max()-ys_b.min())
# White shroud y extent at x=310 (left white block):
col310 = g8[:, 310]
ys_w = np.where(col310 > 180)[0]
print("k_008 x=310 white shroud y extent (>180):", ys_w.min(), ys_w.max(), "span px:", ys_w.max()-ys_w.min())

# Z calibration from white shroud Z thickness = 39.8 mm? Check which y corresponds to backplate outer vs front shroud outer:
# At x=310 white block spans y=ys_w.min()..ys_w.max() -> that's white shroud body thickness (may exclude backplate sheet thickness).
# Compute port cutout y centers relative to bracket plate y extent and scale via known 8pin/port pitch? Use shroud total Z thickness ~40mm from bottom bright line y~489 to top white edge y~311:
# Print y extents of white lines across x=300 and x=600:
for x in [300, 600]:
    col = g8[295:505, x]
    print(f"k_008 col x={x} bright (>180) y runs:", end=" ")
    ys=np.where(col>180)[0]+295
    runs_y=[]; s=ys[0]; p=ys[0]
    for v in ys[1:]:
        if v==p+1: p=v
        else: runs_y.append((s,p)); s=v; p=v
    runs_y.append((s,p))
    print(runs_y)

# Save annotated k_008 with computed Y lines (using linear fit) and screw points to visually verify!
vis = im8.copy()
d = ImageDraw.Draw(vis)
for Yv in range(-20, 135, 10):
    xx = (Yv - bl)/ml
    if 260 <= xx <= 970:
        col = (255,0,0) if Yv%50==0 else (0,255,0)
        d.line([(xx,300),(xx,505)], fill=col, width=1)
        d.text((xx-10, 304 if Yv%20==0 else 492), f"Y{Yv}", fill=col)
for sx,sy in screws:
    d.ellipse((sx-4,sy-4,sx+4,sy+4), outline=(0,255,255), width=2)
for c in cut_xc:
    d.line([(c,440),(c,482)], fill=(255,0,255), width=2)
vis.save(f"{MEASURE}/k008_annotated_verified.png")
