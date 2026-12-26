import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from imgutil import load

im = load("official/official_02.jpg")
g = np.asarray(im.convert("L"), dtype=float)

# Clean line fits
new_top = []
for x in range(295,815,3):
    yexp = 146+(x-280)*0.223
    ya,yb = int(yexp)-8,int(yexp)+10
    new_top.append((x, ya+int(np.argmax(np.diff(g[ya:yb,x])))+0.5))
new_top = np.array(new_top)
mt,bt = np.polyfit(new_top[:,0],new_top[:,1],1)
new_top = new_top[np.abs(new_top[:,1]-(mt*new_top[:,0]+bt))<1.2]
mt,bt = np.polyfit(new_top[:,0],new_top[:,1],1)

# front bottom outer white lip line: find bright lip center after inner bevel drop (~y_drop + 3.5)
# from profiles: at x=300 drop at 537.5, bright lip 540..542 center ~541; dark outer edge ~544.5.
# Fit the dark outer edge below bright lip (transition bright lip ~210 to darker bottom side ~120-160) -> negative gradient around yexp=mb1*x+bb1 + 6
drop_pts = []
lip_dark_pts = []
for x in range(290,820,2):
    yexp = 537.4 + (x-300)*0.183
    ya,yb = int(yexp)-10,int(yexp)+10
    col = g[ya:yb,x]
    for i in range(3,len(col)-1):
        if np.mean(col[i-3:i])>218 and col[i]<195:
            frac=(col[i-1]-195)/(col[i-1]-col[i]+1e-9)
            drop_pts.append((x, ya+i-1+frac))
            break
drop_pts = np.array(drop_pts)
mbd, bbd = np.polyfit(drop_pts[:,0],drop_pts[:,1],1)

# right edge line x = a*y+c
rp=[]
for y in range(285,625,3):
    xexp=832+(y-285)*0.019; xa,xb=int(xexp)-7,int(xexp)+7
    rp.append((xa+int(np.argmin(np.diff(g[y,xa:xb])))+0.5,y))
rp=np.array(rp); ar,cr=np.polyfit(rp[:,1],rp[:,0],1)
rp=rp[np.abs(rp[:,0]-(ar*rp[:,1]+cr))<1.2]; ar,cr=np.polyfit(rp[:,1],rp[:,0],1)

# left edge line
lp=[]
for y in range(160,530,3):
    xexp=278.5-0.025*(y-150); xa,xb=int(xexp)-5,int(xexp)+6
    lp.append((xa+int(np.argmax(g[y,xa:xb])),y))
lp=np.array(lp); al,cl=np.polyfit(lp[:,1],lp[:,0],1)
lp=lp[np.abs(lp[:,0]-(al*lp[:,1]+cl))<1.5]; al,cl=np.polyfit(lp[:,1],lp[:,0],1)

# gold finger bottom line
arr = np.asarray(im, dtype=float)
rb = arr[:,:,0]-arr[:,:,2]
ys,xs = np.where(rb>35)
sel=(ys>585)&(ys<695)&(xs>350)&(xs<625)
fx,fy=[],[]
for x in range(358,615):
    yy=ys[sel][xs[sel]==x]
    if len(yy)>3:
        fx.append(x); fy.append(yy.max())
mf,bf = np.polyfit(fx,fy,1)

# Vx from top outer line and finger bottom line (both 3D parallel to X!)
l_top = np.array([-mt,1,-bt]); l_fing = np.array([-mf,1,-bf]); l_botd = np.array([-mbd,1,-bbd])
def inter_lines(l1,l2):
    p=np.cross(l1,l2); return p[:2]/p[2]
Vx = inter_lines(l_top,l_fing)
Vx_d = inter_lines(l_top,l_botd)
Vy = inter_lines(np.array([1,-al,-cl]), np.array([1,-ar,-cr]))
print("Vx (top & finger):", Vx, "Vx (top & bottom drop):", Vx_d, "Vy:", Vy)

def iyx(m,b,a,c):
    y=(m*c+b)/(1-m*a); return np.array([a*y+c,y])
