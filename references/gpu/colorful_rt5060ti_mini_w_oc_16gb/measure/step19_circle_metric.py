import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, font

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)

# 1) Robust X-parallel lines: top outer line, bottom outer line (first drop), finger gold bottom line, inner top bevel line
def fit_line_xy(pts):
    pts = np.array(pts, dtype=float)
    A = np.column_stack([pts[:,0], np.ones(len(pts))])
    m,b = np.linalg.lstsq(A, pts[:,1], rcond=None)[0]
    r = pts[:,1]-(m*pts[:,0]+b)
    keep = np.abs(r) < max(1.0, 2.5*np.std(r))
    m,b = np.polyfit(pts[keep,0], pts[keep,1], 1)
    return m,b

# top outer line
pts=[]
for x in range(295,815,3):
    yexp=146+(x-280)*0.223; ya,yb=int(yexp)-8,int(yexp)+10
    gr=np.diff(g[ya:yb,x]); k=int(np.argmax(gr))
    if 1<=k<len(gr)-1:
        d0,d1,d2=gr[k-1],gr[k],gr[k+1]; den=d0-2*d1+d2
        off=0.5*(d0-d2)/den if abs(den)>1e-6 else 0
    else: off=0
    pts.append((x, ya+k+0.5+np.clip(off,-0.5,0.5)))
mt,bt = fit_line_xy(pts)

# bottom outer line: outer boundary of white front face. Let's inspect two candidates: first-drop (bevel shadow) and outer bright lip.
# Use MULTIPLE X-parallel lines on front plane (top outer, inner bevel line at ~+14px below top outer, bottom outer) to get Vx consistently.
# Inner top bevel shadow line: strong negative gradient a few px below top outer line (yexp_top + 12)
pts_it=[]
for x in range(300,810,3):
    yexp = (mt*x+bt) + 14
    ya,yb = int(yexp)-6,int(yexp)+6
    gr = np.diff(g[ya:yb,x])
    k = int(np.argmin(gr))
    pts_it.append((x, ya+k+0.5))
mit,bit = fit_line_xy(pts_it)
print(f"top outer line slope {mt:.5f}, inner top bevel slope {mit:.5f}")

# finger bottom line from gold pixels
arr = np.asarray(im, dtype=float)
rb = arr[:,:,0]-arr[:,:,2]
ys,xs = np.where(rb>35)
sel=(ys>585)&(ys<695)&(xs>350)&(xs<625)
fx,fy=[],[]
for x in range(358,615):
    yy=ys[sel][xs[sel]==x]
    if len(yy)>3:
        fx.append(x); fy.append(yy.max())
mf,bf = fit_line_xy(list(zip(fx,fy)))
print(f"finger bottom line slope {mf:.5f}, b {bf:.2f}")

# Vx = intersection of top outer & inner top bevel & finger bottom lines (least squares concurrent point)
lines = [np.array([-mt,1,-bt]), np.array([-mit,1,-bit]), np.array([-mf,1,-bf])]
# least squares intersection: minimize sum (l_i . [x,y,1])^2
M = np.array([[l[0],l[1]] for l in lines]); bvec = np.array([-l[2] for l in lines])
Vx_ls = np.linalg.lstsq(M, bvec, rcond=None)[0]
Vx_top2 = np.cross(lines[0],lines[1]); Vx_top2 = Vx_top2[:2]/Vx_top2[2]
print("Vx from top+inner:", Vx_top2, "Vx LS with fingers:", Vx_ls)

# Left and right front outer vertical edges for Vy
rp=[]
for y in range(285,625,3):
    xexp=832+(y-285)*0.019; xa,xb=int(xexp)-7,int(xexp)+7
    gr=np.diff(g[y,xa:xb]); k=int(np.argmin(gr))
    rp.append((xa+k+0.5,y))
rp=np.array(rp); ar,cr=np.polyfit(rp[:,1],rp[:,0],1)
rp=rp[np.abs(rp[:,0]-(ar*rp[:,1]+cr))<1.2]; ar,cr=np.polyfit(rp[:,1],rp[:,0],1)
# bracket vertical outer edge on far left? Bracket main vertical line near x~196..260? Instead use right edge and left bright rim line:
lp=[]
for y in range(160,530,3):
    xexp=278.5-0.025*(y-150); xa,xb=int(xexp)-5,int(xexp)+6
    lp.append((xa+int(np.argmax(g[y,xa:xb])),y))
