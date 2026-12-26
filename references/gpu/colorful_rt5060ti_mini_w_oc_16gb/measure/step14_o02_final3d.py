import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)

# ---- 1. Front rectangle 4 lines (subpixel gradients) ----
top_pts = np.array([(x, 0) for x in range(295,815,3)], dtype=float)
top_pts[:,1] = [(146+(x-280)*0.223) for x in top_pts[:,0]]
new_top = []
for x in range(295,815,3):
    yexp = 146+(x-280)*0.223
    ya,yb = int(yexp)-8,int(yexp)+10
    gr = np.diff(g[ya:yb,x])
    k = int(np.argmax(gr))
    new_top.append((x, ya+k+0.5))
new_top = np.array(new_top)
mt,bt = np.polyfit(new_top[:,0],new_top[:,1],1)
new_top = new_top[np.abs(new_top[:,1]-(mt*new_top[:,0]+bt))<1.2]
mt,bt = np.polyfit(new_top[:,0],new_top[:,1],1)

bot_pts = []
for x in range(290,820,3):
    yexp = 545+(x-275)*0.171
    ya,yb = int(yexp)-8,int(yexp)+9
    col = g[ya:yb,x]
    k = int(np.argmin(col))
    if col[k]<145: bot_pts.append((x,ya+k))
bot_pts = np.array(bot_pts)
mb,bb = np.polyfit(bot_pts[:,0],bot_pts[:,1],1)

right_pts = []
for y in range(285,625,3):
    xexp = 832+(y-285)*0.019
    xa,xb = int(xexp)-7,int(xexp)+7
    gr = np.diff(g[y,xa:xb])
    right_pts.append((xa+int(np.argmin(gr))+0.5,y))
right_pts = np.array(right_pts)
ar,cr = np.polyfit(right_pts[:,1],right_pts[:,0],1)
right_pts = right_pts[np.abs(right_pts[:,0]-(ar*right_pts[:,1]+cr))<1.2]
ar,cr = np.polyfit(right_pts[:,1],right_pts[:,0],1)

left_pts = []
for y in range(160,530,3):
    xexp = 278.5-0.025*(y-150)
    xa,xb = int(xexp)-5,int(xexp)+6
    seg = g[y,xa:xb]
    left_pts.append((xa+int(np.argmax(seg)),y))
left_pts = np.array(left_pts)
al,cl = np.polyfit(left_pts[:,1],left_pts[:,0],1)
left_pts = left_pts[np.abs(left_pts[:,0]-(al*left_pts[:,1]+cl))<1.5]
al,cl = np.polyfit(left_pts[:,1],left_pts[:,0],1)

def inter_yx(m1,b1,a2,c2):
    y = (m1*c2+b1)/(1-m1*a2)
    return np.array([a2*y+c2, y])
def inter_mm(m1,b1,m2,b2):
    x = (b2-b1)/(m1-m2)
    return np.array([x, m1*x+b1])
TL, TR = inter_yx(mt,bt,al,cl), inter_yx(mt,bt,ar,cr)
BL, BR = inter_yx(mb,bb,al,cl), inter_yx(mb,bb,ar,cr)
Vx = inter_mm(mt,bt,mb,bb)
v = np.cross([1,-al,-cl],[1,-ar,-cr]); Vy = v[:2]/v[2]

C = np.array([im.width/2.0, im.height/2.0])
f = np.sqrt(-np.dot(Vx-C,Vy-C))
K = np.array([[f,0,C[0]],[0,f,C[1]],[0,0,1.0]])
Ki = np.linalg.inv(K)
dx = Ki@np.array([Vx[0],Vx[1],1.0]); dx/=np.linalg.norm(dx)
dy = Ki@np.array([Vy[0],Vy[1],1.0]); dy/=np.linalg.norm(dy)
n = np.cross(dx,dy); n/=np.linalg.norm(n)
if n[2] < 0: n = -n   # ensure normal points INTO scene (positive z_cam)

def ray_pt_front(p):
    r = Ki@np.array([p[0],p[1],1.0])
    lam = 1.0/np.dot(n,r)
    assert lam > 0
    return r*lam

