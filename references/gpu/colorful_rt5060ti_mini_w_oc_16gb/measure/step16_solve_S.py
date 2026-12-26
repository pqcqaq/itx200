import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from imgutil import load

im = load("official/official_02.jpg")
gf = np.asarray(im.convert("L"), dtype=float)

# Clean front edge fits (same as verified step11/14)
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

r_TL = Ki@np.array([TL[0],TL[1],1.0])
k_norm = 1.0/np.dot(n, r_TL)  # converts camera r-units to front plane n.P=1 units
def front_pt(p):
    r = Ki@np.array([p[0],p[1],1.0])
    return r/np.dot(n,r)

P_TL,P_TR,P_BL,P_BR = map(front_pt,(TL,TR,BL,BR))
ex = P_TR-P_TL; L_u = np.linalg.norm(ex); ex/=L_u
ey_up = P_TL-P_BL; H_u = np.linalg.norm(ey_up); ey_up/=H_u
ez = np.cross(ex,ey_up); ez/=np.linalg.norm(ez)
if np.dot(ez, -P_TL) < 0: ez = -ez # +Z toward viewer (front)

def seg_unit_pts_in_front_units(p1, p2, u):
    # returns P1_per_D, P2_per_D in front-plane n.P=1 coordinate units per unit of 3D length D_u
    r1 = Ki@np.array([p1[0],p1[1],1.0])
    r2 = Ki@np.array([p2[0],p2[1],1.0])
    a, b = np.linalg.lstsq(np.column_stack([r1,r2]), u, rcond=None)[0]
    P1_cam = -a*r1 # for D=1
    P2_cam = b*r2
    P1_u = P1_cam * k_norm
    P2_u = P2_cam * k_norm
    # scale so |P2_u - P1_u| == 1 exactly
    L_now = np.linalg.norm(P2_u-P1_u)
    return P1_u/L_now, P2_u/L_now, np.linalg.norm((P2_u-P1_u)/L_now - u)

T180_L = np.array([266.0,123.0]); T180_R = np.array([841.8,254.0])
T123_T = np.array([849.5,274.0]); T123_B = np.array([858.5,643.0])
T39_B = np.array([203.0,172.0]); T39_F = np.array([256.0,130.0]) # refine T39_F below from ascii: row130 '###' at x=255..257 -> apex ~(256,130)

u180_p1, u180_p2, _ = seg_unit_pts_in_front_units(T180_L, T180_R, ex)
u123_p1, u123_p2, _ = seg_unit_pts_in_front_units(T123_T, T123_B, -ey_up)
u39_p1, u39_p2, u39err = seg_unit_pts_in_front_units(T39_B, T39_F, ez)
print("39 unit dir residual:", u39err, "u39 vector per unit length:", u39_p2-u39_p1, "norm:", np.linalg.norm(u39_p2-u39_p1))
# Note u39_p2-u39_p1 should equal ez! Check dot with ez:
print("dot(u39_p2-u39_p1, ez) =", np.dot(u39_p2-u39_p1, ez))

# For a given global scale S (mm per unit in n.P=1 coordinates):
# 180 endpoints P = (180/S)*u180_p (in n.P=1 units); 123 similarly; 39 similarly (using length 39.8)
def card_mm_from_P(P, S):
    # origin P_TL, axes ex, ey_up, ez; distances multiplied by S (mm per n.P=1 unit)
    d = P - P_TL
    return np.array([np.dot(d,ex)*S, np.dot(d,ey_up)*S, np.dot(d,ez)*S])

print("\nScan S to find where 39.8 front tip Z = 0 (front face plane):")
for S in np.linspace(700, 1100, 17):
    P39b = (39.8/S)*u39_p1
    P39f = (39.8/S)*u39_p2
    cb, cf = card_mm_from_P(P39b, S), card_mm_from_P(P39f, S)
    # since P39b, P39f are in n.P=1 coords and P_TL is also in n.P=1 coords, differences d are in n.P=1 units -> multiply by S gives mm!
    print(f"S={S:6.1f}: front rect L={L_u*S:6.2f}, H={H_u*S:6.2f} mm | 39b Z={cb[2]:7.2f}, 39f Z={cf[2]:7.2f} mm")

# Solve exactly for S making Z of 39 front tip = 0:
# Z(cf) = S * dot(ez, (39.8/S)*u39_p2 - P_TL) = 39.8*dot(ez,u39_p2) - S*dot(ez,P_TL) = 0
# => S = 39.8*dot(ez,u39_p2) / dot(ez,P_TL)
S_39front0 = 39.8*np.dot(ez,u39_p2)/np.dot(ez,P_TL)
print("\nExact S making 39.8 front tip lie on front plane Z=0:", S_39front0)
S = S_39front0
print(f"At S={S:.3f}: front shroud rect L={L_u*S:.2f} mm, H={H_u*S:.2f} mm")
# Check 39.8 back tip Z and X,Y:
for name, P in [("39 back tip",39.8/S*u39_p1),("39 front tip",39.8/S*u39_p2),
                ("180 L tip",(180/S)*u180_p1),("180 R tip",(180/S)*u180_p2),
                ("123 T tip",(123/S)*u123_p1),("123 B tip",(123/S)*u123_p2),
                ("TL",P_TL),("TR",P_TR),("BL",P_BL),("BR",P_BR)]:
    c = card_mm_from_P(P, S)
    print(f"  {name:12s}: X={c[0]:8.2f}, Y(rel front top)={c[1]:8.2f}, Z(rel front face)={c[2]:8.2f}")

# Compute finger bottom line 3D position at scale S: finger line is parallel ex and lies on PCB plane.
# Intersect two image points on finger bottom line with plane Z = Z_pcb (unknown), or find plane Y=Y_finger that contains finger line:
# A 3D line parallel ex with image line L_img is intersection of plane through camera & L_img with any plane Y=const? Find its (Y,Z) via knowing its 3D direction ex and two rays -> still 1-param family along camera->line plane? Use intersection with plane X = X_TR (right front side plane): no, finger bottom line is on PCB whose left/right ends visible. Instead intersect ray at a finger endpoint pixel with plane Y = Y_finger? Circular.
# Use 39.8 back tip Z as candidate Z_backplate, and find PCB plane Z from top-left depth edge intersection!
# Left top depth edge goes from front TL=(276.06,145.51) toward back-left along -ez -> its image is line through TL and Vz_back (K @ -ez). Find where it meets backplate outer left vertical edge in image -> gives exact back-top-left corner pixel -> ray intersect plane X = X of back-left vertical plane!
# Also finger bottom line intersects backplate plane Z = Z_backplate? Let's get back-top-left pixel from crop visually: print ASCII / gradient along TL->Vz_back line to find corner where left silhouette turns down.
Vz_back3 = K @ (-ez)
Vz_back = Vz_back3[:2]/Vz_back3[2]
# Line from TL to Vz_back: param points and sample gradient along perpendicular
print("\nSamples along back edge from front TL toward Vz_back (x,y and gray):")
d2 = Vz_back - TL; L2 = np.linalg.norm(d2); u2 = d2/L2
for t in range(0, 90, 4):
    p = TL + t*u2
    x,y = int(round(p[0])), int(round(p[1]))
    print(f"t={t:2d} ({x},{y}) g={gf[y,x]:.0f}", end=" | ")
print()
