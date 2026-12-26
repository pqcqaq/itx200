import sys, os, math, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
TRACE = BASE + "/trace"

# Recompute Hb quickly by importing the Hb dict already saved? exterior_profiles.json wasn't written due to KeyError.
# Use the exact Hb reproduction from ext_build_all.py by exec'ing just up to "# 3. IO BRACKET" with fixes? Simpler: load Hb via function here.
im = Image.open(BASE + "/expreview_hi1200/backplate_outer_full.jpg").convert("RGB")
g = np.asarray(im.convert("L"), dtype=float)

# Recompute Hb (same as ext_build_all.py — deterministic)
def apply_H(H, pts):
    pts = np.asarray(pts, dtype=float)
    single = False
    if pts.ndim == 1: pts = pts[None,:]; single = True
    p = np.column_stack([pts, np.ones(len(pts))]) @ H.T
    out = p[:,:2]/p[:,2:3]
    return out[0] if single else out

def homography_from_points(src, dst):
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u*x, -u*y, -u])
        A.append([0, 0, 0, x, y, 1, -v*x, -v*y, -v])
    _, _, Vt = np.linalg.svd(np.asarray(A, dtype=float))
    H = Vt[-1].reshape(3,3)
    return H/H[2,2]

washer_px = [(569.25, 294.43), (796.08, 308.17), (567.39, 532.51), (794.80, 541.92)]
washer_mm = [(71.7, 36.1), (119.7, 36.1), (71.7, 84.1), (119.7, 84.1)]
abL = (-0.0163218109, 226.863635); abR = (-0.00131087697, 1070.47714)
abT = (0.0667716731, 138.907952); abB = (0.0278717138, 708.405985)
line_samples = {
    "L": [(abL[0]*y+abL[1], y) for y in np.linspace(175, 700, 30)],
    "R": [(abR[0]*y+abR[1], y) for y in np.linspace(220, 725, 30)],
    "T": [(x, abT[0]*x+abT[1]) for x in np.linspace(232, 1060, 40)],
    "B": [(x, abB[0]*x+abB[1]) for x in np.linspace(232, 1060, 40) if not (905 < x < 1018)],
}
def b_res(p):
    Hm = np.array([[p[0],p[1],p[2]],[p[3],p[4],p[5]],[p[6],p[7],1.0]])
    xmin, xmax, ymin, ymax = p[8:12]
    res = []
    for (px, py), (X, Y) in zip(washer_px, washer_mm):
        q = apply_H(Hm, (px, py))
        res.extend([(q[0]-X)*5.0, (q[1]-Y)*5.0])
    for (px, py) in line_samples["L"]: res.append((apply_H(Hm, (px, py))[0] - xmin)*0.4)
    for (px, py) in line_samples["R"]: res.append((apply_H(Hm, (px, py))[0] - xmax)*0.4)
    for (px, py) in line_samples["T"]: res.append((apply_H(Hm, (px, py))[1] - ymin)*0.4)
    for (px, py) in line_samples["B"]: res.append((apply_H(Hm, (px, py))[1] - ymax)*0.4)
    return np.array(res)
Hi = homography_from_points(washer_px, washer_mm)
p = np.array([Hi[0,0],Hi[0,1],Hi[0,2],Hi[1,0],Hi[1,1],Hi[1,2],Hi[2,0],Hi[2,1], 1.2, 179.9, 12.2, 122.5])
for it in range(40):
    r = b_res(p)
    J = np.zeros((len(r), len(p)))
    for j in range(len(p)):
        dp = np.zeros_like(p); dp[j] = 1e-6*(1+abs(p[j]))
        J[:,j] = (b_res(p+dp) - r)/dp[j]
    step = np.linalg.solve(J.T@J + 1e-4*np.eye(len(p)), -J.T@r)
    p += step
    if np.linalg.norm(step) < 1e-9: break
Hb = np.array([[p[0],p[1],p[2]],[p[3],p[4],p[5]],[p[6],p[7],1.0]])
Hb_inv = np.linalg.inv(Hb)

