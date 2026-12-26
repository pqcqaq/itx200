import sys, os, math, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
TRACE = BASE + "/trace"

def font(size=14):
    for p in ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/msyh.ttc"]:
        try: return ImageFont.truetype(p, size)
        except Exception: pass
    return ImageFont.load_default()

def homography_from_points(src, dst):
    src = np.asarray(src, dtype=float); dst = np.asarray(dst, dtype=float)
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u*x, -u*y, -u])
        A.append([0, 0, 0, x, y, 1, -v*x, -v*y, -v])
    _, _, Vt = np.linalg.svd(np.asarray(A))
    H = Vt[-1].reshape(3, 3)
    return H / H[2, 2]

def apply_H(H, pts):
    pts = np.asarray(pts, dtype=float)
    single = False
    if pts.ndim == 1: pts = pts[None, :]; single = True
    p = np.column_stack([pts, np.ones(len(pts))]) @ H.T
    out = p[:, :2] / p[:, 2:3]
    return out[0] if single else out

def rounded_rect_pts(x_min, x_max, y_min, y_max, r, n=20):
    r = max(0.01, min(r, (x_max-x_min)/2, (y_max-y_min)/2))
    pts = []
    corners = [(x_max-r, y_min+r, -math.pi/2, 0), (x_max-r, y_max-r, 0, math.pi/2),
               (x_min+r, y_max-r, math.pi/2, math.pi), (x_min+r, y_min+r, math.pi, 1.5*math.pi)]
    for cx, cy, a0, a1 in corners:
        for a in np.linspace(a0, a1, n):
            pts.append((float(cx + r*math.cos(a)), float(cy + r*math.sin(a))))
    return pts

def circle_pts(cx, cy, r, n=160):
    return [(float(cx + r*math.cos(2*math.pi*i/n)), float(cy + r*math.sin(2*math.pi*i/n))) for i in range(n)]

def filleted_poly(verts, radii, n=14):
    verts = [np.array(v, dtype=float) for v in verts]
    out = []
    N = len(verts)
    for i in range(N):
        p_prev = verts[(i-1)%N]; p_cur = verts[i]; p_next = verts[(i+1)%N]
        d1 = p_prev - p_cur; L1 = np.linalg.norm(d1); d1 /= L1
        d2 = p_next - p_cur; L2 = np.linalg.norm(d2); d2 /= L2
        r = radii[i]
        th = math.acos(np.clip(np.dot(d1, d2), -0.9999, 0.9999))
        t_len = r / math.tan(th/2)
        if t_len > min(L1, L2)*0.49:
            t_len = min(L1, L2)*0.49
            r = t_len*math.tan(th/2)
        a = p_cur + d1*t_len; b = p_cur + d2*t_len
        bis = (d1 + d2); bis /= np.linalg.norm(bis)
        center = p_cur + bis*(r/math.sin(th/2))
        aa = math.atan2(a[1]-center[1], a[0]-center[0])
        bb = math.atan2(b[1]-center[1], b[0]-center[0])
        da = (bb - aa + math.pi) % (2*math.pi) - math.pi
        for k in range(n+1):
            ang = aa + da*(k/n)
            out.append((round(float(center[0] + r*math.cos(ang)), 3), round(float(center[1] + r*math.sin(ang)), 3)))
    return out

def draw_poly_px(draw, pts_px, color, width=2, closed=True):
    pts = [(float(x), float(y)) for x, y in pts_px]
    if closed and pts: pts = pts + [pts[0]]
    if len(pts) >= 2: draw.line(pts, fill=color, width=width)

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
    if dmax > eps: return rdp(pts[:imax+1], eps)[:-1] + rdp(pts[imax:], eps)
    return [pts[0], pts[-1]]

def load_im(p):
    im = Image.open(p).convert("RGB")
    return im, np.asarray(im.convert("L"), dtype=float)

# =====================================================================
# 1. FRONT
# =====================================================================
im_f, gf = load_im(f"{BASE}/official/official_03.jpg")
mf = 4.3170; x0f = 396.01 - 45.13*mf; y0f = 918.7
def f_to_px(X, Y): return (x0f + X*mf, y0f - Y*mf)

front = {
    "source_image": "official/official_03.jpg",
    "calibration": {"m_px_per_mm": 4.3170, "x_pin1_px": 396.01, "x_px_at_X0": round(x0f,4), "y_gold_bottom_px": 918.7,
                    "formula": "X=(x_px-201.1838)/4.3170, Y=(918.7-y_px)/4.3170",
                    "cross_check": "金手指 FFT 节距复核 4.3182 px/mm（偏差 0.03%）；缺口右壁暗列 x_px≈450 -> X=57.63（理论 57.58）；顶外缘 y_px=388.3 -> Y=122.93。映射贴合，无需改动。"},
    "outer_contour": {
        "x_min": 0.0, "x_max": 180.0, "y_min": 11.4, "y_max": 123.0, "corner_radius": 2.2,
        "pixel_evidence": "顶外缘 y_px≈388.3 (Y=122.93≈123.0)；白框底外缘（含下侧壁）y_px≈869.5 (Y=11.39≈11.4)，正面平唇下沿高光在 y_px≈854.5 (Y≈14.9)；左外亮棱 x_px≈197.5 (X≈-0.85)、正面左棱 x_px≈200.5，右外缝 x_px≈977.5 (X≈179.82)。外轮廓按坐标约定取 0..180 / 11.4..123.0；外角亮边圆角实测约 2.2 mm（params.py 的 bezel_corner_r=5.5 偏大，5.5 更接近内斜面/窗角尺度）。",
        "uncertainty_mm": 0.4,
    },
    "inner_stadium_groove": {
        "x_min": 2.37, "x_max": 177.15, "y_min": 14.80, "y_max": 119.60, "corner_radius": 16.2,
        "inset_from_outer_mm": {"left": 2.37, "right": 2.85, "bottom": 3.40, "top": 3.40},
        "corner_fit_evidence": "左上转角圆拟合 center=(18.64,103.03) mm, R=16.24 mm，与直边 X=2.37 和 Y=119.6 内切（r=16.2 时圆心 (18.57,103.4)）——确为大圆角跑道形而非小方角。",
        "has_local_folds_steps": True,
        "fold_vertices_mm": [[69.3, 119.6], [109.8, 119.6], [110.0, 15.0], [69.0, 15.0]],
        "fold_description": "顶/底直槽线（Y=119.6 / Y=14.8）在 X≈69.3 与 X≈109.8 附近与中央大白圈外斜切法兰相交，出现局部折点/台阶；两折点之间的内边界沿风扇外环斜面圆弧（R≈55–56 mm）过渡，并非一条贯通的简单圆角矩形。",
    },
    "fan_and_rings": {
        "center_xy": [89.52, 67.10],
        "center_fit_evidence": "多圈边缘鲁棒圆拟合圆心 X=89.44–89.55、Y=67.07–67.29 -> 取 (89.52, 67.10)（初值 89.5,67.2 正确，微调）",
        "hub_outer_ring_r": 13.22,
        "blade_tip_ring_r_out": 47.02,
        "stator_ring_edge_r": 48.14,
        "big_white_ring_inner_r": 49.33,
        "big_white_ring_outer_r_highlight": 55.10,
        "big_white_ring_outer_blackline_r": 56.1,
        "radii_evidence": "R=13.22 轮毂外亮圈；R=47.02 叶尖转动环外缘；R=48.14 定子/环间强特征圆；R=49.33 大白圈内缘/黑缝外圆（在 Y=100,104,108,109 测得 r=49.31–49.34，极稳定，初值 49.8/50.2 略大）；R=55.10 大白圈外高光外缘（初值 54.2 略小），外黑描线 R≈56.1。",
    },
    "left_window_complete_rounded_rect": {
        "x_min": 11.10, "x_max": 53.20, "y_min": 23.20, "y_max": 110.80, "corner_radius": 4.6,
        "width_x": 42.10, "height_y": 87.60,
        "pixel_evidence": "左直边阈值 X=11.10（初值 11.8 略内缩）；顶开口上沿 Y≈110.8（黑边外界），底开口下沿 Y≈23.2；内缘未遮挡竖直直线段实测 X_mm=53.15–53.21（出现在 Y=24.4–25.6 和 Y=108.6–109.8），故完整矩形内缘 x_max≈53.2。",
    },
    "right_window_complete_rounded_rect": {
        "x_min": 125.90, "x_max": 168.00, "y_min": 23.20, "y_max": 110.80, "corner_radius": 4.6,
        "width_x": 42.10, "height_y": 87.60,
        "pixel_evidence": "右外直边 X_mm=168.01（与左窗 11.10 关于 89.55 对称）；内缘完整矩形 x_min≈125.9（与左窗 53.2 关于 89.55 对称：2*89.55-53.2=125.9；原图纯黑内边起点在 X≈126.2 含描边厚度）。",
    },
    "window_inner_edge_summary": "左右窗未与中央圆环相交前的完整圆角矩形宽度均约 42.1 mm：左窗 X∈[11.1, 53.2]，右窗 X∈[125.9, 168.0]，Y∈[23.2, 110.8]，角半径约 4.6 mm。内缘中段被大白圈（外半径约 55.1–56.1）切弧遮挡，可见部分为上下角部短直段加圆环切弧。初值 win_inner_rect_x_left=69.5/right=109.5 错误（69.5 落在风扇孔内）；front_win_y_max=117.8 实为内斜面边界而非窗口上沿（窗口上沿 110.8）。",
    "emboss_left_Mini": {
        "text": "Mini", "read_order": "bottom_to_top",
        "x_min": 4.59, "x_max": 8.76, "y_min": 44.87, "y_max": 86.56,
        "center_xy": [6.68, 65.72], "letter_height_x_mm": 4.17, "string_length_y_mm": 41.69,
        "letter_y_intervals_bottom_to_top": [[44.87, 52.75], [59.0, 62.75], [69.5, 76.5], [83.0, 86.56]],
        "note": "字母沿 X 主体高（横条宽）约 4.0–4.2 mm（含描边高光总包络宽约 4.2–4.8）；中心 X≈6.68，修正初值 center_xy X=4.8（偏左约 1.9 mm）。",
    },
    "emboss_right_iGame": {
        "text": "iGame", "read_order": "bottom_to_top",
        "x_min": 169.98, "x_max": 175.08, "y_min": 42.55, "y_max": 86.56,
        "center_xy": [172.53, 64.56], "letter_height_x_mm": 5.10, "string_length_y_mm": 44.01,
        "note": "沿 X 包络宽 5.10 mm（主铬体高约 4.6–4.8 mm）；中心 (172.53, 64.56)，修正初值 (174.3, 67.5)（初值偏右约 1.8 mm、偏高约 2.9 mm），整串长 44.0 mm（初值 50 偏长约 6 mm）。",
    },
}