TL = iyx(mt,bt,al,cl); TR = iyx(mt,bt,ar,cr)
BLd = iyx(mbd,bbd,al,cl); BRd = iyx(mbd,bbd,ar,cr)

# On bottom outer line, the bright outer white lip is slightly above dark drop line? Let's find exact bright lip y at several x:
for x in [300, 500, 700, 830]:
    yd = mbd*x+bbd
    ya=int(yd)-12
    print(f"x={x} profile around drop y={yd:.1f}: y={ya}..{int(yd)+6} vals={[int(v) for v in g[ya:int(yd)+7,x]]}")

# Use Vx (robust from widely separated top & finger lines) for projecting along X:
def line_through(p, q):
    return np.cross(np.r_[p,1.0], np.r_[q,1.0])

def proj_via_vanish(p, target_line, van):
    l = line_through(p, van)
    return inter_lines(l, target_line)

# Cross ratio CR(A,B,C,D) for collinear points (homogeneous):
def cr4(A,B,C,D):
    # using determinants: CR = (|A C| * |B D|) / (|A D| * |B C|) for points on line (use 2D coords after picking non-singular 2x2 projection)
    # project to 1D coordinate t along line robustly: t = dot(P - A, u)/dot(B - A, u) -> this is NOT projectively invariant t, compute cross ratio on actual 2D coords via formula:
    # CR = ((xC-xA)(xD-xB))/((xD-xA)(xC-xB)) if line not vertical in chosen coordinate. Use homogeneous cross ratio via 2x2 minors of pairs relative to basis [A,B]:
    def coords_in_AB(P):
        M = np.column_stack([np.r_[A,1.0], np.r_[B,1.0]])
        uv = np.linalg.solve(M, np.r_[P,1.0])
        return uv[0]/uv[1] # lambda/mu ratio; cross ratio of (lambda/mu) values is exact!
    a0 = coords_in_AB(A); # A is 0 -> handle limit via using non-degenerate basis offset
    # easier: affine parameter s where A->0, B->1, van->inf given by homogeneous solve using van as infinity:
    # express P = alpha*A_h + beta*B_h with normalized A_h, B_h chosen so van corresponds to beta=0? Standard formula:
    # cross ratio (A,B;P,V) = (sP - sA)/(sP - sB) divided by (sV - sA)/(sV - sB), with s from linear coordinate P = A_h + s*(B_h - A_h) only affine in 2D not projective.
    # Use determinant formula on homogeneous vectors: CR = (det[A,C]*det[B,D])/(det[A,D]*det[B,C]) where det is 2x2 minor after dropping a coordinate where points nonzero. Choose drop index with max variation:
    Ah,Bh,Ch,Dh = [np.r_[p,1.0] for p in (A,B,C,D)]
    for drop in [0,1]:
        idx = [i for i in range(3) if i!=drop]
        # check denominators nonzero
        d1 = Ah[idx[0]]*Ch[idx[1]] - Ah[idx[1]]*Ch[idx[0]]
        d2 = Bh[idx[0]]*Dh[idx[1]] - Bh[idx[1]]*Dh[idx[0]]
        d3 = Ah[idx[0]]*Dh[idx[1]] - Ah[idx[1]]*Dh[idx[0]]
        d4 = Bh[idx[0]]*Ch[idx[1]] - Bh[idx[1]]*Ch[idx[0]]
        if min(abs(d1),abs(d2),abs(d3),abs(d4)) > 1e-6:
            return (d1*d2)/(d3*d4)
    raise ValueError("CR singular")