P_TL,P_TR,P_BL,P_BR = map(ray_pt_front,(TL,TR,BL,BR))
print("depths of corners (cam z):", P_TL[2], P_TR[2], P_BL[2], P_BR[2])
ex = P_TR-P_TL; L_u = np.linalg.norm(ex); ex/=L_u
ey_up = P_TL-P_BL; H_u = np.linalg.norm(ey_up); ey_up/=H_u
ez = np.cross(ex,ey_up); ez/=np.linalg.norm(ez)
# We want ez pointing toward FRONT (viewer) or BACK? Choose +Z toward BACKPLATE? Let's set +Z_fan toward viewer (dot with -P_TL > 0)
if np.dot(ez, -P_TL) < 0: ez = -ez
print("front rect metric u: L_u=", L_u, "H_u=", H_u, "L_u/H_u=", L_u/H_u)

# ---- 2. Fit 2D dimension shaft lines from dark pixels (g<85) ----
def fit_shaft_y(x0,x1,y_guess_fn,halfwin=4):
    pts=[]
    for x in range(x0,x1,2):
        yg = y_guess_fn(x)
        ya,yb = int(yg-halfwin*2), int(yg+halfwin*2+1)
        ys = [y for y in range(ya,yb) if g[y,x] < 85]
        if ys:
            pts.append((x, np.mean(ys)))
    pts=np.array(pts)
    m,b = np.polyfit(pts[:,0],pts[:,1],1)
    pts=pts[np.abs(pts[:,1]-(m*pts[:,0]+b))<1.5]
    m,b=np.polyfit(pts[:,0],pts[:,1],1)
    return m,b,pts

m180,b180,p180 = fit_shaft_y(295,825, lambda x: 130+(x-278)*0.222)
m123x,a123b,p123 = None,None,None
# 123 vertical: x = a*y+c for y=300..615
pts123=[]
for y in range(300,615,3):
    xs=[x for x in range(846,866) if g[y,x]<85]
    if xs: pts123.append((np.mean(xs),y))
pts123=np.array(pts123)
a123,c123 = np.polyfit(pts123[:,1],pts123[:,0],1)
a123,c123 = np.polyfit(pts123[:,1],pts123[:,0],1)
# 39.8 shaft: between arrows approx x=212..250, y from 166 to 136
m39,b39,p39 = fit_shaft_y(212,250, lambda x: 165-(x-212)*0.78, halfwin=3)
print(f"shaft 180: y={m180:.5f}x+{b180:.3f} (n={len(p180)}); 123: x={a123:.6f}y+{c123:.3f} (n={len(pts123)}); 39.8: y={m39:.5f}x+{b39:.3f} (n={len(p39)})")

