import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)
dark = g < 95

# Recompute front plane & camera (verified)
new_top = []
for x in range(295,815,3):
    yexp = 146+(x-280)*0.223
    ya,yb = int(yexp)-8,int(yexp)+10
    new_top.append((x, ya+int(np.argmax(np.diff(g[ya:yb,x])))+0.5))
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
    right_pts.append((xa+int(np.argmin(np.diff(g[y,xa:xb])))+0.5,y))
right_pts = np.array(right_pts)
ar,cr = np.polyfit(right_pts[:,1],right_pts[:,0],1)
right_pts = right_pts[np.abs(right_pts[:,0]-(ar*right_pts[:,1]+cr))<1.2]
ar,cr = np.polyfit(right_pts[:,1],right_pts[:,0],1)

left_pts = []
for y in range(160,530,3):
    xexp = 278.5-0.025*(y-150)
    xa,xb = int(xexp)-5,int(xexp)+6
    left_pts.append((xa+int(np.argmax(g[y,xa:xb])),y))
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
    return r/np.dot(n,r)
P_TL,P_TR,P_BL,P_BR = map(front_pt,(TL,TR,BL,BR))
ex = P_TR-P_TL; L_u = np.linalg.norm(ex); ex/=L_u
ey_up = P_TL-P_BL; H_u = np.linalg.norm(ey_up); ey_up/=H_u
ez = np.cross(ex,ey_up); ez/=np.linalg.norm(ez)
if np.dot(ez, -P_TL) < 0: ez = -ez

kz = K @ ez; Vz_front = kz[:2]/kz[2]   # toward viewer (+Z)
# Vz_back is opposite direction: K @ (-ez) -> homogeneous gives same point or negative? Projective homogeneous scaling negative gives SAME point!
# Indeed K @ (-ez) = -(K @ ez) -> dividing by third coord gives SAME 2D point! Vanishing point is ONE point in image for both +Z and -Z!
print("Vx:", Vx, "Vy:", Vy, "Vz:", Vz_front)

# Generic: line through vanishing point V with unit direction d_img.
# Maximize dark-pixel count along shaft interval [s_a, s_b] (in pixel arc length from a reference point P_ref near object).
def find_dim_line(V, P_approx, s_range, ang_search_deg, ang_center_dir):
    # direction along line from V toward P_approx
    base_v = P_approx - V
    base_ang = np.arctan2(base_v[1], base_v[0])
    best = None
    for dang in np.linspace(-np.radians(ang_search_deg), np.radians(ang_search_deg), 801):
        ang = base_ang + dang
        dvec = np.array([np.cos(ang), np.sin(ang)])
        if np.dot(dvec, ang_center_dir) < 0:
            dvec = -dvec
        s_ref = np.dot(P_approx - V, dvec)
        ts = np.arange(s_ref + s_range[0], s_ref + s_range[1], 1.0)
        pts = V[None,:] + ts[:,None]*dvec[None,:]
        cnt = 0
        for x,y in pts:
            xi, yi = int(round(x)), int(round(y))
            if 1<=xi<im.width-1 and 1<=yi<im.height-1:
                if np.min(g[yi-1:yi+2, xi-1:xi+2]) < 95:
                    cnt += 1
        if best is None or cnt > best[0]:
            best = (cnt, dvec, ang)
    dvec = best[1]
    if np.dot(dvec, ang_center_dir) < 0: dvec = -dvec
    # Refine line with subpixel centroids of dark pixels within 2.5px perpendicular in shaft range
    s_ref = np.dot(P_approx - V, dvec)
    nvec = np.array([-dvec[1], dvec[0]])
    sub_pts = []
    for t in np.arange(s_ref+s_range[0], s_ref+s_range[1], 1.0):
        p = V + t*dvec
        vals = []
        for off in np.linspace(-3.0, 3.0, 25):
            q = p + off*nvec
            xi, yi = int(round(q[0])), int(round(q[1]))
            if g[yi,xi] < 105:
                vals.append(off)
        if vals:
            sub_pts.append(V + t*dvec + np.mean(vals)*nvec)
    sub_pts = np.array(sub_pts)
    # fit line to sub_pts and intersect with V to enforce through V
    # least squares for point P0 on line closest to mean: line direction = dvec fixed (through V and mean(sub_pts)?)
    # direction through V minimizing sum of squared perp distances to sub_pts:
    vv = sub_pts - V
    # minimize ||perp(vv)||^2 -> principal eigenvector of vv^T vv
    cov = vv.T @ vv
    w, vec = np.linalg.eigh(cov)
    dvec = vec[:, -1]
    if np.dot(dvec, best[1]) < 0: dvec = -dvec
    # refine angle once more around this
    nvec = np.array([-dvec[1], dvec[0]])
    sub_pts2 = []
    for t in np.arange(s_ref+s_range[0], s_ref+s_range[1], 1.0):
        p = V + t*dvec
        vals = []
        for off in np.linspace(-2.5, 2.5, 21):
            q = p + off*nvec
            xi, yi = int(round(q[0])), int(round(q[1]))
            if g[yi,xi] < 105:
                vals.append(off)
        if vals:
            sub_pts2.append(V + t*dvec + np.mean(vals)*nvec)
    sub_pts2 = np.array(sub_pts2)
    vv = sub_pts2 - V
    w, vec = np.linalg.eigh(vv.T @ vv)
    dvec = vec[:, -1]
    if np.dot(dvec, best[1]) < 0: dvec = -dvec
    nvec = np.array([-dvec[1], dvec[0]])
    return V, dvec, nvec, best[0]