# For points A (X=0) and B (X=L_ref) on an X-parallel line with vanishing point Vx, and point P at unknown affine X:
# In 3D affine coordinate x (A->0, B->L_ref, Vx->infinity): cross ratio CR(A,B,P,Vx) = ((P-A)/(P-B)) / ((Vx-A)/(Vx-B)) -> as Vx->infty ratio->1, so CR(A,B,P,Vx) = (P-A)/(P-B)!
# Solve sP = (P-A)/(P-B) in affine units where A=0, B=1: sP = P/(P-1) -> P = sP/(sP-1)!
# Let's verify CR definition (A,B;P,V) = ((P-A)/(P-B)) * ((V-B)/(V-A)) -> for V=inf, (V-B)/(V-A)->1 -> CR = (P-A)/(P-B). Check det formula matches sign:
def affine_pos_on_AB(A, B, V, P):
    # compute CR via standard parameterization: write P = a*A_h + b*B_h -> affine parameter t = b/a / (?) Let's use direct 2D cross ratio along line using homogeneous parameterization:
    # parameterize point as M @ [u,v] with A=M@[1,0], B=M@[0,1]; then cross ratio (A,B;P,V) = (uP/vP) / (uV/vV)? For cross ratio of 4 points with params (t1,t2,t3,t4) = ((t3-t1)(t4-t2))/((t4-t1)(t3-t2)) in parameter t where A t=0? Set parameter w = u/v: A -> inf, B -> 0.
    # Simpler: linear parameter s where A: s=0, B: s=1 is s = u/v / (u0/v0)? Let's use numeric finite-difference calibration of cross ratio to avoid sign mistakes!
    pass

# Numeric exact method: find homography along 1D line mapping (A->0, B->1, V->inf): M1d = solve for 2x2 matrix T s.t. T*[Acoords]->[1,0] (t=inf? use inhomogeneous t = u/v)
# Represent each point P on line by 2D homogeneous coords in basis (A_h, B_h): P_h = p1*A_h + p2*B_h -> coordinate pair (p1,p2), A=(1,0), B=(0,1), P=(p1,p2). Van V=(v1,v2).
# Cross ratio (A,B;P,V) = (p1_P/p2_P - p1_A/p2_A)*... Use standard CR of four collinear points with homogeneous line coords:
def cr_hom(Ah,Bh,Ph,Vh):
    # cross ratio = (det[Ah,Ph] * det[Bh,Vh]) / (det[A h,V h] * det[B h,P h])? Test with simple 1D affine values A=0,B=1,P=p,V=inf=[1,0]:
    # det([1,0],[p,1]) = 1*1-0*p = 1. Let A_h=[0,1] (x/w=0 -> [0,1]), B_h=[1,1] (x/w=1), P_h=[p,1], V_h=[1,0] (inf).
    # Compute det2(U,V) = U[0]*V[1] - U[1]*V[0]:
    # det(A,P) = 0*1 - 1*p = -p. det(B,V) = 1*0 - 1*1 = -1 -> prod = p.
    # det(A,V) = 0*0 - 1*1 = -1. det(B,P) = 1*1 - 1*p = 1-p -> prod = -(1-p) = p-1.
    # ratio = p/(p-1). So CR_form = p/(p-1) for (A,B;P,V)! And true affine cross ratio (A,B;P,V_inf) = (p-0)/(p-1) = p/(p-1) — EXACT MATCH!
    def d2(U,V): return U[0]*V[1]-U[1]*V[0]
    return (d2(Ah,Ph)*d2(Bh,Vh))/(d2(Ah,Vh)*d2(Bh,Ph))