# ---- 3. 3D line from 2D line and known 3D direction u ----
def line3d_from_img(m, b, u, vertical=False):
    # take two far apart image points on 2D line
    if not vertical:
        pA, pB = np.array([100.0, m*100+b]), np.array([900.0, m*900+b])
    else:
        pA, pB = np.array([m*100+b, 100.0]), np.array([m*900+b, 900.0])
    rA = Ki@np.array([pA[0],pA[1],1.0])
    rB = Ki@np.array([pB[0],pB[1],1.0])
    # find Q0 = rA*lamA + t*u? Solve: point on ray A and point on ray B separated along u:
    # P_B - P_A = lamB*rB - lamA*rA parallel u -> cross = 0 -> A_mat [lamA, lamB]^T null vector, choose positive scale lamA>0
    Amat = np.column_stack([-np.cross(rA,u), np.cross(rB,u)])
    _,_,vt = np.linalg.svd(Amat)
    lamA, lamB = vt[-1]
    # We need P_A and P_B on positive rays; overall scale of [lamA,lamB] is ambiguous here! Fix by intersecting with known plane!
    # Instead a 3D line parallel u in camera coords is uniquely given by ONE point Q0 on it and u.
    # Q0 lies on ray rA: Q0 = lamA*rA. Its distance from origin (perp distance to u) is NOT fixed by direction alone unless we use SECOND ray rB!
    # Two rays rA and rB ARE fixed in space (not scalable independently: lamA and lamB ratio IS fixed by nullspace!). And overall scale of BOTH lamA & lamB together scales P_A, P_B along SAME rays -> P_A=lamA*rA scales along rA, changing its position on ray rA!
    # YES! To pin lamA absolute scale we need intersection with a PLANE, or note that line direction u fixes lamB/lamA ratio and intersection of ray rA with... wait ray rA is 1D, P_A MUST lie on ray rA so lamA is free = position along rA; then P_B = lamB*rB and P_B-P_A parallel u: that's 2 scalar eqs (cross product 2 independent) for 2 unknowns (lamA, lamB) -> linear system (NOT nullspace, we can add normalization lamA+lamB=1? No!). Equations: cross(rB,u)*lamB - cross(rA,u)*lamA = 0 -> 2 independent homogeneous eqs in (lamA, lamB) -> ratio lamB/lamA IS uniquely determined, and choosing lamA=1 fixes P_A on ray A! Since ratio is fixed, ALL solutions are multiples of (lamA,lamB,D) — wait P_A = lamA*rA: if (lamA,lamB) -> (k*lamA,k*lamB) then P_A scales by k along ray rA -> different 3D line parallel to u! So homogeneous system MUST give a UNIQUE ratio only if equations are inhomogeneous — check: P_B - P_A = D*u -> 3 scalar eqs in 3 unknowns (lamA,lamB,D) homogeneous -> nontrivial solution ONLY if det[-rA, rB, -u]=0 (which is true only if camera center, rA line, rB line and u are coplanar — they ARE, because pA, pB and V_u are collinear in image!). Therefore ANY (lamA,lamB,D) in nullspace gives a line parallel to u passing through BOTH image lines? NO: if you scale (lamA,lamB,D) by k, P_A moves along ray rA, so its projection is STILL pA (projective ray point!) and P_B moves along ray rB -> its projection is STILL pB! ALL points on ray rA project to pA! So moving P_A along ray rA keeps its 2D projection pA, and keeping P_B-P_A parallel u keeps P_B on ray rB ONLY IF... P_B is constrained to ray rB AND P_B-P_A parallel u -> two constraints (intersect ray rB (1D curve) with line through P_A direction u (1D line) -> two lines in 3D generally DO NOT intersect unless coplanar!). Since they ARE coplanar (all in plane through camera center spanned by rA and u, which contains rB), ANY P_A on ray rA has a corresponding intersection of line(P_A,u) with ray rB! So there is a 1-parameter family of parallel 3D lines matching 2D line?! NO! Think: 2D image line corresponds to a 3D PLANE through camera center (plane Π containing rA and rB and u)! A 3D line lying in plane Π and parallel to u is UNIQUE — it cannot slide along u, and it cannot move closer/further along rA without leaving plane Π? Moving P_A along ray rA KEEPS P_A in plane Π (ray rA is in Π), and line through P_A parallel to u STAYS in plane Π (since u is in Π) -> there ARE infinitely many lines in plane Π parallel to u?! No! In a 2D plane Π, given a direction u and ONE line L0 parallel to u, ANY other line parallel to u in Π is a DIFFERENT parallel line — and its image projection from camera center (which lies IN plane Π!) is THE SAME 2D IMAGE LINE (a line from camera through a shifted parallel line in the same plane through camera projects to the SAME 2D line)! YES! Because camera center lies IN plane Π, all lines in Π parallel to u project to the SAME 2D line! So knowing 2D image line + 3D direction u ONLY gives plane Π (i.e., direction u is automatically IN Π, which holds for any 2D line pointing to V_u), it does NOT determine offset within Π! Offset (depth) is ONLY determined by knowing one 3D point on it OR knowing it lies in a known plane (e.g., parallel to front face at known Z, or intersecting a known 3D plane)!

# -> Correct approach: use KNOWN 3D geometry! Dimension line lies in a plane parallel to front face OR offset along known direction from measured feature. Even better: for X-dimension, its 3D segment direction is u (known) AND its LENGTH D (in mm, known =180!) is known! With D known in Euclidean camera units (once overall scene scale s_mm set by front plane scale), we have P2 - P1 = D_u * u (VECTOR, not just direction!), and P1=lam1*r1, P2=lam2*r2 -> TWO unknowns lam1, lam2 and THREE linear equations (overdetermined least squares, exact if geometry consistent!) -> lam1, lam2 SOLVED UNIQUELY with NO degeneracy!
# Then compare computed |P2-P1| consistency and derived scene scale vs front rect L_u!
def seg_fixed_vec_len(p1, p2, u, len_units):
    r1 = Ki@np.array([p1[0],p1[1],1.0])
    r2 = Ki@np.array([p2[0],p2[1],1.0])
    # lam2*r2 - lam1*r1 = len_units * u -> 3x2 linear system
    A = np.column_stack([-r1, r2])
    b = len_units*u
    sol, res, _, _ = np.linalg.lstsq(A, b, rcond=None)
    lam1, lam2 = sol
    P1, P2 = lam1*r1, lam2*r2
    err = np.linalg.norm(P2-P1 - len_units*u)
    return P1, P2, err, lam1, lam2

