import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font

im = load_rel("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)
arr = np.asarray(im, dtype=float)

# 1. Clean lines:
# Top front edge line (parallel X)
top_pts = []
for x in range(295, 815, 3):
    yexp = 146 + (x-280)*0.223
    ya, yb = int(yexp)-8, int(yexp)+10
    gr = np.diff(g[ya:yb, x])
    top_pts.append((x, ya+int(np.argmax(gr))+0.5))
top_pts = np.array(top_pts)
mt, bt = np.polyfit(top_pts[:,0], top_pts[:,1], 1)
top_pts = top_pts[np.abs(top_pts[:,1]-(mt*top_pts[:,0]+bt))<1.2]
mt, bt = np.polyfit(top_pts[:,0], top_pts[:,1], 1)

# Gold finger bottom line (parallel X): gold mask R-B>35 in y 600..700
Rr, Bb = arr[:,:,0], arr[:,:,2]
ys_g, xs_g = np.where((Rr - Bb) > 35)
fx, fy = [], []
for x in range(360, 645):
    yy = ys_g[(xs_g==x) & (ys_g>600) & (ys_g<700)]
    if len(yy) > 5:
        fx.append(x); fy.append(yy.max())
mf, bf = np.polyfit(fx, fy, 1)
print(f"top front line: y={mt:.5f}x+{bt:.2f}; finger bottom line: y={mf:.5f}x+{bf:.2f} (n={len(fx)})")

# Left & right front vertical lines (parallel Y)
right_pts = []
for y in range(285, 625, 3):
    xexp = 832 + (y-285)*0.019
    xa, xb = int(xexp)-7, int(xexp)+7
    gr = np.diff(g[y, xa:xb])
    right_pts.append((xa+int(np.argmin(gr))+0.5, y))
right_pts = np.array(right_pts)
ar, cr = np.polyfit(right_pts[:,1], right_pts[:,0], 1)
right_pts = right_pts[np.abs(right_pts[:,0]-(ar*right_pts[:,1]+cr))<1.2]
ar, cr = np.polyfit(right_pts[:,1], right_pts[:,0], 1)

left_pts = []
for y in range(160, 530, 3):
    xexp = 278.5 - 0.025*(y-150)
    xa, xb = int(xexp)-5, int(xexp)+6
    seg = g[y, xa:xb]
    left_pts.append((xa+int(np.argmax(seg)), y))
left_pts = np.array(left_pts)
al, cl = np.polyfit(left_pts[:,1], left_pts[:,0], 1)
left_pts = left_pts[np.abs(left_pts[:,0]-(al*left_pts[:,1]+cl))<1.5]
al, cl = np.polyfit(left_pts[:,1], left_pts[:,0], 1)

# 39.8 arrow line and top-left thickness edge line (parallel Z):
# 39.8 tips from visual grid crop: back tip (205.5, 172.5), front tip (256.5, 130.5) -> refine with dark mask comp_tip along direction
def line_inter_2d(m1, b1, m2, b2):
    x = (b2-b1)/(m1-m2)
    return np.array([x, m1*x+b1])

# Left/right vertical lines as x = a*y + c -> [1, -a, -c] homogeneous
l_left = np.array([1.0, -al, -cl]); l_right = np.array([1.0, -ar, -cr])
l_top = np.array([-mt, 1.0, -bt])  # -m*x + y - b = 0
l_fg = np.array([-mf, 1.0, -bf])

Vx_h = np.cross(l_top, l_fg); Vx = Vx_h[:2]/Vx_h[2]
Vy_h = np.cross(l_left, l_right); Vy = Vy_h[:2]/Vy_h[2]
print("Vx =", np.round(Vx,2), "Vy =", np.round(Vy,2))

# 39.8 arrow line: fit dark pixels of dimension line between arrowheads (avoid text & arrowheads)
# From o02_tl_arrows_grid: arrow line runs from ~(212,166) to ~(245,139); fit dark pixels in rotated strip
# sample along segment (213,165)->(244,139), find darkest pixel perpendicular within +-4px
p_a, p_b = np.array([212.0, 166.0]), np.array([245.0, 139.0])
u39 = p_b - p_a; u39 /= np.linalg.norm(u39)
n39 = np.array([-u39[1], u39[0]])
pts39 = []
for t in np.linspace(0, 1, 40):
    c = p_a*(1-t) + p_b*t
    ts = np.arange(-4, 4.5, 0.5)
    xs = np.round(c[0] + ts*n39[0]).astype(int)
    ys = np.round(c[1] + ts*n39[1]).astype(int)
    k = int(np.argmin(g[ys, xs]))
    if g[ys[k], xs[k]] < 100:
        pts39.append(c + ts[k]*n39)
pts39 = np.array(pts39)
m39, b39 = np.polyfit(pts39[:,0], pts39[:,1], 1)
l_39 = np.array([-m39, 1.0, -b39])

# Top-left thickness edge line: from back-top-left corner ~(231,198) to front-top-left corner on l_top.
# Sample along (234,194) -> (272,152) perpendicular to find dark/grey edge? Top face is bright white bevel, back-left edge has dark outline at left of white top face.
# Let's check image crop values along Z direction near (235,190): find line from Vz = l_39 & l_z2; alternatively compute Vz from f (from Vx,Vy) and check orthogonality with 39.8 line direction!
C = np.array([im.width/2.0, im.height/2.0])
f2_xy = -np.dot(Vx - C, Vy - C)
print("f^2 from Vx,Vy =", f2_xy, "f =", np.sqrt(f2_xy) if f2_xy>0 else None)
f = np.sqrt(f2_xy)
K = np.array([[f,0,C[0]],[0,f,C[1]],[0,0,1.0]])
Ki = np.linalg.inv(K)

def dir3_from_vp(V):
    d = Ki @ np.array([V[0], V[1], 1.0])
    return d / np.linalg.norm(d)

ex = dir3_from_vp(Vx)
ey = dir3_from_vp(Vy)
# choose signs: ex toward +X (right in image, from TL to TR): test ray direction of (400,175)
def ray_u(p):
    r = Ki @ np.array([p[0], p[1], 1.0])
    return r/np.linalg.norm(r)
# ex sign: moving along ex should increase image x locally -> project K@(P+ex*eps) vs P
def proj_dir_at(p, d3):
    r = Ki @ np.array([p[0], p[1], 1.0])
    q = K @ (r*3.0 + d3*0.01)
    return q[:2]/q[2] - np.array(p)
if proj_dir_at(np.array([500.0, 200.0]), ex)[0] < 0: ex = -ex
# ey sign: +Y up -> image y decreases
if proj_dir_at(np.array([500.0, 200.0]), ey)[1] > 0: ey = -ey
ez = np.cross(ex, ey); ez /= np.linalg.norm(ez)
# +Z toward viewer/front: dot(ez, -ray_u(TL)) > 0? Ray from camera into scene is +r, toward camera is -r -> want ez pointing toward camera (-r):
if np.dot(ez, -ray_u(np.array([276.0, 146.0]))) < 0:
    ez = -ez
print("ex, ey, ez (camera coords, ex->tail/right, ey->up, ez->front/viewer):")
print(" ex", np.round(ex,4), "ey", np.round(ey,4), "ez", np.round(ez,4), "det", np.dot(np.cross(ex,ey),ez))
# Check 39.8 arrow line vanishing direction consistency: angle between l_39 direction in 3D (at depth of TL) and ez:
# Vanishing point of l_39 on plane through l_39? Project Vz expected = K@(ez) -> image point direction: vanishing point of -ez (toward back) is where lines recede:
Vz_front = (K @ ez); Vz_front = Vz_front[:2]/Vz_front[2]
Vz_back = (K @ (-ez)); Vz_back = Vz_back[:2]/Vz_back[2]
print("Predicted Vz (toward front):", np.round(Vz_front,1), "Vz (toward back):", np.round(Vz_back,1))
# Line through Vz_back and l_39 intersection? Check if l_39 passes near line from T39 points to Vz_back: compute perpendicular distance of T39_back from line(Vz_back, T39_front_est)
# Find T39 arrow tips precisely with comp_tip along l_39 direction
u39_3d_img = np.array([1.0, m39]); u39_3d_img /= np.linalg.norm(u39_3d_img)
# check angle of l_39 in image vs line from T39_mid to Vz_back:
mid39 = np.array([(pts39[:,0].mean()), m39*pts39[:,0].mean()+b39])
v_pred = mid39 - Vz_back; v_pred /= np.linalg.norm(v_pred)
ang_err = np.degrees(np.arccos(np.clip(np.dot(u39_3d_img, v_pred), -1, 1)))
print(f"Angle between fitted 39.8 line and predicted Z-line from Vz_back: {ang_err:.2f} deg (small => consistent!)")

# 2. Find front plane Z position: need one known point on front face. Use front-top-left corner TL = intersection of l_top and l_left:
def inter_ll(l1, l2):
    p = np.cross(l1, l2)
    return p[:2]/p[2]
TL_img = inter_ll(l_top, l_left)
TR_img = inter_ll(l_top, l_right)
print("TL_img, TR_img:", np.round(TL_img,2), np.round(TR_img,2))

# Front plane normal in camera coords is ez (since front face is XY plane). Plane passes through unknown point on ray TL_img:
# We can find front plane position along Z (relative to gold finger plane) using the 39.8 arrow tips AND finger bottom line once scale is set!
# First get scale in mm per camera-unit from 180 and 123 arrows using line-line closest point with direction ex / ey:
# For two pixel tips p1, p2 defining a 3D segment parallel to unit dir u:
# r1 = ray_u(p1), r2 = ray_u(p2). Solve s1*r1 - s2*r2 = L*u -> unknowns [s1, s2, L] via SVD of 3x3 [r1, -r2, -u] (all columns UNIT length -> well conditioned!)
def seg_3d(p1, p2, u):
    r1 = ray_u(p1); r2 = ray_u(p2)
    M = np.column_stack([r1, -r2, -u])  # 3x3 unit columns
    _, svals, vt = np.linalg.svd(M)
    v = vt[-1]
    if v[0] < 0: v = -v  # enforce positive camera depth for P1
    # P1 = v[0]*r1, P2 = v[1]*r2 -> P2-P1 = v[1]*r2 - v[0]*r1 = v[2]*u (since v[0]*r1 - v[1]*r2 - v[2]*u = 0)
    P1 = v[0]*r1; P2 = v[1]*r2
    diff = P2 - P1
    L = np.linalg.norm(diff)
    cosang = np.dot(diff/L, u)
    return P1, P2, L, v[0], v[1], cosang

# Arrow tip pixel coords (verified visually from 8x/2x grid crops):
# T180_L, T180_R: find exact tips via comp_tip
def comp_tip(seed, box, u_dir, thr=100):
    x0,y0,x1,y1 = box
    mask = g[y0:y1, x0:x1] < thr
    sx, sy = int(seed[0])-x0, int(seed[1])-y0
    if not mask[sy, sx]:
        ys, xs = np.where(mask)
        k = np.argmin((xs-sx)**2 + (ys-sy)**2)
        sx, sy = xs[k], ys[k]
    vis = np.zeros_like(mask, dtype=bool)
    stack = [(sx,sy)]; vis[sy,sx] = True
    pts = []
    while stack:
        x,y = stack.pop()
        pts.append((x+x0, y+y0))
        for dx,dy in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(1,-1),(-1,1)]:
            nx, ny = x+dx, y+dy
            if 0<=nx<mask.shape[1] and 0<=ny<mask.shape[0] and mask[ny,nx] and not vis[ny,nx]:
                vis[ny,nx] = True
                stack.append((nx,ny))
    pts = np.array(pts, dtype=float)
    u = np.asarray(u_dir, dtype=float); u /= np.linalg.norm(u)
    ts = pts @ u
    tmax = ts.max()
    return pts[ts >= tmax - 0.4].mean(axis=0)