def affine_t(A, B, V, P):
    # CR_form with A=0,B=1,V=inf gives p/(p-1). For general V (not inf), formula gives ((p-pA)*(v-pB)?) -> just solve linear map!
    # Use cross ratio: in affine coordinate t (A=0, B=1, V=t_v), CR(A,B;P,V) = ((p-0)*(t_v-1))/((p-1)*(t_v-0))? Test our cr_hom for V finite [tv,1]: det(A,V)=0*1-1*tv=-tv; det(B,V)=1*1-1*tv=1-tv -> d2(B,V)/d2(A,V)=(1-tv)/(-tv)=(tv-1)/tv; det(A,P)/det(B,P)=(-p)/(1-p)=p/(p-1) -> cr_hom = (p/(p-1))*((tv-1)/tv). For V=inf tv=inf -> (tv-1)/tv=1 -> p/(p-1). Matches!
    # So compute cr_val = cr_hom(A,B,P,V) and t_v known from applying affine_t? Simpler: compute t_v of V by same unknown? Instead directly compute p from cr_val and t_v:
    # Get t_v by cross ratio (A,B;V,V)? Compute affine coordinate of V via parameterization: point P maps under projective 1D map from homogeneous (p1,p2) basis.
    # Easiest bulletproof: construct explicit 1D projective map t(P) with t(A)=0, t(B)=1, t(V)=1e12? No, exact t(v) = t_v from basis: any point on line P_h = a*A_h + b*B_h; find representation in basis where V_h is at infinity: let P_h = c*(V_h - ?). Use explicit homography from parameter s in P = (1-s)*A_h + s*B_h (s here affine along image chord, V has s_v, P has s_p):
    # In terms of s (linear along image chord A->B), cross ratio formula holds directly in s! Since cross ratio of 4 points = cross ratio of their linear parameters s (projective parameter along line, s is projective parameter because P(s)=(1-s)A_h+sB_h -> cross ratio invariant under fractional linear transforms AND equals simple ratio formula in s!)!
    A_h, B_h = np.r_[A,1.0], np.r_[B,1.0]
    def s_of(P):
        # solve A_h + s*(B_h-A_h) = lam*P_h -> two eqs for s, lam -> use 2 eqs least squares exact
        M = np.column_stack([B_h-A_h, -np.r_[P,1.0]])
        # solve A_h = -s*(B_h-A_h) + lam*P_h
        sol = np.linalg.lstsq(np.column_stack([-(B_h-A_h), np.r_[P,1.0]]), A_h, rcond=None)[0]
        return sol[0]
    sA, sB, sV, sP = s_of(A), s_of(B), s_of(V), s_of(P)
    cr = ((sP-sA)*(sV-sB))/((sV-sA)*(sP-sB))
    # Now find affine t (with t_A=0, t_B=1, t_V=t_v): CR(A,B;P,V) = ((t_P-0)*(t_v-1))/((t_P-1)*(t_v-0))? Verify with formula above: cr_hom gave (p/(p-1))*((tv-1)/tv) for A=0,B=1. Check formula ((p-0)*(tv-1))/((p-1)*(tv-0)) = p/(p-1) * (tv-1)/tv -> SAME! And compute t_v of V directly from s_v? We can solve t_v and t_P simultaneously using TWO cross ratios OR compute t_v from s_v via same formula for a known reference:
    # Even simpler: use cross ratio with V AND one more known -> or solve t_v from relation cr_hom = p/(p-1)*(tv-1)/tv and also cr_hom computed directly from s gives t_P/t_V ratio via projective map: fractional linear map t(s) = (a*s+b)/(c*s+d) with t(0)=0 -> b=0; t(1)=1 -> a = c+d; t(s_v) = inf -> c*s_v + d = 0 -> d = -c*s_v -> a = c*(1-s_v). Choose c=1 -> t(s) = ((1-s_v)*s)/(s - s_v)! Check t(0)=0, t(1)=(1-s_v)/(1-s_v)=1, t(s_v)=inf! EXACT!
    return ((1-sV)*sP)/(sP-sV)

# 1) Top front line: A=TL (X=0), B=TR (X=L_front_top), V=Vx
# Project 180 arrow tips along Y direction (lines through Vy) onto top front line:
top_line = l_top
T180_L = np.array([266.65, 122.36]) # verified from VP-constrained fit (ASCII ~ (266,123) -> use both check)
T180_L2 = np.array([266.0, 123.0])
T180_R = np.array([841.8, 254.0]) # from ASCII sharp apex (VP line extremes gave (840.7,254.7))
T180_R2 = np.array([840.73, 254.66])
for nm, tL, tR in [("ASCII tips", T180_L2, T180_R), ("line-extreme tips", T180_L, T180_R2)]:
    pL = proj_via_vanish(tL, top_line, Vy)
    pR = proj_via_vanish(tR, top_line, Vy)
    tLx = affine_t(TL, TR, Vx, pL)
    tRx = affine_t(TL, TR, Vx, pR)
    print(f"{nm}: 180 endpoints projected via Vy onto top front edge: tL={tLx:.4f}, tR={tRx:.4f}, span/L_front = {tRx-tLx:.4f}")
    # Also project along Z? No, Vy preserves X & Z. Also test projecting vertically in 2D (x=const) for reference:
    # Linear image ratio:
    print(f"   projected pixel pts: L={pL}, R={pR} vs TL={TL}, TR={TR}")