# Since front rect L_u is unknown in mm (that's what we want to find!), set scene scale so that front rect L_u corresponds to unknown L_mm:
# Work in camera units where front rect L_u = L_u (absolute units from n·P=1), then use labels to solve scale!
# For each candidate scene scale s (mm per unit u), test which feature the dimension endpoints align with!
# Simpler: use seg with D in u-units computed for unit length then multiply by unknown: solve direction with constraint lam1 = t*lam2? Degenerate as shown.
# Use least squares with D_u parameterized: minimize perpendicular component error ONLY (cross product) -> gives ratio lam1/lam2? Still homogeneous.
# Instead use KNOWN front plane and vanishing points to get metric positions of dimension lines if they lie in a plane parallel to front face at unknown offset Z_off along ez!
# In CAD renders, dimension lines for length & height are drawn in a single 3D plane parallel to front face (offset in +Z toward camera so not occluded, or offset in Y/X within plane). Let's find Z_off of 180 and 123 lines by intersecting tip rays with the 3D plane parallel to front plane at offset z_off, and requiring the mapped segment length = 180 (for 180 line) and =123 (for 123 line)!
# Given plane parallel to front with normal ez and offset such that plane point P0(zoff) = P_TL + zoff*ez (ez unit): for any pixel p, ray intersection lambda = dot(ez, P_TL + zoff*ez - 0) / dot(ez, r) = (dot(ez,P_TL)+zoff)/dot(ez,r).
# Euclidean distance between two mapped points scales LINEARLY with (dot(ez,P_TL)+zoff)! Let's verify: P_i = lam_i*r_i where lam_i = C_num/den_i, C_num = dot(ez,P_TL)+zoff -> P_i = C_num * (r_i/den_i) = C_num * r_i_normalized_plane! So mapped points are simply C_num times base points on plane C_num=1!
# Therefore for ANY dimension segment whose direction in 3D is u (unit), the mapped endpoints on parallel plane at offset zoff have Euclidean distance D_u(zoff) = C_num * d_base (linear in C_num!). Setting D_u(zoff)*s_mm = label_mm and also front rect L_u*s_mm etc. gives ONE equation in TWO unknowns (zoff, s_mm) -> solve BOTH 180 and 123 and 39.8 simultaneously (3 equations for 3 unknowns: zoff_180, zoff_123, s_mm, plus 39.8 gives zoff_39 check)!
r_unit_cache = {}
def base_vec_on_unit_plane(p):
    r = Ki@np.array([p[0],p[1],1.0])
    v = np.dot(ez, P_TL) / np.dot(ez, r) # scale for plane at dot(ez,P)=dot(ez,P_TL) (zoff=0, i.e., FRONT PLANE itself!)
    return r*v # point on FRONT PLANE along ray p!

# For plane parallel to front at zoff (along ez from front plane): points = (1 + zoff/dot(ez,P_TL)?) Careful: P_TL has dot(ez,P_TL)=h0. Plane parallel to front at zoff from front plane has points with dot(ez,P)=h0+zoff. Ray intersection: lam*dot(ez,r) = h0+zoff -> P = ((h0+zoff)/(h0)) * (r * h0/dot(ez,r)) = ((h0+zoff)/h0) * base_front(p)!
# So define alpha = (h0+zoff)/h0 = distance ratio from camera along normal: mapped point P(p, zoff) = alpha * base_front(p)!
# Distance between mapped endpoints = alpha * dist_base_front(p1,p2)! Linear in alpha!
h0 = np.dot(ez, P_TL)
# Arrow tip pixels (accurate manual + local component extreme along shaft direction):
# compute tips by intersecting 2D shaft line with extreme vertex of arrowhead component
def tip_on_shaft(seed, box, shaft_mb, u_img, vertical=False):
    x0,y0,x1,y1=box
    mask = g[y0:y1,x0:x1]<95
    sx,sy=int(seed[0])-x0,int(seed[1])-y0
    if not (0<=sx<mask.shape[1] and 0<=sy<mask.shape[0] and mask[sy,sx]):
        ys,xs=np.where(mask); k=np.argmin((xs-sx)**2+(ys-sy)**2); sx,sy=xs[k],ys[k]
    vis=np.zeros_like(mask,bool); st=[(sx,sy)]; vis[sy,sx]=1; pts=[]
    while st:
        x,y=st.pop(); pts.append((x+x0,y+y0))
        for dx,dy in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(-1,1),(1,-1)]:
            nx,ny=x+dx,y+dy
            if 0<=nx<mask.shape[1] and 0<=ny<mask.shape[0] and mask[ny,nx] and not vis[ny,nx]:
                vis[ny,nx]=1; st.append((nx,ny))
    pts=np.array(pts,dtype=float)
    u=np.asarray(u_img,float); u/=np.linalg.norm(u)
    t=pts@u; tmax=t.max()
    tip=pts[t>=tmax-0.3].mean(axis=0)
    # project tip onto shaft line so it lies exactly on fitted shaft axis
    if not vertical:
        m,b=shaft_mb
        # intersection of line through tip perpendicular? No, orthographic snap to nearest point on shaft line:
        # nearest point on y=mx+b to (tx,ty)
        tx,ty=tip; xn=(tx+m*(ty-b))/(1+m*m); yn=m*xn+b
        return np.array([xn,yn]), pts
    else:
        a,c=shaft_mb # x=a*y+c
        tx,ty=tip; yn=(ty+a*(tx-c))/(1+a*a); xn=a*yn+c
        return np.array([xn,yn]), pts