def samp_mm(XX, YY):
    XX = np.asarray(XX, dtype=float); YY = np.asarray(YY, dtype=float)
    w = Hb_inv[2,0]*XX + Hb_inv[2,1]*YY + Hb_inv[2,2]
    u = (Hb_inv[0,0]*XX + Hb_inv[0,1]*YY + Hb_inv[0,2])/w
    v = (Hb_inv[1,0]*XX + Hb_inv[1,1]*YY + Hb_inv[1,2])/w
    ui = np.clip(np.floor(u).astype(int), 0, g.shape[1]-2); vi = np.clip(np.floor(v).astype(int), 0, g.shape[0]-2)
    fu = u - ui; fv = v - vi
    return g[vi,ui]*(1-fu)*(1-fv) + g[vi,ui+1]*fu*(1-fv) + g[vi+1,ui]*(1-fu)*fv + g[vi+1,ui+1]*fu*fv

# Use slot_ang initial 134.95 to test directional persistence
slot_ang0 = 134.95
a0 = math.radians(slot_ang0)
du = np.array([math.cos(a0), math.sin(a0)])  # (-0.707, +0.707)
nv = np.array([-math.sin(a0), math.cos(a0)]) # (-0.707, -0.707) -> wait normal to du=(-0.707,0.707) is (-0.707,-0.707)? dot = 0.5 - 0.5 = 0 YES!

# Sample mm grid in slot/emboss region X 50..176, Y 13..120 at 0.2mm step
xs = np.arange(50.0, 176.0, 0.2)
ys = np.arange(13.0, 120.0, 0.2)
XX, YY = np.meshgrid(xs, ys)
I0 = samp_mm(XX, YY)
# along-slot persistence offsets: du direction (-0.707, +0.707) — note sign of Y along du: as X decreases (-0.707), Y increases (+0.707) -> both along same line
I_p1 = samp_mm(XX + 2.0*du[0], YY + 2.0*du[1])
I_m1 = samp_mm(XX - 2.0*du[0], YY - 2.0*du[1])
I_p2 = samp_mm(XX + 4.0*du[0], YY + 4.0*du[1])
I_m2 = samp_mm(XX - 4.0*du[0], YY - 4.0*du[1])

# Black slots mask: all points along slot dark (< 150 at center and < 165 at +-2mm along slot)
slot_mask = (I0 < 145) & (I_p1 < 160) & (I_m1 < 160) & (I0 < 135)
# Restrict to plausible slot band region (right side)
slot_mask &= (XX > 145) & (XX < 175) & (YY > 32) & (YY < 105)