lp=np.array(lp); al,cl=np.polyfit(lp[:,1],lp[:,0],1)
lp=lp[np.abs(lp[:,0]-(al*lp[:,1]+cl))<1.5]; al,cl=np.polyfit(lp[:,1],lp[:,0],1)

l_left = np.array([1,-al,-cl]); l_right = np.array([1,-ar,-cr])
v = np.cross(l_left,l_right); Vy = v[:2]/v[2]
print("Vy from left/right front edges:", Vy)
Vx = Vx_ls

# l_inf of front plane
l_inf = np.cross(np.r_[Vx,1.0], np.r_[Vy,1.0]); l_inf /= l_inf[2] if abs(l_inf[2])>1e-12 else 1
print("l_inf:", l_inf)

# Hub sticker circle points: sample edges of hub rim via radial gradient peaks around center (557.4,404.6)
cx0,cy0 = 557.4,404.6
angles = np.deg2rad(np.arange(0,360,3))
hub_pts = []
for a in angles:
    rs = np.linspace(42, 60, 180)
    xs = cx0 + rs*np.cos(a); ys = cy0 + rs*np.sin(a)
    vals = np.array([g[int(round(y)),int(round(x))] for x,y in zip(xs,ys)])
    # hub sticker rim has dark ring/shadow then bright -> find strongest positive or negative gradient
    gr = np.diff(vals)
    # print mean r of max abs gradient
    k = int(np.argmax(np.abs(gr)))
    rpk = rs[k]+0.5*(rs[1]-rs[0])
    hub_pts.append((cx0+rpk*np.cos(a), cy0+rpk*np.sin(a)))
hub_pts = np.array(hub_pts)

# Also outer fan ring inner dark circle or outer bright ring: use fixed r range 165..185
ring_pts = []
for a in np.deg2rad(np.arange(0,360,3)):
    rs = np.linspace(165, 188, 200)
    xs = cx0 + rs*np.cos(a); ys = cy0 + rs*np.sin(a)
    vals = np.array([g[int(round(y)),int(round(x))] for x,y in zip(xs,ys)])
    gr = np.diff(vals)
    k = int(np.argmax(gr)) # bright outer bezel ring peak
    ring_pts.append((cx0+rs[k]*np.cos(a), cy0+rs[k]*np.sin(a)))
ring_pts = np.array(ring_pts)

def apply_hom(H, pts):
    arrp = np.column_stack([pts, np.ones(len(pts))]) @ H.T
    return arrp[:,:2]/arrp[:,2:3]

# H_aff: maps l_inf to [0,0,1]
H_aff = np.array([[1,0,0],[0,1,0],[l_inf[0],l_inf[1],l_inf[2]]])
hub_aff = apply_hom(H_aff, hub_pts)

# Fit axis-aligned/rotated ellipse to hub_aff via covariance whitening (uniform angles -> covariance = 0.5*R*diag(a^2,b^2)*R^T):
def whiten_to_circle(pts):
    c = pts.mean(axis=0)
    cov = np.cov((pts-c).T)
    w, v = np.linalg.eigh(cov) # ascending eigenvalues -> radii^2/2
    W = v @ np.diag(1.0/np.sqrt(2*w)) @ v.T # maps to unit circle covariance 1/2? Check: if cov = (r^2/2) I, then W cov W^T = (1/2) I -> unit circle radius 1/sqrt(2) -> multiply by sqrt(2): use 1/sqrt(w)
    W = v @ np.diag(1.0/np.sqrt(w)) @ v.T
    # Check resulting ellipse axes: transform pts-c by W -> std along x,y should be equal = r!
    out = (pts-c) @ W.T
    return out, W, c

