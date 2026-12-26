import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image
from imgutil import load, MEASURE, draw_annots, grid_crop

# --- 1) img_07 receptacle shield outer boxes ---
im7 = load("expreview_w_1000/img_07.jpg")
g7 = np.asarray(im7.convert("L"), dtype=float)
# 90th percentile across shell metal width x=156..204 (inside outer shell edges, avoiding feet outside)
p90 = np.percentile(g7[:, 158:202], 88, axis=1)
# finger bottom line y = -0.000847*x + 598.586 from step07; scale = 4.22540 px/mm
mfb, bfb = -0.000847, 598.586
scale7 = 4.22540

in_s = False
shells = []
for y in range(175, 535):
    b = p90[y] > 135
    if b and not in_s:
        y0 = y; in_s = True
    elif not b and in_s:
        if y - y0 > 35:
            shells.append((y0, y-1))
        in_s = False
if in_s: shells.append((y0, 534))
print("img_07 shell bright y runs (p88>135):", shells)

# Refine top/bottom outer metal edge via gradient of p90 around each run start/end (outer boundary of metal shell)
shell_info = []
for y0, y1 in shells:
    # look for sharp positive gradient near y0 (within -4..+4) and negative near y1
    ytop_f = y0 - 2 + np.argmax(np.diff(p90[y0-3:y0+4])) + 0.5 if y0>5 else y0
    ybot_f = y1 - 2 + np.argmin(np.diff(p90[y1-3:y1+4])) + 0.5 if y1<660 else y1
    # center x of metal shell
    row = g7[int((y0+y1)/2), 145:220]
    xs = np.where(row > 120)[0] + 145
    xc = 0.5*(xs.min()+xs.max())
    yc = 0.5*(ytop_f + ybot_f)
    y_fing = mfb*xc + bfb
    Y_mm = (y_fing - yc)/scale7
    H_mm = (ybot_f - ytop_f)/scale7
    shell_info.append((ytop_f, ybot_f, yc, xc, Y_mm, H_mm))
    print(f"shell: y_top={ytop_f:.2f}, y_bot={ybot_f:.2f}, center_y={yc:.2f}, x_c={xc:.1f} -> H={H_mm:.2f}mm, Y_center_above_finger={Y_mm:.3f}mm")

# --- 2) k_008 port cutouts ---
im8 = load("extra/_work/raw/kool_17826/k_008.jpg")
g8 = np.asarray(im8.convert("L"), dtype=float)
# port dark interiors around y=450..480
prof_dark = (g8[452:476, 380:820] < 65).mean(axis=0)
xs8 = np.arange(380, 820)
runs = []
in_r = False
for i,v in enumerate(prof_dark):
    if v > 0.5 and not in_r:
        x0 = xs8[i]; in_r = True
    elif v <= 0.5 and in_r:
        if x1 if False else (xs8[i-1]-x0) > 20:
            runs.append((x0, xs8[i-1]))
        in_r = False
if in_r: runs.append((x0, xs8[-1]))
print("\nk_008 dark port interior x runs:", runs)
# For each dark run, find outer metal cutout window boundary (left/right edges of rectangular cutout in bracket):
# Bracket cutout has bright rim / darker recess edge; inspect horizontal profile averaged over port height y=445..483 (including shell)
prof_row8 = g8[448:480, 370:820].mean(axis=0)
# find dark interior y bounds for each run at its center x
cut_info = []
for x0,x1 in runs:
    xc_in = 0.5*(x0+x1)
    # y bounds of dark interior
    col = g8[435:490, int(xc_in)]
    ys = np.where(col < 65)[0] + 435
    yc_in = 0.5*(ys.min()+ys.max())
    # outer cutout metal rim: find width of black/dark frame around interior (values <110) near yc_in
    row = g8[int(yc_in), x0-25:x1+25]
    # leftmost/rightmost where value < 115 contiguous from interior
    xl = x0
    while xl > x0-25 and g8[int(yc_in), xl-1] < 120:
        xl -= 1
    xr = x1
    while xr < x1+25 and g8[int(yc_in), xr+1] < 120:
        xr += 1
    xc = 0.5*(xl+xr)
    yc = 0.5*(ys.min()+ys.max())
    cut_info.append((xl, xr, xc, ys.min(), ys.max(), yc, xr-xl+1, ys.max()-ys.min()+1))
    print(f"cutout inner x=[{x0},{x1}], with dark rim x=[{xl},{xr}] center_x={xc:.2f}, width={xr-xl+1}px; y=[{ys.min()},{ys.max()}] h={ys.max()-ys.min()+1}px, center_y={yc:.1f}")

