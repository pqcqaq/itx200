import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json
import numpy as np
from PIL import Image, ImageDraw
from collections import deque

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CS = os.path.join(BASE, "cooler_study")

S = 4.2154
def img07_to_mm(x, y):
    return np.array([(x - 347.23) / S + 45.13, (597.0 - y) / S])
def mm_to_img07(X, Y):
    return np.array([(X - 45.13) * S + 347.23, 597.0 - Y * S])

def blobs(mask, min_area=10):
    H, W = mask.shape
    vis = np.zeros_like(mask, dtype=bool)
    out = []
    ys, xs = np.where(mask)
    for y0, x0 in zip(ys, xs):
        if vis[y0, x0]:
            continue
        stack = [(x0, y0)]
        vis[y0, x0] = True
        pts = []
        while stack:
            x, y = stack.pop()
            pts.append((x, y))
            for nx in (x-1, x, x+1):
                for ny in (y-1, y, y+1):
                    if 0 <= nx < W and 0 <= ny < H and mask[ny, nx] and not vis[ny, nx]:
                        vis[ny, nx] = True
                        stack.append((nx, ny))
        if len(pts) >= min_area:
            p = np.array(pts, dtype=float)
            out.append(p)
    return out

def orange_rings(path, box):
    im = Image.open(path).convert("RGB")
    arr = np.asarray(im, dtype=float)
    R, G, B = arr[:,:,0], arr[:,:,1], arr[:,:,2]
    x0, y0, x1, y1 = box
    m = np.zeros(R.shape, dtype=bool)
    m[y0:y1, x0:x1] = (R[y0:y1, x0:x1] > 110) & (R[y0:y1, x0:x1] - B[y0:y1, x0:x1] > 40) & (R[y0:y1, x0:x1] - G[y0:y1, x0:x1] > 18)
    g = np.asarray(im.convert("L"), dtype=float)
    rings = []
    for p in blobs(m, 40):
        xmin, ymin, xmax, ymax = p[:,0].min(), p[:,1].min(), p[:,0].max(), p[:,1].max()
        w, h = xmax - xmin + 1, ymax - ymin + 1
        if not (20 <= w <= 60 and 20 <= h <= 60):
            continue
        if not (0.75 < w/h < 1.33):
            continue
        cx, cy = (xmin+xmax)/2.0, (ymin+ymax)/2.0
        # dark hole at center check: central 10x10 mean gray must be darker than ring mean
        ccx, ccy = int(round(cx)), int(round(cy))
        inner_g = g[ccy-5:ccy+6, ccx-5:ccx+6].mean()
        ring_g = g[p[:,1].astype(int), p[:,0].astype(int)].mean()
        if inner_g > ring_g + 12 or inner_g > 110:
            continue
        rings.append((float(cx), float(cy), float(w), float(inner_g), float(len(p))))
    rings.sort(key=lambda r: r[2], reverse=True)
    return rings

r_front = orange_rings(os.path.join(BASE, "expreview_w_1000/img_07.jpg"), (140, 90, 870, 600))
print("Front PCB orange rings (cx, cy, w_px, inner_g, area):")
for r in r_front:
    X, Y = img07_to_mm(r[0], r[1])
    print(f"  px=({r[0]:.1f},{r[1]:.1f}) mm=({X:.2f},{Y:.2f}) w={r[2]:.0f} inner_g={r[3]:.0f}")

r_back = orange_rings(os.path.join(BASE, "extra/_work/exp_real_w/expw_24.jpg"), (150, 100, 1050, 710))
print("Back PCB orange rings:")
for r in r_back:
    print(f"  px=({r[0]:.1f},{r[1]:.1f}) w={r[2]:.0f} inner_g={r[3]:.0f}")