hub_circ, W_h, c_h = whiten_to_circle(hub_aff)
ring_aff = apply_hom(H_aff, ring_pts)
# apply same W_h to ring_aff
ring_circ = (ring_aff - c_h) @ W_h.T
# Check ring_circ ellipse axis ratio & roundness (fit circle center & radii via covariance after subtracting mean):
cov_ring = np.cov(ring_circ.T)
w_ring = np.linalg.eigvalsh(cov_ring)
print(f"After metric rectification using hub circle: ring covariance eigen sqrt ratio (minor/major std) = {np.sqrt(w_ring[0]/w_ring[1]):.4f} (should be ~1.000 if both are circles on same plane!)")
# Better check: distance distribution from mean of ring_circ (for uniform circle points all radii equal!)
r_ring_d = np.linalg.norm(ring_circ - ring_circ.mean(axis=0), axis=1)
print(f"ring_circ radius mean={r_ring_d.mean():.3f}, std={r_ring_d.std():.3f}, max/min={r_ring_d.max()/r_ring_d.min():.4f} (std/mean={r_ring_d.std()/r_ring_d.mean():.4f}, ideal 0.00 for circle)")

# H_metric mapping original image points -> metric 2D points
T_trans = np.array([[1,0,-c_h[0]],[0,1,-c_h[1]],[0,0,1]])
M_w = np.array([[W_h[0,0],W_h[0,1],0],[W_h[1,0],W_h[1,1],0],[0,0,1]])
H_met = M_w @ T_trans @ H_aff

# Metric coordinates of front shroud corners & features:
def met(p):
    v = H_met @ np.array([p[0],p[1],1.0])
    return v[:2]/v[2]

# corners using clean lines
def iyx(m1,b1,a2,c2):
    y=(m1*c2+b1)/(1-m1*a2); return np.array([a2*y+c2,y])
TL, TR = iyx(mt,bt,al,cl), iyx(mt,bt,ar,cr)
# bottom line candidates: compute first-drop line AND bright lip line and dark line -> map all and report H!
bot_drop = []
for x in range(290,820,2):
    yexp = 537.4 + (x-300)*0.183
    ya,yb = int(yexp)-12,int(yexp)+12
    col=g[ya:yb,x]
    for i in range(3,len(col)-1):
        if np.mean(col[i-3:i])>218 and col[i]<195:
            frac=(col[i-1]-195)/(col[i-1]-col[i]+1e-9)
            bot_drop.append((x, ya+i-1+frac))
            break
mb1,bb1 = fit_line_xy(bot_drop)
BL1, BR1 = iyx(mb1,bb1,al,cl), iyx(mb1,bb1,ar,cr)

mTL,mTR,mBL1,mBR1 = map(met,(TL,TR,BL1,BR1))
# distance function in metric plane (uniform scale up to similarity)
L_met = np.linalg.norm(mTR-mTL)
H_met_h = np.linalg.norm(mBL1-mTL)
print(f"\nMetric front rect from circle rectification: L={L_met:.3f}, H={H_met_h:.3f}, aspect L/H = {L_met/H_met_h:.4f}")
print(f"If L_front = 180 mm -> H_front = {180*H_met_h/L_met:.2f} mm; scale = {L_met/180:.4f} metric units/mm")
print(f"If H_front = 123 mm -> L_front = {123*L_met/H_met_h:.2f} mm")

# Map finger bottom line onto metric coordinates by intersecting with left/right edge lines (lines parallel to Y on front plane? finger bottom is parallel to front plane but at Z_pcb NOT on front plane -> mapping its pixels via H_frontplane projects along camera rays, giving apparent position not physical Y! Note that caveat).
# Map 123 arrow tips via H_frontplane too (apparent on front plane) AND via parallel-to-Z direction (need Vz from orthogonality? We can get Vz from Z edges on card! Find Vz directly from image depth edges -> then project arrow tips along lines to Vz onto front plane to find which Y level they belong to!).
# Let's find Vz empirically from two Z-parallel edges on the card:
# Edge Z1: top-left depth edge through TL=(276.06,145.56) and back-top-left corner (we'll read from grid crop).
# Edge Z2: bottom-right depth edge (bottom side face depth direction) through front bottom-right (BR_lip) and back bottom-right corner (~795,669).
# For now report metric positions on front plane of 123 tips and finger bottom line for inspection:
# compute orthonormal basis in metric plane aligned with front TL->TR
mTL0, mTR0, mBL0 = met(TL), met(TR), met(BL1)
ux0 = (mTR0-mTL0)/np.linalg.norm(mTR0-mTL0)
uy0 = (mBL0-mTL0) - np.dot(mBL0-mTL0,ux0)*ux0
uy0 /= np.linalg.norm(uy0)
if np.dot(uy0, mBL0-mTL0) < 0: uy0 = -uy0
L_mm_scale = L_met/180.0
for name,p in [("TR front",(TR[0],TR[1])),("BL1 front",(BL1[0],BL1[1])),("123 top tip",(849.9,274.0)),("123 bot tip",(858.1,643.0)),("180 L tip",(266.6,122.4)),("180 R tip",(840.7,254.7)),("finger left bot",(350,mf*350+bf)),("finger right bot",(620,mf*620+bf))]:
    mp = met(np.array(p,dtype=float))
    dx_mm = np.dot(mp-mTL0, ux0)/L_mm_scale
    dy_mm = np.dot(mp-mTL0, uy0)/L_mm_scale
    print(f"{name} mapped via front-plane H: dx_from_TL={dx_mm:.2f} mm, dy_down_from_TL={dy_mm:.2f} mm (if front L=180mm)")

