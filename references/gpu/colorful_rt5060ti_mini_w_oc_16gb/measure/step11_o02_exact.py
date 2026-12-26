import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, font, apply_h

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)

# --- Fit top front outer line: positive gradient bg->white rim around yexp ---
top_pts = []
for x in range(295, 815, 3):
    yexp = 146 + (x-280)*0.223
    ya, yb = int(yexp)-8, int(yexp)+10
    gr = np.diff(g[ya:yb, x])
    k = int(np.argmax(gr))
    # parabolic on gradient
    if 1 <= k < len(gr)-1:
        d0,d1,d2 = gr[k-1],gr[k],gr[k+1]
        den = d0-2*d1+d2
        off = 0.5*(d0-d2)/den if abs(den)>1e-6 else 0
    else: off=0
    top_pts.append((x, ya+k+0.5+off))
top_pts = np.array(top_pts)
mt, bt = np.polyfit(top_pts[:,0], top_pts[:,1], 1)
res = top_pts[:,1] - (mt*top_pts[:,0]+bt)
top_pts = top_pts[np.abs(res)<1.2]
mt, bt = np.polyfit(top_pts[:,0], top_pts[:,1], 1)
print(f"top front line: y={mt:.6f}x+{bt:.3f}, n={len(top_pts)}")

# --- Fit bottom front outer line: find dark outer line after bright lip; inspect and fit min intensity around yexp2 ---
bot_pts = []
for x in range(290, 820, 3):
    yexp = 545 + (x-275)*0.171
    ya, yb = int(yexp)-8, int(yexp)+9
    col = g[ya:yb, x]
    # find local dark minimum after bright peak (>200)
    # use strongest negative then positive pair -> choose minimum of col between ya+2 and yb
    k = int(np.argmin(col))
    bot_pts.append((x, ya+k, col[k], col.min(), col.max()))
bot_pts = np.array(bot_pts)
# print a few samples to verify what argmin picks
for i in [0, 20, 50, 80, 100]:
    x,y,v,cmin,cmax = bot_pts[i]
    print(f"bot sample x={x:.0f} miny={y:.0f} val={v:.0f} (min{cmin:.0f},max{cmax:.0f})")
# filter where minimum is genuinely dark (<140) relative to local bright
valid = bot_pts[:,2] < 145
mb, bb = np.polyfit(bot_pts[valid,0], bot_pts[valid,1], 1)
res = bot_pts[valid,1] - (mb*bot_pts[valid,0]+bb)
print(f"bottom dark line: y={mb:.6f}x+{bb:.3f}, n={valid.sum()}")

# --- Fit right front outer line: negative gradient white->grey bg in x window ---
right_pts = []
for y in range(285, 625, 3):
    xexp = 832 + (y-285)*0.019
    xa, xb = int(xexp)-7, int(xexp)+7
    gr = np.diff(g[y, xa:xb])
    k = int(np.argmin(gr))
    if -3 < k < len(gr)-3:
        right_pts.append((xa+k+0.5, y))
right_pts = np.array(right_pts)
# fit x = a*y + c
ar, cr = np.polyfit(right_pts[:,1], right_pts[:,0], 1)
res = right_pts[:,0] - (ar*right_pts[:,1]+cr)
keep = np.abs(res) < 1.2
ar, cr = np.polyfit(right_pts[keep,1], right_pts[keep,0], 1)
print(f"right front line: x={ar:.6f}y+{cr:.3f}, n={keep.sum()}, x@y=271 -> {ar*271+cr:.2f}, x@y=638 -> {ar*638+cr:.2f}")

# --- Fit left front outer line: bright vertical rim peak near xexp (x~278 at y=150 to x~269 at y=540) ---
left_pts = []
for y in range(160, 530, 3):
    # skip letter region? letters are to right of rim so local max near rim still fine
    xexp = 278.5 - 0.025*(y-150)
    xa, xb = int(xexp)-5, int(xexp)+6
    seg = g[y, xa:xb]
    k = int(np.argmax(seg))
    left_pts.append((xa+k, y, seg[k]))