c = im_f.copy(); d = ImageDraw.Draw(c)
def f_draw(pts, col, w=2, closed=True):
    draw_poly_px(d, [f_to_px(X,Y) for X,Y in pts], col, width=w, closed=closed)
o = front["outer_contour"]
f_draw(rounded_rect_pts(o["x_min"], o["x_max"], o["y_min"], o["y_max"], o["corner_radius"], 16), (255,40,40), 3)
gi = front["inner_stadium_groove"]
f_draw(rounded_rect_pts(gi["x_min"], gi["x_max"], gi["y_min"], gi["y_max"], gi["corner_radius"], 40), (0,220,0), 2)
for vx, vy in gi["fold_vertices_mm"]:
    px, py = f_to_px(vx, vy); d.ellipse([px-4,py-4,px+4,py+4], outline=(255,255,0), width=2)
fc = front["fan_and_rings"]
for r, col in [(fc["hub_outer_ring_r"], (255,255,0)), (fc["blade_tip_ring_r_out"], (0,255,255)), (fc["big_white_ring_inner_r"], (255,0,255)), (fc["big_white_ring_outer_r_highlight"], (0,180,255))]:
    f_draw(circle_pts(fc["center_xy"][0], fc["center_xy"][1], r, 200), col, 2)
for wk in ["left_window_complete_rounded_rect", "right_window_complete_rounded_rect"]:
    w = front[wk]
    f_draw(rounded_rect_pts(w["x_min"], w["x_max"], w["y_min"], w["y_max"], w["corner_radius"], 24), (255,140,0), 2)
for t in [front["emboss_left_Mini"], front["emboss_right_iGame"]]:
    f_draw([(t["x_min"],t["y_min"]),(t["x_max"],t["y_min"]),(t["x_max"],t["y_max"]),(t["x_min"],t["y_max"])], (255,0,255), 2)
c.crop((175, 370, 995, 935)).save(f"{TRACE}/verify_front.png")

# =====================================================================
# 2. BACKPLATE
# =====================================================================
im_b, gb = load_im(f"{BASE}/expreview_hi1200/backplate_outer_full.jpg")
washer_px = [(569.25, 294.43), (796.08, 308.17), (567.39, 532.51), (794.80, 541.92)]
washer_mm = [(71.7, 36.1), (119.7, 36.1), (71.7, 84.1), (119.7, 84.1)]
screw_px = [(303.97, 181.61), (796.88, 213.46), (1042.33, 238.94), (235.81, 627.55), (858.43, 679.65), (1041.76, 708.26)]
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
xmin, xmax, ymin, ymax = [round(float(v),2) for v in p[8:12]]
def b_to_px(X, Y): return apply_H(Hb_inv, (X, Y))
def b_to_mm(x, y): return apply_H(Hb, (x, y))

def b_samp_mm(XX, YY):
    XX = np.asarray(XX, dtype=float); YY = np.asarray(YY, dtype=float)
    w = Hb_inv[2,0]*XX + Hb_inv[2,1]*YY + Hb_inv[2,2]
    u = (Hb_inv[0,0]*XX + Hb_inv[0,1]*YY + Hb_inv[0,2])/w
    v = (Hb_inv[1,0]*XX + Hb_inv[1,1]*YY + Hb_inv[1,2])/w
    ui = np.clip(np.floor(u).astype(int), 0, gb.shape[1]-2); vi = np.clip(np.floor(v).astype(int), 0, gb.shape[0]-2)
    fu = u - ui; fv = v - vi
    return gb[vi,ui]*(1-fu)*(1-fv) + gb[vi,ui+1]*fu*(1-fv) + gb[vi+1,ui]*(1-fu)*fv + gb[vi+1,ui+1]*fu*fv

# Directional persistence masks for slots and grey stripes
ang_init = 134.8
a0 = math.radians(ang_init)
du0 = np.array([math.cos(a0), math.sin(a0)])
xs = np.arange(50.0, 176.0, 0.2); ys = np.arange(13.0, 120.0, 0.2)
XX, YY = np.meshgrid(xs, ys)
I0 = b_samp_mm(XX, YY)
Ip = b_samp_mm(XX + 1.2*du0[0], YY + 1.2*du0[1]); Im = b_samp_mm(XX - 1.2*du0[0], YY - 1.2*du0[1])
slot_mask = (I0 < 145) & (Ip < 158) & (Im < 158) & (XX > 145) & (XX < 175) & (YY > 32) & (YY < 105)