# Spring rings = 4 with largest w (or near w~45-55 on front, ~50 on back); let's inspect distribution
# Instead find the 4 big dark holes directly on both PCBs for rock-solid initial alignment
def big_dark_holes(path, box, min_a, max_a):
    im = Image.open(path).convert("RGB")
    g = np.asarray(im.convert("L"), dtype=float)
    x0, y0, x1, y1 = box
    m = np.zeros(g.shape, dtype=bool)
    m[y0:y1, x0:x1] = g[y0:y1, x0:x1] < 30
    hs = []
    for p in blobs(m, min_a):
        if len(p) > max_a:
            continue
        w = p[:,0].max()-p[:,0].min()+1
        h = p[:,1].max()-p[:,1].min()+1
        if 0.7 < w/h < 1.4 and 8 <= w <= 30:
            hs.append((float(p[:,0].mean()), float(p[:,1].mean()), float(w)))
    return hs

h_front = big_dark_holes(os.path.join(BASE, "expreview_w_1000/img_07.jpg"), (430, 215, 700, 475), 120, 400)
h_back = big_dark_holes(os.path.join(BASE, "extra/_work/exp_real_w/expw_24.jpg"), (370, 250, 700, 570), 150, 600)
print("front spring dark holes:", h_front)
print("back spring dark holes:", h_back)

# Sort spring holes into TL, TR, BL, BR in mm front frame:
# front image: X right, Y up -> TL=(min x, min y_px), TR=(max x, min y_px), BL=(min x, max y_px), BR=(max x, max y_px)
def sort4_quad_front(pts):
    pts = np.array([(p[0], p[1]) for p in pts])
    # order by angle around centroid or simply TL,TR,BR,BL via sorting
    c = pts.mean(axis=0)
    # TL: x<c, y<c; TR: x>c, y<c; BR: x>c, y>c; BL: x<c, y>c
    tl = min(pts, key=lambda p: p[0]+p[1])
    br = max(pts, key=lambda p: p[0]+p[1])
    tr = max(pts, key=lambda p: p[0]-p[1])
    bl = min(pts, key=lambda p: p[0]-p[1])
    return np.array([tl, tr, br, bl], dtype=float)

Qf = sort4_quad_front(h_front)  # in img_07 px
Qb = sort4_quad_front(h_back)   # in expw_24 px (image frame: fingers at bottom, mirrored horizontally relative to front!)
# Qb in image coords: top-left of image corresponds to physical TR (since mirrored X)!
# Let's handle by RANSAC over 24 permutations of matching 4 front to 4 back holes!

def homography(src, dst):
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u*x, -u*y])
        A.append([0, 0, 0, x, y, 1, -v*x, -v*y])
    h = np.linalg.solve(np.array(A, dtype=float), np.array(dst, dtype=float).reshape(-1)) if False else None
    b = np.array(dst, dtype=float).reshape(-1)
    h = np.linalg.lstsq(np.array(A, dtype=float), b, rcond=None)[0]
    return np.array([[h[0], h[1], h[2]], [h[3], h[4], h[5]], [h[6], h[7], 1.0]])

def apply_h(H, pts):
    pts = np.asarray(pts, dtype=float)
    ones = np.ones((len(pts), 1))
    q = (H @ np.column_stack([pts, ones]).T).T
    return q[:, :2] / q[:, 2:3]

# RANSAC affine from 3 pairs of orange rings or spring hole quads to align expw_24 to img_07
from itertools import permutations
best = None
rng = np.random.default_rng(42)
# use affine RANSAC on all orange ring centers + spring hole centers
Pf = np.array([(r[0], r[1]) for r in r_front] + [(h[0], h[1]) for h in h_front])
Pb = np.array([(r[0], r[1]) for r in r_back] + [(h[0], h[1]) for h in h_back])
# initial similarity approx from spring holes: try all bijections of 4 spring holes, fit affine from 3, score inliers
for perm in permutations(range(4)):
    src = Qb[list(perm)]
    dst = Qf
    # try each subset of 3 of 4
    for skip in range(4):
        idx = [i for i in range(4) if i != skip]
        s3 = src[idx]; d3 = dst[idx]
        A = np.column_stack([s3, np.ones(3)])
        M = np.linalg.solve(A, d3)  # 3x2: [x,y,1] @ M = [u,v]
        H = np.array([[M[0,0], M[1,0], M[2,0]], [M[0,1], M[1,1], M[2,1]], [0, 0, 1.0]])
        proj = apply_h(H, Pb)
        # nearest neighbor distance to Pf
        dmat = np.linalg.norm(proj[:, None, :] - Pf[None, :, :], axis=2)
        dmin = dmat.min(axis=1)
        inl = dmin < 4.0
        score = int(inl.sum())
        if best is None or score > best[0]:
            best = (score, H, inl, dmin)