left_pts = np.array(left_pts)
al, cl = np.polyfit(left_pts[:,1], left_pts[:,0], 1)
res = left_pts[:,0] - (al*left_pts[:,1]+cl)
keep = np.abs(res) < 1.5
al, cl = np.polyfit(left_pts[keep,1], left_pts[keep,0], 1)
print(f"left rim bright line: x={al:.6f}y+{cl:.3f}, n={keep.sum()}, x@y=146 -> {al*146+cl:.2f}, x@y=540 -> {al*540+cl:.2f}")

def inter_yx(m1,b1, a2,c2):
    # y = m1*x+b1, x = a2*y+c2
    y = (m1*c2 + b1)/(1 - m1*a2)
    x = a2*y + c2
    return np.array([x,y])

def inter_mm(m1,b1,m2,b2):
    x = (b2-b1)/(m1-m2)
    return np.array([x, m1*x+b1])

TL = inter_yx(mt,bt, al,cl)
TR = inter_yx(mt,bt, ar,cr)
BL = inter_yx(mb,bb, al,cl)
BR = inter_yx(mb,bb, ar,cr)
print("corners TL,TR,BL,BR:", TL, TR, BL, BR)
Vx = inter_mm(mt,bt, mb,bb)
Vy = np.array([0,0])
# x = a*y+c -> lines in homogeneous: left [1,-al,-cl], right [1,-ar,-cr]
l1 = np.array([1,-al,-cl]); l2 = np.array([1,-ar,-cr])
v = np.cross(l1,l2); Vy = v[:2]/v[2]
print("Vx:", Vx, "Vy:", Vy)

