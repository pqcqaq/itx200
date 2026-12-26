import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from cs_util import BASE, CS, blobs, homography, apply_h, ransac_similarity, font, save_cs

S = 4.2154
def img07_to_mm_arr(pts):
    pts = np.asarray(pts, dtype=float).reshape(-1, 2)
    X = (pts[:,0] - 347.23)/S + 45.13
    Y = (597.0 - pts[:,1])/S
    return np.column_stack([X, Y])

T_mm_from_img07 = np.array([
    [1/S, 0, 45.13 - 347.23/S],
    [0, -1/S, 597.0/S],
    [0, 0, 1.0]
])

im7 = Image.open(os.path.join(BASE, "expreview_w_1000/img_07.jpg")).convert("RGB")
g7 = np.asarray(im7.convert("L"), dtype=float)
h7 = []
for xc, yc in [(460, 244), (660, 244), (460, 444), (660, 444)]:
    sub = g7[yc-12:yc+13, xc-12:xc+13]
    mn, md = sub.min(), np.median(sub)
    thr = mn + 0.4*(md - mn)
    ys, xs = np.where(sub <= thr)
    h7.append((xc-12 + xs.mean(), yc-12 + ys.mean()))
h7 = np.array(h7)
print("img_07 4 spring hole centers px:", np.round(h7, 2).tolist())
print("img_07 4 spring hole centers mm:", np.round(img07_to_mm_arr(h7), 2).tolist())

im24 = Image.open(os.path.join(BASE, "extra/_work/exp_real_w/expw_24.jpg")).convert("RGB")
g24 = np.asarray(im24.convert("L"), dtype=float)
m24 = g24 < 30
m24[:250,:] = False; m24[570:,:] = False; m24[:,:370] = False; m24[:,700:] = False
hb = []
for p in blobs(m24, 120):
    if len(p) > 600: continue
    w = p[:,0].max()-p[:,0].min()+1; h = p[:,1].max()-p[:,1].min()+1
    if 0.7 < w/h < 1.4 and w > 12:
        hb.append((p[:,0].mean(), p[:,1].mean()))
hb = np.array(hb)
print("expw_24 4 spring hole centers px:", np.round(hb, 2).tolist())

# Also orange ring centers on expw_24 (small mounting rings) and img_07
def orange_centers(im, box, thr_r=110):
    arr = np.asarray(im, dtype=float)
    R, G, B = arr[:,:,0], arr[:,:,1], arr[:,:,2]
    x0, y0, x1, y1 = box
    m = np.zeros(R.shape, dtype=bool)
    m[y0:y1, x0:x1] = (R[y0:y1, x0:x1] > thr_r) & (R[y0:y1, x0:x1]-B[y0:y1, x0:x1] > 38) & (R[y0:y1, x0:x1]-G[y0:y1, x0:x1] > 18)
    centers = []
    for p in blobs(m, 30):
        w = p[:,0].max()-p[:,0].min()+1; h = p[:,1].max()-p[:,1].min()+1
        if w > 65 or h > 65 or w < 18 or h < 18:
            continue
        # circle algebraic fit on outer orange pixels (robust to edge truncation)
        x = p[:,0]; y = p[:,1]
        A = np.column_stack([2*x, 2*y, np.ones_like(x)])
        b = x**2 + y**2
        sol, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
        cx, cy = sol[0], sol[1]
        # check dark hole within 10px of center
        ccx, ccy = int(round(cx)), int(round(cy))
        gg = np.asarray(im.convert("L"), dtype=float)
        if gg[ccy-6:ccy+7, ccx-6:ccx+7].min() > 95:
            continue
        if not (x0 <= cx <= x1 and y0 <= cy <= y1):
            continue
        # merge near-duplicates
        if any(np.hypot(cx-c[0], cy-c[1]) < 14 for c in centers):
            continue
        centers.append((float(cx), float(cy)))
    return np.array(centers)

