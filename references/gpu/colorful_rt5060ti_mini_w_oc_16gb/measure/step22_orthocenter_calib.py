import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)

# --- X-parallel lines: top front outer & finger bottom ---
pts=[]
for x in range(295,815,3):
    yexp=146+(x-280)*0.223; ya,yb=int(yexp)-8,int(yexp)+10
    gr=np.diff(g[ya:yb,x]); k=int(np.argmax(gr))
    pts.append((x,ya+k+0.5))
pts=np.array(pts); mt,bt=np.polyfit(pts[:,0],pts[:,1],1)
pts=pts[np.abs(pts[:,1]-(mt*pts[:,0]+bt))<1.0]; mt,bt=np.polyfit(pts[:,0],pts[:,1],1)

arr=np.asarray(im,dtype=float); rb=arr[:,:,0]-arr[:,:,2]
ys,xs=np.where(rb>35); sel=(ys>585)&(ys<695)&(xs>350)&(xs<625)
fx,fy=[],[]
for x in range(358,615):
    yy=ys[sel][xs[sel]==x]
    if len(yy)>3: fx.append(x); fy.append(yy.max())
mf,bf=np.polyfit(fx,fy,1)
def il(l1,l2):
    p=np.cross(l1,l2); return p[:2]/p[2]
Vx = il(np.array([-mt,1,-bt]), np.array([-mf,1,-bf]))

# --- Y-parallel lines: right front outer edge & left outer silhouette of front face ---
# Left outer silhouette of front white face (between left side bevel and front face):
rp=[]
for y in range(285,625,3):
    xexp=832+(y-285)*0.019; xa,xb=int(xexp)-7,int(xexp)+7
    gr=np.diff(g[y,xa:xb])
    rp.append((xa+int(np.argmin(gr))+0.5,y))
rp=np.array(rp); ar,cr=np.polyfit(rp[:,1],rp[:,0],1)
rp=rp[np.abs(rp[:,0]-(ar*rp[:,1]+cr))<1.2]; ar,cr=np.polyfit(rp[:,1],rp[:,0],1)
lp=[]
for y in range(160,530,3):
    xexp=278.5-0.025*(y-150); xa,xb=int(xexp)-5,int(xexp)+6
    gr=np.diff(g[y,xa:xb])
    lp.append((xa+int(np.argmax(gr))+0.5,y))
lp=np.array(lp); al,cl=np.polyfit(lp[:,1],lp[:,0],1)
lp=lp[np.abs(lp[:,0]-(al*lp[:,1]+cl))<1.2]; al,cl=np.polyfit(lp[:,1],lp[:,0],1)
Vy = il(np.array([1,-al,-cl]), np.array([1,-ar,-cr]))

# --- Z-parallel lines: fit 3 depth edges ---
# Z1 top-left outer depth silhouette: from (214,198) to (276,146). For each x in 218..272 find topmost bright pixel (>230) of white bevel
z1=[]
for x in range(218,272,1):
    yexp = 198 + (x-214)*(146-198)/(276-214)
    ya,yb = int(yexp)-8, int(yexp)+8
    col = g[ya:yb, x]
    # find sharpest positive gradient bg->white
    gr = np.diff(col)
    k = int(np.argmax(gr))
    z1.append((x, ya+k+0.5))
z1 = np.array(z1)
mz1,bz1 = np.polyfit(z1[:,0],z1[:,1],1)
z1 = z1[np.abs(z1[:,1]-(mz1*z1[:,0]+bz1))<1.0]
mz1,bz1 = np.polyfit(z1[:,0],z1[:,1],1)

# Z2 bottom-right outer depth edge: from (778,664) to (837,638) -> outer boundary card -> grey bg (~212): for each x find max y where g>235 (white outer edge)
z2=[]
for x in range(782,833,1):
    yexp = 664 + (x-778)*(638-664)/(837-778)
    ya,yb = int(yexp)-10,int(yexp)+10
    col = g[ya:yb, x]
    # find positive gradient bg->white going UP (min negative gradient going down): sharpest negative gradient
    gr = np.diff(col)
    k = int(np.argmin(gr))
    z2.append((x, ya+k+0.5))