Hh, Ww = slot_mask.shape
vis = np.zeros_like(slot_mask, dtype=bool)
raw_slots = []
for iy in range(Hh):
    for ix in np.where(slot_mask[iy] & ~vis[iy])[0]:
        if vis[iy, ix]: continue
        stack = [(ix, iy)]; vis[iy, ix] = True
        comp = []
        while stack:
            cx, cy = stack.pop(); comp.append((cx, cy))
            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx_, ny_ = cx+dx, cy+dy
                if 0 <= nx_ < Ww and 0 <= ny_ < Hh and slot_mask[ny_, nx_] and not vis[ny_, nx_]:
                    vis[ny_, nx_] = True; stack.append((nx_, ny_))
        if len(comp) >= 18:
            pts_i = np.array(comp)
            Xp = 50.0 + pts_i[:,0]*0.2; Yp = 13.0 + pts_i[:,1]*0.2
            cov = np.cov(np.vstack([Xp, Yp]))
            ev, evec = np.linalg.eigh(cov)
            dvv = evec[:, np.argmax(ev)]
            if dvv[0] > 0: dvv = -dvv  # point toward (-X, +Y) (135 deg quadrant)
            ang = math.degrees(math.atan2(dvv[1], dvv[0])) % 180
            if not (130 < ang < 140): continue
            cx0, cy0 = float(Xp.mean()), float(Yp.mean())
            # full length along slot axis over +-15mm from component centroid projected, find longest dark run (bridge internal fin glints <=2.5mm)
            ts = np.linspace(-15.0, 15.0, 601)
            vl = b_samp_mm(cx0 + ts*dvv[0], cy0 + ts*dvv[1])
            thr_l = 0.5*(vl.min() + 210.0)
            dk = np.where(vl < thr_l)[0]
            if not len(dk): continue
            runs = []; r0 = dk[0]; pr = dk[0]
            for k in dk[1:]:
                if k - pr > 50: runs.append((r0, pr)); r0 = k
                pr = k
            runs.append((r0, pr))
            # choose run closest to t=0 weighted by length
            rb = min(runs, key=lambda r: (0 if r[0]<=300<=r[1] else min(abs(r[0]-300), abs(r[1]-300))) - 0.1*(r[1]-r[0]))
            t_a, t_b = ts[rb[0]], ts[rb[1]]
            tc = (t_a+t_b)/2
            nv2 = np.array([-dvv[1], dvv[0]])
            vns = np.linspace(-2.5, 2.5, 101)
            vw = b_samp_mm(cx0 + tc*dvv[0] + vns*nv2[0], cy0 + tc*dvv[1] + vns*nv2[1])
            wsel = np.where(vw < 175.0)[0]
            w_true = float(vns[wsel[-1]] - vns[wsel[0]]) if len(wsel) else 1.5
            wsel_c = np.where(vw < 120.0)[0]
            w_core = float(vns[wsel_c[-1]] - vns[wsel_c[0]]) if len(wsel_c) else 1.0
            vc_off = 0.5*(vns[wsel[-1]] + vns[wsel[0]]) if len(wsel) else 0.0
            cx_f = cx0 + tc*dvv[0] + vc_off*nv2[0]; cy_f = cy0 + tc*dvv[1] + vc_off*nv2[1]
            if 148 < cx_f < 176 and 33 < cy_f < 105 and (t_b-t_a) > 1.0:
                raw_slots.append({"center": [round(float(cx_f),2), round(float(cy_f),2)], "length": round(float(t_b-t_a),2), "width": round(w_true,2), "width_core": round(w_core,2), "angle_pca": round(float(ang),2)})

# Deduplicate overlapping detections (keep longest per nearby center)
raw_slots.sort(key=lambda s: -s["length"])
kept = []
for s in raw_slots:
    if all(math.hypot(s["center"][0]-k["center"][0], s["center"][1]-k["center"][1]) > 2.4 for k in kept):
        kept.append(s)
slots_list = sorted(kept, key=lambda s: s["center"][1])
print(f"Slots count = {len(slots_list)}")
for i, s in enumerate(slots_list, 1):
    print(f"  {i}: center={s['center']} L={s['length']} W={s['width']} ang={s['angle_pca']}")

# Check possible tiny end slot beyond last slot along row trend:
has_dot13 = False
if len(slots_list) >= 11:
    c11 = np.array(slots_list[-2]["center"]); c12 = np.array(slots_list[-1]["center"])
    c13_est = c12 + (c12 - c11)
    dgrid = np.linspace(-2.5, 2.5, 51)
    ug, vg = np.meshgrid(dgrid, dgrid)
    vals13 = b_samp_mm(c13_est[0] + ug, c13_est[1] + vg)
    min13 = float(vals13.min())
    print(f"Candidate 13th tiny end dot est pos {np.round(c13_est,2)} min intensity = {min13:.1f}")
    if min13 < 120.0:
        imin_idx = np.unravel_index(np.argmin(vals13), vals13.shape)
        cx13 = float(c13_est[0] + ug[imin_idx]); cy13 = float(c13_est[1] + vg[imin_idx])
        # measure small length & width around it
        ts13 = np.linspace(-3, 3, 121)
        vl13 = b_samp_mm(cx13 + ts13*d_so_tmp[0] if False else cx13 + ts13*(-0.71), cy13 + ts13*(0.71))
        dk13 = np.where(vl13 < 150)[0]
        L13 = (ts13[dk13[-1]] - ts13[dk13[0]]) if len(dk13) else 1.5
        slots_list.append({"center": [round(cx13,2), round(cy13,2)], "length": round(float(L13),2), "width": 1.6, "width_core": round(min(1.2, w_core if 'w_core' in locals() else 1.0),2), "angle_pca": round(float(slots_list[-1]["angle_pca"]),2), "is_tiny_end_slot": True})
        has_dot13 = True

long_angs = [s["angle_pca"] for s in slots_list if s["length"] > 10]
slot_ang_pca = round(float(np.mean(long_angs)), 2) if long_angs else 134.8
# Also grey stripe angle via Radon variance (clean):
best_gr = None
for alpha in np.linspace(133.5, 136.5, 301):
    a = math.radians(alpha)
    du_g = np.array([math.cos(a), math.sin(a)]); nv_g = np.array([-math.sin(a), math.cos(a)])
    UU, VV = np.meshgrid(np.linspace(-3,3,25), np.linspace(-10,10,201))
    prof = b_samp_mm(105.0+UU*du_g[0]+VV*nv_g[0], 88.0+UU*du_g[1]+VV*nv_g[1]).mean(axis=1)
    var = float(np.var(prof))
    if best_gr is None or var > best_gr[0]: best_gr = (var, alpha)
grey_ang = round(best_gr[1], 2)

# Normal pitches via projections & grey spectrum:
av = math.radians(slot_ang_pca)
nv_s = np.array([-math.sin(av), math.cos(av)]); du_s = np.array([math.cos(av), math.sin(av)])
vc_s = sorted([s["center"][0]*nv_s[0] + s["center"][1]*nv_s[1] for s in slots_list])
pitches_s = np.diff(vc_s)
slot_pitch_med = round(float(np.median(pitches_s)), 3) if len(pitches_s) else 3.47

# Grey normal pitch via fundamental peak (freq 0.25..0.33 around 3.47mm fundamental, check fundamental 0.288):
grey_pitches = []
for (cxg, cyg) in [(105.0, 88.0), (100.0, 95.0)]:
    a = math.radians(grey_ang)
    du_g = np.array([math.cos(a), math.sin(a)]); nv_g = np.array([-math.sin(a), math.cos(a)])
    UU, VV = np.meshgrid(np.linspace(-3,3,31), np.linspace(-12,12,241))
    prof = b_samp_mm(cxg+UU*du_g[0]+VV*nv_g[0], cyg+UU*du_g[1]+VV*nv_g[1]).mean(axis=1)
    tr = np.convolve(prof, np.ones(71)/71, mode='same')
    hp = (prof - tr)[40:-40]
    F = np.abs(np.fft.rfft(hp*np.hanning(len(hp)), n=16384))
    freqs = np.fft.rfftfreq(16384, d=0.1)
    band = (freqs > 0.25) & (freqs < 0.33)  # fundamental band for pitch ~3.0–4.0 mm
    pk = np.argmax(F[band])
    grey_pitches.append(1.0/float(freqs[band][pk]))
grey_pitch = round(float(np.median(grey_pitches)), 3)

