import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from imgutil import load

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=int)

print("     " + "".join(str((x//10)%10) for x in range(236,263)))
print("     " + "".join(str(x%10) for x in range(236,263)))
for y in range(126,147):
    print(f"{y:4d} " + "".join("#" if g[y,x]<90 else "." for x in range(236,263)))

# Front plane calibration (same clean fit as step14, verified L_top=L_bot etc.)
gf = g.astype(float)
new_top = []
for x in range(295,815,3):
    yexp = 146+(x-280)*0.223
    ya,yb = int(yexp)-8,int(yexp)+10
    gr = np.diff(gf[ya:yb,x])
    new_top.append((x, ya+int(np.argmax(gr))+0.5))
new_top = np.array(new_top)
mt,bt = np.polyfit(new_top[:,0],new_top[:,1],1)
new_top = new_top[np.abs(new_top[:,1]-(mt*new_top[:,0]+bt))<1.2]
mt,bt = np.polyfit(new_top[:,0],new_top[:,1],1)

bot_pts = []
for x in range(290,820,3):
    yexp = 545+(x-275)*0.171
    ya,yb = int(yexp)-8,int(yexp)+9
    col = gf[ya:yb,x]
    k = int(np.argmin(col))
    if col[k]<145: bot_pts.append((x,ya+k))
bot_pts = np.array(bot_pts)
mb,bb = np.polyfit(bot_pts[:,0],bot_pts[:,1],1)

right_pts = []
for y in range(285,625,3):
    xexp = 832+(y-285)*0.019
    xa,xb = int(xexp)-7,int(xexp)+7
    gr = np.diff(gf[y,xa:xb])
    right_pts.append((xa+int(np.argmin(gr))+0.5,y))
right_pts = np.array(right_pts)
ar,cr = np.polyfit(right_pts[:,1],right_pts[:,0],1)
right_pts = right_pts[np.abs(right_pts[:,0]-(ar*right_pts[:,1]+cr))<1.2]
ar,cr = np.polyfit(right_pts[:,1],right_pts[:,0],1)

left_pts = []
for y in range(160,530,3):
    xexp = 278.5-0.025*(y-150)
    xa,xb = int(xexp)-5,int(xexp)+6
    seg = gf[y,xa:xb]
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
if n[2] < 0: n = -n

def front_pt(p):
    r = Ki@np.array([p[0],p[1],1.0])
    return r*(1.0/np.dot(n,r))
P_TL,P_TR,P_BL,P_BR = map(front_pt,(TL,TR,BL,BR))
ex = P_TR-P_TL; L_u = np.linalg.norm(ex); ex/=L_u
ey_up = P_TL-P_BL; H_u = np.linalg.norm(ey_up); ey_up/=H_u
ez = np.cross(ex,ey_up); ez/=np.linalg.norm(ez)
if np.dot(ez, -P_TL) < 0: ez = -ez  # ez points toward viewer (front fan side, +Z)

# Solve ray-ray segment length given 3D direction u: cross(r2*lam2 - r1*lam1, u) = 0 -> 2 indep eqs in lam1,lam2 (homogeneous? NO! cross = 0 gives TWO homogeneous linear eqs in TWO unknowns lam1,lam2 -> ONLY trivial solution lam1=lam2=0 unless rank 1!)
# Correct nonhomogeneous formulation: P2 - P1 = D*u with D unknown -> 3 equations in 3 unknowns (lam1,lam2,D) IS homogeneous -> nontrivial null vector ONLY because det=0 (rays coplanar with u) -> ALL multiples (lam1,lam2,D) satisfy P2(k)-P1(k) = k*D*u!
# Indeed scaling lam1,lam2 by k scales P1,P2 by k along their rays -> P2-P1 scales by k and remains parallel to u! So direction u does NOT fix absolute positions along rays — confirmed mathematically.
# Therefore MUST use known plane or known D in metric units. Let's use D known via label_mm and unknown global scene scale S (mm per u): ratio D_u1 / D_u2 of two segments is scale-independent IF we solve for lam1,lam2 using cross product? No, cross eqs give ratio lam2/lam1 fixed? Let's check rank of 3x2 matrix [ -cross(r1,u), cross(r2,u) ]: cross(r1,u) and cross(r2,u) are TWO 3D vectors. Equation lam2*cross(r2,u) = lam1*cross(r1,u). Since cross(r1,u) and cross(r2,u) are generally NOT parallel, the ONLY solution is lam1=lam2=0 -> RANK 2! Then SVD vt[-1] gave a vector with tiny residual NOT exact nullspace -> lam1,lam2 arbitrary garbage from rounding!
# YES! That explains wild numbers! Let's verify singular values of that 3x2 matrix!

def test_seg_svd(p1,p2,u):
    r1 = Ki@np.array([p1[0],p1[1],1.0])
    r2 = Ki@np.array([p2[0],p2[1],1.0])
    A = np.column_stack([-np.cross(r1,u), np.cross(r2,u)])
    s = np.linalg.svd(A, compute_uv=False)
    print("singular values of [ -cross(r1,u), cross(r2,u) ]:", s, "cond:", s[0]/s[1])

T180_L = np.array([266.0,123.0]); T180_R = np.array([841.8,254.0])
T123_T = np.array([849.5,274.0]); T123_B = np.array([858.5,643.0])
test_seg_svd(T180_L,T180_R,ex)

# Proper exact solution: For a 3D segment parallel to unit vector u, with 2D endpoints p1,p2:
# P1 lies on plane spanned by camera and line? We know P1 = lam1*r1, P2 = lam2*r2, and (P2-P1) is parallel u.
# Write u in terms of rays r1, r2 (since P2-P1, r1, r2 all lie in the SAME 3D plane through camera center Π = span(r1,r2)!!):
# Is u in span(r1,r2)? YES because direction from P1 to P2 lies in plane Π containing camera center and both endpoints!
# Therefore u = a*r1 + b*r2 for some scalars a,b (solve 3x2 least squares -> EXACT)!
# Then P2 - P1 = D*u = D*a*r1 + D*b*r2, while P2 - P1 = lam2*r2 - lam1*r1 -> comparing coefficients of independent r1, r2:
#   -lam1 = D*a  AND  lam2 = D*b !!
# So lam1 = -D*a, lam2 = D*b -> ratio lam2/lam1 = -b/a IS uniquely determined! AND P1 = lam1*r1 = -D*a*r1 -> P1 scales linearly with D!
# So for ANY D (in u units), P1(D) = -a*D*r1 and P2(D) = b*D*r2 -> P1 and P2 positions relative to camera ORIGIN scale with D, which is correct because scaling segment length along a fixed direction while keeping BOTH endpoint image rays fixed moves both endpoints along their rays proportionally to D!
# THEREFORE distance |P2-P1| = D*|u| = D is EXACT, and P1 = -a*D*r1, P2 = b*D*r2 are the EXACT 3D coordinates in camera space for segment 3D vector length D (in same Euclidean units as camera vectors r1=Ki@[x,y,1])!!
# Let's compute a,b from least squares u = a*r1 + b*r2!

def exact_seg_by_D(p1, p2, u, D):
    r1 = Ki@np.array([p1[0],p1[1],1.0])
    r2 = Ki@np.array([p2[0],p2[1],1.0])
    a, b = np.linalg.lstsq(np.column_stack([r1,r2]), u, rcond=None)[0]
    P1 = -D*a*r1
    P2 = D*b*r2
    err = np.linalg.norm((P2-P1)-D*u)
    return P1, P2, err

# Note: u must be unit 3D direction in camera coords, and D is true Euclidean 3D length of segment in same units as L_u, H_u!
P1_180, P2_180, e_180 = exact_seg_by_D(T180_L, T180_R, ex, 1.0) # D=1 unit length along ex -> measure length directly as 1? Let's compute |P2-P1| for unit u (u=ex is unit) -> |P2-P1| = 1 by construction!
# Instead compute D for two segments in COMMON arbitrary units: choose for 180 segment D_180 = 1 (so P1,P2 scaled so length=1), then for 123 segment its true length in SAME units is found how? If we set D_123=1 separately we force both length 1!
# Right: we still need ONE common scale linking 180 segment and 123 segment. Use camera ray parameterization: P1 = lam1*r1 with lam1>0 in meters. Equations lam2*r2 - lam1*r1 = D_vec (vector of known 3D direction and UNKNOWN length D): 3 linear eqs in 3 unknowns (lam1,lam2,D) homogeneous -> det=0 -> infinite solutions scaling (lam1,lam2,D) together, which scales P1,P2 toward camera origin -> changing depth of segment along Z_cam while keeping direction u and 2D endpoints p1,p2 fixed IS geometrically possible?! Let's check: take segment in front of camera, scale its 3D endpoints toward camera by k -> P1'=k*P1 -> its image projection is STILL p1! And direction P2'-P1' = k*(P2-P1) is STILL parallel to u! SO YES: a 2D segment image + 3D direction u does NOT determine its distance from camera OR its 3D length — moving it closer to camera along rays shrinks its 3D length proportionally and keeps 2D projection identical!
# Fundamental truth: to get 3D length from 2D segment you MUST know EITHER its depth (Z) OR its absolute 3D length D in known units!
# Here we HAVE known absolute lengths in mm: L180_mm=180, L123_mm=123! In camera Euclidean coordinates r=Ki@[x,y,1] (which are in camera-focal units where f is in pixels -> r units are pixels of depth at unit focal? Actually r has units of pixels: r=[ (x-cx)/f, (y-cy)/f, 1 ], so |P2-P1| for lam dimensionless is dimensionless depth-scale units!). If P1 = lam1*r1, P2 = lam2*r2, and we know physical length L_mm = S * |P2-P1| where S converts (lam*r) units to mm, S is UNKNOWN global scene scale (same for whole scene). Then |lam2*r2 - lam1*r1| = L_mm / S. For TWO segments: |P2-P1|_180 = 180/S and |P2-P1|_123 = 123/S -> their RATIO of norms |...| is fixed = 180/123, but individual lam1,lam2 still free? No: for segment 180 we know D_180 = 180/S in (lam*r) units -> exact_seg_by_D(T180_L,T180_R,ex, 180/S) gives P1(S), P2(S) as functions of ONE unknown scalar S! Similarly 123 and 39.8 give points parameterized by the SAME single scalar S! And we ALSO know 3D direction ez gives relationship between 39.8 endpoints independent of S -> solve for S by requiring 39.8 segment direction = ez (or 39.8 length ratio)! Let's do that!

# For a given D_180 = 180/S (in r-units), compute P180_1(S) = (180/S)*p1_unit, P180_2(S) = (180/S)*p2_unit where p_unit computed at D=1:
u180_1, u180_2, _ = exact_seg_by_D(T180_L,T180_R,ex,1.0) # P1=u180_1*D, P2=u180_2*D (since formula linear in D!)
u123_1, u123_2, _ = exact_seg_by_D(T123_T,T123_B,-ey_up,1.0)
# So P180_i = (180/S)*u180_i and P123_i = (123/S)*u123_i -> EVERYTHING scales as 1/S -> ratios of distances in 3D are FIXED independent of S!
# Compute ratio |P180_2-P180_1| / |P123_2-P123_1| — by construction u180 has length 1 and u123 has length 1 (since u is unit), so ratio = 1! The label lengths 180 and 123 are ASSUMED in D -> ratio always matches by fiat. To TEST labels, we must NOT assume both D's — instead compute 3D positions of a dimension segment when placed at a KNOWN plane (e.g. on a plane parallel to front face whose Z offset we can solve from requiring D=180mm for unknown S), then PREDICT the 123 length on that SAME plane (or solve its plane offset independently)!

# Let's test Hypothesis: 180 dim line and 123 dim line lie in ONE common 3D plane parallel to front face (alpha common). Earlier we computed d180_base/d123_base on front plane = 1.5509 vs 180/123=1.4634 -> NOT equal, so they do NOT lie in a common plane parallel to front face with those tip coords!
# Test Hypothesis: each dimension line is parallel to its measured card edge AND lies in a plane PERPENDICULAR to front face containing the measured edge (i.e., standard 3D CAD dimension style: dimension line offset purely along normal to edge within the SIDE plane or FRONT plane)!
# Specifically:
# - For 123 (height dim on right side of card): measured Y span lies along the RIGHT SIDE PLANE of the cooler (the plane containing TR, BR and depth direction ez)! On the right side plane, we know TR, BR (front edge) and we can find BACK-right edge on that plane using a known point on backplate right side! Even without back edge, the right side PLANE is spanned by ex_normal = ez and line TR->BR -> plane normal n_right = normalize(cross(TR->BR, ez)). It IS fully determined by TR, BR and ez! So we can intersect 123 tip rays with THIS KNOWN RIGHT SIDE PLANE (3D plane in space!) -> get exact 3D positions of T123_T and T123_B on right side plane -> compute exact Euclidean distance between them in front-plane u units -> multiply by scale (mm per u from front rect L or label) and check what Y features they align with!
n_right = np.cross(P_BR-P_TR, ez); n_right /= np.linalg.norm(n_right)
if np.dot(n_right, P_TR) < 0: n_right = -n_right # orient into scene? ensure consistent with ray_pt formula
def ray_on_plane(p, P0, nrm):
    r = Ki@np.array([p[0],p[1],1.0])
    lam = np.dot(nrm, P0)/np.dot(nrm, r)
    return lam*r

R123_T = ray_on_plane(T123_T, P_TR, n_right)
R123_B = ray_on_plane(T123_B, P_TR, n_right)
H123_on_right = np.linalg.norm(R123_B - R123_T)
print(f"\nIf 123 arrow endpoints lie on RIGHT SIDE PLANE (through front right edge, depth dir ez): H123_3d = {H123_on_right:.6f} (in units where front L_u={L_u:.6f}, H_u={H_u:.6f})")
print(f"  H123_on_right / H_front(H_u) = {H123_on_right/H_u:.5f}, H123_on_right / L_front(L_u) = {H123_on_right/L_u:.5f}")
# Also compute Y coordinates of R123_T, R123_B in card frame (origin P_TL, ex, ey_up, ez):
def card_u(P):
    d = P - P_TL
    return np.array([np.dot(d,ex), np.dot(d,ey_up), np.dot(d,ez)])
print("  R123_T card coords (units u, Y rel front TL):", card_u(R123_T))
print("  R123_B card coords:", card_u(R123_B))
print("  TR card coords:", card_u(P_TR), "BR card coords:", card_u(P_BR))
# If H123 corresponds to 123 mm -> scale s = 123/H123_on_right:
s123 = 123.0/H123_on_right
print(f"  If H123_on_right = 123 mm (s={s123:.3f} mm/u): front L={L_u*s123:.2f} mm, front H={H_u*s123:.2f} mm")
for name,P in [("R123_T",R123_T),("R123_B",R123_B),("TR",P_TR),("BR",P_BR),("TL",P_TL),("BL",P_BL)]:
    c = card_u(P)*s123
    print(f"    {name}: Y_rel_frontTL = {c[1]:.2f} mm (above BR/front-bottom {c[1]-card_u(P_BR)[1]*s123:.2f} mm)")

# Similarly 180 on TOP SIDE PLANE (through front top edge TL->TR and depth direction ez):
n_top = np.cross(P_TR-P_TL, ez); n_top /= np.linalg.norm(n_top)
R180_L = ray_on_plane(T180_L, P_TL, n_top)
R180_R = ray_on_plane(T180_R, P_TL, n_top)
L180_on_top = np.linalg.norm(R180_R - R180_L)
print(f"\nIf 180 arrow endpoints lie on TOP SIDE PLANE (through front top edge): L180_3d = {L180_on_top:.6f}, /L_u = {L180_on_top/L_u:.5f}")
s180 = 180.0/L180_on_top
print(f"  If L180_on_top = 180 mm (s={s180:.3f} mm/u): front L={L_u*s180:.2f} mm, front H={H_u*s180:.2f} mm")
print("  R180_L card mm (rel front TL):", card_u(R180_L)*s180)
print("  R180_R card mm:", card_u(R180_R)*s180)
# Compare s123 and s180:
print(f"\nScale ratio s123/s180 = {s123/s180:.4f}")
