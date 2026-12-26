import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, font

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)

# reuse exact fits from step11 (recompute cleanly)
top_pts = []
for x in range(295, 815, 3):
    yexp = 146 + (x-280)*0.223
    ya, yb = int(yexp)-8, int(yexp)+10
    gr = np.diff(g[ya:yb, x])
    k = int(np.argmax(gr))
    top_pts.append((x, ya+k+0.5))
top_pts = np.array(top_pts)
mt, bt = np.polyfit(top_pts[:,0], top_pts[:,1], 1)
top_pts = top_pts[np.abs(top_pts[:,1]-(mt*top_pts[:,0]+bt))<1.2]
mt, bt = np.polyfit(top_pts[:,0], top_pts[:,1], 1)

bot_pts = []
for x in range(290, 820, 3):
    yexp = 545 + (x-275)*0.171
    ya, yb = int(yexp)-8, int(yexp)+9
    col = g[ya:yb, x]
    k = int(np.argmin(col))
    if col[k] < 145:
        bot_pts.append((x, ya+k))
bot_pts = np.array(bot_pts)
mb, bb = np.polyfit(bot_pts[:,0], bot_pts[:,1], 1)

right_pts = []
for y in range(285, 625, 3):
    xexp = 832 + (y-285)*0.019
    xa, xb = int(xexp)-7, int(xexp)+7
    gr = np.diff(g[y, xa:xb])
    k = int(np.argmin(gr))
    right_pts.append((xa+k+0.5, y))
right_pts = np.array(right_pts)
ar, cr = np.polyfit(right_pts[:,1], right_pts[:,0], 1)
right_pts = right_pts[np.abs(right_pts[:,0]-(ar*right_pts[:,1]+cr))<1.2]
ar, cr = np.polyfit(right_pts[keep_idx] if False else right_pts[:,1], right_pts[:,0], 1)

left_pts = []
for y in range(160, 530, 3):
    xexp = 278.5 - 0.025*(y-150)
    xa, xb = int(xexp)-5, int(xexp)+6
    seg = g[y, xa:xb]
    k = int(np.argmax(seg))
    left_pts.append((xa+k, y))
left_pts = np.array(left_pts)
al, cl = np.polyfit(left_pts[:,1], left_pts[:,0], 1)
left_pts = left_pts[np.abs(left_pts[:,0]-(al*left_pts[:,1]+cl))<1.5]
al, cl = np.polyfit(left_pts[:,1], left_pts[:,0], 1)

def inter_yx(m1,b1, a2,c2):
    y = (m1*c2 + b1)/(1 - m1*a2)
    return np.array([a2*y + c2, y])
def inter_mm(m1,b1,m2,b2):
    x = (b2-b1)/(m1-m2)
    return np.array([x, m1*x+b1])

TL, TR, BL, BR = inter_yx(mt,bt,al,cl), inter_yx(mt,bt,ar,cr), inter_yx(mb,bb,al,cl), inter_yx(mb,bb,ar,cr)
Vx = inter_mm(mt,bt,mb,bb)
v = np.cross([1,-al,-cl],[1,-ar,-cr]); Vy = v[:2]/v[2]

C = np.array([im.width/2.0, im.height/2.0])
f = np.sqrt(-np.dot(Vx-C, Vy-C))
K = np.array([[f,0,C[0]],[0,f,C[1]],[0,0,1.0]])
Ki = np.linalg.inv(K)
dx = Ki @ np.array([Vx[0],Vx[1],1.0]); dx /= np.linalg.norm(dx)
dy = Ki @ np.array([Vy[0],Vy[1],1.0]); dy /= np.linalg.norm(dy)

# Card basis in camera coords: ex along +X (TL->TR), ey up (+Y, opposite dy direction check)
rTL = Ki @ np.array([TL[0],TL[1],1.0]); PTL = rTL / np.dot(-dx, rTL) # placeholder
# get plane normal from cross(dx,dy)
n = np.cross(dx,dy); n /= np.linalg.norm(n)
def ray_pt(p, nvec, off=1.0):
    r = Ki @ np.array([p[0],p[1],1.0])
    return r * (off / np.dot(nvec, r))

P_TL, P_TR, P_BL, P_BR = [ray_pt(p,n,1.0) for p in (TL,TR,BL,BR)]
ex = P_TR - P_TL; L_u = np.linalg.norm(ex); ex /= L_u
ey_up = P_TL - P_BL; H_u = np.linalg.norm(ey_up); ey_up /= H_u
ez = np.cross(ex, ey_up); ez /= np.linalg.norm(ez) # +Z points toward viewer? check sign via dot with (camera_center - P_TL)
cam_pos = np.zeros(3) # camera at origin; vector from surface point to camera = -P_TL
if np.dot(ez, -P_TL) < 0:
    ez = -ez # make ez point toward viewer (front fan side +Z)