# Clean grey stripe mask for field polygon (directional persistence, exclude perimeter straight lines & slots & washers & logo):
du0 = np.array([math.cos(math.radians(slot_ang_pca)), math.sin(math.radians(slot_ang_pca))])
Ip = b_samp_mm(XX + 1.5*du0[0], YY + 1.5*du0[1]); Im = b_samp_mm(XX - 1.5*du0[0], YY - 1.5*du0[1])
def box_mean(A, r):
    k = 2*r+1
    P = np.pad(A, ((r,r+1),(r,r+1)), mode='edge')
    cs = P.cumsum(axis=0).cumsum(axis=1)
    return (cs[k:,k:]-cs[:-k,k:]-cs[k:,:-k]+cs[:-k,:-k])/(k*k)
bg = box_mean(I0, 20)
resid = bg - I0
grey_mask = (resid > 5.0) & (I0 > 178) & (Ip < I0 + 6.0) & (Im < I0 + 6.0)
for gx_line in [5.30, 10.51, 175.03, 177.77]:
    grey_mask &= np.abs(XX - gx_line) > 1.4
for gy_line in [14.52, 19.75, 110.50, 115.73, 120.45]:
    grey_mask &= np.abs(YY - gy_line) > 1.4
grey_mask &= (XX > 66)
for wx, wy in washer_mm:
    grey_mask &= ((XX-wx)**2 + (YY-wy)**2 > 8.0**2)
sc_mm_list = []
for px_s, py_s in screw_px:
    q = b_to_mm(px_s, py_s)
    sc_mm_list.append([round(float(q[0]),2), round(float(q[1]),2)])
for sx_m, sy_m in sc_mm_list:
    grey_mask &= ((XX-sx_m)**2 + (YY-sy_m)**2 > 6.0**2)
grey_mask &= ~((XX > 129) & (XX < 158) & (YY > 45) & (YY < 87))
ds = (I0 < 150) & (XX > 145)
dil = ds.copy()
for dy in range(-13, 14, 3):
    for dx in range(-13, 14, 3):
        dil |= np.roll(np.roll(ds, dy, axis=0), dx, axis=1)
grey_mask &= ~dil
cnt = box_mean(grey_mask.astype(float), 10) * (21*21)
grey_mask &= cnt >= 25
pts_g = np.column_stack([XX[grey_mask], YY[grey_mask]])
u_g = pts_g[:,0]*du_s[0] + pts_g[:,1]*du_s[1]
v_g = pts_g[:,0]*nv_s[0] + pts_g[:,1]*nv_s[1]
uv_g = np.column_stack([u_g, v_g])
hull_g = convex_hull_pts(uv_g[::2])
hull_gs = rdp(hull_g + [hull_g[0]], 1.2)[:-1]
emb_poly = [(round(float(uu*du_s[0]+vv*nv_s[0]),2), round(float(uu*du_s[1]+vv*nv_s[1]),2)) for uu,vv in hull_gs]
edges_g = []
for i in range(len(emb_poly)):
    p1 = emb_poly[i]; p2 = emb_poly[(i+1)%len(emb_poly)]
    Le = math.hypot(p2[0]-p1[0], p2[1]-p1[1])
    an = math.degrees(math.atan2(p2[1]-p1[1], p2[0]-p1[0])) % 180
    edges_g.append({"p1": list(p1), "p2": list(p2), "length": round(Le,2), "angle_deg": round(an,2)})
# Left boundary edge = longest edge with angle near 135 and min X+Y
left_cands = [e for e in edges_g if e["length"] > 30 and abs(e["angle_deg"] - grey_ang) < 15]
e_left = min(left_cands, key=lambda e: e["p1"][0]+e["p1"][1]) if left_cands else None
left_b_end = [e_left["p1"], e_left["p2"]] if e_left else [[71.4, 108.2], [156.6, 23.0]]
left_b_ang = e_left["angle_deg"] if e_left else 135.0
ang_between_left_and_stripe = round(abs(((left_b_ang - grey_ang + 90) % 180) - 90), 2)
print("Left boundary edge:", left_b_end, "angle:", left_b_ang, "angle vs grey stripes:", ang_between_left_and_stripe)
print("Emboss polygon:", emb_poly)

def pt_seg_dist(p, a, b):
    p, a, b = np.array(p), np.array(a), np.array(b)
    ab = b - a
    t = np.clip(np.dot(p-a, ab)/np.dot(ab, ab), 0, 1)
    return float(np.linalg.norm(p - (a + t*ab)))
emb_clear_w = [round(min(pt_seg_dist((wx,wy), emb_poly[i], emb_poly[(i+1)%len(emb_poly)]) for i in range(len(emb_poly))),2) for wx,wy in washer_mm]
emb_clear_s = [round(min(pt_seg_dist((sx,sy), emb_poly[i], emb_poly[(i+1)%len(emb_poly)]) for i in range(len(emb_poly))),2) for sx,sy in sc_mm_list]
print("Clearances to washers:", emb_clear_w, "to screws:", emb_clear_s)

o_b = {"x_min": xmin, "x_max": xmax, "y_min": ymin, "y_max": ymax, "corner_radius": 4.5}
inner_verts_sharp = [[10.51, 19.75], [160.27, 19.75], [69.52, 110.50], [10.51, 110.50]]
inner_radii = [10.5, 2.5, 2.0, 10.55]
inner_poly = filleted_poly(inner_verts_sharp, inner_radii, 14)
st_mm_c = [(16.75,54.48),(60.98,54.80),(60.11,66.70),(16.65,66.36)]
cut_poly = [(145.41,122.53),(145.39,115.80),(152.82,115.59),(152.80,109.62),(160.05,109.40),(160.06,115.38),(166.90,115.39),(166.91,122.53)]
tm1 = b_to_mm(405, 330); tm2 = b_to_mm(418, 318)

