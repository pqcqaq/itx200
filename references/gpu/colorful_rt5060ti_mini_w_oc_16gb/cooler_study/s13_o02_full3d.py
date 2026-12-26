import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font

im = load_rel("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)
arr = np.asarray(im, dtype=float)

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
    tip_pts = pts[ts >= tmax - 0.4]
    return tip_pts.mean(axis=0)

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

# Bottom front outer line: from o02_full_px_grid, the bottom of white front face on right is around y~635 at x~838;
# on left around y~540 at x~275. Let's fit the dark line at yexp=545+(x-275)*0.171 -> at x=545 gives 591? Let's check what line that is:
# In o02_full_px_grid: dark line at bottom of grey vent strip? Let's find sharp dark line near y=560..590 at x=450 (col x=450 had minimum around 574:97 and bright 255 at 550).
# Print exact profile at x=300, 550, 800 for y 540..660
for x in [300, 550, 800]:
    print(f"col {x} y=545..660 step1 minima:")
    col = g[545:665, x]
    mins = []
    for i in range(1, len(col)-1):
        if col[i] <= col[i-1] and col[i] < col[i+1] and col[i] < 170:
            mins.append((545+i, int(col[i])))
    print("  local minima:", mins)

# Use step11 bottom line fit for consistency, then also fit lower bright lip edge:
bot_pts = []
for x in range(290, 820, 3):
    yexp = 545 + (x-275)*0.171
    ya, yb = int(yexp)-8, int(yexp)+9
    col = g[ya:yb, x]
    k = int(np.argmin(col))
    if col[k] < 145: bot_pts.append((x, ya+k))
bot_pts = np.array(bot_pts)
mb, bb = np.polyfit(bot_pts[:,0], bot_pts[:,1], 1)
print(f"step11 bottom dark line: y = {mb:.6f}x + {bb:.3f}; at x=280 -> {mb*280+bb:.2f}, at x=835 -> {mb*835+bb:.2f}")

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
print("Corners TL,TR,BL,BR:", np.round([TL,TR,BL,BR],2).tolist())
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
ex = P_TR - P_TL; ex /= np.linalg.norm(ex)
ey_up = P_TL - P_BL; ey_up /= np.linalg.norm(ey_up)
ez = np.cross(ex, ey_up); ez /= np.linalg.norm(ez)
if np.dot(ez, -P_TL) < 0: ez = -ez

def img_dir(p, d3):
    P = ray_pt(p)
    q = K @ (P + d3*0.001)
    q2 = q[:2]/q[2]
    vv = q2 - p
    return vv / np.linalg.norm(vv)

T180_L = comp_tip((272,127), (260,116,283,136), -img_dir(np.array([272.,127.]), ex))
T180_R = comp_tip((840,252), (827,241,852,262), img_dir(np.array([840.,252.]), ex))
T123_T = comp_tip((851,280), (841,271,861,289), img_dir(np.array([851.,280.]), ey_up))
T123_B = comp_tip((860,636), (849,629,870,647), -img_dir(np.array([860.,636.]), ey_up))
T39_back = comp_tip((210,168), (199,158,222,177), -img_dir(np.array([233.,149.]), ez))
T39_front = comp_tip((263,130), (251,119,275,140), img_dir(np.array([263.,130.]), ez))
print("Tips:", "180L", np.round(T180_L,2), "180R", np.round(T180_R,2), "123T", np.round(T123_T,2), "123B", np.round(T123_B,2), "39B", np.round(T39_back,2), "39F", np.round(T39_front,2))

def seg_points(p1, p2, u):
    r1 = Ki @ np.array([p1[0],p1[1],1.0])
    r2 = Ki @ np.array([p2[0],p2[1],1.0])
    A = np.column_stack([-np.cross(r1,u), np.cross(r2,u)])
    _,_,vt = np.linalg.svd(A)
    lam1, lam2 = vt[-1]
    if lam1 < 0 and lam2 < 0:
        lam1, lam2 = -lam1, -lam2
    P1, P2 = lam1*r1, lam2*r2
    perp = (P2-P1) - np.dot(P2-P1, u)*u
    return P1, P2, np.linalg.norm(P2-P1), np.linalg.norm(perp)/np.linalg.norm(P2-P1)

P180_1, P180_2, L180, e180 = seg_points(T180_L, T180_R, ex)
P123_1, P123_2, H123, e123 = seg_points(T123_T, T123_B, -ey_up)
P39_1, P39_2, L39, e39 = seg_points(T39_back, T39_front, ez)
print(f"L180={L180:.4f}, H123={H123:.4f}, L180/H123={L180/H123:.5f} (180/123={180/123:.5f})")
print(f"L39={L39:.4f}, L39/L180={L39/L180:.5f} (39.8/180={39.8/180:.5f})")

s180 = 180.0/L180
s123 = 123.0/H123
s39 = 39.8/L39
print(f"Scales mm/unit: s180={s180:.4f}, s123={s123:.4f}, s39={s39:.4f}")

# Front rectangle lengths in units scaled by s180 and s123:
L_front_top = np.linalg.norm(P_TR - P_TL)
L_front_bot = np.linalg.norm(P_BR - P_BL)
H_front_left = np.linalg.norm(P_TL - P_BL)
H_front_right = np.linalg.norm(P_TR - P_BR)
print(f"Front rect L_top={L_front_top:.4f} (mm@s180={L_front_top*s180:.2f}, @s123={L_front_top*s123:.2f}), H_right={H_front_right:.4f} (mm@s180={H_front_right*s180:.2f}, @s123={H_front_right*s123:.2f})")

# Use combined scale from 180 & 39.8 (most reliable 3D directions), and also report in 180mm scale:
s_use = 0.5*(s180 + s123)
def card_mm(P):
    d = P - P_TL
    return np.array([np.dot(d,ex), np.dot(d,ey_up), np.dot(d,ez)])*s_use

print("\nCard-frame mm (origin front TL, +X right, +Y up, +Z front; scale avg(180,123)):")
for name, P in [("TL front",P_TL),("TR front",P_TR),("BL front",P_BL),("BR front",P_BR),
                ("180L",P180_1),("180R",P180_2),("123T",P123_1),("123B",P123_2),("39back",P39_1),("39front",P39_2)]:
    print(f"  {name:10s}: {np.round(card_mm(P), 2).tolist()}")

# Project 123 tips along ex (X direction) onto right front edge line (TR->BR) to read their exact Y on the front right edge:
def proj_to_line_along_dir_3d(P_pt, A, B, d3):
    # P_pt + t*d3 intersects line A + s*(B-A)
    M = np.column_stack([d3, -(B-A)])
    t, s = np.linalg.lstsq(M, A - P_pt, rcond=None)[0]
    return P_pt + t*d3, s
r123t, s_t = proj_to_line_along_dir_3d(P123_1, P_TR, P_BR, ex)
r123b, s_b = proj_to_line_along_dir_3d(P123_2, P_TR, P_BR, ex)
print(f"123 tips projected along X onto right front edge: top s={s_t:.4f} (0=TR,1=BR), bot s={s_b:.4f}")
print(f"  => 123 arrow spans Y from {card_mm(r123t)[1]:.2f} to {card_mm(r123b)[1]:.2f} relative to front TL (TR Y=0, BR Y={card_mm(P_BR)[1]:.2f})")

# Project 180 tips along ey_up (Y direction) onto top front edge (TL->TR):
r180l, s_180l = proj_to_line_along_dir_3d(P180_1, P_TL, P_TR, ey_up)
r180r, s_180r = proj_to_line_along_dir_3d(P180_2, P_TL, P_TR, ey_up)
print(f"180 tips projected along Y onto top front edge: s_left={s_180l:.4f} (0=TL,1=TR), s_right={s_180r:.4f} -> X_mm = {s_180l*L_front_top*s_use:.2f} .. {s_180r*L_front_top*s_use:.2f}")

# Gold finger bottom line: find gold pixels in o02
Rr, Bb = arr[:,:,0], arr[:,:,2]
ys_g, xs_g = np.where((Rr - Bb) > 35)
sel = (ys_g > 600) & (ys_g < 700) & (xs_g > 340) & (xs_g < 650)
xs_sel, ys_sel = xs_g[sel], ys_g[sel]
fx, fy = [], []
for x in range(int(xs_sel.min())+3, int(xs_sel.max())-3):
    yy = ys_sel[xs_sel==x]
    if len(yy)>3:
        fx.append(x); fy.append(yy.max())
mf, bf = np.polyfit(fx, fy, 1)
pf1 = np.array([min(fx), mf*min(fx)+bf]); pf2 = np.array([max(fx), mf*max(fx)+bf])
Pf1, Pf2, Lf, ef = seg_points(pf1, pf2, ex)
cf1 = card_mm(Pf1)
print(f"\nGold finger bottom line in card frame (rel front TL, scale s_use): point={np.round(cf1,2)} (X is along ex from P_TL; Y_rel_TL={cf1[1]:.2f}, Z_rel_front={cf1[2]:.2f})")
# Also compute distance from front TL down to finger bottom along Y: Y_finger_rel_TL = cf1[1] (negative); front top Y=0 -> total height from finger bottom to front top = -cf1[1] mm!
H_from_finger_to_frontTL = -cf1[1]
print(f"=> Height from gold finger bottom UP to front face top edge (TR-TL line) = {H_from_finger_to_frontTL:.2f} mm")
print(f"=> Height from gold finger bottom UP to 123 top arrow Y level = {card_mm(r123t)[1] - cf1[1]:.2f} mm")
print(f"=> Distance from 123 bottom arrow Y level DOWN to gold finger bottom = {card_mm(r123b)[1] - cf1[1]:.2f} mm")

# Find PCB left edge / bracket position along X in card_mm: detect leftmost bracket pixels in o02 (bracket is left of TL)
# Project a point on left bracket outer metal face onto X axis: bracket front-left vertical plate around x_px 208..218, y_px 220..560 -> find its 3D line along ey_up
# Find dark vertical line of bracket outer face near x=208..220:
# Also backplate left edge / shroud back-left corner:
# Ray through TL in -ez direction intersects back-left top edge: find pixel of back-top-left corner where top back edge meets left back vertical edge.
# From o02_tl_arrows_grid, back-left vertical edge (bracket/backplate) is around x=225..232 from y=198..560; top-left back corner around (230, 197)
P_back_tl = ray_pt(np.array([231.0, 198.0]))
# intersect ray P_back_tl with line through P_TL along -ez (direction -ez): solve P_TL + t*(-ez) closest to ray
A = np.column_stack([-ez, -P_back_tl/np.linalg.norm(P_back_tl)])
# least squares closest points between two lines: P_TL + t*(-ez) = s*(P_back_tl) (camera origin 0!)
u1 = -ez; u2 = P_back_tl / np.linalg.norm(P_back_tl)
M = np.column_stack([u1, -u2])
ts = np.linalg.lstsq(M, -P_TL, rcond=None)[0]
P_btl_inter = P_TL + ts[0]*u1
cb = card_mm(P_btl_inter)
print(f"Back-top-left corner (pixel 231,198 projected onto Z line through TL): card_mm = {np.round(cb,2)}, Z distance front-to-this-plane = {-cb[2]:.2f} mm (compare 39.8 arrow span {np.dot(P39_2-P39_1,ez)*s_use:.2f})")

# Save visual check plot
vis = im.copy()
d = ImageDraw.Draw(vis)
for a,b_,c_ in [(TL,TR,(255,0,0)),(TR,BR,(0,200,0)),(BL,BR,(255,0,0)),(TL,BL,(0,200,0))]:
    d.line([tuple(a), tuple(b_)], fill=c_, width=2)
for pt, colr in [(T180_L,(255,0,255)),(T180_R,(255,0,255)),(T123_T,(0,200,255)),(T123_B,(0,200,255)),(T39_back,(255,140,0)),(T39_front,(255,140,0))]:
    x,y = pt
    d.ellipse((x-4,y-4,x+4,y+4), outline=colr, width=2)
d.line([(pf1[0],pf1[1]),(pf2[0],pf2[1])], fill=(0,0,255), width=2)
save_cs(vis.crop((120, 70, 920, 730)), "verify/o02_3d_check_cs.png")