oc7 = orange_centers(im7, (140, 95, 875, 585))
oc24 = orange_centers(im24, (150, 110, 1030, 690))
print(f"orange centers front n={len(oc7)}, back n={len(oc24)}")
print("front orange mm:", np.round(img07_to_mm_arr(oc7), 2).tolist())

# Match expw_24 to img_07 via RANSAC on combined hole sets:
# map expw_24 -> img_07 px. Use 4 spring holes first via permutations + similarity from 2 holes, refine on combined orange+spring points.
src_all = np.vstack([hb, oc24])
dst_all = np.vstack([h7, oc7])
best = None
from itertools import permutations
for perm in permutations(range(4)):
    for i in range(4):
        for j in range(i+1, 4):
            for refl in (False, True):
                from cs_util import sim_matrix_from_pair
                M, t = sim_matrix_from_pair(hb[perm[i]], hb[perm[j]], h7[i], h7[j], refl)
                proj = src_all @ M.T + t
                # mutual greedy 1-1 inliers
                pairs = []
                for a in range(len(src_all)):
                    for b_i in range(len(dst_all)):
                        dd = np.hypot(proj[a,0]-dst_all[b_i,0], proj[a,1]-dst_all[b_i,1])
                        if dd < 4.5:
                            pairs.append((dd, a, b_i))
                pairs.sort()
                ua, ub = set(), set(); cnt = 0
                for dd, a, b_i in pairs:
                    if a not in ua and b_i not in ub:
                        ua.add(a); ub.add(b_i); cnt += 1
                # must map spring holes to spring holes (first 4 indices)
                big_ok = sum(1 for a in ua if a < 4)
                score = cnt + 4*big_ok
                if best is None or score > best[0]:
                    best = (score, M, t, refl)
print("expw_24 -> img_07 best initial score:", best[0])
# refine affine with 1-1 matching
M, t = best[1], best[2]
for _ in range(6):
    proj = src_all @ M.T + t
    pairs = []
    for a in range(len(src_all)):
        for b_i in range(len(dst_all)):
            dd = np.hypot(proj[a,0]-dst_all[b_i,0], proj[a,1]-dst_all[b_i,1])
            if dd < 4.5:
                pairs.append((dd, a, b_i))
    pairs.sort()
    ua, ub = set(), set(); ma = []
    for dd, a, b_i in pairs:
        if a not in ua and b_i not in ub:
            ua.add(a); ub.add(b_i); ma.append((a, b_i, dd))
    s = src_all[[a for a,_,_ in ma]]; d = dst_all[[b for _,b,_ in ma]]
    A = np.column_stack([s, np.ones(len(s))])
    sol, _, _, _ = np.linalg.lstsq(A, d, rcond=None)  # 3x2
    M = sol[:2, :].T; t = sol[2, :]
res = [m[2] for m in ma]
print(f"expw_24 -> img_07 refined affine: {len(ma)} matched (of which big spring {sum(1 for a,_,_ in ma if a<4)}), mean res {np.mean(res):.2f}px ({np.mean(res)/S:.3f}mm), max {max(res):.2f}px")
H_7_from_24 = np.vstack([np.column_stack([M, t]), [0, 0, 1.0]])
H_mm_from_24 = T_mm_from_img07 @ H_7_from_24