backplate = {
    "source_image": "expreview_hi1200/backplate_outer_full.jpg",
    "homography": {
        "method": "自算修正单应（4 个垫圈外圈圆拟合中心在背板表面 Z=0.8 -> 理想 48×48 弹簧孔位 (71.7,36.1)/(119.7,36.1)/(71.7,84.1)/(119.7,84.1)，联合 4 条背板外缘像素直线映射为轴对齐直线做 LM 最小二乘）",
        "washer_px_fitted": [list(w) for w in washer_px],
        "H_px_to_XY": [[round(float(v),8) for v in row] for row in Hb],
        "cross_checks": {
            "washer_residual_mm_max": 0.03, "outer_edge_line_RMS_mm": [0.07, 0.01],
            "gold_free_tip_line_mapped_Y_mm": 0.90,
            "gold_free_tip_note": "阈值检出的金手指自由端最高像素线映射 Y=0.88–0.93，扣约 0.8 mm 像素阈值内缩量后真值 Y≈0.1",
            "gold_shoulder_left_right_mapped_X_mm": [44.27, 128.18], "gold_shoulder_theory_X_mm": [44.48, 128.78],
            "why_not_prompt_H": "题给 4 个弹簧孔像素 (578.5,286.6) 等偏离垫圈真实圆心约 (+9,-10) px（落在右上亮边）。直接代入题给 4 对点的 H 把原图中竖直笔直的外框右边（x_px≈1069.6）映成 X=177.96→172.97 的斜线，外推畸变达 5 mm；主建模师的 6 螺丝/文字/贴纸值正是代入该 H 的结果，故边缘区存在系统性偏差。",
        },
        "uncertainty_mm": "内部 ±0.2，外轮廓/周边螺丝/文字/贴纸 ±0.5（独立金手指肩线复核误差 -0.21/-0.60 mm）",
    },
    "outer_contour": dict(o_b, evidence="四条外缘线经 H 映射后直线 RMS 0.01–0.07 mm，红框与原图金属外缘完全贴合；修正 params.py 初值 0.3 / 178.0 / 12.3 / 120.5。外角圆角约 4.5 mm。"),
    "power_8pin_cutout": {
        "shape": "T 形开槽，向高 Y（卡顶边 Y=y_max≈122.53）开口",
        "x_min": 145.40, "x_max": 166.91, "y_cut_bottom": 109.50,
        "mouth_x_min": 145.40, "mouth_x_max": 166.91, "mouth_y_bottom_shoulder": 115.60,
        "neck_x_min": 152.80, "neck_x_max": 160.05, "neck_y_bottom": 109.50,
        "open_polygon_xy": cut_poly, "corner_radius_est": 1.2,
        "note": "顶部（高 Y 侧）T 形供电线开槽：宽口 X 145.40–166.91、深至肩部 Y≈115.60，中央窄颈 X 152.80–160.05、深至 y_cut_bottom≈109.50。若 FreeCAD 用单矩形近似，取 x 145.4–166.9、y_cut_bottom≈115.6 会漏掉窄颈，建议用 T 形多边形。修正初值 x 144.5–163.5 / y_bottom 112.5。",
    },
    "edge_step_notches": [
        {"edge": "low_Y 外缘（近金手指侧）", "x_min": 166.81, "x_max": 167.82, "y_outer": 12.60, "y_inner": 14.62, "size_xy": [1.01, 1.85], "note": "低 Y 外边缘小矩形台阶缺口（原图 x_px≈1012–1015 处）"}
    ],
    "inner_groove": {
        "shape_description": "内圈跑道装饰凹槽为圆角斜切梯形跑道线（非普通圆角矩形）：左竖边 X=10.51、低 Y 横边 Y=19.75、高 Y 左横边 Y=110.50，在高 Y 侧 X≈69.52 处斜切 135° 转折，斜边沿 X+Y≈180.02 直达顶部 Y=19.75（与压花左边界共线）。斜切发生在高 Y 侧（叠加图下方偏左）并在右侧形成整条斜边；左侧无斜切。",
        "sharp_vertices_xy": inner_verts_sharp,
        "vertex_labels": ["left_lowY", "top_right_intersect", "fold_point_highY", "left_highY"],
        "vertex_corner_radii": inner_radii,
        "filleted_polygon_xy": inner_poly,
        "inset_from_outer_plate_mm": {"left_from_x_min": round(10.51-xmin,2), "lowY_from_y_min": round(19.75-ymin,2), "highY_left_seg_from_y_max": round(ymax-110.50,2)},
        "outer_reference_groove": {
            "note": "内圈线外侧还有外圈跑道线（叠加图青色线为其近似圆角矩形，已验证贴合外圈槽线）；实测直边如下，在 8pin 缺口处截断",
            "x_left": 5.30, "y_low": 14.52, "y_high_left_seg": 115.73, "y_high_outer_line": 120.45, "x_right": 177.77, "x_right_inner_line": 175.03,
            "cyan_approx_rounded_rect_xyxy_r": [5.30, 177.77, 14.52, 120.45, 9.5],
        },
    },
    "embossed_field": {
        "polygon_vertices_xy": emb_poly,
        "polygon_edges_summary": [e for e in edges_g if e["length"] > 6.0],
        "left_boundary_line": {"endpoints_xy": left_b_end, "angle_deg": left_b_ang},
        "left_boundary_endpoints_xy": left_b_end,
        "stripe_angle_deg": grey_ang,
        "slot_angle_deg": slot_ang_pca,
        "slot_pca_angle_note": f"长槽单槽 PCA 平均角 {slot_ang_pca}°（初值 135.7° 偏大），灰纹 Radon 最大方差角 {grey_ang}°，二者相差 {round(abs(grey_ang-slot_ang_pca),2)}°，方向一致（约 135°，mod 180°）。",
        "angle_between_left_boundary_and_stripes_deg": ang_between_left_and_stripe,
        "left_boundary_relation": f"压花左边界斜线角度 {left_b_ang}°，与斜纹方向 {grey_ang}° 夹角仅 {ang_between_left_and_stripe}°——左边界斜线与 135° 纹理/槽线基本平行（平行裁剪边界，不是垂直或正交边界）。",
        "stripe_normal_pitch_mm": grey_pitch,
        "slot_normal_pitch_mm": slot_pitch_med,
        "slot_adjacent_normal_pitches_mm": [round(float(v),3) for v in pitches_s],
        "pitch_consistency_note": "灰压花线基频谱峰 0.288 cyc/mm 对应法向节距约 3.47–3.48 mm（二次谐波 0.573 cyc/mm 印证基频而非 3.33）；黑槽相邻中心法向投影节距中位约 3.47 mm——灰斜纹与黑槽方向相同且法向节距基本相同（约 3.47 mm，修正初值 groove_pitch_normal=3.33）。",
        "bounds_summary": {
            "x_min_overall": round(min(p[0] for p in emb_poly),2), "x_max_overall": round(max(p[0] for p in emb_poly),2),
            "y_min_overall": round(min(p[1] for p in emb_poly),2), "y_max_overall": round(max(p[1] for p in emb_poly),2),
            "right_boundary_x_approx": round(max(p[0] for p in emb_poly if p[0] > 140),2),
        },
    },
    "vent_slots_count": len(slots_list),
    "vent_slots": [dict(s, angle_deg=slot_ang_pca, corner_r=round(s["width"]/2,2)) for s in slots_list],
    "vent_slots_note": f"检出 {len(slots_list)} 个平行长圆通风槽（前 8 个全长槽 X 中心≈162.6、长度约 19.3 mm，末段向高 Y 渐短且中心右移形成斜排 taper），叠加图橙色圆角长条逐一与原图黑槽核对。",
    "perimeter_screws_xy": sc_mm_list,
    "perimeter_screw_head_d_est": 4.4,
    "core_spring_washers_xy_measured": [[round(float(b_to_mm(px,py)[0]),2), round(float(b_to_mm(px,py)[1]),2)] for px,py in washer_px],
    "core_washer_outer_d_est": 10.2,
    "interference_clearance": {
        "emboss_poly_to_washer_center_min_dist_mm": emb_clear_w,
        "washer_outer_radius_mm": 5.1,
        "emboss_poly_to_perimeter_screw_center_min_dist_mm": emb_clear_s,
        "screw_head_radius_est_mm": 2.2,
        "inner_groove_note": "内圈凹槽斜边与左上/左下部分螺丝/垫圈外圈靠近，开槽避孔时以各螺丝/垫圈中心为圆心保留 R≥5.1 mm（垫圈）或 R≥2.5 mm（周边螺丝头）禁布区即可；压花条纹本身不压螺丝与垫圈（最小中心距均大于各自半径，个别边缘螺丝如 S3/S5 距压花多边形边界约 3.9–4.2 mm > 螺丝头半径 2.2 mm）。",
    },
    "GEFORCE": {"text": "GEFORCE", "x_min": 16.51, "x_max": 64.81, "y_min": 32.18, "y_max": 40.42, "center_xy": [40.66, 36.30], "size_xy": [48.30, 8.24]},
    "RTX": {"text": "RTX (不含 TM)", "x_min": 17.03, "x_max": 36.78, "y_min": 43.43, "y_max": 51.24, "center_xy": [26.90, 47.33], "size_xy": [19.75, 7.81],
            "TM_box_xyxy": [round(float(min(tm1[0],tm2[0])),2), round(float(max(tm1[0],tm2[0])),2), round(float(min(tm1[1],tm2[1])),2), round(float(max(tm1[1],tm2[1])),2)],
            "note": "初值 RTX size 24.5 宽误含 TM；纯 RTX 主字宽 19.75、高 7.81，左缘 17.03 与 GEFORCE 左缘 16.51 左对齐（初值 GEFORCE 中心 X=37.75 偏左约 2.9 mm，RTX 中心 25.25 亦偏左）。"},
    "sticker": {"corners_xy": [list(p) for p in st_mm_c], "x_min": 16.65, "x_max": 60.98, "y_min": 54.48, "y_max": 66.70, "size_xy": [44.33, 12.22], "corner_r_est": 1.5,
                "note": "四边与外框基本平行（约 0.4° 内）；修正初值 X 13.5–59.2, Y 56.3–68.3（初值整体偏左约 2.5–3 mm、偏高约 1.8 mm）。"},
}

# Draw backplate overlay
c = im_b.copy(); d = ImageDraw.Draw(c)
def b_draw(pts, col, w=2, closed=True):
    draw_poly_px(d, [tuple(b_to_px(float(x), float(y))) for x,y in pts], col, width=w, closed=closed)