# Save annotated metric verification image: warp front plane to rectangle and save rectified crop!
# Build warp from output image coords (x_mm*scale + margin) to input via H_met inverse
scale_out = 4.0 # output px per metric unit? normalize so L -> 180*4 px
s_out = 180.0*4.0 / L_met
# Map metric points: compute mTR-mTL direction as +X out, downward as +Y out
ux = (mTR-mTL)/np.linalg.norm(mTR-mTL)
uy = (mBL1-mTL)/np.linalg.norm(mBL1-mTL) # ensure orthogonal (should be)
# orthonormalize uy
uy = uy - np.dot(uy,ux)*ux; uy/=np.linalg.norm(uy)
if np.dot(uy, mBL1-mTL) < 0: uy = -uy
Wout, Hout = int(220*4), int(170*4)
# affine from output pixel (ox,oy) -> metric point m = mTL + (ox-40)/(4*s_out? let's define mm per out px = 1/4 with L=180mm)
# Let output represent mm directly: mm_x = (ox - 20*4)/4, mm_y = (oy - 20*4)/4 where TL at (0,0) mm
# m = mTL + (mm_x/180)*L_vec_mm... simpler: m = mTL + (mm_x/ (L_met/ (L_met/s...)))
L_per_mm = L_met/180.0 # metric units per mm if L_front=180
ox_grid, oy_grid = np.meshgrid(np.arange(Wout), np.arange(Hout))
mmx = (ox_grid - 80)/4.0
mmy = (oy_grid - 80)/4.0
mx = mTL[0] + mmx*L_per_mm*ux[0] + mmy*L_per_mm*uy[0]
my = mTL[1] + mmx*L_per_mm*ux[1] + mmy*L_per_mm*uy[1]
# map m back to original image: H_met maps img -> m, so img = inv(H_met) @ m
H_inv = np.linalg.inv(H_met)
den = H_inv[2,0]*mx + H_inv[2,1]*my + H_inv[2,2]
ix = (H_inv[0,0]*mx + H_inv[0,1]*my + H_inv[0,2])/den
iy = (H_inv[1,0]*mx + H_inv[1,1]*my + H_inv[1,2])/den
src = np.asarray(im, dtype=np.uint8)
ix_c = np.clip(np.round(ix).astype(int),0,im.width-1)
iy_c = np.clip(np.round(iy).astype(int),0,im.height-1)
warped = src[iy_c, ix_c]
wim = Image.fromarray(warped)
wd = ImageDraw.Draw(wim)
fnt = font(14)
# draw mm grid every 10mm
for mmx_v in range(0, 201, 10):
    ox = int(80 + mmx_v*4)
    wd.line([(ox,0),(ox,Hout)], fill=(0,200,255) if mmx_v%50==0 else (150,230,255), width=1)
    if mmx_v%20==0: wd.text((ox+2,2), str(mmx_v), fill=(255,0,0), font=fnt)
for mmy_v in range(0, 151, 10):
    oy = int(80 + mmy_v*4)
    wd.line([(0,oy),(Wout,oy)], fill=(0,200,255) if mmy_v%50==0 else (150,230,255), width=1)
    if mmy_v%10==0: wd.text((2,oy+2), str(mmy_v), fill=(255,0,0), font=fnt)
wim.save(f"{MEASURE}/o02_metric_rectified_assumeL180.png")
print("saved rectified front view assuming front L=180mm (for visual verification of shroud bottom, fingers, arrow levels)")