print(f"PCB back->front initial best inliers: {best[0]} / {len(Pb)}")

# refine with iterative closest point homography/affine on inliers
H = best[1]
for it in range(5):
    proj = apply_h(H, Pb)
    dmat = np.linalg.norm(proj[:, None, :] - Pf[None, :, :], axis=2)
    j = dmat.argmin(axis=1)
    dmin = dmat[np.arange(len(Pb)), j]
    keep = dmin < 4.0
    src = Pb[keep]; dst = Pf[j[keep]]
    # affine least squares
    A = np.column_stack([src, np.ones(len(src))])
    M, _, _, _ = np.linalg.lstsq(A, dst, rcond=None)
    H = np.array([[M[0,0], M[1,0], M[2,0]], [M[0,1], M[1,1], M[2,1]], [0, 0, 1.0]])
print("PCB back->front refined affine residuals (px in img_07):")
proj = apply_h(H, src)
res = np.linalg.norm(proj - dst, axis=1)
print(f"  n={len(src)}, mean res={res.mean():.2f} px ({res.mean()/S:.3f} mm), max={res.max():.2f} px")
for s, d in zip(src, dst):
    print(f"  back ({s[0]:.1f},{s[1]:.1f}) -> front ({d[0]:.1f},{d[1]:.1f})")

# Convert expw_24 px directly to master mm (X,Y):
# master px in img_07 = apply_h(H, p24); then img07_to_mm
def back24_to_mm(pts):
    p7 = apply_h(H, np.asarray(pts, dtype=float).reshape(-1, 2))
    return np.array([img07_to_mm(x, y) for x, y in p7])

# Check where back VRAM chips land:
# In expw_24, find 4 dark rectangular chips M501..M504 inside windows:
im24 = Image.open(os.path.join(BASE, "extra/_work/exp_real_w/expw_24.jpg")).convert("RGB")
g24 = np.asarray(im24.convert("L"), dtype=float)
# Windows for 4 chips estimated from full view:
wins = [(340, 220, 530, 315), (340, 335, 435, 425), (340, 425, 435, 515), (535, 220, 625, 310)]
print("\nBack VRAM chips in master mm:")
back_vram = []
for (x0, y0, x1, y1) in wins:
    sub = g24[y0:y1, x0:x1]
    # chip body is very dark uniform (~22-32) vs PCB (~35-45)? Let's print percentiles and use < percentile
    thr = np.percentile(sub, 30)
    m = sub < max(thr, 28)
    # fill to bbox of largest connected component
    bs = blobs(m, 200)
    b = max(bs, key=len)
    xa, xb = x0 + b[:,0].min(), x0 + b[:,0].max()
    ya, yb = y0 + b[:,1].min(), y0 + b[:,1].max()
    corners_mm = back24_to_mm([(xa, ya), (xb, ya), (xb, yb), (xa, yb)])
    corners_mm = np.array(corners_mm)
    Xmin, Ymin = corners_mm.min(axis=0); Xmax, Ymax = corners_mm.max(axis=0)
    print(f"  window {(x0,y0,x1,y1)} px bbox ({xa},{ya})..({xb},{yb}) -> X {Xmin:.2f}..{Xmax:.2f} (w={Xmax-Xmin:.2f}), Y {Ymin:.2f}..{Ymax:.2f} (h={Ymax-Ymin:.2f}), center=({(Xmin+Xmax)/2:.2f},{(Ymin+Ymax)/2:.2f})")
    back_vram.append(((Xmin+Xmax)/2, (Ymin+Ymax)/2, Xmax-Xmin, Ymax-Ymin))