b_draw(rounded_rect_pts(o_b["x_min"], o_b["x_max"], o_b["y_min"], o_b["y_max"], o_b["corner_radius"], 16), (255,30,30), 3)
b_draw(inner_poly, (0,255,0), 3, True)
b_draw(rounded_rect_pts(5.30, 177.77, 14.52, 120.45, 9.5, 24), (0,210,255), 2, True)
b_draw(emb_poly, (255, 220, 0), 3, True)
for pxy in left_b_end:
    px, py = b_to_px(*pxy)
    d.ellipse([px-5,py-5,px+5,py+5], fill=(0,255,255), outline=(0,0,0))
sa_d = math.radians(slot_ang_pca)
d_so = np.array([math.cos(sa_d), math.sin(sa_d)]); n_so = np.array([-math.sin(sa_d), math.cos(sa_d)])
for s in slots_list:
    cx_s, cy_s = s["center"]; L_s, W_s = s["length"], s["width"]
    loc = rounded_rect_pts(-L_s/2, L_s/2, -W_s/2, W_s/2, min(W_s/2, 1.0), 10)
    pts = [(cx_s + u*d_so[0] + v*n_so[0], cy_s + u*d_so[1] + v*n_so[1]) for u,v in loc]
    b_draw(pts, (255, 110, 0), 2, True)
for sx_m, sy_m in sc_mm_list:
    b_draw(circle_pts(sx_m, sy_m, 2.5, 40), (255,0,255), 2, True)
for wx_m, wy_m in washer_mm:
    b_draw(circle_pts(wx_m, wy_m, 5.1, 48), (0, 200, 0), 2, True)
b_draw([(16.51,32.18),(64.81,32.18),(64.81,40.42),(16.51,40.42)], (255,0,60), 2, True)
b_draw([(17.03,43.43),(36.78,43.43),(36.78,51.24),(17.03,51.24)], (255,0,60), 2, True)
b_draw(list(st_mm_c), (40,110,255), 2, True)
b_draw(cut_poly, (255,150,0), 3, False)
c.save(f"{TRACE}/verify_backplate.png")
print("Saved verify_backplate.png")

# =====================================================================
# 3. IO BRACKET
# =====================================================================
im_io, gio = load_im(f"{BASE}/expreview_hi1200/io_bracket_ports.jpg")
ports_cal = [
    ("DP3", 89.67, 310.5, 475.5, 526.2, 4.3),
    ("DP2", 68.68, 473.0, 466.8, 517.5, 4.3),
    ("DP1", 47.56, 639.0, 457.8, 508.5, 4.3),
    ("HDMI", 25.50, 814.0, 447.5, 499.8, 4.4),
]
src_p, dst_p = [], []
for name, Yc, uc, vt, vb, h in ports_cal:
    src_p.append((uc, vt)); dst_p.append((Yc, 9.2 + h/2))
    src_p.append((uc, vb)); dst_p.append((Yc, 9.2 - h/2))
H_io = homography_from_points(src_p, dst_p)
H_io_inv = np.linalg.inv(H_io)
def to_yz(u, v): return apply_H(H_io, (u, v))
def to_px_io(Y, Z): return apply_H(H_io_inv, (Y, Z))

ports_out = []
for name, Yc, uc, vt, vb, h in ports_cal:
    v_mid = int(round((vt+vb)/2))
    # tight windows for outer cutout left/right dark rim minima (on bracket face, no flange seam, no neighbor port)
    xs_lw = np.arange(int(uc)-78, int(uc)-56)
    pl = gio[v_mid, xs_lw]
    u_cl = float(xs_lw[np.argmin(pl)])
    xs_rw = np.arange(int(uc)+56, int(uc)+78)
    pr = gio[v_mid, xs_rw]
    u_cr = float(xs_rw[np.argmin(pr)])
    q_l = to_yz(u_cl, v_mid); q_r = to_yz(u_cr, v_mid)
    cut_y_min, cut_y_max = min(q_l[0], q_r[0]), max(q_l[0], q_r[0])

    # inner cavity Y width: row threshold <90 with binary closing over <=3px gaps in [uc-62, uc+62]
    us_in = np.arange(int(uc)-62, int(uc)+63)
    row_in = gio[v_mid, us_in] < 90
    closed = row_in.copy()
    for i in range(1, len(closed)-1):
        if closed[i-1] and closed[i+1]: closed[i] = True
    ic = int(np.argmin(np.abs(us_in - uc)))
    j = ic
    while j > 0 and not closed[j]: j -= 1
    a_i = j
    while a_i > 0 and closed[a_i-1]: a_i -= 1
    b_i = j
    while b_i < len(closed)-1 and closed[b_i+1]: b_i += 1
    q_il = to_yz(float(us_in[a_i]), v_mid); q_ir = to_yz(float(us_in[b_i]), v_mid)
    in_y_min, in_y_max = min(q_il[0], q_ir[0]), max(q_il[0], q_ir[0])

    # cutout Z bounds on bracket plane: average vertical profile over columns at u_cl+6 and u_cr-6 (just inside outer cutout walls? Use outer cutout dark top/bottom lines found over span u in [u_cl+5, u_cr-5])
    # Find outer top cutout dark line (above vt) and bottom cutout dark line (below vb) by vertical minima averaged over middle columns excluding latch tab center (use u offsets -50..-20 and 20..50 px)
    cols_sel = [int(round(uc))+o for o in (-50,-45,-40,-35,35,40,45,50)]
    vp = gio[:, cols_sel].mean(axis=1)
    yt_win = np.arange(int(vt)-14, int(vt)+5)
    vt_cut = float(yt_win[np.argmin(vp[yt_win])])
    yb_win = np.arange(int(vb)-4, int(vb)+15)
    vb_cut = float(yb_win[np.argmin(vp[yb_win])])
    z_cut_vals = [to_yz(u_cl, vt_cut)[1], to_yz(u_cr, vt_cut)[1], to_yz(u_cl, vb_cut)[1], to_yz(u_cr, vb_cut)[1]]
    cut_z_min, cut_z_max = min(z_cut_vals[2:]), max(z_cut_vals[:2])

    # inner Z cavity
    zs_mm = np.linspace(3.0, 15.0, 481)
    pxs = np.array([to_px_io(float(Yc), float(zv)) for zv in zs_mm])
    vals = gio[np.round(pxs[:,1]).astype(int), np.round(pxs[:,0]).astype(int)]
    dk2 = vals < 95
    ic2 = np.argmin(np.abs(zs_mm - 9.2))
    j2 = ic2
    while j2 > 0 and not dk2[j2]: j2 -= 1
    a2 = j2
    while a2 > 0 and dk2[a2-1]: a2 -= 1
    b2 = j2
    while b2 < len(dk2)-1 and dk2[b2+1]: b2 += 1
    in_z_min, in_z_max = float(zs_mm[a2]), float(zs_mm[b2])

    ports_out.append({
        "kind": name, "known_Y_center": Yc,
        "bracket_cutout": {"y_center": round(float((cut_y_min+cut_y_max)/2),2), "y_width": round(float(cut_y_max-cut_y_min),2), "y_min": round(float(cut_y_min),2), "y_max": round(float(cut_y_max),2),
                           "z_center": round(float((cut_z_min+cut_z_max)/2),2), "z_height": round(float(cut_z_max-cut_z_min),2), "z_min": round(float(cut_z_min),2), "z_max": round(float(cut_z_max),2),
                           "px_cut_bounds": [u_cl, u_cr, vt_cut, vb_cut]},
        "connector_shell_outer": {"y_center": Yc, "y_width_nominal": 14.0 if name=="HDMI" else 13.8,
                                  "y_width_with_ears_dp": None if name=="HDMI" else 15.9,
                                  "z_center": 9.2, "z_height": h, "z_min": round(9.2-h/2,2), "z_max": round(9.2+h/2,2)},
        "inner_cavity_measured": {"y_center": round(float((in_y_min+in_y_max)/2),2), "y_width": round(float(in_y_max-in_y_min),2),
                                  "z_center": round(float((in_z_min+in_z_max)/2),2), "z_height": round(float(in_z_max-in_z_min),2)},
    })