z2 = np.array(z2)
mz2,bz2 = np.polyfit(z2[:,0],z2[:,1],1)
z2 = z2[np.abs(z2[:,1]-(mz2*z2[:,0]+bz2))<1.2]
mz2,bz2 = np.polyfit(z2[:,0],z2[:,1],1)

# Z3: inner bright line parallel to Z2 on bottom face? Look at o02_zedge_botright: there are parallel diagonal lines inside vent area:
# at y=635..655 around x=775..810 there is dark slot edge parallel Z. Let's fit middle bright diagonal from ~(775,650) to ~(810,633)? Better find another Z edge: top-left inner rim line parallel to Z1 (white inner bevel around y+8):
# Use left bracket vertical plate thickness top edge? Instead find bottom-left depth edge from (232,544) to (260,524) in o02_zedge_botleft: diagonal transition from grey left panel to bright? Print profile to locate clean edge:
z3=[]
for x in range(228,255,1):
    yexp = 544 + (x-232)*(524-544)/(260-232)
    ya,yb = int(yexp)-7, int(yexp)+7
    col = g[ya:yb, x]
    gr = np.diff(col)
    k = int(np.argmax(np.abs(gr)))
    z3.append((x, ya+k+0.5))
z3=np.array(z3); mz3,bz3=np.polyfit(z3[:,0],z3[:,1],1)
print("Z1 slope:", mz1, "b", bz1, "Z2 slope:", mz2, "b", bz2, "Z3 candidate slope:", mz3, "b", bz3)

# Intersect Z1 and Z2 for Vz (check Z3 line proximity)
Vz12 = il(np.array([-mz1,1,-bz1]), np.array([-mz2,1,-bz2]))
print("Vz from Z1 & Z2:", Vz12, "distance of Vz12 from Z3 line (px):", abs(Vz12[1]-(mz3*Vz12[0]+bz3))/np.sqrt(mz3**2+1))
# LS concurrency of Z1, Z2 (and Z3 if close)
zlines = [np.array([-mz1,1,-bz1]), np.array([-mz2,1,-bz2])]
if abs(Vz12[1]-(mz3*Vz12[0]+bz3))/np.sqrt(mz3**2+1) < 15:
    zlines.append(np.array([-mz3,1,-bz3]))
M = np.array([[l[0],l[1]] for l in zlines]); bv = np.array([-l[2] for l in zlines])
Vz = np.linalg.lstsq(M,bv,rcond=None)[0]
print("Vz LS:", Vz, "Vx:", Vx, "Vy:", Vy)

# Orthocenter of triangle Vx, Vy, Vz = principal point for orthogonal directions with square pixels!
# Orthocenter H_pt satisfies (H_pt - Vx) . (Vy - Vz) = 0 and (H_pt - Vy) . (Vx - Vz) = 0 -> linear system:
A = np.array([Vy-Vz, Vx-Vz])
bvec = np.array([np.dot(Vy-Vz,Vx), np.dot(Vx-Vz,Vy)]) # (H-Vx).(Vy-Vz)=0 -> H.(Vy-Vz)=Vx.(Vy-Vz)
bvec = np.array([np.dot(Vx,Vy-Vz), np.dot(Vy,Vx-Vz)])
C = np.linalg.solve(A, bvec)
print("Orthocenter principal point C:", C, "vs image center:", (im.width/2, im.height/2))

def vdot(V1,V2): return np.dot(V1-C, V2-C)
print("pairwise dot at C (should all be -f^2 and equal):", vdot(Vx,Vy), vdot(Vx,Vz), vdot(Vy,Vz))
# With C orthocenter they are mathematically equal! f^2 = -dot = distance product etc.
f2 = -vdot(Vx,Vy)
print("f^2:", f2, "f:", np.sqrt(f2) if f2>0 else None)
# Also check using Vx,Vz and Vy,Vz:
print("f from Vx,Vz:", -vdot(Vx,Vz), "f from Vy,Vz:", -vdot(Vy,Vz))