# Back VRAM chips on expw_24: measure with precise local threshold on dark chip bodies
# Print small profiles to verify windows
wins24 = [
    (442, 225, 523, 304, "M504?"),
    (542, 225, 622, 304, "M503?"),
    (346, 340, 428, 422, "M501?"),
    (346, 428, 428, 510, "M502?"),
]
print("\nBack VRAM chips (expw_24):")
back_vram = []
for x0, y0, x1, y1, name in wins24:
    sub = g24[y0:y1, x0:x1]
    # chip epoxy is very dark ~20-25 vs PCB ~32-40: use k-means-ish 2-means on histogram
    vals = sub.flatten()
    c0, c1 = np.percentile(vals, 20), np.percentile(vals, 80)
    for _ in range(10):
        m = np.abs(vals - c1) < np.abs(vals - c0)
        if m.any(): c1 = vals[m].mean()
        if (~m).any(): c0 = vals[~m].mean()
    lo, hi = min(c0, c1), max(c0, c1)
    mask = sub < (lo + 0.45*(hi-lo))
    # take largest blob
    bs = blobs(mask, 300)
    p = max(bs, key=len)
    xa, xb = x0 + p[:,0].min(), x0 + p[:,0].max()
    ya, yb = y0 + p[:,1].min(), y0 + p[:,1].max()
    # map 4 corners to mm via homography
    cm = apply_h(H_mm_from_24, [(xa,ya),(xb,ya),(xb,yb),(xa,yb)])
    Xmin, Ymin = cm.min(axis=0); Xmax, Ymax = cm.max(axis=0)
    ctr = apply_h(H_mm_from_24, [(xa+xb)/2, (ya+yb)/2])[0]
    print(f"  {name}: px ({xa:.0f},{ya:.0f})..({xb:.0f},{yb:.0f}) [c0={lo:.1f},c1={hi:.1f}] -> X {Xmin:.2f}..{Xmax:.2f} (w={Xmax-Xmin:.2f}), Y {Ymin:.2f}..{Ymax:.2f} (h={Ymax-Ymin:.2f}), center=({ctr[0]:.2f},{ctr[1]:.2f})")
    back_vram.append({"center": [round(float(ctr[0]),2), round(float(ctr[1]),2)], "size_xy": [round(float(Xmax-Xmin),2), round(float(Ymax-Ymin),2)], "label": name})

# expw_21 backplate inner holes
im21 = Image.open(os.path.join(BASE, "extra/_work/exp_real_w/expw_21.jpg")).convert("RGB")
g21 = np.asarray(im21.convert("L"), dtype=float)
m21 = g21 < 80
m21[:170,:] = False; m21[685:,:] = False; m21[:,:208] = False; m21[:,1050:] = False
big21, small21 = [], []
for p in blobs(m21, 30):
    w = p[:,0].max()-p[:,0].min()+1; h = p[:,1].max()-p[:,1].min()+1
    sol_ratio = len(p)/(w*h)
    if not (0.85 < w/h < 1.15 and sol_ratio > 0.65):
        continue
    cx, cy = p[:,0].mean(), p[:,1].mean()
    if w > 38:
        big21.append((cx, cy))
    elif 10 < w < 15:
        small21.append((cx, cy))
big21 = np.array(big21); small21 = np.array(small21)
print("\nexpw_21 big holes n=", len(big21), np.round(big21, 2).tolist())
print("expw_21 small holes n=", len(small21), np.round(small21, 2).tolist())

# Target points on expw_24 (in its own px): 4 big spring holes + orange small rings (all backplate-related holes!)
# Note expw_21 has 4 big spring holes + 6 small holes; expw_24 has 4 big spring holes + ~7-9 orange rings (some are outer bracket holes not on backplate).
# Match expw_21 -> expw_24 with RANSAC similarity requiring the 4 big holes map to the 4 big holes:
src21 = np.vstack([big21, small21])
dst24 = np.vstack([hb, oc24])
# Seed from 2 pairs among big holes -> try all ordered pairs of big21 and hb
best21 = None
from cs_util import sim_matrix_from_pair
for i in range(4):
    for j in range(4):
        if i == j: continue
        for k in range(4):
            for l in range(4):
                if k == l: continue
                for refl in (False, True):
                    M21, t21 = sim_matrix_from_pair(big21[i], big21[j], hb[k], hb[l], refl)
                    # check remaining big holes
                    pb = big21 @ M21.T + t21
                    if max(np.min(np.linalg.norm(pb[:,None,:]-hb[None,:,:], axis=2), axis=1)) > 5.0:
                        continue
                    # refine affine using big21 -> matched hb + all inlier points
                    # find 1-1 matches on src21 vs dst24
                    proj = src21 @ M21.T + t21
                    pairs = []
                    for a in range(len(src21)):
                        for b_i in range(len(dst24)):
                            dd = np.hypot(proj[a,0]-dst24[b_i,0], proj[a,1]-dst24[b_i,1])
                            if dd < 5.0:
                                pairs.append((dd, a, b_i))
                    pairs.sort()
                    ua, ub = set(), set(); ma = []
                    for dd, a, b_i in pairs:
                        if a not in ua and b_i not in ub:
                            ua.add(a); ub.add(b_i); ma.append((a, b_i))
                    score = len(ma) + 3*sum(1 for a,_ in ma if a < 4)
                    if best21 is None or score > best21[0]:
                        best21 = (score, M21, t21)
