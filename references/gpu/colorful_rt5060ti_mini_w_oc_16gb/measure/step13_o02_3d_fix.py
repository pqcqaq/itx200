import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)

# Component-based arrow tip finder
def comp_tip(seed, box, u_dir, thr=100):
    x0,y0,x1,y1 = box
    mask = g[y0:y1, x0:x1] < thr
    sx, sy = int(seed[0])-x0, int(seed[1])-y0
    # find nearest True to seed if seed not True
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
        for dx,dy in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(-1,1),(1,-1)]:
            nx, ny = x+dx, y+dy
            if 0<=nx<mask.shape[1] and 0<=ny<mask.shape[0] and mask[ny,nx] and not vis[ny,nx]:
                vis[ny,nx] = True
                stack.append((nx,ny))
    pts = np.array(pts, dtype=float)
    u = np.asarray(u_dir, dtype=float); u /= np.linalg.norm(u)
    ts = pts @ u
    tmax = ts.max()
    tip_pts = pts[ts >= tmax - 0.4]
    return tip_pts.mean(axis=0), len(pts), pts

# First recompute front plane lines/corners/camera as before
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

bot_pts = []
for x in range(290, 820, 3):
    yexp = 545 + (x-275)*0.171
    ya, yb = int(yexp)-8, int(yexp)+9
    col = g[ya:yb, x]
    k = int(np.argmin(col))
    if col[k] < 145: bot_pts.append((x, ya+k))
bot_pts = np.array(bot_pts)
mb, bb = np.polyfit(bot_pts[:,0], bot_pts[:,1], 1)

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
n = np.cross(dx,dy); n /= np.linalg.norm(n)
def ray_pt(p):
    r = Ki @ np.array([p[0],p[1],1.0])
    return r / np.dot(n, r)
P_TL, P_TR, P_BL, P_BR = map(ray_pt, (TL,TR,BL,BR))
ex = P_TR - P_TL; L_u = np.linalg.norm(ex); ex /= L_u
ey_up = P_TL - P_BL; H_u = np.linalg.norm(ey_up); ey_up /= H_u
ez = np.cross(ex, ey_up); ez /= np.linalg.norm(ez)
if np.dot(ez, -P_TL) < 0: ez = -ez

def img_dir(p, d3):
    # direction in image of moving along 3D vector d3 from 3D point on ray to p (approx use front plane point at p)
    P = ray_pt(p)
    q = K @ (P + d3*0.001)
    q2 = q[:2]/q[2]
    v = q2 - p
    return v / np.linalg.norm(v)

# 180 tips: seeds inside arrowhead
T180_L, _, ptsL = comp_tip((272,127), (260,116,283,136), -img_dir(np.array([272.,127.]), ex))
T180_R, _, ptsR = comp_tip((840,252), (827,241,852,262), img_dir(np.array([840.,252.]), ex))
T123_T, _, _ = comp_tip((851,280), (841,271,861,289), img_dir(np.array([851.,280.]), ey_up))
T123_B, _, _ = comp_tip((860,636), (849,629,870,647), -img_dir(np.array([860.,636.]), ey_up))
# 39.8 tips along ez direction: seed inside triangles
u39im = img_dir(np.array([233.,149.]), ez) # +Z toward viewer/front is up-right in image
T39_back, _, _ = comp_tip((210,168), (199,158,222,177), -u39im)
T39_front, _, _ = comp_tip((263,130), (251,119,275,140), u39im)
print("tips:", "180L", T180_L, "180R", T180_R, "123T", T123_T, "123B", T123_B, "39B", T39_back, "39F", T39_front)

def seg_points(p1, p2, u):
    r1 = Ki @ np.array([p1[0],p1[1],1.0])
    r2 = Ki @ np.array([p2[0],p2[1],1.0])
    A = np.column_stack([-np.cross(r1,u), np.cross(r2,u)])
    _,_,vt = np.linalg.svd(A)
    lam1, lam2 = vt[-1]
    # want P1, P2 at positive ray depth along r1, r2 (note r vectors point from cam into scene with positive z_c)
    # lam sign relative to positive depth: check Ki@[x,y,1] z component is 1 > 0 so lam1, lam2 should BOTH be > 0!
    if lam1 < 0 and lam2 < 0:
        lam1, lam2 = -lam1, -lam2
    P1, P2 = lam1*r1, lam2*r2
    perp = (P2-P1) - np.dot(P2-P1, u)*u
    return P1, P2, np.linalg.norm(P2-P1), np.linalg.norm(perp)/np.linalg.norm(P2-P1)

P180_1, P180_2, L180, e180 = seg_points(T180_L, T180_R, ex)
P123_1, P123_2, H123, e123 = seg_points(T123_T, T123_B, -ey_up)
P39_1, P39_2, L39, e39 = seg_points(T39_back, T39_front, ez)

print(f"L180 3D = {L180:.5f} (rel perp err {e180:.4f}), H123 3D = {H123:.5f} (err {e123:.4f}), ratio = {L180/H123:.5f} vs 180/123 = {180/123:.5f}")
print(f"L39 3D = {L39:.5f} (err {e39:.4f}); predicted L39 from 39.8mm if L180=180mm: {L180*39.8/180:.5f} -> ratio L39/L180 = {L39/L180:.4f} vs 39.8/180 = {39.8/180:.4f}")