if f2 > 0:
    f = np.sqrt(f2)
    K = np.array([[f,0,C[0]],[0,f,C[1]],[0,0,1.0]])
    Ki = np.linalg.inv(K)
    dx = Ki@np.r_[Vx,1.0]; dx/=np.linalg.norm(dx)
    dy = Ki@np.r_[Vy,1.0]; dy/=np.linalg.norm(dy)
    dz = Ki@np.r_[Vz,1.0]; dz/=np.linalg.norm(dz)
    print("3D direction unit vectors pairwise dots (should be ~0):", np.dot(dx,dy), np.dot(dx,dz), np.dot(dy,dz))
    # Orient axes: ex along top front TL->TR (+X to tail), ey_up +Y up, ez toward front fan (+Z toward viewer)
    n = np.cross(dx,dy); n/=np.linalg.norm(n)
    if n[2] < 0: n = -n
    def fpt(p):
        r = Ki@np.r_[p,1.0]; return r/np.dot(n,r)
    TL = il(np.array([-mt,1,-bt]), np.array([1,-al,-cl]))
    TR = il(np.array([-mt,1,-bt]), np.array([1,-ar,-cr]))
    P_TL,P_TR = fpt(TL),fpt(TR)
    ex = P_TR-P_TL; ex/=np.linalg.norm(ex)
    ey_up = -dy if np.dot(dy, (P_TR-P_TL))==0 else dy # dy points toward Vy (above image) = +Y UP!
    if np.dot(dy, Ki@np.r_[0,-100,0]) < 0: pass
    # check dy direction: moving up in image (y decreases) corresponds to +ey_up: vector Ki@[0,-1,0]
    up_test = Ki@np.array([0.0,-100.0,0.0])
    ey_up = dy if np.dot(dy, up_test) > 0 else -dy
    # re-orthogonalize ey_up against ex (should be already orthogonal since dx.dy~0)
    ey_up = ey_up - np.dot(ey_up,ex)*ex; ey_up/=np.linalg.norm(ey_up)
    ez = np.cross(ex, ey_up); ez/=np.linalg.norm(ez)
    if np.dot(ez, -P_TL) < 0: ez = -ez # toward viewer (+Z front fan side)
    # verify dz aligns with ez:
    print("dz vs ez dot:", np.dot(dz,ez), "dz vs -ez:", np.dot(dz,-ez))

    # Plane normal of front face = ez (since ex,ey_up span front plane and are orthogonal!). Use n_front = ez and plane through P_TL:
    nf = ez
    if np.dot(nf, Ki@np.r_[TL[0],TL[1],1.0]) < 0: pass # plane eq nf.P = d0 with d0 = dot(nf,P_TL)
    d0 = np.dot(nf, P_TL)
    def front_pt2(p):
        r = Ki@np.r_[p,1.0]
        return r*(d0/np.dot(nf,r))
    PT, PR, PB, PL = map(front_pt2, [TL,TR, il(np.array([-mbd if False else -0.182974,1,-482.473]),np.array([1,-al,-cl])), None]) if False else (None,)*4
    # bottom outer lip line refit cleanly: at x=300 lip peak y=541, at x=830 lip peak y=638 (from profiles values 255 at 638-639!)
    # compute lip ridge as local bright max after drop:
    lp_b=[]
    for x in range(290,820,2):
        yd = 537.4 + (x-300)*0.183
        # search drop then bright max within +2..+8
        ya,yb=int(yd),int(yd)+9
        col=g[ya:yb,x]
        k=int(np.argmax(col))
        lp_b.append((x, ya+k))
    lp_b=np.array(lp_b); mlip,blip=np.polyfit(lp_b[:,0],lp_b[:,1],1)
    BL = il(np.array([-mlip,1,-blip]), np.array([1,-al,-cl]))
    BR = il(np.array([-mlip,1,-blip]), np.array([1,-ar,-cr]))
    PTL,PTR,PBL,PBR = map(front_pt2, (TL,TR,BL,BR))
    print(f"TRUE rectified front shroud (top line to bottom bright lip): L_top={np.linalg.norm(PTR-PTL):.5f}, L_bot={np.linalg.norm(PBR-PBL):.5f}, H_left={np.linalg.norm(PTL-PBL):.5f}, H_right={np.linalg.norm(PTR-PBR):.5f}")
    Lu = 0.5*(np.linalg.norm(PTR-PTL)+np.linalg.norm(PBR-PBL))
    Hu = 0.5*(np.linalg.norm(PTL-PBL)+np.linalg.norm(PTR-PBR))
    print(f"True front shroud aspect L/H = {Lu/Hu:.4f} -> if L=180mm then H={180*Hu/Lu:.2f}mm; if H=123mm then L={123*Lu/Hu:.2f}mm")

    # 3D positions on right side plane (plane X = X_TR, normal ex through P_TR) for 123 tips & finger bottom projection:
    # Plane X = X_TR: normal = ex, d = dot(ex, P_TR)
    def ray_on_plane(p, nrm, dval):
        r = Ki@np.r_[p,1.0]
        return r*(dval/np.dot(nrm,r))
    d_right = np.dot(ex, P_TR)
    T123_T = np.array([849.93, 273.99]); T123_B = np.array([858.12, 643.00])
    # Note: intersecting with plane X=X_TR assumes arrow tips at X=X_TR; if arrow offset in +X, better intersect with plane containing front right edge and ez (which IS plane X=X_TR). Report both Y and Z of intersection:
    qT = ray_on_plane(T123_T, ex, d_right)
    qB = ray_on_plane(T123_B, ex, d_right)
    def card_mm_rel_frontTL(P, scale_mm_per_unit):
        d = P - PTL
        return np.array([np.dot(d,ex), np.dot(d,ey_up), np.dot(d,ez)])*scale_mm_per_unit
    scale_L180 = 180.0/Lu # mm per u if front shroud length = 180mm
    print("\nUsing front shroud L = 180 mm -> scale mm/unit:", scale_L180, "-> front H (top->lip) =", Hu*scale_L180, "mm")
    for nm,P in [("123 T (on X=right plane)",qT),("123 B (on X=right plane)",qB),("TL",PTL),("TR",PTR),("BL(lip)",PBL),("BR(lip)",PBR)]:
        print(f"  {nm}: card mm rel front TL = {card_mm_rel_frontTL(P, scale_L180)}")
    # Finger bottom line 3D position: intersect its image line points with PCB plane Z = Z_pcb. Find PCB plane Z from front-to-PCB offset? We can find Z_pcb by intersecting finger bottom line rays with plane Y = Y? Instead compute 3D point on finger bottom line by intersecting one ray with right side plane? No, finger bottom ends before right side plane. Use plane X = X of PCB left/right? Instead compute finger bottom Y by projecting along X (Vx) to right side plane X=X_TR: for ANY pixel on finger bottom line, draw image line through Vx and intersect with right front edge image line -> that point ON right front edge line is at SAME Y as finger bottom AND on right side plane (X=X_TR, Z=Z_front -> its ray intersects X=X_TR at Z_front, not Z_pcb!). To get TRUE Y of finger bottom on right side plane X=X_TR, project along **X direction in 3D** -> image line through Vx -> intersect with **plane X = X_TR**! YES: plane X = X_TR contains all Z values (not just front edge line!), so intersecting ray of intersection pixel (image line through Vx ∩ right front edge line) with plane X = X_TR gives a point whose Z = Z_front — still not Z_pcb! Because intersecting image line with image of right front edge picks ONE pixel on right front edge whose ray hits plane X=X_TR at Z_front by construction.
    # To find Y_finger without assuming Z_pcb: intersect ray of finger-bottom pixel with plane **X = X_left_or_right_end_of_finger_line**? Unknown X of that pixel. Instead intersect finger bottom 3D line (direction ex) with known plane **Z = Z_backplate_PCB** — need one known Z. Use backplate/back-left top corner Z from depth edge Z1 endpoint (back-top-left corner pixel ~ (214,198) lies on backplate top plane? Back-top-left corner is where backplate outer surface meets top -> its ray intersected with plane Y = Y_TL (top plane Y = const!) gives back-top-left 3D point -> its Z is Z of back-top-left corner = backplane Z!).
    d_top = np.dot(ey_up, P_TL) # plane Y = Y_TL (horizontal top plane of front face; backplate top is ~same Y or slightly lower)
    # find back-top-left corner pixel precisely: along Z1 line where white top bevel ends at dark bracket/port gap (~x=214,y=198 from crop: in o02_zedge_topleft white band goes down-left to (214,198) then dark below y=200)
    p_btl = np.array([214.0, mz1*214.0+bz1])
    P_btl = ray_on_plane(p_btl, ey_up, d_top)
    print("Back-top-left approx point on Y=Y_TL plane: card mm rel front TL =", card_mm_rel_frontTL(P_btl, scale_L180), "pixel", p_btl)