# Now expw_21 (white backplate inner):
# Detect 4 big black holes and small holes
im21 = Image.open(os.path.join(BASE, "extra/_work/exp_real_w/expw_21.jpg")).convert("RGB")
g21 = np.asarray(im21.convert("L"), dtype=float)
dark21 = g21 < 55
reg = np.zeros_like(dark21); reg[170:685, 208:1050] = True
bs21 = blobs(dark21 & reg, 20)
holes21_big, holes21_small = [], []
for p in bs21:
    w = p[:,0].max()-p[:,0].min()+1; h = p[:,1].max()-p[:,1].min()+1
    if not (0.75 < w/h < 1.33):
        continue
    cx, cy = p[:,0].mean(), p[:,1].mean()
    if w > 35 and len(p) > 1500:
        holes21_big.append((cx, cy, w))
    elif 12 < w < 30 and len(p) > 100:
        # exclude vent slots (elongated filtered by w/h, but vent ends might connect? check solidity)
        if len(p) / (w*h) > 0.6:
            holes21_small.append((cx, cy, w))
print("\nexpw_21 big holes:", [(round(a,1), round(b,1), round(w,1)) for a,b,w in holes21_big])
print("expw_21 small holes:", [(round(a,1), round(b,1), round(w,1)) for a,b,w in holes21_small])

# Match expw_21 holes to expw_24 PCB holes (4 big spring + small orange rings)!
# In back view (expw_24), small orange rings are backplate screws going into PCB back!
# Also in expw_09 outer backplate, 6 perimeter screws were visible; here we have small rings in expw_21:
# Let's RANSAC similarity between holes21 (big+small) and holes in expw_24 (big dark holes + small orange ring centers from r_back)
Pb_big = [(h[0], h[1]) for h in h_back]
Pb_pts = np.array(Pb_big + [(r[0], r[1]) for r in r_back if r[2] < 40])
P21_pts = np.array([(a, b) for a, b, w in holes21_big] + [(a, b) for a, b, w in holes21_small])
P21_big = np.array([(a, b) for a, b, w in holes21_big])

# Try mapping P21_big to h_back quads under 24 permutations -> similarity from 2 points, score inliers on all points
best21 = None
for perm in permutations(range(4)):
    src = P21_big[list(perm)]
    dst = np.array(Pb_big)
    for i in range(4):
        for j in range(i+1, 4):
            p1, p2 = src[i], src[j]
            q1, q2 = dst[i], dst[j]
            v = p2 - p1; w = q2 - q1
            # complex similarity: scale & rotation (det>0) AND also allow reflection? H21 will map back-view to back-view (both viewed from -Z side? expw_24 is PCB back viewed from -Z, expw_21 is backplate inner viewed from +Z? Let's allow BOTH det>0 and det<0!)
            for refl in (1, -1):
                vv = np.array([v[0], refl*v[1]])
                # matrix R such that R @ vv = w and orientation scaled
                # use complex: z = vx + i*vy' ; w = c * z
                z = complex(vv[0], vv[1]); zz = complex(w[0], w[1])
                c = zz / z
                # map point p: q = q1 + c * (p - p1) with appropriate y reflection
                def apply_sim(P, p1=p1, q1=q1, c=c, refl=refl):
                    P = np.asarray(P, dtype=float)
                    out = []
                    for x, y in P:
                        dz = complex(x - p1[0], refl*(y - p1[1])) * c
                        out.append((q1[0] + dz.real, q1[1] + dz.imag))
                    return np.array(out)
                proj = apply_sim(P21_pts)
                dmat = np.linalg.norm(proj[:, None, :] - Pb_pts[None, :, :], axis=2)
                dmin = dmat.min(axis=1)
                inl = dmin < 6.0
                # bonus if big holes map to big holes
                proj_big = apply_sim(P21_big)
                dbig = np.linalg.norm(proj_big[:, None, :] - np.array(Pb_big)[None, :, :], axis=2).min(axis=1)
                score = int(inl.sum()) + 5 * int((dbig < 8.0).sum())
                if best21 is None or score > best21[0]:
                    best21 = (score, p1, q1, c, refl, proj_big)