# 180 shaft middle: x=300..800 excluding text? text is above line; support search over slope around line from (266,123) to Vx
V180, d180, n180, cnt180 = find_dim_line(Vx, np.array([266.,123.]), (0, 580), 3.0, np.array([1.0, 0.2]))
# Note s_range relative to Vx: Vx is at x~8020, P_approx at 266 -> s_ref negative (~ -8000), s_range (0,580) adds +0..580 -> from P_approx toward RIGHT (+dvec) 0..580 px! Let's verify direction d180 points +x.
print("180 line dir:", d180, "normal:", n180, "support cnt:", cnt180)
# Collect ALL dark pixels within 3px perp distance of this line for x between 240 and 870, project onto d180
xs_g, ys_g = np.where(dark)
pts_all = np.column_stack([xs_g, ys_g]).astype(float)
# careful np.where gives row(y), col(x) -> swap!
ys_g, xs_g = np.where(dark)
pts_all = np.column_stack([xs_g, ys_g]).astype(float)
def tips_on_line(V, dvec, nvec, t_range_approx, halfwidth=3.2):
    rel = pts_all - V[None,:]
    tpar = rel @ dvec
    tperp = np.abs(rel @ nvec)
    sel = (tperp < halfwidth) & (tpar > t_range_approx[0]) & (tpar < t_range_approx[1])
    ts = tpar[sel]
    # histogram in 1px bins to find contiguous main clusters (allow small gaps <= 2 px from anti-alias gaps)
    tmin, tmax = ts.min(), ts.max()
    print(f"  line dark projection t min/max rel V: {tmin:.2f} .. {tmax:.2f}")
    # find leftmost cluster and rightmost cluster separated by big gap
    st = np.sort(np.unique(np.round(ts)))
    # group gaps > 8 px
    groups = []
    cur = [st[0]]
    for v in st[1:]:
        if v - cur[-1] > 8:
            groups.append((cur[0], cur[-1], len(cur)))
            cur = [v]
        else:
            cur.append(v)
    groups.append((cur[0], cur[-1], len(cur)))
    print("  t groups along line (rel V):", [(round(a,1),round(b,1),c) for a,b,c in groups])
    t_start, t_end = groups[0][0], groups[-1][1]
    # refine tip as centroid of pixels within 0.8 px of extreme t
    p_tip1 = V + t_start*dvec
    p_tip2 = V + t_end*dvec
    # average dark points near extremes
    near1 = pts_all[(np.abs((pts_all-V)@dvec - t_start) < 1.0) & (np.abs((pts_all-V)@nvec) < halfwidth)]
    near2 = pts_all[(np.abs((pts_all-V)@dvec - t_end) < 1.0) & (np.abs((pts_all-V)@nvec) < halfwidth)]
    # project their mean onto line
    def proj_line(P):
        t = np.dot(P - V, dvec)
        return V + t*dvec
    return proj_line(near1.mean(axis=0)), proj_line(near2.mean(axis=0))