# Also project bracket leftmost top ear point & PCB/backplate left point along Vy onto top line:
# Find leftmost metal tab in official_02 around y=230..260? Let's crop left bracket upper to find coordinates
# 2) Right front edge line: A=TR (Y_top_front), B=BR_white_lip (Y_bot_front_shroud). Need exact BR at white bottom outer lip:
# Find white lip y at right edge by intersecting right edge line with bottom outer line. Let's find bottom outer white lip line:
# From profile at x=830: white lip is local maximum near drop+4px -> fit bright lip ridge (argmax in window [drop-2, drop+8] restricted to bright pixels)
lip_pts=[]
for x in range(290,820,2):
    yd = mbd*x+bbd
    ya,yb = int(yd)-3, int(yd)+8
    col = g[ya:yb,x]
    # find first peak after drop: local max in col > 200 closest to ya
    k = int(np.argmax(col))
    lip_pts.append((x, ya+k))
lip_pts=np.array(lip_pts)
mlip, blip = np.polyfit(lip_pts[:,0], lip_pts[:,1], 1)
BLlip = iyx(mlip,blip,al,cl); BRlip = iyx(mlip,blip,ar,cr)
print(f"\nbottom bright lip line: y={mlip:.5f}x+{blip:.2f}; BLlip={BLlip}, BRlip={BRlip}, BRdrop={BRd}")
print(f"Right front edge vertical pixel span TR->BRlip: {BRlip[1]-TR[1]:.2f}px; TR->BRdrop: {BRd[1]-TR[1]:.2f}px")

right_line = np.array([1,-ar,-cr])
# Project 123 tips along X direction (lines through Vx) onto right front line:
T123_T = np.array([849.93, 273.99]); T123_B = np.array([858.12, 643.00])
p123T = proj_via_vanish(T123_T, right_line, Vx)
p123B = proj_via_vanish(T123_B, right_line, Vx)
t_top = affine_t(TR, BRlip, Vx*0+Vy, p123T) # V for Y-parallel lines is Vy!
t_bot = affine_t(TR, BRlip, Vy, p123B)
t_BRdrop = affine_t(TR, BRlip, Vy, BRd)
print(f"\n123 tips projected via Vx onto right front edge (relative TR=0, BRlip=1): t_top={t_top:.4f}, t_bot={t_bot:.4f}, t_BRdrop={t_BRdrop:.4f}")
# finger bottom line projected via Vx onto right front line (intersect finger line with line through Vx and p123? Project a point of finger line along X to right edge):
f_pt = np.array([500.0, mf*500+bf])
p_fing_on_right = proj_via_vanish(f_pt, right_line, Vx)
t_fing = affine_t(TR, BRlip, Vy, p_fing_on_right)
print(f"finger bottom line projected via Vx onto right front edge: t_finger={t_fing:.4f} (pixel pt {p_fing_on_right})")
# Convert to mm if 123 span t_bot - t_top corresponds to 123 mm:
mm_per_t = 123.0/(t_bot - t_top)
print(f"If 123 span (t_bot-t_top) = 123 mm: scale={mm_per_t:.2f} mm per unit t -> front top-to-BRlip height = {1.0*mm_per_t:.2f} mm, front top-to-finger bottom height = {(t_fing-t_top)*mm_per_t:.2f} mm, shroud bottom (BRlip) to finger bottom = {(t_fing-t_bot)*mm_per_t:.2f} mm")
# If instead t_fing - t_top = 123 mm -> heights:
mm_per_t2 = 123.0/(t_fing - t_top)
print(f"If top-to-finger span = 123 mm: front shroud height (top->BRlip) = {1.0*mm_per_t2:.2f} mm, shroud bottom to finger bottom = {(t_fing-t_bot)*mm_per_t2:.2f} mm")