# vanishing point of ez (toward viewer +Z): Vz = K @ ez
Vz_front = (K @ ez)[:2] / (K @ ez)[2]
print("Vx,Vy:", Vx, Vy)
print("Vz (toward front/viewer):", Vz_front, "f:", f)
print("ex,ey_up,ez orthonormal check:", np.dot(ex,ey_up), np.dot(ex,ez), np.dot(ey_up,ez))
# check projection of a Z-parallel edge: front TL + t*(-ez) should project toward back-left (down-left in image)
test_back = P_TL - 0.02*ez
p_test = (K @ test_back); p_test = p_test[:2]/p_test[2]
print("test move -0.02 along ez from TL projects to:", p_test, "vs TL", TL)

# exact arrow tips (refine by dark mask apex along shaft direction)
arr = np.asarray(im, dtype=float)
dark = g < 80
# refine tip along expected shaft direction: find extreme dark pixel near manual tip within small window along unit dir
def refine_tip(cx, cy, ux, uy, win=8):
    best_t = -1e9; best_p = None
    # project all dark pixels in ROI onto (ux,uy), tip is extreme in direction (ux,uy)
    pts = []
    for y in range(int(cy)-win, int(cy)+win+1):
        for x in range(int(cx)-win, int(cx)+win+1):
            if dark[y,x]:
                # must be near line through (cx,cy) with dir (ux,uy) within perpendicular distance 5 px
                dxp, dyp = x-cx, y-cy
                perp = abs(dxp*(-uy) + dyp*ux)
                if perp < 5.0:
                    t = dxp*ux + dyp*uy
                    pts.append((t, x, y))
    tmax = max(p[0] for p in pts)
    top = [p for p in pts if p[0] >= tmax - 0.5]
    mx = np.mean([p[1] for p in top]); my = np.mean([p[2] for p in top])
    return np.array([mx, my])

u180 = np.array([0.976, 0.217]); u180 /= np.linalg.norm(u180)
T180_L = refine_tip(265, 128, -u180[0], -u180[1], 9)
T180_R = refine_tip(847, 254, u180[0], u180[1], 9)
T123_T = refine_tip(851, 273, 0, -1, 8)
T123_B = refine_tip(860, 643, 0, 1, 8)
print("refined tips:", T180_L, T180_R, T123_T, T123_B)

def seg_3d(p1, p2, u):
    # p1 + a*u = lam1*r1, p2 + b*u = lam2*r2 -> solve for 3D endpoints P1, P2 with P2-P1 parallel u:
    # lam1*r1 - lam2*r2 + alpha*u = 0? Let P1 = s1*r1, P2 = s2*r2, P2 - P1 = D*u
    # unknowns (s1, s2, D): -s1*r1 + s2*r2 - D*u = 0
    r1 = Ki @ np.array([p1[0],p1[1],1.0])
    r2 = Ki @ np.array([p2[0],p2[1],1.0])
    M = np.column_stack([-r1, r2, -u])
    _,_,vt = np.linalg.svd(M)
    v = vt[-1]
    s1, s2, D = v/v[2]  # normalize D=1 -> s1, s2 give P1, P2 for D=1 unit length!
    P1 = s1*r1; P2 = s2*r2
    # length for unit D is 1 by construction; get true Euclidean distance |P2-P1| before scaling?
    # Wait setting D=1 means length is 1! Instead normalize s1 (scale invariant) via s2/s1 ratio:
    pass