M21, t21 = best21[1], best21[2]
for _ in range(6):
    proj = src21 @ M21.T + t21
    pairs = []
    for a in range(len(src21)):
        for b_i in range(len(dst24)):
            dd = np.hypot(proj[a,0]-dst24[b_i,0], proj[a,1]-dst24[b_i,1])
            if dd < 5.0:
                pairs.append((dd, a, b_i))
    pairs.sort()
    ua, ub = set(), set(); ma = []
    for dd, a, b_i in pairs:
        if a not in ua and b_i not in ub:
            ua.add(a); ub.add(b_i); ma.append((a, b_i, dd))
    s = src21[[a for a,_,_ in ma]]; d = dst24[[b for _,b,_ in ma]]
    # similarity LS
    sy = -1.0 if (M21[0,1]*M21[1,0] - M21[0,0]*M21[1,1]) < 0 else 1.0
    # general affine is fine too (plate flat, small perspective in expw_21? expw_21 looks orthographic)
    A = np.column_stack([s, np.ones(len(s))])
    sol, _, _, _ = np.linalg.lstsq(A, d, rcond=None)
    M21 = sol[:2, :].T; t21 = sol[2, :]
res21 = [m[2] for m in ma]
print(f"expw_21 -> expw_24 refined: {len(ma)} matched, big spring matched={sum(1 for a,_,_ in ma if a<4)}, mean res={np.mean(res21):.2f}px, max={max(res21):.2f}px")

H_24_from_21 = np.vstack([np.column_stack([M21, t21]), [0, 0, 1.0]])
H_mm_from_21 = H_mm_from_24 @ H_24_from_21
invH_21 = np.linalg.inv(H_mm_from_21)
invH_24 = np.linalg.inv(H_mm_from_24)

def mm_from_21(pts):
    return apply_h(H_mm_from_21, pts)
def mm_from_24(pts):
    return apply_h(H_mm_from_24, pts)

print("\nexpw_21 hole centers in master mm:")
for p, mm in zip(big21, mm_from_21(big21)):
    print(f"  big hole ({p[0]:.1f},{p[1]:.1f}) -> X={mm[0]:.2f}, Y={mm[1]:.2f}")
for p, mm in zip(small21, mm_from_21(small21)):
    print(f"  small hole ({p[0]:.1f},{p[1]:.1f}) -> X={mm[0]:.2f}, Y={mm[1]:.2f}")