# Connected components on slot_mask (4-neighbor)
Hh, Ww = slot_mask.shape
vis = np.zeros_like(slot_mask, dtype=bool)
comps = []
for iy in range(Hh):
    for ix in np.where(slot_mask[iy] & ~vis[iy])[0]:
        if vis[iy, ix]: continue
        stack = [(ix, iy)]; vis[iy, ix] = True
        comp = []
        while stack:
            cx, cy = stack.pop()
            comp.append((cx, cy))
            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx_, ny_ = cx+dx, cy+dy
                if 0 <= nx_ < Ww and 0 <= ny_ < Hh and slot_mask[ny_, nx_] and not vis[ny_, nx_]:
                    vis[ny_, nx_] = True
                    stack.append((nx_, ny_))
        if len(comp) >= 40:
            pts_i = np.array(comp)
            Xp = 50.0 + pts_i[:,0]*0.2
            Yp = 13.0 + pts_i[:,1]*0.2
            # PCA in (X,Y)
            cov = np.cov(np.vstack([Xp, Yp]))
            ev, evec = np.linalg.eigh(cov)
            dv = evec[:, np.argmax(ev)]
            ang = math.degrees(math.atan2(dv[1], dv[0])) % 180
            u = Xp*du[0] + Yp*du[1]  # project on reference slot direction for length
            # better use dv for length and perpendicular for width
            dvv = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
            uu = (Xp-Xp.mean())*dvv[0] + (Yp-Yp.mean())*dvv[1]
            nv2 = np.array([-dvv[1], dvv[0]])
            vv = (Xp-Xp.mean())*nv2[0] + (Yp-Yp.mean())*nv2[1]
            L = uu.max() - uu.min()
            W = vv.max() - vv.min()
            if L > 1.5 and W < 3.5 and 128 < ang < 142:
                # refine endpoints along slot centerline at (Xp.mean(), Yp.mean()) projected perp center
                cx0, cy0 = float(Xp.mean()), float(Yp.mean())
                # adjust center perpendicular to slot axis so it lies on max darkness ridge:
                ts = np.linspace(uu.min()-0.5, uu.max()+0.5, int((L+1)*20))
                vals_l = samp_mm(cx0 + ts*dvv[0], cy0 + ts*dvv[1])
                # take contiguous dark span around darkest point merging gaps < 2.5mm
                thr_l = 0.5*(vals_l.min() + 210.0)
                dk = np.where(vals_l < thr_l)[0]
                # bridge gaps <= 2.5mm (50 samples of 0.05mm)
                runs = []; r0 = dk[0]; pr = dk[0]
                for k in dk[1:]:
                    if k - pr > 50: runs.append((r0, pr)); r0 = k
                    pr = k
                runs.append((r0, pr))
                rb = max(runs, key=lambda r: r[1]-r[0])
                t_a, t_b = ts[rb[0]], ts[rb[1]]
                tc = (t_a+t_b)/2
                # center cross at tc perpendicular midpoint
                cx_c = cx0 + tc*dvv[0]; cy_c = cy0 + tc*dvv[1]
                vns = np.linspace(-2.5, 2.5, 101)
                vw = samp_mm(cx_c + vns*nv2[0], cy_c + vns*nv2[1])
                wsel = np.where(vw < 0.5*(vw.min()+210.0))[0]
                w_true = float(vns[wsel[-1]] - vns[wsel[0]]) if len(wsel) else W
                # center of width interval:
                vc_off = 0.5*(vns[wsel[-1]] + vns[wsel[0]]) if len(wsel) else 0.0
                cx_f = cx_c + vc_off*nv2[0]; cy_f = cy_c + vc_off*nv2[1]
                slots_c.append if False else None
                comps.append({"center": [round(cx_f,2), round(cy_f,2)], "length": round(float(t_b-t_a),2), "width": round(w_true,2), "angle_pca": round(float(ang),2)})
print("Directional-persistence slots found:", len(comps))
comps.sort(key=lambda c: c["center"][1])
for i, c in enumerate(comps, 1):
    print(f"  S{i}: center={c['center']} L={c['length']} W={c['width']} ang={c['angle_pca']}")
full_ang = [c["angle_pca"] for c in comps if c["length"] > 12]
print("Mean PCA angle of full slots:", round(float(np.mean(full_ang)), 3) if full_ang else None, "std:", round(float(np.std(full_ang)),3) if full_ang else None)
# Normal pitch from centers projected on normal to mean angle:
ang_use = round(float(np.mean(full_ang)), 2) if full_ang else 134.95
av = math.radians(ang_use)
nv_s = np.array([-math.sin(av), math.cos(av)])
vc_s = sorted([c["center"][0]*nv_s[0] + c["center"][1]*nv_s[1] for c in comps])
pitches_s = np.diff(vc_s)
print("Adjacent slot normal pitches:", [round(float(p_),2) for p_ in pitches_s], "median:", round(float(np.median(pitches_s)),3) if len(pitches_s) else None)