# Correct scale-invariant solve: D_free unknown, equations 3x3 with homogeneous unknown [s1,s2,D] null vector:
# For any multiple of null vector (s1,s2,D), P1=s1*r1, P2=s2*r2 are SAME physical 3D points independent of scaling all three!
# Because r1, r2 fixed 3D vectors (rays scaled arbitrarily but r1=Ki@[x,y,1] fixed Euclidean vector in camera coords), scaling s1 and s2 and D together scales P1 and P2 -> NOT scale invariant!
# Fix: equations lam2*r2 - lam1*r1 - D*u = 0 -> unknowns lam1, lam2 (2 unknowns!) and D known=1 -> 3 equations overdetermined, solve least squares for lam1,lam2 with D=1? No, D unknown -> 3 unknowns lam1,lam2,D and 3 eqs = homogeneous trivial 0 unless use ratio!
# Proper formulation: P2 - P1 parallel u => (P2-P1) x u = 0 (2 independent scalar equations in lam1, lam2 -> linear least squares exact!)
def seg_points_on_ray_with_dir(p1, p2, u):
    r1 = Ki @ np.array([p1[0],p1[1],1.0])
    r2 = Ki @ np.array([p2[0],p2[1],1.0])
    # cross(P2-P1, u) = 0 -> cross(r2*lam2 - r1*lam1, u) = 0 -> cross(r2,u)*lam2 - cross(r1,u)*lam1 = 0
    a = np.cross(r2, u) # coeff of lam2
    b = -np.cross(r1, u) # coeff of lam1
    A = np.column_stack([b, a]) # 3x2: b*lam1 + a*lam2 = 0 -> find nullspace of 3x2
    _,_,vt = np.linalg.svd(A)
    lam1, lam2 = vt[-1]
    P1 = lam1*r1; P2 = lam2*r2
    L = np.linalg.norm(P2-P1)
    return P1, P2, L

P180_1, P180_2, L180_3d = seg_points_on_ray_with_dir(T180_L, T180_R, dx)
P123_1, P123_2, H123_3d = seg_points_on_ray_with_dir(T123_T, T123_B, -ey_up) # -ey_up points down
print(f"L180_3d = {L180_3d:.6f}, H123_3d = {H123_3d:.6f}, ratio L/H = {L180_3d/H123_3d:.5f} (180/123={180/123:.5f})")
print(f"L_front rect in L180 units: L_u/L180_3d = {L_u/L180_3d:.5f} (x180 = {L_u/L180_3d*180:.2f} mm)")
print(f"H_front rect in H123 units: H_u/H123_3d = {H_u/H123_3d:.5f} (x123 = {H_u/H123_3d*123:.2f} mm)")

# Express all in card mm frame with origin at P_TL, ex, ey_up, ez:
scale_mm_per_u = 180.0 / L180_3d  # primary from 180 label
scale_from_123 = 123.0 / H123_3d
print(f"scale from 180 = {scale_mm_per_u:.4f} mm/u, scale from 123 = {scale_from_123:.4f} mm/u (ratio {scale_mm_per_u/scale_from_123:.4f})")
# Use average scale for reporting geometry positions and note consistency
s_mm = 0.5*(scale_mm_per_u + scale_from_123)
def to_card_mm(P):
    d = P - P_TL
    return np.array([np.dot(d,ex), np.dot(d,ey_up), np.dot(d,ez)]) * s_mm

print("\n3D coordinates in card frame (origin front TL, +X right, +Y up, +Z toward fan front) in mm (avg scale):")
for name, P in [("TL front",P_TL),("TR front",P_TR),("BL front",P_BL),("BR front",P_BR),
                ("180 tip L",P180_1),("180 tip R",P180_2),("123 tip T",P123_1),("123 tip B",P123_2)]:
    print(f"  {name:12s}: X={to_card_mm(P)[0]:8.2f}, Y={to_card_mm(P)[1]:8.2f}, Z={to_card_mm(P)[2]:8.2f}")

# Now locate other 3D points on card by intersecting rays with planes of known coordinate:
# Back-top-left corner (intersection of left side and top back edge) - find from image crop coordinates
# Let's inspect image around (205..225, 190..215) and finger bottom line
# Gold finger bottom line in official_02: sample gold pixels R-B > 40 in bottom region
arrf = arr.astype(float)
rb = arrf[:,:,0] - arrf[:,:,2]
ys_g, xs_g = np.where(rb > 35)
sel = (ys_g > 580) & (ys_g < 700) & (xs_g > 330) & (xs_g < 650)
print("\ngold pixels count:", sel.sum(), "x range", xs_g[sel].min(), xs_g[sel].max(), "y range", ys_g[sel].min(), ys_g[sel].max())
# fit bottom edge of gold region: for each x bin find max y of gold
fx = []
fy = []
for x in range(int(xs_g[sel].min())+3, int(xs_g[sel].max())-3):
    yy = ys_g[sel][xs_g[sel]==x]
    if len(yy) > 3:
        fx.append(x); fy.append(yy.max())