print("expw_21 -> expw_24 initial best score:", best21[0])
# refine using all matched pairs via similarity least squares (with reflection)
_, p1, q1, c, refl, _ = best21
for it in range(5):
    proj = None
    # apply current sim
    def sim_cur(P):
        out = []
        for x, y in P:
            dz = complex(x - p1[0], refl*(y - p1[1])) * c
            out.append((q1[0] + dz.real, q1[1] + dz.imag))
        return np.array(out)
    proj = sim_cur(P21_pts)
    dmat = np.linalg.norm(proj[:, None, :] - Pb_pts[None, :, :], axis=2)
    j = dmat.argmin(axis=1)
    dmin = dmat[np.arange(len(P21_pts)), j]
    keep = dmin < 6.0
    # least squares for complex c and offset t: w_k = c * z_k + t -> linear in (cr, ci, tr, ti)
    Z = []
    W = []
    for (x, y) in P21_pts[keep]:
        Z.append([x, refl*y])
    Z = np.array(Z)
    W = Pb_pts[j[keep]]
    # w_x = cr*x - ci*(refl*y) + tx ; w_y = ci*x + cr*(refl*y) + ty
    A = []
    b = []
    for (zx, zy), (wx, wy) in zip(Z, W):
        A.append([zx, -zy, 1, 0]); b.append(wx)
        A.append([zy, zx, 0, 1]); b.append(wy)
    sol, _, _, _ = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)
    cr, ci, tx, ty = sol
    c = complex(cr, ci)
    # new mapping q = M @ p + t where M = [[cr, -ci*refl],[ci*refl? ...]] let's define affine directly:
    # w_x = cr*x + (-ci*refl)*y + tx ; w_y = (ci)*x + (cr*refl)*y + ty -> check: z=x+i*refl*y; c*z = (cr+ici)(x+i refl y) = cr x - ci refl y + i(ci x + cr refl y)
    M = np.array([[cr, -ci*refl], [ci, cr*refl]])
    t = np.array([tx, ty])
    def sim_cur(P, M=M, t=t):
        return np.asarray(P) @ M.T + t

M21_to_24 = M; t21_to_24 = t
print(f"expw_21 -> expw_24 matched {keep.sum()} pts, residuals px:", np.round(np.linalg.norm(sim_cur(P21_pts[keep]) - Pb_pts[j[keep]], axis=1), 2))
print("M21_to_24 linear scale:", np.sqrt(abs(np.linalg.det(M21_to_24))), "det:", np.linalg.det(M21_to_24))

def mm21(pts):
    p24 = np.asarray(pts, dtype=float).reshape(-1, 2) @ M21_to_24.T + t21_to_24
    return back24_to_mm(p24)

# Verify backplate inner hole centers in master mm:
print("\nBackplate inner (expw_21) features in master mm:")
big_mm = mm21(P21_big)
for p, orig in zip(big_mm, P21_big):
    print(f"  big hole px({orig[0]:.1f},{orig[1]:.1f}) -> X={p[0]:.2f}, Y={p[1]:.2f}")
for p, orig in zip(mm21([(a,b) for a,b,w in holes21_small]), holes21_small):
    print(f"  small hole px({orig[0]:.1f},{orig[1]:.1f}) -> X={p[0]:.2f}, Y={p[1]:.2f}")