s_ref180 = np.dot(np.array([266.,123.]) - V180, d180)
T180_a, T180_b = tips_on_line(V180, d180, n180, (s_ref180-20, s_ref180+620))
print("180 tips from line extremes:", T180_a, T180_b, "pixel dist:", np.linalg.norm(T180_b-T180_a))

# 123 line through Vy near (850,274)->(858,643)
dir123_approx = np.array([858.,643.]) - np.array([850.,274.])
V123, d123, n123, cnt123 = find_dim_line(Vy, np.array([850.,274.]), (0, 420), 2.0, np.array([0.0, 1.0]))
print("123 line dir:", d123, "normal:", n123, "support cnt:", cnt123)
s_ref123 = np.dot(np.array([850.,274.]) - V123, d123)
# s along d123: make d123 point DOWN (+y)
if d123[1] < 0: d123 = -d123; n123 = -n123
s_ref123 = np.dot(np.array([850.,274.]) - V123, d123)
T123_a, T123_b = tips_on_line(V123, d123, n123, (s_ref123-15, s_ref123+420), halfwidth=3.0)
print("123 tips from line extremes:", T123_a, T123_b, "pixel dist:", np.linalg.norm(T123_b-T123_a))

# 39.8 line through Vz (Vz is down-left, 39.8 goes from down-left back tip (203,172) to up-right front tip ~ (255,130) -> direction away from Vz!)
Vz = Vz_front # vanishing point is same for +ez and -ez
# find line through Vz passing near (203,172), shaft between arrowheads s_range from ~20 to ~48 px away from (203,172)
V39, d39, n39, cnt39 = find_dim_line(Vz, np.array([203.,172.]), (15, 50), 3.0, np.array([0.6,-0.8]))
if np.dot(d39, np.array([0.6,-0.8])) < 0: d39 = -d39; n39 = -n39
print("39.8 line dir:", d39, "normal:", n39, "support cnt:", cnt39)
s_ref39 = np.dot(np.array([203.,172.]) - V39, d39)
T39_a, T39_b = tips_on_line(V39, d39, n39, (s_ref39-15, s_ref39+80), halfwidth=3.0)
print("39.8 tips from line extremes:", T39_a, T39_b, "pixel dist:", np.linalg.norm(T39_b-T39_a))

# Now exact 3D segment reconstruction: since 2D lines pass through V_u, u IS in span(r1,r2)!
def exact_seg_at_D(p1, p2, u, D_u):
    r1 = Ki@np.array([p1[0],p1[1],1.0])
    r2 = Ki@np.array([p2[0],p2[1],1.0])
    a, b = np.linalg.lstsq(np.column_stack([r1,r2]), u, rcond=None)[0]
    P1 = (-a*r1)*k_norm_global(D_u) if False else None
    # compute k_norm for front plane n.P=1:
    k_n = 1.0 / np.dot(n, Ki@np.array([TL[0],TL[1],1.0]))
    P1_u = -a*r1*k_n
    P2_u = b*r2*k_n
    # normalize so length is D_u (should already be D_u!)
    L_calc = np.linalg.norm(P2_u-P1_u)
    return P1_u*(D_u/L_calc), P2_u*(D_u/L_calc), L_calc

k_n_global = 1.0/np.dot(n, Ki@np.array([TL[0],TL[1],1.0]))
# Verify at D_u=1 lengths are 1:
for nm, pa, pb, u in [("180",T180_a,T180_b,ex),("123",T123_a,T123_b,-ey_up),("39",T39_a,T39_b,ez)]:
    p1,p2,lcalc = exact_seg_at_D(pa,pb,u,1.0)
    print(f"{nm} check unit length calc={lcalc:.6f}")

# Now parameterize all 3D points as linear functions of 1/S where S = mm per n.P=1 unit:
# D180_u = 180/S, D123_u = 123/S, D39_u = 39.8/S
u180_1, u180_2, _ = exact_seg_at_D(T180_a, T180_b, ex, 1.0)
u123_1, u123_2, _ = exact_seg_at_D(T123_a, T123_b, -ey_up, 1.0)
u39_1, u39_2, _ = exact_seg_at_D(T39_a, T39_b, ez, 1.0)