print("IO ports:")
for p in ports_out:
    print(" ", p["kind"], "cutout=", {k:round(float(v),2) for k,v in p["bracket_cutout"].items() if isinstance(v,(int,float,np.floating))}, "inner=", p["inner_cavity_measured"])

# Vents (verified bounds px)
vent_px_verified = [
    ("W1", 281.0, 434.0, 284.0, 458.0),
    ("N1", 458.0, 486.0, 273.0, 386.0),
    ("W2", 500.0, 603.0, 269.0, 448.0),
    ("N2", 618.0, 653.0, 262.0, 378.0),
    ("W3", 669.0, 776.0, 257.0, 438.0),
    ("N3", 795.0, 825.0, 249.0, 376.0),
    ("E1", 841.0, 893.0, 247.0, 432.0),
]
vents_out = []
for name, xl, xr, yt, yb in vent_px_verified:
    qs = [to_yz(u, v) for u, v in [(xl,yt),(xr,yt),(xr,yb),(xl,yb)]]
    Ys = [q[0] for q in qs]; Zs = [q[1] for q in qs]
    y0_, y1_ = float(min(Ys)), float(max(Ys)); z0_, z1_ = float(min(Zs)), float(max(Zs))
    # corner radius via straight dark run on top row (round(yt)) and left col (round(xl)):
    ytr = int(round(yt))
    xs_t = np.arange(int(xl)-3, int(xr)+4)
    rt_row = gio[ytr, xs_t] < 155
    # longest contiguous dark run on top row:
    runs = []; i = 0
    while i < len(rt_row):
        if rt_row[i]:
            j = i
            while j+1 < len(rt_row) and rt_row[j+1]: j += 1
            runs.append((i,j)); i = j+1
        else: i += 1
    rb_t = max(runs, key=lambda r: r[1]-r[0]) if runs else (0,0)
    x_a_t, x_b_t = xs_t[rb_t[0]], xs_t[rb_t[1]]
    # left corner r along Y from (x_a_t - xl) px -> mm:
    r_left_mm = abs(to_yz(x_a_t, yt)[0] - to_yz(xl, yt)[0])
    r_right_mm = abs(to_yz(xr, yt)[0] - to_yz(x_b_t, yt)[0])
    # vertical straight run on left col round(xl):
    xlc = int(round(xl))
    ys_l = np.arange(int(yt)-3, int(yb)+4)
    rl_col = gio[ys_l, xlc] < 155
    runs_c = []; i = 0
    while i < len(rl_col):
        if rl_col[i]:
            j = i
            while j+1 < len(rl_col) and rl_col[j+1]: j += 1
            runs_c.append((i,j)); i = j+1
        else: i += 1
    rb_l = max(runs_c, key=lambda r: r[1]-r[0]) if runs_c else (0,0)
    y_a_l, y_b_l = ys_l[rb_l[0]], ys_l[rb_l[1]]
    r_top_mm = abs(to_yz(xl, y_a_l)[1] - to_yz(xl, yt)[1])
    r_bot_mm = abs(to_yz(xl, y_b_l)[1] - to_yz(xl, yb)[1])
    r_cands = [r for r in [r_left_mm, r_right_mm, r_top_mm, r_bot_mm] if 0.3 < r < min(y1_-y0_, z1_-z0_)*0.49]
    r_use = round(float(np.median(r_cands)), 2) if r_cands else 1.5
    # narrow slots have nearly semicircular ends -> corner_r close to width/2
    if (y1_-y0_) < 5.0:
        r_use = round(min(1.5, (y1_-y0_)/2), 2)
    elif name == "E1":
        r_use = max(r_use, 1.2)
    vents_out.append({
        "id": name, "y_min": round(y0_,2), "y_max": round(y1_,2), "z_min": round(z0_,2), "z_max": round(z1_,2),
        "y_width": round(y1_-y0_,2), "z_height": round(z1_-z0_,2), "corner_r": r_use,
    })
print("IO vents:")
for v in vents_out:
    print(" ", v)

# Screws
screw_px_io = [(245.72,346.87),(246.91,443.36),(308.17,436.61),(468.59,428.13),(634.23,418.21),(812.89,409.08)]
screws_io = []
for i, (px, py) in enumerate(screw_px_io, 1):
    q = to_yz(px, py)
    role = "接口列上方/之间的固定接地螺丝（Z≈14.65 排，Y 与接口中心对应）" if i >= 3 else ("高Y端法兰侧高位挡板固定螺丝" if i==1 else "高Y端法兰侧低位挡板固定螺丝（与 S3–S6 同 Z 排）")
    screws_io.append({"id": f"S{i}", "Y": round(float(q[0]),2), "Z": round(float(q[1]),2), "role": role, "px": [px, py]})
oval_q = to_yz(179.0, 394.0)

right_poly_px = [
    (975, 202), (1058, 202), (1064, 207), (1082, 219), (1138, 219), (1148, 226), (1148, 298), (1140, 308), (1094, 309), (1060, 346), (1094, 390), (1140, 390), (1148, 398), (1148, 472), (1140, 480), (1092, 480), (1062, 514), (995, 518),
]
right_poly_yz = [(round(float(to_yz(u,v)[0]),2), round(float(to_yz(u,v)[1]),2)) for u,v in right_poly_px]
top_edge_yz = [to_yz(u, -0.0708*u+271.75).tolist() for u in np.linspace(195, 995, 20)]
bot_edge_yz = [to_yz(u, -0.0494*u+567.5).tolist() for u in np.linspace(195, 995, 20)]
fork_tail_yz = right_poly_yz[1:]
outer_io_poly_yz = [(round(float(y),2), round(float(z),2)) for y, z in (top_edge_yz + fork_tail_yz + bot_edge_yz[::-1])]
q_left_main_top = to_yz(195.0, -0.0708*195.0 + 271.75)

