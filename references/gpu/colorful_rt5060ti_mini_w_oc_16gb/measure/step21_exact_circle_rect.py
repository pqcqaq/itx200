import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image
from imgutil import load

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)

def fit_ellipse_conic(pts):
    x, y = pts[:,0], pts[:,1]
    mx, my = x.mean(), y.mean()
    s = np.std(np.r_[x-mx, y-my])
    xn, yn = (x-mx)/s, (y-my)/s
    A = np.column_stack([xn*xn, xn*yn, yn*yn, xn, yn, np.ones_like(xn)])
    _,_,vt = np.linalg.svd(A)
    a,b,c,d,e,f = vt[-1]
    Cn = np.array([[a, b/2.0, d/2.0],[b/2.0, c, e/2.0],[d/2.0, e/2.0, f]])
    T = np.array([[1.0/s, 0, -mx/s],[0, 1.0/s, -my/s],[0,0,1.0]])
    return T.T @ Cn @ T

def conic_center_axes(C):
    # center = solve top-left 2x2 with linear terms
    A2 = C[:2,:2]
    ce = np.linalg.solve(A2, -C[:2,2])
    val = ce @ A2 @ ce + 2*C[:2,2]@ce + C[2,2] # F_center
    M = A2 / (-val) # ellipse equation (x-ce)^T M (x-ce) = 1
    w, v = np.linalg.eigh(M) # eigenvalues = 1/r^2
    radii = 1.0/np.sqrt(w) # ascending w -> descending radii; w[0] smaller -> radii[0] larger
    return ce, radii, v

def map_conic(C, H):
    # if x' = H x -> x = H^-1 x' -> C' = H^{-T} C H^{-1}
    Hi = np.linalg.inv(H)
    return Hi.T @ C @ Hi

def metric_map_from_circle_conic(C_aff):
    # C_aff in affine-rectified coords. We want matrix B (2x2) s.t. B maps ellipse points to circle points: (B(x-ce)) -> unit circle iff M' = B^T B proportional identity... Actually ellipse eq x^T M x = 1 -> under y = B(x-ce), x-ce = B^-1 y -> y^T B^{-T} M B^{-1} y = 1 -> want B^{-T} M B^{-1} = (1/r^2) I -> M = (1/r^2) B^T B -> B = r * chol(M)^T or via eigen: M = V diag(w) V^T -> B = sqrt(diag(w)) @ V^T gives B^T B? Check: B^{-T} M B^{-1}: choose B = sqrtm(M) (symmetric sqrt of M) -> B^{-1} = sqrtm(M)^-1 -> B^{-T} M B^{-1} = M^-1/2 * M * M^-1/2 = I! So B = sqrtm(M) maps ellipse to UNIT CIRCLE!
    ce, radii, v = conic_center_axes(C_aff)
    A2 = C_aff[:2,:2]
    val = ce @ A2 @ ce + 2*C_aff[:2,2]@ce + C_aff[2,2]
    M = A2 / (-val)
    w, V = np.linalg.eigh(M)
    sqrtM = V @ np.diag(np.sqrt(w)) @ V.T # symmetric sqrt
    # B maps x -> sqrtM (x - ce): homogeneous T_m = [[sqrtM, -sqrtM@ce],[0,0,1]]
    Tm = np.eye(3)
    Tm[:2,:2] = sqrtM
    Tm[:2,2] = -sqrtM @ ce
    return Tm, ce, radii

# Collect hub sticker rim edge points: hub sticker has dark outer ring boundary -> use radial max gradient around (557.4,404.6) but fit conic robustly and trim outliers iteratively!
def radial_edge_pts(cx,cy,r0,r1,mode="maxabs",n=180):
    pts=[]
    for a in np.deg2rad(np.linspace(0,360,n,endpoint=False)):
        rs=np.linspace(r0,r1,400)
        xs=cx+rs*np.cos(a); ys=cy+rs*np.sin(a)
        vals=np.array([g[int(round(y)),int(round(x))] for x,y in zip(xs,ys)])
        # smooth slightly
        sm=np.convolve(vals,np.ones(5)/5,mode='same')
        gr=np.diff(sm)
        if mode=="maxabs": k=int(np.argmax(np.abs(gr)))
        elif mode=="pos": k=int(np.argmax(gr))
        else: k=int(np.argmin(gr))
        r=rs[k]+0.5*(rs[1]-rs[0])
        pts.append((cx+r*np.cos(a),cy+r*np.sin(a)))
    return np.array(pts)

def robust_conic_from_circle(pts, n_iter=5):
    C = fit_ellipse_conic(pts)
    for _ in range(n_iter):
        # algebraic distance residual normalized
        v = np.column_stack([pts, np.ones(len(pts))])
        res = np.abs(np.sum((v@C)*v, axis=1))
        keep = res < np.median(res)*2.0
        C = fit_ellipse_conic(pts[keep])
    return C

# Hub sticker: try different r windows to find cleanest circle (hub outer sticker ring ~ r=52..56)
for r0,r1,mode in [(48,58,'maxabs'),(50,56,'neg'),(53,62,'pos'),(45,65,'maxabs')]:
    hp = radial_edge_pts(557.4,404.6,r0,r1,mode)
    C = robust_conic_from_circle(hp)
    ce,rad,v = conic_center_axes(C)
    # conic residual
    vv=np.column_stack([hp,np.ones(len(hp))])
    res=np.abs(np.sum((vv@C)*vv,axis=1))
    print(f"hub r={r0}..{r1} {mode}: center=({ce[0]:.2f},{ce[1]:.2f}), radii=({rad[0]:.2f},{rad[1]:.2f}), ratio min/maj={rad[1]/rad[0]:.4f}, med res={np.median(res):.4f}")