# Grey embossed stripes with directional persistence (along stripe direction stay grey/darkish: I(P+-1.5*du) < I(P)+6, and I0 in [176, 212], local dip):
# Compute normal profile spectrum on clean grey patch using Hann + detrend and broad freq band [0.15..0.8]
for (cxg, cyg) in [(105.0, 88.0), (100.0, 95.0)]:
    prof_a = np.radians(ang_use)
    du_g = np.array([math.cos(prof_a), math.sin(prof_a)]); nv_g = np.array([-math.sin(prof_a), math.cos(prof_a)])
    UU, VV = np.meshgrid(np.linspace(-3,3,31), np.linspace(-12,12,241))
    prof = samp_mm(cxg+UU*du_g[0]+VV*nv_g[0], cyg+UU*du_g[1]+VV*nv_g[1]).mean(axis=1)
    # detrend with moving average of 7mm (71 samples)
    tr = np.convolve(prof, np.ones(71)/71, mode='same')
    hp = (prof - tr)[40:-40]
    F = np.abs(np.fft.rfft(hp*np.hanning(len(hp)), n=16384))
    freqs = np.fft.rfftfreq(16384, d=0.1)
    band = (freqs > 0.12) & (freqs < 0.80)
    Fb = F.copy(); Fb[~band] = 0
    # top 5 peaks separated in frequency by >=0.05
    idx_sorted = np.argsort(-Fb)
    tops = []
    for ii in idx_sorted:
        f_ = freqs[ii]
        if all(abs(f_-t[0]) > 0.05 for t in tops):
            tops.append((round(float(f_),4), round(float(1/f_),3), round(float(Fb[ii]),1)))
        if len(tops) >= 5: break
    print(f"Grey patch ({cxg},{cyg}) top spectral peaks (freq, pitch_mm, amp):", tops)

# Also angle of grey stripes via Radon variance of normal profile at angle alpha using clean patch (105,88) with u averaged over [-3,3] and v [-10,10] -> variance of mean profile (aligned lines give max variance):
best_gr = None
for alpha in np.linspace(133.0, 137.0, 401):
    a = math.radians(alpha)
    du_g = np.array([math.cos(a), math.sin(a)]); nv_g = np.array([-math.sin(a), math.cos(a)])
    UU, VV = np.meshgrid(np.linspace(-3,3,25), np.linspace(-10,10,201))
    prof = samp_mm(105.0+UU*du_g[0]+VV*nv_g[0], 88.0+UU*du_g[1]+VV*nv_g[1]).mean(axis=1)
    var = float(np.var(prof))
    if best_gr is None or var > best_gr[0]:
        best_gr = (var, alpha)
print("Grey Radon variance max angle (deg):", round(best_gr[1], 3))

# Grey leftmost stripe boundary & extents via directional persistence mask for grey ridges:
# Grey ridge point = local minimum across normal OR simply pixels darker than local bg by >=5 with along-slot neighbors within +4 intensity:
def box_mean(A, r):
    k = 2*r+1
    P = np.pad(A, ((r,r+1),(r,r+1)), mode='edge')
    cs = P.cumsum(axis=0).cumsum(axis=1)
    return (cs[k:,k:]-cs[:-k,k:]-cs[k:,:-k]+cs[:-k,:-k])/(k*k)
bg = box_mean(I0, 20)  # +-4mm box
resid = bg - I0
grey_mask = (resid > 5.0) & (I0 > 178) & (I_p1 < I0 + 6.0) & (I_m1 < I0 + 6.0) & (I_p2 < I0 + 9.0) & (I_m2 < I0 + 9.0)
# exclude perimeter groove straight lines by masking pixels within 1.4mm of known horizontal/vertical groove lines:
for gx_line in [5.30, 10.51, 175.03, 177.77]:
    grey_mask &= np.abs(XX - gx_line) > 1.4
for gy_line in [14.52, 19.75, 110.50, 115.73, 120.45]:
    grey_mask &= np.abs(YY - gy_line) > 1.4
# exclude washers, screws, logo, black slots (dilated 2mm), and X < 66
grey_mask &= (XX > 66)
for wx, wy in washer_mm:
    grey_mask &= ((XX-wx)**2 + (YY-wy)**2 > 8.0**2)
for sx_p, sy_p in [(303.97,181.61),(796.88,213.46),(1042.33,238.94),(235.81,627.55),(858.43,679.65),(1041.76,708.26)]:
    q = apply_H(Hb, (sx_p, sy_p))
    grey_mask &= ((XX-q[0])**2 + (YY-q[1])**2 > 6.0**2)