# Thermal pads in expw_21: grey rectangles inside white plate
# Grey pad color around R~190,G~200,B~205 (bluish grey) vs white plate ~235
arr21 = np.asarray(im21, dtype=float)
# pad mask: brightness between 150 and 218, and B - R > 2 or just brightness < 218 inside region away from holes
Rr, Gg, Bb = arr21[:,:,0], arr21[:,:,1], arr21[:,:,2]
pmask = (g21 > 150) & (g21 < 216) & (Rr < 215)
# restrict to central area x 390..700, y 300..580 where pads are
regp = np.zeros_like(pmask); regp[300:585, 390:700] = True
# exclude black hole neighborhoods (holes are dark <55, dilate hole mask by 8px)
from PIL import ImageFilter
hole_dil = np.asarray(Image.fromarray(((g21<80)*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(17))) > 0
pmask = pmask & regp & (~hole_dil)
pblobs = blobs(pmask, 500)
print("\nBackplate thermal pads detected in expw_21:")
pads21 = []
for p in pblobs:
    xa, xb = p[:,0].min(), p[:,0].max()
    ya, yb = p[:,1].min(), p[:,1].max()
    # corners -> mm
    cmm = mm21([(xa, ya), (xb, ya), (xb, yb), (xa, yb)])
    Xmin, Ymin = cmm.min(axis=0); Xmax, Ymax = cmm.max(axis=0)
    # also centroid mapped (more robust for slightly skewed blobs)
    ctr_mm = mm21([(p[:,0].mean(), p[:,1].mean())])[0]
    w_mm = (Xmax - Xmin); h_mm = (Ymax - Ymin)
    # average color of pad interior
    cols = arr21[p[:,1].astype(int), p[:,0].astype(int)].mean(axis=0)
    print(f"  px bbox ({xa:.0f},{ya:.0f})..({xb:.0f},{yb:.0f}) -> center=({ctr_mm[0]:.2f},{ctr_mm[1]:.2f}), bbox center=({(Xmin+Xmax)/2:.2f},{(Ymin+Ymax)/2:.2f}), size w={w_mm:.2f}, h={h_mm:.2f}, meanRGB={cols.round(0)}")
    pads21.append({"center": [round(float(ctr_mm[0]),2), round(float(ctr_mm[1]),2)], "size_xy": [round(float(w_mm),2), round(float(h_mm),2)]})

# Save H (expw_24 -> img_07) and backplate transform to JSON for reuse
H_mm_24 = np.zeros((3,3))
# build mapping from img_07 px -> master mm homogeneous: x_mm = (x - 347.23)/S + 45.13, y_mm = (597 - y)/S
T_mm_from_img07 = np.array([
    [1/S, 0, 45.13 - 347.23/S],
    [0, -1/S, 597.0/S],
    [0, 0, 1.0]
])
H_mm_from_back24 = T_mm_from_img07 @ H
H_mm_from_backplate21 = H_mm_from_back24 @ np.array([[M21_to_24[0,0], M21_to_24[0,1], t21_to_24[0]], [M21_to_24[1,0], M21_to_24[1,1], t21_to_24[1]], [0,0,1.0]])
json.dump({
    "H_mm_from_back24": H_mm_from_back24.tolist(),
    "H_mm_from_backplate21": H_mm_from_backplate21.tolist(),
    "back_vram": back_vram,
    "backplate_pads": pads21,
}, open(os.path.join(CS, "back_registration.json"), "w", encoding="utf-8"), indent=2)

# Draw verification overlays:
# 1) back VRAM boxes and backplate pad boxes on img_07
vis = Image.open(os.path.join(BASE, "expreview_w_1000/img_07.jpg")).convert("RGB")
vis = vis.resize((vis.width*2, vis.height*2), Image.Resampling.LANCZOS)
d = ImageDraw.Draw(vis)
def px7(X, Y):
    x, y = mm_to_img07(X, Y)
    return (x*2, y*2)
for cx, cy, w, h in back_vram:
    p0 = px7(cx-w/2, cy+h/2); p1 = px7(cx+w/2, cy-h/2)
    d.rectangle([p0, p1], outline=(255, 0, 255), width=3)
for p in pads21:
    (cx, cy), (w, h) = p["center"], p["size_xy"]
    p0 = px7(cx-w/2, cy+h/2); p1 = px7(cx+w/2, cy-h/2)
    d.rectangle([p0, p1], outline=(0, 255, 0), width=2)
for X, Y in big_mm:
    x, y = px7(X, Y)
    d.ellipse((x-8, y-8, x+8, y+8), outline=(0, 255, 255), width=3)
save_cs(vis.crop((240, 120, 1760, 1220)), "verify/back_vram_pads_on_pcb_front.png")

# 2) draw mapped PCB-front reference boxes (GPU substrate, M1..M4, spring holes) onto expw_21 and expw_24
H_mm_21 = np.array(H_mm_from_backplate21)
H_21_from_mm = np.linalg.inv(H_mm_21)
def mm_to_21(X, Y):
    q = H_21_from_mm @ np.array([X, Y, 1.0])
    return (q[0]/q[2], q[1]/q[2])
vis21 = im21.copy()
d21 = ImageDraw.Draw(vis21)
# draw front M1..M4 (red) and back VRAM (magenta) and GPU die (cyan)
for (x0, y0, x1, y1), name in [((80.55,81.35,92.85,95.65),"M3f"),((97.85,81.35,110.15,95.65),"M4f"),((116.05,61.15,130.35,73.45),"M1f"),((116.05,44.25,130.35,56.55),"M2f")]:
    pts = [mm_to_21(x0,y0), mm_to_21(x1,y0), mm_to_21(x1,y1), mm_to_21(x0,y1)]
    d21.polygon(pts, outline=(255,0,0), width=3)
for cx, cy, w, h in back_vram:
    pts = [mm_to_21(cx-w/2,cy-h/2), mm_to_21(cx+w/2,cy-h/2), mm_to_21(cx+w/2,cy+h/2), mm_to_21(cx-w/2,cy+h/2)]
    d21.polygon(pts, outline=(255,0,255), width=3)
for x0, y0, x1, y1 in [(88.5,53.5,102.5,67.5)]:
    pts = [mm_to_21(x0,y0), mm_to_21(x1,y0), mm_to_21(x1,y1), mm_to_21(x0,y1)]
    d21.polygon(pts, outline=(0,200,255), width=3)
save_cs(vis21, "verify/expw21_mapped_front_back_boxes.png")

H_24_from_mm = np.linalg.inv(H_mm_from_back24)
def mm_to_24(X, Y):
    q = H_24_from_mm @ np.array([X, Y, 1.0])
    return (q[0]/q[2], q[1]/q[2])
vis24 = im24.copy()
d24 = ImageDraw.Draw(vis24)
for (x0, y0, x1, y1) in [(80.55,81.35,92.85,95.65),(97.85,81.35,110.15,95.65),(116.05,61.15,130.35,73.45),(116.05,44.25,130.35,56.55)]:
    pts = [mm_to_24(x0,y0), mm_to_24(x1,y0), mm_to_24(x1,y1), mm_to_24(x0,y1)]
    d24.polygon(pts, outline=(0,255,0), width=3)
for p in pads21:
    (cx, cy), (w, h) = p["center"], p["size_xy"]
    pts = [mm_to_24(cx-w/2,cy-h/2), mm_to_24(cx+w/2,cy-h/2), mm_to_24(cx+w/2,cy+h/2), mm_to_24(cx-w/2,cy+h/2)]
    d24.polygon(pts, outline=(255,200,0), width=3)
save_cs(vis24, "verify/expw24_mapped_front_and_pads.png")
print("Saved verification overlays.")
