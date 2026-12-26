import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import json
import numpy as np
from PIL import Image, ImageDraw
from collections import deque

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
im = Image.open(BASE + "/expreview_hi1200/backplate_outer_full.jpg").convert("RGB")

# Source pixel points (4 spring clearance hole centers on backplate outer image)
src_px = np.array([
    (578.5, 286.6),   # small X, small Y (closer to gold fingers)
    (804.6, 301.0),   # large X, small Y
    (578.0, 525.4),   # small X, large Y
    (805.2, 535.8),   # large X, large Y
], dtype=float)

# Corresponding mm (X, Y) from PCB calibrated measurements (spring_holes_img07_mm)
dst_mm = np.array([
    (71.78, 35.92),
    (120.11, 36.48),
    (71.92, 83.94),
    (119.31, 83.77),
], dtype=float)

def solve_h(src, dst):
    # find H mapping src -> dst (3x3, H[2,2]=1)
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([-x, -y, -1, 0, 0, 0, u*x, u*y, u])
        A.append([0, 0, 0, -x, -y, -1, v*x, v*y, v])
    A = np.array(A, dtype=float)
    _, _, Vt = np.linalg.svd(A)
    H = Vt[-1].reshape(3, 3)
    return H / H[2, 2]

H_px_to_mm = solve_h(src_px, dst_mm)
# Verify mapping of known points
for p, q in zip(src_px, dst_mm):
    hp = H_px_to_mm @ np.array([p[0], p[1], 1.0])
    hp = hp[:2]/hp[2]
    print("check", p, "->", np.round(hp, 2), "expected", q)

# Output canvas: X from -10 to 190 mm, Y_up from -10 to 145 mm, 6 px/mm
# Canvas pixel (cx, cy) corresponds to X = X0 + cx/ppm, Y = Y0 + (ch-1-cy)/ppm (Y increases UP on canvas)
X0, Y0 = -10.0, -10.0
W_MM, H_MM = 200.0, 160.0
PPM = 6.0
CW, CH = int(W_MM*PPM), int(H_MM*PPM)

# Build 4 canvas pixel corners -> their mm coords -> solve H mapping canvas_px -> src_px directly!
canvas_px_corners = np.array([
    (0, CH),          # bottom-left -> (X0, Y0)
    (CW, CH),         # bottom-right -> (X0+W_MM, Y0)
    (0, 0),           # top-left -> (X0, Y0+H_MM)
    (CW, 0),          # top-right -> (X0+W_MM, Y0+H_MM)
], dtype=float)
mm_corners = np.array([
    (X0, Y0), (X0+W_MM, Y0), (X0, Y0+H_MM), (X0+W_MM, Y0+H_MM)
], dtype=float)
# H mapping (X_mm, Y_mm) -> src_px
H_mm_to_px = np.linalg.inv(H_px_to_mm)
H_mm_to_px /= H_mm_to_px[2, 2]
# Now map canvas pixel -> mm -> src_px via homography composition or direct 4 pairs canvas_px -> src_px
src_for_canvas_corners = []
for m in mm_corners:
    v = H_mm_to_px @ np.array([m[0], m[1], 1.0])
    src_for_canvas_corners.append(v[:2]/v[2])
src_for_canvas_corners = np.array(src_for_canvas_corners)

# PIL perspective needs coeffs mapping OUTPUT (canvas px) -> INPUT (src px)
# Solve using linear equations directly for 8 unknowns (g,h in denominator)
A_rows = []
for (x, y), (u, v) in zip(canvas_px_corners, src_for_canvas_corners):
    A_rows.append([x, y, 1, 0, 0, 0, -u*x, -u*y])
    A_rows.append([0, 0, 0, x, y, 1, -v*x, -v*y])
b_vec = []
for (u, v) in src_for_canvas_corners:
    b_vec.extend([u, v])
coeffs = np.linalg.solve(np.array(A_rows, dtype=float), np.array(b_vec, dtype=float))

warped = im.transform((CW, CH), Image.Transform.PERSPECTIVE, tuple(coeffs), Image.Resampling.BICUBIC)
warped.save(BASE + "/measure/backplate09_rectified_mm.png")

# Draw mm grid with labels (X, Y)
grid_im = warped.copy()
d = ImageDraw.Draw(grid_im)
for xm in range(0, 190, 10):
    cx = int(round((xm - X0)*PPM))
    if 0 <= cx < CW:
        d.line([(cx, 0), (cx, CH)], fill=(255, 60, 60) if xm%20==0 else (120, 200, 255), width=1)
        d.text((cx+2, 4), f"X{xm}", fill=(200, 0, 0))
for ym in range(0, 145, 10):
    cy = int(round((Y0 + H_MM - ym)*PPM))
    if 0 <= cy < CH:
        d.line([(0, cy), (CW, cy)], fill=(255, 60, 60) if ym%20==0 else (120, 200, 255), width=1)
        d.text((4, cy+2), f"Y{ym}", fill=(200, 0, 0))
grid_im.save(BASE + "/measure/backplate09_rectified_mm_grid.png")

# Also compute mapping function src_px -> mm for arbitrary points (to map slot boxes etc)
def px_to_mm(pts):
    out = []
    for x, y in pts:
        v = H_px_to_mm @ np.array([x, y, 1.0])
        out.append((v[0]/v[2], v[1]/v[2]))
    return np.array(out)