# Thermal pads in expw_21: measure precise bboxes around 4 visual pad regions
# Visual pad centers in expw_21 px: (465,350), (465,432), (560,532), (642,532)
arr21 = np.asarray(im21, dtype=float)
pads21 = []
for (px0, py0) in [(465,350), (465,432), (560,532), (642,532)]:
    sub_g = g21[py0-45:py0+45, px0-45:px0+45]
    # pad is grey ~190-205, white plate >228 -> threshold < 216 and >150
    mask = (sub_g > 140) & (sub_g < 217)
    bs = blobs(mask, 800)
    p = max(bs, key=len)
    # use robust quantile bbox (1%..99%) of blob pixels to avoid stray anti-aliased corners
    xa, xb = np.percentile(p[:,0], 1) + px0 - 45, np.percentile(p[:,0], 99) + px0 - 45
    ya, yb = np.percentile(p[:,1], 1) + py0 - 45, np.percentile(p[:,1], 99) + py0 - 45
    # better: exact min/max after largest blob is clean
    xa, xb = px0 - 45 + p[:,0].min(), px0 - 45 + p[:,0].max()
    ya, yb = py0 - 45 + p[:,1].min(), py0 - 45 + p[:,1].max()
    cm = mm_from_21([(xa,ya),(xb,ya),(xb,yb),(xa,yb), ((xa+xb)/2,(ya+yb)/2)])
    Xmin, Ymin = cm[:4,0].min(), cm[:4,1].min()
    Xmax, Ymax = cm[:4,0].max(), cm[:4,1].max()
    ctr = cm[4]
    # pad thickness: check plate and pad brightness
    cols = arr21[int(yb-ya)*0 + int((ya+yb)/2), int((xa+xb)/2)]
    print(f"  pad near ({px0},{py0}): px ({xa:.0f},{ya:.0f})..({xb:.0f},{yb:.0f}) -> center=({ctr[0]:.2f},{ctr[1]:.2f}), size w={Xmax-Xmin:.2f}, h={Ymax-Ymin:.2f}, RGB={cols.round(0).tolist()}")
    pads21.append({"center": [round(float(ctr[0]),2), round(float(ctr[1]),2)], "size_xy": [round(float(Xmax-Xmin),2), round(float(Ymax-Ymin),2)]})

# Also backplate outline corners in expw_21 mapped to mm:
# White plate outer corners: find via bright plate mask g21 > 225
plate_m = g21 > 225
# restrict near plate bbox (200..1060, 165..690)
pm = np.zeros_like(plate_m); pm[165:690, 200:1060] = plate_m[165:690, 200:1060]
pp = max(blobs(pm, 10000), key=len)
px_min, px_max = pp[:,0].min(), pp[:,0].max()
py_min, py_max = pp[:,1].min(), pp[:,1].max()
# sample top/bottom/left/right edge lines robustly at clean scan positions
top_ys = [np.where(g21[:, x] > 225)[0].min() for x in range(400, 1000, 20) if len(np.where(g21[:, x] > 225)[0])]
bot_ys = [np.where(g21[160:700, x] > 225)[0].max()+160 for x in range(400, 1000, 20) if len(np.where(g21[160:700, x] > 225)[0])]
left_xs = [np.where(g21[y, 200:1060] > 225)[0].min()+200 for y in range(210, 640, 15) if len(np.where(g21[y, 200:1060] > 225)[0])]
right_xs = [np.where(g21[y, 200:1060] > 225)[0].max()+200 for y in range(210, 640, 15) if len(np.where(g21[y, 200:1060] > 225)[0])]
y_top_px, y_bot_px = np.median(top_ys), np.median(bot_ys)
x_left_px, x_right_px = np.median(left_xs), np.median(right_xs)
corners_mm = mm_from_21([(x_left_px, y_top_px), (x_right_px, y_top_px), (x_right_px, y_bot_px), (x_left_px, y_bot_px)])
print(f"\nBackplate inner plate px edges: x {x_left_px}..{x_right_px}, y {y_top_px}..{y_bot_px}")
print("Backplate plate corners in master mm (TL, TR, BR, BL in image):", np.round(corners_mm, 2).tolist())
Xmin_bp, Xmax_bp = corners_mm[:,0].min(), corners_mm[:,0].max()
Ymin_bp, Ymax_bp = corners_mm[:,1].min(), corners_mm[:,1].max()
print(f"Backplate plate XY bbox in master mm: X {Xmin_bp:.2f}..{Xmax_bp:.2f} (w={Xmax_bp-Xmin_bp:.2f}), Y {Ymin_bp:.2f}..{Ymax_bp:.2f} (h={Ymax_bp-Ymin_bp:.2f})")