# Euclidean reconstruction of front plane
C = np.array([im.width/2.0, im.height/2.0])
f2 = -np.dot(Vx-C, Vy-C)
print("f^2 =", f2, "f =", np.sqrt(f2) if f2>0 else None, "angle check deg:", np.degrees(np.arccos(np.dot(Vx-C,Vy-C)/(np.linalg.norm(Vx-C)*np.linalg.norm(Vy-C)))))
if f2 > 0:
    f = np.sqrt(f2)
    K = np.array([[f,0,C[0]],[0,f,C[1]],[0,0,1.0]])
    Ki = np.linalg.inv(K)
    dx = Ki @ np.array([Vx[0],Vx[1],1.0]); dx /= np.linalg.norm(dx)
    dy = Ki @ np.array([Vy[0],Vy[1],1.0]); dy /= np.linalg.norm(dy)
    print("orthogonality dx.dy after f:", np.dot(dx,dy), "angle deg:", np.degrees(np.arccos(np.clip(np.dot(dx,dy),-1,1))))
    n = np.cross(dx,dy); n /= np.linalg.norm(n)
    def ray_plane(p):
        r = Ki @ np.array([p[0],p[1],1.0])
        lam = 1.0 / np.dot(n, r)
        return r*lam
    PTL, PTR, PBL, PBR = map(ray_plane, [TL,TR,BL,BR])
    L_top = np.linalg.norm(PTR-PTL); L_bot = np.linalg.norm(PBR-PBL)
    H_left = np.linalg.norm(PTL-PBL); H_right = np.linalg.norm(PTR-PBR)
    print(f"3D front plane metric lengths (arbitrary unit): L_top={L_top:.4f}, L_bot={L_bot:.4f}, H_left={H_left:.4f}, H_right={H_right:.4f}, L/H top={L_top/H_left:.4f}, L/H right={L_top/H_right:.4f}, bottom H ratio={L_bot/H_left:.4f}")
    ex = (PTR-PTL)/np.linalg.norm(PTR-PTL)
    ey = (PBL-PTL)/np.linalg.norm(PBL-PTL)
    # orthonormalize ey against ex in plane
    ey_o = ey - np.dot(ey,ex)*ex; ey_o /= np.linalg.norm(ey_o)
    print("angle between top and left edge in 3D deg:", np.degrees(np.arccos(np.clip(np.dot(ex,(PBL-PTL)/np.linalg.norm(PBL-PTL)),-1,1))))
    def plane_xy(p):
        P = ray_plane(p)
        return np.array([np.dot(P-PTL, ex), np.dot(P-PTL, ey_o)]) # in arbitrary unit where L~L_top
    print("plane coords TL,TR,BL,BR:", plane_xy(TL), plane_xy(TR), plane_xy(BL), plane_xy(BR))
    # arrow tips exact from manual verified 10x readings:
    T180_L = np.array([264.5, 127.5])
    T180_R = np.array([847.5, 254.0])
    T123_T = np.array([851.0, 273.0])
    T123_B = np.array([860.0, 643.5])
    pTL, pTR, pBL, pBR = map(plane_xy, [TL,TR,BL,BR])
    q180L, q180R, q123T, q123B = map(plane_xy, [T180_L,T180_R,T123_T,T123_B])
    # metric conversion using known 180 mm if q180 span = 180? First express in L_top units
    scale_if_Ltop180 = 180.0 / L_top
    print("In front-plane metric mm IF L_top=180mm:")
    print("  corners x/y (mm from TL along ex, ey_down):")
    for name, q in [("TL",pTL),("TR",pTR),("BL",pBL),("BR",pBR)]:
        print(f"   {name}: ({q[0]*scale_if_Ltop180:.2f}, {q[1]*scale_if_Ltop180:.2f})")
    print("  arrow mapped points:", "180L", q180L*scale_if_Ltop180, "180R", q180R*scale_if_Ltop180, "123T", q123T*scale_if_Ltop180, "123B", q123B*scale_if_Ltop180)
    print(f"  180 arrow mapped dx span = {(q180R[0]-q180L[0])*scale_if_Ltop180:.2f} mm (if mapped to front plane directly)")
    print(f"  123 arrow mapped dy span = {(q123B[1]-q123T[1])*scale_if_Ltop180:.2f} mm (if mapped to front plane directly)")
    # Also compute cross-ratio on vertical right side line extended to 123 line via X-parallel lines (project T123_T and T123_B along Vx onto right edge line!)
    def project_to_line_along_vanish(p, line_a, line_b, van):
        # line through p and van intersect line(line_a,line_b)
        l_pv = np.cross([p[0],p[1],1.0],[van[0],van[1],1.0])
        l_t = np.cross([line_a[0],line_a[1],1.0],[line_b[0],line_b[1],1.0])
        r = np.cross(l_pv, l_t)
        return r[:2]/r[2]
    # project 123 tips along X vanishing direction (Vx) onto right edge line (through TR and BR)
    # since line is parallel to X axis in 3D, line through tip and Vx intersects right edge at same Y!
    r_top = project_to_line_along_vanish(T123_T, TR, BR, Vx)
    r_bot = project_to_line_along_vanish(T123_B, TR, BR, Vx)
    print("123 tips projected along Vx onto right edge line: r_top=", r_top, "r_bot=", r_bot, "TR=", TR, "BR=", BR)
    # ratio of distances along right edge via cross ratio or Euclidean on plane:
    print("  r_top plane_y vs TR/BR:", plane_xy(r_top), plane_xy(r_bot))
    # project 180 tips along Y vanishing direction (Vy) onto TOP front edge line (through TL,TR)
    def project_to_line_along_van2(p, a1, a2, van):
        return project_to_line_along_vanish(p, a1, a2, van)
    l_left_180 = project_to_line_along_van2(T180_L, TL, TR, Vy)
    l_right_180 = project_to_line_along_van2(T180_R, TL, TR, Vy)
    print("180 tips projected along Vy onto TOP front edge: L=", l_left_180, "R=", l_right_180)
    print("  plane_xy of projected 180 endpoints:", plane_xy(l_left_180), plane_xy(l_right_180))

# Draw fitted corners and arrow projections on image for visual verification
vis = im.copy()
d = ImageDraw.Draw(vis)
for P,Q,col in [(TL,TR,(255,0,0)),(TR,BR,(0,200,0)),(BL,BR,(255,0,0)),(TL,BL,(0,200,0))]:
    d.line([tuple(P),tuple(Q)], fill=col, width=2)
for P in [TL,TR,BL,BR]:
    d.ellipse((P[0]-4,P[1]-4,P[0]+4,P[1]+4), fill=(0,0,255))
for P in [T180_L,T180_R,T123_T,T123_B]:
    pass
vis.crop((130,80,900,720)).save(f"{MEASURE}/o02_fitted_corners.png")