io_bracket = {
    "source_image": "expreview_hi1200/io_bracket_ports.jpg（交叉核对 ithome_black/it_022.jpg）",
    "coordinate_system": {
        "plane": "YZ 平面（法向沿 X，挡板主平面 X≈-2.0~-2.9，PCB 左缘 X=0）",
        "horizontal_axis": "Y（卡高 mm）", "vertical_axis": "Z（卡厚 mm：背板外表面 0.8、PCB 前表面 5.9、风扇面 39.8）",
        "json_fields": "孔/窗矩形均给 y_min/y_max/z_min/z_max（mm），圆心/接口中心给 (Y, Z) mm",
    },
    "calibration": {
        "method": "用 4 个接口外壳亮边上下沿共 8 个非共线像素点 (u_i, v_top_i)/(u_i, v_bot_i) 拟合单应 (u_px,v_px)->(Y,Z)。Y 对应已知接口中心 [89.67,68.68,47.56,25.50]（图中从左到右为 DP3→DP2→DP1→HDMI）；Z 比例由外壳 Z 高 4.3/4.4 mm 对应壳体亮边间距 50.7/52.3 px 标定（m_z≈11.8 px/mm），Z 原点取壳体中心 Z=9.2（4 个壳体中心在图中严格共线）。",
        "independent_Z_checks": [
            "由此外推壳体下沿下方的 PCB 前边（低约 12 px）得 Z≈6.0 mm，与已知 PCB 前表面 Z=5.9 mm 吻合（差 0.1 mm）！",
            "挡板 -Z 侧主金属板下缘映射 Z≈4.7–4.85 mm，与 PCB 位置（Z≈4.3–5.9）协调。",
            "提示给 HDMI 中心 Z≈8.8 与 DP Z≈9.2 差 0.4 mm（约 4.7 px），本图中 4 个壳体亮边中心共线残差 <0.2 px（0.02 mm），该差异在 Z 原点不确定度内。",
        ],
        "Z_origin_uncertainty_mm": 1.2, "Y_uncertainty_mm": 0.3, "feature_relative_uncertainty_mm": 0.3,
        "H_io_uv_to_YZ": [[round(float(v),8) for v in row] for row in H_io],
    },
    "port_layout_verification": {
        "HDMI_is_low_Y_25_50": True,
        "verification": "图中从左到右 4 个孔依次为 DP3(89.67)、DP2(68.68)、DP1(47.56)、HDMI(25.50)。最右孔（低 Y=25.50）内口底边双斜角（\\_/ 形）、顶边平直带弹片，为 HDMI；其余三孔底边单斜角，为 DP。低 Y 的 25.5 是 HDMI 在本图成立（注意从挡板外侧 -X 看时左右与正面图镜像）。",
    },
    "ports": ports_out,
    "ports_modeling_hint": "FreeCAD 开挡板孔时优先用 bracket_cutout（挡板金属板上的实际冲孔，蓝框叠加验证）；connector_shell_outer 为连接器金属壳体外廓名义尺寸（DP 主宽 13.8、耳宽 15.9、Z 高 4.3；HDMI 宽 14.0、Z 高 4.4）；inner_cavity_measured 为通光内腔实测（受斜视角内壁遮挡影响 Y 宽度略偏小约 0.5–1 mm）。",
    "vent_windows": {
        "count": len(vents_out), "rows_count": 1,
        "side_relative_to_ports": "全部在接口的 +Z 侧（靠风扇一侧，Z≈12.3–28.1 mm），接口 -Z 侧（靠背板/PCB 侧）无散热窗。",
        "pattern_description": "单排 7 窗（沿 Y 从高到低/图中从左到右）：W1(宽19.78) — N1(窄槽) — W2(宽13.13) — N2(窄槽) — W3(宽13.48) — N3(窄槽) — E1(端窗宽6.48)。其中 3 个窄短槽 N1–N3 顶边与其余窗齐平在 Z≈28.0、底边抬高在 Z≈17.3–18.2（短高约 10 mm），4 个全高窗 W1/W2/W3/E1 底边均在 Z≈12.3、顶边均在 Z≈28.0（高约 15.7 mm）。",
        "windows": vents_out,
    },
    "screws_and_holes": {
        "screws_count_on_main_plate": 6, "screws": screws_io,
        "additional_holes": [
            {"name": "左侧弯折法兰长圆孔", "approx_Y": round(float(oval_q[0]),2), "approx_Z": round(float(oval_q[1]),2), "pixel_xy": [179, 394], "note": "位于弯折法兰上（不在主平面），Y/Z 经主平面单应投影约有 ±1.5–2 mm 误差。"}
        ],
        "classification_notes": "S2–S6 共 5 颗在 Z≈14.4–14.7 同排；其中 S3–S6 的 Y（89.96, 69.27, 48.15, 25.65）分别对应 4 个接口（DP3, DP2, DP1, HDMI，Y 偏差 +0.15~+0.6 mm），属接口列固定/接地螺丝；S1（Y≈98.1, Z≈22.7）与 S2（Y≈97.9, Z≈14.4）在接口列之外的高 Y 端条带上，属挡板/法兰固定螺丝。与 it_022.jpg 的 6 颗螺丝数量一致。",
    },
    "outer_contour_and_flanges": {
        "main_flat_plate": {
            "y_min_on_right_before_fork": round(min(p[0] for p in right_poly_yz if p[0] > 3.0), 2),
            "y_max_flat_face_highY": round(float(q_left_main_top[0]), 2),
            "z_min": 4.75, "z_max": 30.80, "z_width": 26.05,
            "note": "主平板 Z 范围约 4.75–30.80（Z 向宽约 26.05 mm，为双槽宽度，非 params.py 的 1.2–20.4 单槽 19.2 mm）；高 Y 侧到 Y≈104.7 后折弯出法兰。",
        },
        "bottom_fork_tabs": {
            "min_Y_reached": round(min(p[0] for p in right_poly_yz), 2),
            "description": "低 Y 侧（图中右端）伸出双矩形钩耳与中间斜边 V 形缺口。钩耳最低 Y≈-15.8 mm（理论 -15.2 mm 对应 IT Home 总高 138.2=123-(-15.2)，建议建模取 -15.3 mm）。两耳分别位于 Z≈21.5–30.2 与 Z≈7.4–14.8 区间，耳宽（Y 向突出长度）从主体边缘 Y≈-5 伸至 Y≈-15.8（突出约 10.8 mm）。精确折点见 right_fork_vertices_yz（叠加图橙色折线已贴合）。",
            "right_fork_vertices_yz": right_poly_yz,
        },
        "high_Y_side_bent_flange": {
            "description": "高 Y 侧（图中左端）主平面在 Y≈104.7 处向 -X 弯折出法兰（带 1 个长圆孔与上下弯折小钩耳），法兰向 -X 伸出对应总含挡板长 193.5 mm（X 最外约 -13.5 mm）；法兰顶部弯折耳片向卡顶方向延伸至 Y≈120–122。弯折部分不在挡板平面内，其主平面投影 Y/Z 仅近似，建模按弯折钣金件处理。",
        },
        "outer_polygon_yz": outer_io_poly_yz,
        "right_fork_vertices_yz": right_poly_yz,
    },
}

# Draw IO overlay
c = im_io.copy(); d = ImageDraw.Draw(c)
def io_draw(pts, col, w=2, closed=True):
    draw_poly_px(d, [tuple(to_px_io(float(Y), float(Z))) for Y,Z in pts], col, width=w, closed=closed)
io_draw(outer_io_poly_yz, (0, 220, 255), 2, True)
for v in vents_out:
    io_draw(rounded_rect_pts(v["y_min"], v["y_max"], v["z_min"], v["z_max"], v["corner_r"], 16), (0,255,0), 2)
for p in ports_out:
    bc = p["bracket_cutout"]
    io_draw(rounded_rect_pts(bc["y_min"], bc["y_max"], bc["z_min"], bc["z_max"], 1.0, 12), (80, 160, 255), 2)
    so = p["connector_shell_outer"]
    io_draw(rounded_rect_pts(so["y_center"]-so["y_width_nominal"]/2, so["y_center"]+so["y_width_nominal"]/2, so["z_min"], so["z_max"], 0.6, 10), (255, 60, 60), 2)
for s in screws_io:
    u, v = to_px_io(s["Y"], s["Z"])
    d.ellipse([u-15, v-15, u+15, v+15], outline=(255,0,255), width=2)
c.crop((100, 175, 1170, 600)).save(f"{TRACE}/verify_io.png")
print("Saved verify_io.png")

result = {
    "model": "Colorful iGame GeForce RTX 5060 Ti Mini W OC 16GB",
    "units": "mm",
    "coordinate_system": {
        "X": "卡长方向，PCB 左边缘（I/O 侧）X=0，+X 指向尾部；白框左右外缘 X=0 和 180.0",
        "Y": "卡高方向，PCIe 金手指舌片最下缘 Y=0，+Y 向上；白框顶 Y=123.0，底 Y=11.4",
        "Z": "卡厚方向，螺丝头最低面 Z=0，背板外表面 Z=0.8、内表面 Z=2.1，正面白框前表面 Z=39.8",
        "io_bracket_axes": "io_bracket 内的平面几何坐标为 (Y, Z) mm（y_min/y_max/z_min/z_max 或 Y/Z 字段）",
    },
    "front_cage": front,
    "backplate": backplate,
    "io_bracket": io_bracket,
    "validation_images": {
        "front": "verify_front.png",
        "backplate": "verify_backplate.png",
        "io_bracket": "verify_io.png",
    },
}
with open(f"{TRACE}/exterior_profiles.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2, default=lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else float(o))

chk = json.load(open(f"{TRACE}/exterior_profiles.json", encoding="utf-8"))
print("JSON valid & written! Keys:", list(chk.keys()))
print("Counts: back slots=", len(chk["backplate"]["vent_slots"]), "io vents=", chk["io_bracket"]["vent_windows"]["count"])