# Fit 1D homography Y_mm = (a*x + b)/(c*x + 1) from cutout centers to receptacle centers Y_mm
if len(cut_info) == 4 and len(shell_info) == 4:
    xs_c = np.array([c[2] for c in cut_info])
    Ys = np.array([s[4] for s in shell_info])
    # linear least squares for a, b, c: Y*(c*x+1) = a*x+b -> a*x + b - Y*x*c = Y
    A = np.column_stack([xs_c, np.ones_like(xs_c), -Ys*xs_c])
    a,b,c = np.linalg.lstsq(A, Ys, rcond=None)[0]
    pred = (a*xs_c + b)/(c*xs_c + 1)
    print("\n1D homography fit k_008 cutout centers -> PCB receptacle Y (mm):")
    print("coeffs a,b,c:", a, b, c)
    print("pred vs measured:", [(round(p,3), round(y,3), round(p-y,3)) for p,y in zip(pred,Ys)])
    def x_to_Y(x):
        x = np.asarray(x, dtype=float)
        return (a*x + b)/(c*x + 1.0)

    # Find bracket / shroud x extents in k_008:
    # Silver bracket main flat plate top-left & right edges: inspect column profiles / brightness on row y=380 (between windows and ports? windows at y=330..440, ports y=445..480; use y=385..410)
    row_b = g8[380:405, 250:980].mean(axis=0)
    # silver bracket is grey ~90-140, background pure black <15, white shroud block ~230
    # print intervals along x at y=390:
    vals = g8[390, 250:980]
    # find transitions between black (<20) and non-black (>40)
    trans = []
    for i in range(len(vals)-1):
        if (vals[i]<25) != (vals[i+1]<25):
            trans.append(250+i)
    print("k_008 non-black transitions along y=390 (x from 250):", trans)

    # Compute Y for key x positions from trans and shroud bounds:
    # White shroud block left/right along top strip y=315..330:
    wprof = g8[315:330, 250:420].mean(axis=0)
    print("k_008 white shroud top-left block x profile (x=250..419 step5):", [(250+i, round(float(wprof[i]),1)) for i in range(0,len(wprof),5)])

    # Screws & windows: measure via crops/grids. Find screw bright rings positions along row y=370 and y=425:
    # Screws in k_008 visible around y=365 and y=425 -> find local bright blobs via simple connected components on bright (>150) inside bracket area x=360..880,y=350..435
    # Print grid coordinates from k008_full_grid instead + auto find circular cross dark centers
    # Save annotated k_008 with vertical lines every Y_mm multiple of 5 mm!
    vis = im8.copy()
    from PIL import ImageDraw
    d = ImageDraw.Draw(vis)
    # invert x_to_Y to find x for given Y_mm via bisection (monotonic)
    def Y_to_x(Yval):
        lo, hi = 200.0, 1050.0
        f_lo = x_to_Y(lo) - Yval
        for _ in range(40):
            mid = 0.5*(lo+hi)
            if (x_to_Y(mid)-Yval)*f_lo <= 0: hi = mid
            else: lo = mid; f_lo = x_to_Y(lo)-Yval
        return 0.5*(lo+hi)
    # Need linear-ish monotonic check: print x_to_Y at sample xs
    print("x_to_Y samples x=250..1000 step50:", [(xx, round(float(x_to_Y(xx)),2)) for xx in range(250,1001,50)])
    for Yval in range(-20, 135, 5):
        try:
            xx = Y_to_x(Yval)
        except Exception:
            continue
        if 250 <= xx <= 1000 and (Yval%10==0):
            col = (255,0,0) if Yval%50==0 else (0,200,0)
            d.line([(xx, 295), (xx, 525)], fill=col, width=1)
            d.text((xx-10, 296 if Yval%20==0 else 510), f"{Yval}", fill=(255,80,80) if Yval%50==0 else (255,255,0))
    # mark cutout centers and shell positions
    for c in cut_info:
        d.ellipse((c[2]-3, c[5]-3, c[2]+3, c[5]+3), outline=(0,255,255), width=2)
    vis.save(f"{MEASURE}/k008_Y_mm_overlay.png")