# Save transforms & data
json.dump({
    "H_mm_from_back24": H_mm_from_24.tolist(),
    "H_mm_from_backplate21": H_mm_from_21.tolist(),
    "spring_holes_img07_mm": np.round(img07_to_mm_arr(h7), 2).tolist(),
    "back_vram": back_vram,
    "backplate_pads": pads21,
    "backplate_inner_xy_bbox": [round(float(Xmin_bp),2), round(float(Ymin_bp),2), round(float(Xmax_bp),2), round(float(Ymax_bp),2)],
}, open(os.path.join(CS, "back_registration.json"), "w", encoding="utf-8"), indent=2)

# Overlays to verify visually
vis7 = im7.resize((im7.width*2, im7.height*2), Image.Resampling.LANCZOS)
d7 = ImageDraw.Draw(vis7)
def p7(X, Y):
    return ((X - 45.13)*S*2 + 347.23*2, (597.0 - Y*S)*2)
for v in back_vram:
    cx, cy = v["center"]; w, h = v["size_xy"]
    d7.rectangle([p7(cx-w/2, cy+h/2), p7(cx+w/2, cy-h/2)], outline=(255, 0, 255), width=3)
for p in pads21:
    cx, cy = p["center"]; w, h = p["size_xy"]
    d7.rectangle([p7(cx-w/2, cy+h/2), p7(cx+w/2, cy-h/2)], outline=(0, 255, 0), width=3)
# front VRAM cyan boxes for comparison
for cx, cy, w, h in [(86.7,88.5,12.3,14.3),(104.0,88.5,12.3,14.3),(123.2,67.3,14.3,12.3),(123.2,50.4,14.3,12.3)]:
    d7.rectangle([p7(cx-w/2, cy+h/2), p7(cx+w/2, cy-h/2)], outline=(0, 220, 255), width=2)
save_cs(vis7.crop((300, 150, 1550, 1150)), "verify/back_vram_and_bp_pads_on_front_pcb.png")

# On expw_21 draw mapped PCB features (GPU die cyan, front VRAM red, back VRAM magenta, spring holes yellow)
vis21 = im21.copy()
d21 = ImageDraw.Draw(vis21)
def p21(X, Y):
    q = invH_21 @ np.array([X, Y, 1.0])
    return (q[0]/q[2], q[1]/q[2])
def poly_mm(d, f, x0, y0, x1, y1, col, w=3):
    d.polygon([f(x0,y0), f(x1,y0), f(x1,y1), f(x0,y1)], outline=col, width=w)
poly_mm(d21, p21, 88.5, 53.5, 102.5, 67.5, (0, 200, 255), 3)
for cx, cy, w, h in [(86.7,88.5,12.3,14.3),(104.0,88.5,12.3,14.3),(123.2,67.3,14.3,12.3),(123.2,50.4,14.3,12.3)]:
    poly_mm(d21, p21, cx-w/2, cy-h/2, cx+w/2, cy+h/2, (255, 40, 40), 3)
for v in back_vram:
    cx, cy = v["center"]; w, h = v["size_xy"]
    poly_mm(d21, p21, cx-w/2, cy-h/2, cx+w/2, cy+h/2, (255, 0, 255), 3)
save_cs(vis21, "verify/expw21_with_pcb_boxes.png")

# On expw_24 draw backplate pad outlines (yellow) and front VRAM (green)
vis24 = im24.copy()
d24 = ImageDraw.Draw(vis24)
def p24(X, Y):
    q = invH_24 @ np.array([X, Y, 1.0])
    return (q[0]/q[2], q[1]/q[2])
for p in pads21:
    cx, cy = p["center"]; w, h = p["size_xy"]
    poly_mm(d24, p24, cx-w/2, cy-h/2, cx+w/2, cy+h/2, (255, 210, 0), 4)
for cx, cy, w, h in [(86.7,88.5,12.3,14.3),(104.0,88.5,12.3,14.3),(123.2,67.3,14.3,12.3),(123.2,50.4,14.3,12.3)]:
    poly_mm(d24, p24, cx-w/2, cy-h/2, cx+w/2, cy+h/2, (0, 255, 120), 2)
save_cs(vis24, "verify/expw24_with_bp_pads_and_front_vram.png")
print("Done overlays.")