u180im = np.array([1.0, m180]); u180im/=np.linalg.norm(u180im)
T180_L,_ = tip_on_shaft((272,127),(258,115,284,136),(m180,b180), -u180im)
T180_R,_ = tip_on_shaft((840,252),(827,240,852,262),(m180,b180), u180im)
T123_T,_ = tip_on_shaft((851,280),(840,271,862,290),(a123,c123), np.array([-a123,-1.0]), True) # up
T123_B,_ = tip_on_shaft((860,636),(849,629,870,647),(a123,c123), np.array([a123,1.0]), True)
print("tips on shafts:", T180_L, T180_R, T123_T, T123_B)

# Base distances on FRONT PLANE (alpha=1) between tips:
d180_base = np.linalg.norm(base_vec_on_unit_plane(T180_R)-base_vec_on_unit_plane(T180_L)) # on front plane, L_u=0.2271 -> in u units directly
# Actually base_vec_on_unit_plane already returns points in same Euclidean u units as P_TL! Let's check norm for L:
print("check front L on base plane:", np.linalg.norm(base_vec_on_unit_plane(TR)-base_vec_on_unit_plane(TL)), "L_u=",L_u)
# alpha relates plane distance from camera: P(alpha) = alpha * base_front(p) -> distance = alpha * d_base, and actual perpendicular offset from front plane zoff = (alpha-1)*h0_along_normal? Since front plane satisfies ez·P = h0, for P'=alpha*P we have ez·P' = alpha*h0 -> offset along ez from front plane = (alpha-1)*h0 (where h0 = ez·P_TL can be negative if ez points toward camera!). Compute alpha for 180 and 123 independently from their labels in u units (still arbitrary global scale until s_mm chosen):
# Unknown s_mm (mm per u) and alphas a180, a123, a39.
# For 180: distance in mm = a180 * d180_base * s_mm = 180.
# For 123: a123 * d123_base * s_mm = 123.
# For 39.8 along ez: find points on 39.8 line by intersecting tip rays with plane at alpha39 -> distance between projected along ez = |dot(ez, P_F - P_B)| = 39.8 mm.
# Solve first two for ratios: a180*s_mm = 180/d180_base, a123*s_mm = 123/d123_base. Still need assumption alpha180 or alpha123 OR geometric offset direction!
# If dimension line for 180 is offset from front top edge purely along +Y (in a plane parallel to front? then alpha180 ~1) OR offset perpendicular to front face along +Z (then alpha180 is slightly >1 since camera ray lengths increase toward camera).
# Let's compute what a180*s_mm and a123*s_mm imply for zoff if we assume they are drawn at SAME Z offset from front plane (common Z plane for all 2D annotation graphics!):
# i.e., alpha180 = alpha123 = alpha39 = alpha_common!! In a 3D render (Blender/KeyShot/C4D), annotation lines+text are 2D overlay OR 3D objects placed in a common plane parallel to image plane OR parallel to front face. Test BOTH hypotheses and see which gives exact 39.8mm AND consistent front L/H!

def tips_39():
    # 39.8 line fit: p39 fitted m39,b39. Get arrowhead tips along u39im:
    u39im = np.array([1.0, m39]); u39im/=np.linalg.norm(u39im)
    tb,_ = tip_on_shaft((210,168),(198,158,222,178),(m39,b39), -u39im)
    tf,_ = tip_on_shaft((262,127),(250,118,275,139),(m39,b39), u39im)
    return tb, tf
T39_B, T39_F = tips_39()
print("39.8 tips on shaft:", T39_B, T39_F)