# Now compute scale using each label independently and check front rect L and H
for label, s in [("from 180", 180.0/L180), ("from 123", 123.0/H123), ("from 39.8", 39.8/L39), ("avg 180+123", 0.5*(180.0/L180 + 123.0/H123))]:
    print(f"scale {label}: {s:.4f} mm/u -> front rect L={L_u*s:.2f} mm, H={H_u*s:.2f} mm, L39={L39*s:.2f} mm")

s = 180.0/L180 # use 180 label to put card frame
def card_mm(P):
    d = P - P_TL
    return np.array([np.dot(d,ex), np.dot(d,ey_up), np.dot(d,ez)])*s

print("\nCard-frame coords using 180mm scale (origin = front TL, +X toward tail/right, +Y up, +Z toward fan front; front face Z=0):")
for name, P in [("TL front",P_TL),("TR front",P_TR),("BL front",P_BL),("BR front",P_BR),
                ("180 L tip",P180_1),("180 R tip",P180_2),("123 T tip",P123_1),("123 B tip",P123_2),
                ("39 back tip",P39_1),("39 front tip",P39_2)]:
    c = card_mm(P)
    print(f"  {name:12s}: X={c[0]:8.2f}, Y={c[1]:8.2f}, Z={c[2]:8.2f}")

# Finger bottom line -> 3D line position (X arbitrary along ex, so find Y,Z of any point on its ray & line direction ex)
arrf = np.asarray(im, dtype=float)
rb = arrf[:,:,0] - arrf[:,:,2]
ys_g, xs_g = np.where(rb > 35)
sel = (ys_g > 580) & (ys_g < 700) & (xs_g > 340) & (xs_g < 640)
fx, fy = [], []
for x in range(356, 616):
    yy = ys_g[sel][xs_g[sel]==x]
    if len(yy)>3: fx.append(x); fy.append(yy.max())
mf, bf = np.polyfit(fx, fy, 1)
pf1 = np.array([min(fx), mf*min(fx)+bf]); pf2 = np.array([max(fx), mf*max(fx)+bf])
Pf1, Pf2, Lf, ef = seg_points(pf1, pf2, ex)
print("\nfinger bottom visible segment card mm:", card_mm(Pf1), card_mm(Pf2), "perp err", ef)
# Find X intersection of finger bottom line with right shroud plane X = X_TR and left plane X = X_TL, etc:
c_f1, c_f2 = card_mm(Pf1), card_mm(Pf2)
# line P(x) = c_f1 + t*(ex_mm) where direction card_mm(Pf2-Pf1) normalized:
d_f = (c_f2-c_f1); d_f /= np.linalg.norm(d_f)
# Since line parallel X, Y and Z constant along it:
Y_finger = c_f1[1]; Z_pcb = c_f1[2]
print(f"=> Finger bottom plane (Y above front TL negative): Y_rel_frontTL = {Y_finger:.2f} mm, Z_pcb = {Z_pcb:.2f} mm (front face Z=0, back is -Z)")
# Compute Y of TR (front top outer line) and BR (front bottom line) relative to finger bottom!
Y_TR_above_finger = -Y_finger # TR has Y=0 rel front TL -> height above finger = 0 - Y_finger
Y_BR_above_finger = card_mm(P_BR)[1] - Y_finger
print(f"Front top edge Y above finger bottom = {Y_TR_above_finger:.2f} mm; Front bottom dark line Y above finger bottom = {Y_BR_above_finger:.2f} mm")

# Find backplate plane Z: use back-left top corner. From o02_back_tl_corner or dark silhouette top-left:
# Back-left vertical edge of PCB / backplate outer surface: find point where Z-thickness top-left edge ends at back.
# Let's sample along ray from TL in direction -ez in 3D (i.e. back-left top edge line in image = line through TL and Vz_back)
# Find pixel where that line meets left outer silhouette of card (or top-left corner of backplate):
# Intersect image line (TL -> Vz_back) with back-left vertical edge image line (fit left edge of backplate/bracket?)
# Simpler: 39.8 arrow measured thickness! Its two tips Z values from card_mm above tell us directly!
c_39b, c_39f = card_mm(P39_1), card_mm(P39_2)
print(f"39.8 arrow Z span = {c_39f[2]-c_39b[2]:.2f} mm; front tip Z={c_39f[2]:.2f} vs front face Z=0; back tip Z={c_39b[2]:.2f}")

# Save visual verification with tips and key projected points
vis = im.copy()
d = ImageDraw.Draw(vis)
def P2(pt): return (float(pt[0]), float(pt[1]))
for a,b,col in [(TL,TR,(255,0,0)),(TR,BR,(0,200,0)),(BL,BR,(255,0,0)),(TL,BL,(0,200,0))]:
    d.line([P2(a),P2(b)], fill=col, width=2)
for pt,col in [(T180_L,(255,0,255)),(T180_R,(255,0,255)),(T123_T,(0,255,255)),(T123_B,(0,255,255)),(T39_back,(255,150,0)),(T39_front,(255,150,0))]:
    x,y = P2(pt)
    d.ellipse((x-5,y-5,x+5,y+5), outline=col, width=2)
    d.line([(x-8,y),(x+8,y)], fill=col, width=1)
    d.line([(x,y-8),(x,y+8)], fill=col, width=1)
d.line([P2(pf1),P2(pf2)], fill=(0,0,255), width=2)
# draw line along ex through 123 tips projected to right side (along Vx) for visual
vis.crop((120,70,900,730)).resize((1170,990)).save(f"{MEASURE}/o02_3d_verified.png")