T180_L = comp_tip((272,127), (258,115,283,136), -np.array([1.0, mt]))
T180_R = comp_tip((840,252), (827,241,855,264), np.array([1.0, mt]))
T123_T = comp_tip((851,280), (841,268,861,289), -ey[:1]*0 + np.array([0.0, -1.0]))  # upward in image ~ -y; let's pass explicit dirs
# better use explicit image directions of ey and ex:
def img_u_of_d3(p_img, d3):
    r = Ki @ np.array([p_img[0], p_img[1], 1.0])
    q0 = K @ (r*2.0)
    q1 = K @ (r*2.0 + d3*0.01)
    v = q1[:2]/q1[2] - q0[:2]/q0[2]
    return v/np.linalg.norm(v)

T123_T = comp_tip((851,280), (841,268,861,289), img_u_of_d3((851,280), ey))
T123_B = comp_tip((860,636), (849,628,870,647), -img_u_of_d3((860,636), ey))
T39_B  = comp_tip((210,168), (198,158,222,177), -img_u_of_d3((210,168), ez))
T39_F  = comp_tip((263,130), (251,119,275,140), img_u_of_d3((263,130), ez))
print("Refined tips px:", {k: np.round(v,2).tolist() for k,v in [("180L",T180_L),("180R",T180_R),("123T",T123_T),("123B",T123_B),("39B",T39_B),("39F",T39_F)]})