# Hypothesis A: common plane parallel to FRONT plane (same alpha for all three dimensions):
d123_base = np.linalg.norm(base_vec_on_unit_plane(T123_B)-base_vec_on_unit_plane(T123_T))
bF, bB = base_vec_on_unit_plane(T39_F), base_vec_on_unit_plane(T39_B)
# On plane alpha, P(alpha)=alpha*base_front(p), so for 39.8 segment direction ez: length along ez at plane alpha is alpha*|dot(ez,bF-bB)| ONLY IF segment is along ez; its endpoints P_F(alpha)-P_B(alpha)=alpha*(bF-bB) -> dot(ez, ...)=alpha*dot(ez,bF-bB)!
d39_z_base = abs(np.dot(ez, bF-bB))
# Equations:
# alpha * d180_base * s_mm = 180
# alpha * d123_base * s_mm = 123
# alpha * d39_z_base * s_mm = 39.8
# Ratios predicted vs label:
print("\nHypothesis A (all dims in one plane parallel to front face at common alpha):")
print("  ratio d180_base/d123_base =", d180_base/d123_base, "label 180/123 =", 180/123)
print("  ratio (d180_base*39.8? ) L39_pred if 180 ok =", 39.8/180 * d180_base, "vs measured base 39.8 z-span", d39_z_base)
print("  predicted 39.8 from label ratio (d39_z_base/d180_base)*180 =", d39_z_base/d180_base*180, "mm")
print("  predicted 123 from (d123_base/d180_base)*180 =", d123_base/d180_base*180, "mm")
# Solve alpha*s_mm from each label and compute zoff and front rect L,H in mm:
for name, lab, db in [("180",180.0,d180_base),("123",123.0,d123_base),("39.8",39.8,d39_z_base)]:
    print(f"  if {name} sets scale: front L={L_u*(lab/db):.2f}mm, front H={H_u*(lab/db):.2f}mm")

# Hypothesis B: dimension lines lie in plane parallel to IMAGE sensor (fronto-parallel screen plane, common depth Z_cam!) -> 2D overlay text/lines in 3D at fixed Z_cam!
# In camera coords plane Z_cam = Zc: for pixel p, point = (Zc / r[2]) * r. Distance between two points at same Zc = (Zc/Zr?) compute base at Zc=1: Q(p) = r / r[2] (has z=1). Distance on plane Zc=Zc0 = Zc0 * |Q(p2)-Q(p1)|!
def q_at_z1(p):
    r = Ki@np.array([p[0],p[1],1.0])
    return r / r[2]
print("\nHypothesis B (all dims at common camera depth Z_cam, screen-parallel plane):")
d180_z1 = np.linalg.norm(q_at_z1(T180_R)-q_at_z1(T180_L))
d123_z1 = np.linalg.norm(q_at_z1(T123_B)-q_at_z1(T123_T))
d39_z1 = np.linalg.norm(q_at_z1(T39_F)-q_at_z1(T39_B))
print("  ratio d180_z1/d123_z1 =", d180_z1/d123_z1, "vs 180/123 =", 180/123)
print("  predicted 123 from 180 scale =", d123_z1/d180_z1*180, "mm")
print("  predicted 39.8 from 180 scale =", d39_z1/d180_z1*180, "mm")

# Hypothesis C: dimension lines are IN THE FRONT FACE PLANE (alpha=1, offset only within plane along +Y for 180 and +X for 123)! Test lengths on front plane:
print("\nHypothesis C (dimension segments lie IN front face plane, alpha=1):")
d180_f = np.linalg.norm(base_vec_on_unit_plane(T180_R)-base_vec_on_unit_plane(T180_L))
d123_f = np.linalg.norm(base_vec_on_unit_plane(T123_B)-base_vec_on_unit_plane(T123_T))
bFf, bBf = base_vec_on_unit_plane(T39_F), base_vec_on_unit_plane(T39_B)
d39_f = np.linalg.norm(bFf-bBf)
print("  on front plane: L180_seg/L_front =", d180_f/L_u, "-> if L_front=180mm then L180_seg=", d180_f/L_u*180, "mm")
print("  on front plane: H123_seg/H_front =", d123_f/H_u, "-> H123_seg if H_front=123:", d123_f/H_u*123, "mm")
# Ratios independent of s_mm:
print("  ratio d180_f/d123_f =", d180_f/d123_f, "vs 180/123 =", 180/123)
print("  predicted 123 from 180 if on front plane =", d123_f/d180_f*180, "mm")