# Choose cleanest hub circle (radii around 53-56)
C_hub = robust_conic_from_circle(radial_edge_pts(557.4,404.6,50,57,'neg'))

# Vanishing points:
# Vx: top outer line and finger bottom line (well separated)
mt,bt = 0.227787, 82.626 # recompute precisely:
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
l_top=np.array([-mt,1,-bt]); l_fing=np.array([-mf,1,-bf])
def il(l1,l2):
    p=np.cross(l1,l2); return p[:2]/p[2]
Vx = il(l_top,l_fing)

# Vy: left/right front vertical lines — try right outer edge + left outer front panel edge (gradient edge rather than rim peak)
# Find left outer edge of front face: left side face (grey ~222) meets front white strip (~245): positive gradient in x around xexp
lp=[]
for y in range(160,530,3):
    xexp=278.5-0.025*(y-150); xa,xb=int(xexp)-5,int(xexp)+6
    # use subpixel max of gradient in window
    gr=np.diff(g[y,xa:xb])
    lp.append((xa+int(np.argmax(gr))+0.5,y))
lp=np.array(lp); al,cl=np.polyfit(lp[:,1],lp[:,0],1)
lp=lp[np.abs(lp[:,0]-(al*lp[:,1]+cl))<1.2]; al,cl=np.polyfit(lp[:,1],lp[:,0],1)
rp=[]
for y in range(285,625,3):
    xexp=832+(y-285)*0.019; xa,xb=int(xexp)-7,int(xexp)+7
    gr=np.diff(g[y,xa:xb])
    rp.append((xa+int(np.argmin(gr))+0.5,y))
rp=np.array(rp); ar,cr=np.polyfit(rp[:,1],rp[:,0],1)
rp=rp[np.abs(rp[:,0]-(ar*rp[:,1]+cr))<1.2]; ar,cr=np.polyfit(rp[:,1],rp[:,0],1)
Vy = il(np.array([1,-al,-cl]), np.array([1,-ar,-cr]))
print("\nVx=",Vx,"Vy=",Vy, "al,cl=",al,cl, "ar,cr=",ar,cr)

l_inf = np.cross(np.r_[Vx,1.0], np.r_[Vy,1.0])
print("check l_inf·Vx, l_inf·Vy:", l_inf@np.r_[Vx,1.], l_inf@np.r_[Vy,1.])
l_inf_n = l_inf/l_inf[2]
H_aff = np.array([[1,0,0],[0,1,0],[l_inf_n[0],l_inf_n[1],l_inf_n[2]]])
# Verify H_aff maps direction at infinity of l_top to w=0: direction at infinity of line y=mx+b is [1,m,0]
print("H_aff maps l_top direction [1,m,0] to w =", (H_aff@np.array([1,mt,0]))[2], "should be 0")
# Now map C_hub to affine coords, then metric:
C_hub_aff = map_conic(C_hub, H_aff)
Tm, _, _ = metric_map_from_circle_conic(C_hub_aff)
H_met = Tm @ H_aff

def mp(p):
    v = H_met@np.r_[p,1.0]; return v[:2]/v[2]

# Front corners: TL, TR, and bottom candidates (drop line & lip line)
TL = il(l_top, np.array([1,-al,-cl])); TR = il(l_top, np.array([1,-ar,-cr]))
# bottom drop line (inner bevel bottom shadow) and bright lip line
mbd,bbd = 0.182974, 482.473
mlip,blip = 0.19930, 473.32
BLd, BRd = il(np.array([-mbd,1,-bbd]),np.array([1,-al,-cl])), il(np.array([-mbd,1,-bbd]),np.array([1,-ar,-cr]))
BLl, BRl = il(np.array([-mlip,1,-blip]),np.array([1,-al,-cl])), il(np.array([-mlip,1,-blip]),np.array([1,-ar,-cr]))

for nm, BL, BR in [("bottom drop line",BLd,BRd),("bottom bright lip line",BLl,BRl)]:
    mTL,mTR,mBL,mBR = map(mp,(TL,TR,BL,BR))
    vX1, vX2 = mTR-mTL, mBR-mBL
    vY1, vY2 = mBL-mTL, mBR-mTR
    L1, L2 = np.linalg.norm(vX1), np.linalg.norm(vX2)
    H1, H2 = np.linalg.norm(vY1), np.linalg.norm(vY2)
    cosT = np.dot(vX1,vY1)/(L1*H1)
    cosB = np.dot(vX2,vY2)/(L2*H2)
    print(f"{nm}: L1={L1:.3f},L2={L2:.3f} (ratio {L1/L2:.4f}), H1={H1:.3f},H2={H2:.3f} (ratio {H1/H2:.4f}), angles={np.degrees(np.arccos(cosT)):.2f},{np.degrees(np.arccos(cosB)):.2f}, mean L/H = {(0.5*(L1+L2))/(0.5*(H1+H2)):.4f}")

# Also test ring conic mapped by H_met -> radii ratio
# use ring inner dark circle boundary (sharpest consistent circle): sample neg gradient around r~150..175
for r0,r1,mode in [(160,180,'neg'),(170,190,'pos'),(140,170,'neg')]:
    rp2 = radial_edge_pts(557.4,404.6,r0,r1,mode)
    Cr = robust_conic_from_circle(rp2)
    Cr_met = map_conic(Cr, H_met)
    ce,rads,_ = conic_center_axes(Cr_met)
    print(f"ring ({r0}..{r1},{mode}) mapped by H_met: radii ratio min/maj = {rads[1]/rads[0]:.4f} (1.000 = perfect circle)")