P180a, P180b, L180u, s1, s2, ca180 = seg_3d(T180_L, T180_R, ex)
P123a, P123b, H123u, s3, s4, ca123 = seg_3d(T123_T, T123_B, ey)
P39a, P39b, L39u, s5, s6, ca39 = seg_3d(T39_B, T39_F, ez)
print(f"3D lengths (arbitrary camera units): L180u={L180u:.5f} (cosang {ca180:.5f}, depths {s1:.3f},{s2:.3f}), H123u={H123u:.5f} (cosang {ca123:.5f}, depths {s3:.3f},{s4:.3f}), L39u={L39u:.5f} (cosang {ca39:.5f}, depths {s5:.3f},{s6:.3f})")

scale180 = 180.0 / L180u
scale123 = 123.0 / H123u
scale39 = 39.8 / L39u
print(f"Scales mm/unit: from180={scale180:.3f}, from123={scale123:.3f}, from39.8={scale39:.3f}")
print(f"Predicted L180 if scale123: {L180u*scale123:.2f}mm; predicted H123 if scale180: {H123u*scale180:.2f}mm; predicted L39 if scale180: {L39u*scale180:.2f}mm")

# Use scale from 123 and 180 average (check agreement), print positions relative to P_TL on front plane
s_mm = 0.5*(scale180 + scale123)
# Front plane point P_TL: intersection of ray TL_img with plane normal ez passing through P39b? P39b (front tip of 39.8 arrow) is in plane parallel to front face (offset by arrow placement!).
# Better: get front plane Z directly by intersecting ray TL_img with... we know 39.8mm is thickness between back and front planes, and P39a->P39b is along ez with length L39u -> use midpoint line.
# Define card frame with origin at intersection of ray TL_img with plane through origin? For RELATIVE measurements we only need a common origin: use camera origin projected? Simpler: express all vectors as dot((P - P_ref), axis)*scale where P_ref = ray_u(TL_img)*depth_ref, with depth_ref chosen so front plane Z_rel = 0!
# Find depth_ref of P_TL on front plane from 39.8 arrow: front plane contains front-left vertical edge (line through TL_img with direction ey_img). Any point on front-left vertical edge is P_TL + t*ey. Distance along ez from P39b (front arrow tip plane) is unknown offset, so use RELATIVE Y differences only (Y differences are independent of origin!).