mf, bf = np.polyfit(fx, fy, 1)
print(f"finger gold bottom edge line: y = {mf:.5f}x + {bf:.2f}, n={len(fx)}, x_min={min(fx)}, x_max={max(fx)}")
# Intersect this line with plane Z = Z_backplate? We don't know Z yet, but PCB bottom edge lies at Y of finger bottom plane.
# Find Y of finger bottom by intersecting two points on finger line with plane Y = y_f (unknown) and Z = z_pcb (unknown):
# Instead find point where finger bottom line meets LEFT edge / bracket plane and RIGHT edge? Let's intersect finger line with line through 123? No.
# Better: PCB bottom line direction is X! Find its 3D position (s1,s2) along X via seg_points_on_ray_with_dir on two endpoints of finger line -> gives full 3D line position in (Y,Z)!
p_f1 = np.array([min(fx), mf*min(fx)+bf])
p_f2 = np.array([max(fx), mf*max(fx)+bf])
Pf1, Pf2, _ = seg_points_on_ray_with_dir(p_f1, p_f2, ex) # ex points +X; direction check sign doesn't matter
# check direction Pf2-Pf1 along +ex:
if np.dot(Pf2-Pf1, ex) < 0:
    Pf1, Pf2 = Pf2, Pf1
print("finger bottom 3D line endpoints card mm:", to_card_mm(Pf1), to_card_mm(Pf2))
# Also find Z of PCB plane from finger line Z coordinate!

# Find backplate top-left / left side outer plane via Z thickness edge from TL going -ez:
# The 39.8 arrow tips! Refine 39.8 arrow tips along Z direction projected in image.
# Direction of 39.8 line: from o02_a39 crops, line goes from lower-left (~204,173) to upper-right (~262,125)
u39 = np.array([262-204, 125-173.0]); u39 /= np.linalg.norm(u39)
# Check if 39.8 line direction is parallel to -ez in image (perspective): vanishing point of ez for back direction (-ez): Vz_back = K @ (-ez) / ...
K_ez_back = K @ (-ez); Vz_back = K_ez_back[:2]/K_ez_back[2]
print("Vz toward back:", Vz_back)
# solve 39.8 segment along -ez direction (3D segment from back plane to front plane along Z axis)
T39_BL = np.array([204.0, 172.5]) # refine below via dark mask
T39_TR = np.array([263.0, 126.0])
u39_exact = T39_TR - T39_BL; u39_exact /= np.linalg.norm(u39_exact)
T39_BL = refine_tip(204, 173, -u39_exact[0], -u39_exact[1], 8)
T39_TR = refine_tip(263, 126, u39_exact[0], u39_exact[1], 8)
# direction of 39.8 segment in 3D is along ez (Z axis)! Use ez for seg solver:
P39_1, P39_2, L39_3d = seg_points_on_ray_with_dir(T39_BL, T39_TR, ez)
print(f"39.8 refined tips: {T39_BL}, {T39_TR}, L39_3d*s_mm = {L39_3d*s_mm:.2f} mm (should be 39.8!)")
# Note L39 solver assumes segment exactly along ez; compute error: (P39_2-P39_1) perpendicular to ez residual
perp = (P39_2-P39_1) - np.dot(P39_2-P39_1, ez)*ez
print("39.8 perp residual mm:", np.linalg.norm(perp)*s_mm)
for name, P in [("39.8 back tip",P39_1),("39.8 front tip",P39_2)]:
    print(f"  {name}: card mm = {to_card_mm(P)}")

# Also compute true back-top-left corner on left plane: intersect ray to pixel ~(214,199) with plane X = X of back-left? Find back-left top edge line along ez from known pixel.
# Crop to locate back-left-top vertex precisely
im.crop((180,180,245,235)).resize((390,330)).save(f"{MEASURE}/o02_back_tl_corner.png")

# Draw verification image with tips and lines
vis = im.copy()
d = ImageDraw.Draw(vis)
for P,Q,col in [(TL,TR,(255,0,0)),(TR,BR,(0,180,0)),(BL,BR,(255,0,0)),(TL,BL,(0,180,0))]:
    d.line([tuple(P),tuple(Q)], fill=col, width=2)
for P,col in [(T180_L,(255,0,255)),(T180_R,(255,0,255)),(T123_T,(0,255,255)),(T123_B,(0,255,255)),(T39_BL,(255,120,0)),(T39_TR,(255,120,0))]:
    d.ellipse((P[0]-4,P[1]-4,P[0]+4,P[1]+4), outline=col, width=2)
d.line([(min(fx),mf*min(fx)+bf),(max(fx),mf*max(fx)+bf)], fill=(0,0,255), width=2)
vis.crop((130,80,900,720)).save(f"{MEASURE}/o02_3d_calib_check.png")