# Find 6 perimeter screws on original: bright silver ring with dark cross near perimeter
# Coordinates read from grid image:
screw_px_approx = [(308, 182), (796, 214), (1041, 239), (236, 629), (858, 679), (1040, 706)]
print("\n6 perimeter screw approximate mm (from approx px centers):")
arr_o = np.asarray(im).astype(float)
g_o = arr_o.mean(axis=2)
refined_screws = []
for sx, sy in screw_px_approx:
    # find dark cross/inner circle centroid within 12px
    sub = g_o[sy-12:sy+13, sx-12:sx+13]
    # cross is darker than bright screw face (~200)
    thr = np.median(sub) * 0.55
    ys, xs = np.where(sub < thr)
    if len(xs):
        rx = sx-12 + xs.mean(); ry = sy-12 + ys.mean()
    else:
        rx, ry = sx, sy
    mm = px_to_mm([(rx, ry)])[0]
    refined_screws.append((round(float(mm[0]),2), round(float(mm[1]),2)))
    print(f"  px~({sx},{sy}) refined ({rx:.1f},{ry:.1f}) -> mm (X={mm[0]:.2f}, Y={mm[1]:.2f})")

# Detect diagonal vent slots on warped mm image (dark elongated blobs on white backplate in right region)
wa = np.asarray(warped.convert("L")).astype(float)
# Slots are dark (<120) on white (>220). Region X > 125, Y between 10 and 120 to avoid ports/text
mask = wa < 135
# restrict to X>125 region (cx > (125-X0)*PPM)
mask[:, :int((125-X0)*PPM)] = False
mask[:int((Y0+H_MM-122)*PPM), :] = False  # Y > 122 masked out
mask[int((Y0+H_MM-5)*PPM):, :] = False   # Y < 5 masked out
Hh, Ww = mask.shape
vis = np.zeros_like(mask, dtype=bool)
slots = []
for yy in range(0, Hh, 1):
    # vectorized row scan for speed
    xs_row = np.where(mask[yy] & ~vis[yy])[0]
    for xx in xs_row:
        if vis[yy, xx] or not mask[yy, xx]:
            continue
        q = deque([(xx, yy)]); vis[yy, xx] = True
        pts = []
        while q:
            x0_, y0_ = q.popleft(); pts.append((x0_, y0_))
            for nx, ny in ((x0_+1,y0_),(x0_-1,y0_),(x0_,y0_+1),(x0_,y0_-1)):
                if 0<=nx<Ww and 0<=ny<Hh and not vis[ny,nx] and mask[ny,nx]:
                    vis[ny,nx]=True; q.append((nx,ny))
        if len(pts) < 120:
            continue
        arr_p = np.array(pts, dtype=float)
        cx_px, cy_px = arr_p.mean(axis=0)
        X = X0 + cx_px/PPM
        Y = Y0 + (CH - cy_px)/PPM
        # PCA for orientation & length/width
        cov = np.cov(arr_p.T)
        vals, vecs = np.linalg.eigh(cov)
        major = vecs[:, 1]
        # direction angle in mm coords (dX, dY): px dx -> dX = dx/PPM, dY = -dy/PPM
        dx_mm = major[0]; dy_mm = -major[1]
        ang_deg = np.degrees(np.arctan2(dy_mm, dx_mm))
        proj = (arr_p - arr_p.mean(axis=0)) @ major
        perp = (arr_p - arr_p.mean(axis=0)) @ vecs[:, 0]
        length_mm = (proj.max() - proj.min()) / PPM
        width_mm = (perp.max() - perp.min()) / PPM
        slots.append((X, Y, length_mm, width_mm, ang_deg, len(pts)))

print("\nDetected slots on backplate (X, Y, length, width, angle_deg, area_px):", len(slots))
slots_valid = [s for s in slots if 3.0 < s[3] < 12.0 and s[2] > 3.0]
slots_valid.sort(key=lambda s: (round(s[0]/10), -s[1]))
for s in slots_valid:
    print(f"  center=({s[0]:6.2f}, {s[1]:6.2f}) L={s[2]:5.2f} W={s[3]:4.2f} angle={s[4]:6.1f} deg area={s[5]}")

# Save detected slots overlay on rectified image
ov = warped.copy()
d2 = ImageDraw.Draw(ov)
for X, Y, L, W, ang, area in slots_valid:
    cx = (X - X0)*PPM; cy = (Y0 + H_MM - Y)*PPM
    r = 6
    d2.ellipse([cx-r, cy-r, cx+r, cy+r], outline=(255,0,0), width=2)
    d2.text((cx+6, cy-6), f"{X:.0f},{Y:.0f}", fill=(255,0,0))
ov.save(BASE + "/measure/backplate09_slots_detected.png")

json_out = {
    "perimeter_screws_xy": refined_screws,
    "spring_holes_xy": [[round(float(x),2), round(float(y),2)] for x,y in dst_mm],
    "vent_slots": [
        {"center": [round(s[0],2), round(s[1],2)], "length": round(s[2],2), "width": round(s[3],2), "angle_deg": round(s[4],1)}
        for s in slots_valid
    ],
}
json.dump(json_out, open(BASE + "/measure/backplate_outer_measured.json", "w"), indent=2)
print("Saved backplate_outer_measured.json")