# Y of 123 top/bottom relative to each other is H123. To get Y of 123 tips relative to gold finger bottom line, we need 3D position of gold finger bottom line (a line parallel to ex):
# Intersect two rays of points on finger bottom line (pf1, pf2) with line direction ex:
def point_on_line_at_x(p_img, x_known_on_line, u_line):
    # find point Q on ray(p_img) such that Q = x_known_on_line + t*u_line (x_known_on_line is 3D point on target line!)
    r = ray_u(p_img)
    # solve [r, -u_line] [s, t]^T = x_known_on_line (3x2 lstsq)
    M = np.column_stack([r, -u_line])
    st, _, _, _ = np.linalg.lstsq(M, x_known_on_line, rcond=None)
    Q = st[0]*r
    return Q

# Build finger bottom 3D line: we know one point on it from seg_3d on (pf1, pf2) along ex!
pf1 = np.array([min(fx), mf*min(fx)+bf]); pf2 = np.array([max(fx), mf*max(fx)+bf])
Qf1, Qf2, Lfu, _, _, caf = seg_3d(pf1, pf2, ex)
print(f"Finger bottom line 3D segment len units={Lfu:.4f} (mm={Lfu*s_mm:.2f}), cosang={caf:.5f}")

# Now compute Y and Z of key features relative to finger bottom line (Qf1), in mm, using s_mm:
# Use average scale s_mm and also scale123 separately to compare:
for sc_label, sc in [("s_avg", s_mm), ("s_123", scale123), ("s_180", scale180)]:
    print(f"\n=== Relative 3D coords in mm using {sc_label} (origin = Qf1 on gold finger bottom line; X along ex, Y up along ey, Z front along ez; finger bottom has Y=0) ===")
    def rel_mm(P):
        d = (P - Qf1)*sc
        return np.array([np.dot(d, ex), np.dot(d, ey), np.dot(d, ez)])
    # 123 top and bottom arrow tips projected along X onto front-right vertical plane? Their own 3D Y coordinate IS independent of X!
    # Since ey is orthogonal to ex, dot(P - Qf1, ey) gives exact Y above finger bottom for ANY point P!
    y123t = np.dot((P123a - Qf1)*sc, ey)
    y123b = np.dot((P123b - Qf1)*sc, ey)
    y123t_from_a, y123b_from_a = np.dot((P123b - Qf1)*sc, ey), np.dot((P123a - Qf1)*sc, ey)
    print(f"123 arrow tip A Y={y123t:.2f}, tip B Y={y123b:.2f} above finger bottom (span={abs(y123t-y123b):.2f})")
    # Front top edge line (l_top) Y: get a 3D point on l_top via ray of TL_img and known line direction ex -> find point on ray TL_img closest to line? Need one point on l_top in 3D: intersect two rays of points on l_top along ex (seg_3d works for ANY line parallel to ex!)
    # Use two image points on l_top separated by >300px:
    pt_a = np.array([300.0, mt*300.0+bt]); pt_b = np.array([800.0, mt*800.0+bt])
    Qt_a, Qt_b, Lt_u, _, _, cat = seg_3d(pt_a, pt_b, ex)
    y_top_front = np.dot((Qt_a - Qf1)*sc, ey)
    z_top_front = np.dot((Qt_a - Qf1)*sc, ez)
    print(f"Front top edge (l_top) Y above finger bottom = {y_top_front:.2f} mm, Z rel to finger-bottom Z = {z_top_front:.2f} mm (cosang={cat:.5f})")
    # Left & right front vertical lines X positions relative to Qf1: get points on left/right lines via their intersection with l_top in image then... intersect ray of intersection point with plane?
    # Intersect ray of TL_img (l_top & l_left intersection) with line through Qt_a along ey (since TL lies on l_top! ray from camera to TL_img intersects front top edge line Qt_a + t*ey at exactly Q_TL!):
    # Solve ray_u(TL_img)*lam = Qt_a + t*ey (3x2 lstsq for lam,t):
    rTL = ray_u(TL_img)
    M = np.column_stack([rTL, -ey])
    sol, _, _, _ = np.linalg.lstsq(M, Qt_a, rcond=None)
    Q_TL = sol[0]*rTL
    rTR = ray_u(TR_img)
    M = np.column_stack([rTR, -ey])
    sol, _, _, _ = np.linalg.lstsq(M, Qt_a, rcond=None)
    Q_TR = sol[0]*rTR
    print(f"Front TL rel finger bottom: {np.round(rel_mm(Q_TL),2).tolist()}, TR: {np.round(rel_mm(Q_TR),2).tolist()}, front width L_front = {np.linalg.norm(Q_TR-Q_TL)*sc:.2f} mm")
    # Also 180 arrow tips relative to Q_TL along ex:
    x180l = np.dot((P180a - Q_TL)*sc, ex)
    x180r = np.dot((P180b - Q_TL)*sc, ex)
    print(f"180 arrow tips X relative to front TL (Q_TL) along ex: {min(x180l,x180r):.2f} .. {max(x180l,x180r):.2f} mm (span {abs(x180r-x180l):.2f} mm)")
    # Finger bottom left/right endpoints X relative to Q_TL:
    print(f"Finger bottom measured segment X rel Q_TL: {min(np.dot((Qf1-Q_TL)*sc,ex), np.dot((Qf2-Q_TL)*sc,ex)):.2f} .. {max(np.dot((Qf1-Q_TL)*sc,ex), np.dot((Qf2-Q_TL)*sc,ex)):.2f} mm")
    # Back-top-left corner Z: back-left vertical edge line? Use 39.8 arrow tips Z relative to front plane:
    z39b = np.dot((P39a - Q_TL)*sc, ez); z39f = np.dot((P39b - Q_TL)*sc, ez)
    print(f"39.8 arrow tips Z relative to front plane (Q_TL plane): {z39b:.2f} and {z39f:.2f} (span {z39f-z39b:.2f} mm); finger bottom Z rel front plane = {np.dot((Qf1-Q_TL)*sc, ez):.2f} mm")