grey_mask &= ~((XX > 129) & (XX < 158) & (YY > 45) & (YY < 87))
# exclude black slots dilated by 2.5mm (12 grid steps):
ds = (I0 < 150) & (XX > 145)
dil = ds.copy()
for dy in range(-13, 14, 3):
    for dx in range(-13, 14, 3):
        dil |= np.roll(np.roll(ds, dy, axis=0), dx, axis=1)
grey_mask &= ~dil

# Density filter: local count in +-2mm window >= 25 to drop sparse remnants
cnt = box_mean(grey_mask.astype(float), 10) * (21*21)
grey_mask &= cnt >= 25
pts_g = np.column_stack([XX[grey_mask], YY[grey_mask]])
print("Clean grey stripe pixels count:", len(pts_g))
if len(pts_g):
    print("Grey pixels X range:", pts_g[:,0].min(), pts_g[:,0].max(), "Y range:", pts_g[:,1].min(), pts_g[:,1].max())

# Convex hull in (u,v) aligned to ang_use:
a_u = math.radians(ang_use)
du_f = np.array([math.cos(a_u), math.sin(a_u)]); nv_f = np.array([-math.sin(a_u), math.cos(a_u)])
u_g = pts_g[:,0]*du_f[0] + pts_g[:,1]*du_f[1]
v_g = pts_g[:,0]*nv_f[0] + pts_g[:,1]*nv_f[1]

def convex_hull_pts(pts):
    P = sorted(set((round(float(x),3), round(float(y),3)) for x,y in pts))
    if len(P) < 3: return P
    def cr(o,a,b): return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lo = []
    for p in P:
        while len(lo)>=2 and cr(lo[-2],lo[-1],p) <= 0: lo.pop()
        lo.append(p)
    up = []
    for p in reversed(P):
        while len(up)>=2 and cr(up[-2],up[-1],p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]

def rdp(pts, eps):
    if len(pts) < 3: return pts
    x0,y0 = pts[0]; x1,y1 = pts[-1]
    dx, dy = x1-x0, y1-y0
    L = math.hypot(dx,dy)
    dmax, imax = -1, 0
    for i in range(1, len(pts)-1):
        d = math.hypot(pts[i][0]-x0, pts[i][1]-y0) if L<1e-9 else abs(dy*pts[i][0]-dx*pts[i][1]+x1*y0-y1*x0)/L
        if d > dmax: dmax, imax = d, i
    if dmax > eps:
        return rdp(pts[:imax+1], eps)[:-1] + rdp(pts[imax:], eps)
    return [pts[0], pts[-1]]

uv_g = np.column_stack([u_g, v_g])
hull_g = convex_hull_pts(uv_g[::2])
hull_gs = rdp(hull_g + [hull_g[0]], 1.2)[:-1]
poly_g = [(round(float(uu*du_f[0]+vv*nv_f[0]),2), round(float(uu*du_f[1]+vv*nv_f[1]),2)) for uu,vv in hull_gs]
print("Clean grey emboss polygon (mm):", poly_g)
edges_g = []
for i in range(len(poly_g)):
    p1, p2 = poly_g[i], poly_g[(i+1)%len(poly_g)]
    Le = math.hypot(p2[0]-p1[0], p2[1]-p1[1])
    an = math.degrees(math.atan2(p2[1]-p1[1], p2[0]-p1[0])) % 180
    edges_g.append({"p1": list(p1), "p2": list(p2), "length": round(Le,2), "angle_deg": round(an,2)})
print("Grey polygon edges > 8mm:")
for e in edges_g:
    if e["length"] > 8: print(" ", e)

json.dump({
    "slots": comps, "slot_ang_pca_mean": ang_use, "slot_pitch_normal_median": round(float(np.median(pitches_s)),3) if len(pitches_s) else 3.45,
    "grey_radon_ang": round(best_gr[1],3), "grey_poly": poly_g, "grey_edges": edges_g,
}, open(f"{TRACE}/ext_bp_pattern_results.json", "w"), indent=2)
print("Saved ext_bp_pattern_results.json")