def card_mm(P, S):
    d = P - P_TL
    return np.array([np.dot(d,ex)*S, np.dot(d,ey_up)*S, np.dot(d,ez)*S])

# Find S where 39.8 front tip (which is T39_b, up-right = front +Z side) lies on front plane Z=0 (ez.(P-P_TL)=0):
# P39f = (39.8/S)*u39_2 -> S*dot(ez, P39f - P_TL) = 39.8*dot(ez,u39_2) - S*dot(ez,P_TL) = 0
S39 = 39.8*np.dot(ez,u39_2)/np.dot(ez,P_TL)
print("\nS from 39.8 front tip on front plane:", S39)
for label, S in [("S_39front0", S39)]:
    print(f"Front rect L={L_u*S:.2f}mm, H={H_u*S:.2f}mm, aspect={L_u/H_u:.4f}")
    for nm, P in [("39 back",39.8/S*u39_1),("39 front",39.8/S*u39_2),
                  ("180 L",180/S*u180_1),("180 R",180/S*u180_2),
                  ("123 T",123/S*u123_1),("123 B",123/S*u123_2),
                  ("TL front",P_TL),("TR front",P_TR),("BL front",P_BL),("BR front",P_BR)]:
        c = card_mm(P,S)
        print(f"  {nm:10s}: X={c[0]:7.2f}, Y(rel front top)={c[1]:7.2f}, Z(rel front)={c[2]:7.2f}")

# Also scan S where 180 L tip X aligns with shroud left X (X_TL=0) OR PCB/bracket left X, and where 123 B tip Y aligns with finger bottom Y!
print("\nScan S overview (front L,H; 39 span Z; 180 span dx at their own 3D positions; 123 span dy):")
for S in [780, 800, 820, 840, 860, 880, 900]:
    p180_1, p180_2 = (180/S)*u180_1, (180/S)*u180_2
    p123_1, p123_2 = (123/S)*u123_1, (123/S)*u123_2
    p39_1, p39_2 = (39.8/S)*u39_1, (39.8/S)*u39_2
    c180a, c180b = card_mm(p180_1,S), card_mm(p180_2,S)
    c123a, c123b = card_mm(p123_1,S), card_mm(p123_2,S)
    c39a, c39b = card_mm(p39_1,S), card_mm(p39_2,S)
    print(f"S={S}: Lfront={L_u*S:.1f} Hfront={H_u*S:.1f} | 39 Z [{c39a[2]:.1f},{c39b[2]:.1f}] | 180 X [{c180a[0]:.1f},{c180b[0]:.1f}] Y~{c180a[1]:.1f} Z~{c180a[2]:.1f} | 123 Y [{c123a[1]:.1f},{c123b[1]:.1f}] X~{c123a[0]:.1f}")

# Save overlay with verified tips & lines
vis = im.copy()
d = ImageDraw.Draw(vis)
for a,b,col in [(TL,TR,(255,0,0)),(TR,BR,(0,200,0)),(BL,BR,(255,0,0)),(TL,BL,(0,200,0))]:
    d.line([tuple(a),tuple(b)], fill=col, width=2)
for p,col in [(T180_a,(255,0,255)),(T180_b,(255,0,255)),(T123_a,(0,220,255)),(T123_b,(0,220,255)),(T39_a,(255,140,0)),(T39_b,(255,140,0))]:
    x,y=p; d.ellipse((x-4,y-4,x+4,y+4), outline=col, width=2)
    d.line([(x-7,y),(x+7,y)], fill=col, width=1); d.line([(x,y-7),(x,y+7)], fill=col, width=1)
d.line([tuple(T180_a),tuple(T180_b)], fill=(255,0,255), width=1)
d.line([tuple(T123_a),tuple(T123_b)], fill=(0,220,255), width=1)
d.line([tuple(T39_a),tuple(T39_b)], fill=(255,140,0), width=1)
vis.crop((120,70,900,720)).resize((1170,975)).save(f"{MEASURE}/o02_vp_verified_tips.png")
