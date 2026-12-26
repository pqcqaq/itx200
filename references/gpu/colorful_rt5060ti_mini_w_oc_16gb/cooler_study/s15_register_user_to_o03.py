import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, numpy as np
from PIL import Image, ImageDraw
from cs_util import load_rel, save_cs, font

im_o = load_rel("official/official_03.jpg")
im_u = load_rel("USER")
go = np.asarray(im_o.convert("L"), dtype=float)
gu = np.asarray(im_u.convert("L"), dtype=float)

# o03 calibration (verified 80 gaps):
m_o, b_o = 4.31698, 396.014
y0_o = 917.8  # Y=0 (gold finger tongue bottom) in o03 px; m_y = m_o

def o_x2mm(x): return (x - b_o)/m_o + 45.13
def o_y2mm(y): return (y0_o - y)/m_o

# Sample a dense grid of USER pixels in overlapping front region, excluding yellow badge (x_u > 955 & y_u < 540) and fan center text? Fan rotates so blades DIFFER between renders!
# IMPORTANT: fan blade angular positions differ between USER and official render! Mask OUT fan interior or use only static parts (shroud frame + window outer rims + letters + bracket)!
# Static parts: shroud border frame, window rectangles edges, iGame/MINI letters. Fan ring may rotate too? Outer stator ring static, blades move.
# Let's build sample points on static structure: outer border band (X_mm in [-3, 12] or [168, 183], Y_mm in [8, 125]) and top/bottom bands (Y_mm in [108, 125] or [8, 22] all X).
# Use initial approx map from USER to o03: estimate from shroud corners:
# USER shroud approx left x~262 (X~0), right x~961 (X~180), top y~341 (Y~123), bottom y~785 (Y~11.3)
# o03 for those mm: X=0 -> x_o=201.19, X=180 -> x_o=978.24; Y=123 -> y_o = 917.8-123*4.317 = 386.8; Y=11.3 -> y_o = 869.0
# approx a = (978.24-201.19)/(961-262) = 777.05/699 = 1.1117; c = (869.0-386.8)/(785-341) = 482.2/444 = 1.0860

# Build target sample points in o03 pixel coords on static frame bands (avoid fan & blades & secondary fin interiors? Fin blades are static! Fins don't move! Only fan rotor (inside rotating ring) moves! So mask OUT fan circle radius < 55mm around fan center (~X=91, Y=67)):
# Fan center in o03 roughly around (x_px~590, y_px~625)? From grid image fan center was around X=91, Y=66 -> x_o = 201.19 + 91*4.317 = 594, y_o = 917.8 - 66*4.317 = 633.
# Exclude circle around (594, 633) of radius < 245 px (~57mm) to remove rotating fan entirely! Keep everything else (fins are static in both photos? In USER and o03 fins are static — yes! Only fan blades rotated!). Also exclude yellow badge in USER by mapping check.

# Sample points in o03 on grid every 3 px in static region:
xs_o = np.arange(185, 985, 3.0)
ys_o = np.arange(375, 875, 3.0)
XX, YY = np.meshgrid(xs_o, ys_o)
XX = XX.ravel(); YY = YY.ravel()
keep = (np.hypot(XX - 594.0, YY - 633.0) > 250.0)
# exclude left/right letters? letters static too (printed on shroud) -> fine!
XXk, YYk = XX[keep], YY[keep]
vo = go[np.round(YYk).astype(int), np.round(XXk).astype(int)]

def sample_bilinear(img, x, y):
    h, w = img.shape
    x = np.clip(x, 0, w-2.001); y = np.clip(y, 0, h-2.001)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    fx = x - x0; fy = y - y0
    return (img[y0, x0]*(1-fx)*(1-fy) + img[y0, x0+1]*fx*(1-fy) + img[y0+1, x0]*(1-fx)*fy + img[y0+1, x0+1]*fx*fy)

# Mapping USER->o03: x_o = a*x_u + tx, y_o = c*y_u + ty. Given (a,c,tx,ty), invert to sample USER at corresponding points of XXk,YYk:
# x_u = (XXk - tx)/a, y_u = (YYk - ty)/c
# Mask out points mapping into yellow badge on USER (x_u > 952 and y_u < 540)
vo_sub = vo - vo.mean()
vo_norm = np.linalg.norm(vo_sub)

def ncc_params(a, c, tx, ty):
    xu = (XXk - tx)/a
    yu = (YYk - ty)/c
    valid = ~((xu > 950) & (yu < 545))
    # also within USER bounds
    valid &= (xu >= 2) & (xu < im_u.width-3) & (yu >= 2) & (yu < im_u.height-3)
    vu = sample_bilinear(gu, xu[valid], yu[valid])
    vo_v = vo[valid]
    vu = vu - vu.mean(); vo_v = vo_v - vo_v.mean()
    return float(np.dot(vu, vo_v)/(np.linalg.norm(vu)*np.linalg.norm(vo_v) + 1e-9))

# Coarse search around initial estimate
a0, c0 = 1.1117, 1.0860
tx0 = 201.19 - a0*262.0   # since x_o = a*x_u + tx and x_u=262 -> x_o=201.19 -> tx = 201.19 - a*262
ty0 = 386.8 - c0*341.0
best = (ncc_params(a0, c0, tx0, ty0), a0, c0, tx0, ty0)
print("initial ncc:", best[0], "params", best[1:])

# Coordinate descent / pattern search with shrinking steps
steps = [0.02, 0.02, 8.0, 8.0]
cur = list(best[1:])
cur_s = best[0]
for it in range(60):
    improved = False
    for k in range(4):
        for sgn in (1, -1):
            cand = cur.copy()
            cand[k] += sgn*steps[k]
            s = ncc_params(*cand)
            if s > cur_s + 1e-6:
                cur_s = s; cur = cand; improved = True
    if not improved:
        steps = [st*0.55 for st in steps]
        if max(steps) < 1e-4:
            break
print(f"Final NCC={cur_s:.5f}, a={cur[0]:.6f}, c={cur[1]:.6f}, tx={cur[2]:.3f}, ty={cur[3]:.3f}")
a, c, tx, ty = cur

# Mapping USER px -> master mm via o03:
# x_o = a*x_u + tx -> X_mm = (a*x_u + tx - b_o)/m_o + 45.13
# y_o = c*y_u + ty -> Y_mm = (y0_o - (c*y_u + ty))/m_o
def u_x2mm(x): return (a*x + tx - b_o)/m_o + 45.13
def u_y2mm(y): return (y0_o - (c*y + ty))/m_o
def mm2ux(X): return ((X - 45.13)*m_o + b_o - tx)/a
def mm2uy(Y): return (y0_o - Y*m_o - ty)/c
print(f"Effective USER scales: m_x_user = {a and m_o/a:.5f} px/mm, m_y_user = {m_o/c:.5f} px/mm")
print(f"USER shroud X=0 at x_u={mm2ux(0):.2f}, X=180 at x_u={mm2ux(180):.2f}, Y=123 at y_u={mm2uy(123):.2f}, Y=11.3 at y_u={mm2uy(11.3):.2f}")

# Now measure USER shroud outer silhouette directly using its clean mm calibration (bg is pure white 255 on left/bottom, shroud ~225):
print("\nUSER shroud outer edges in master mm (via registration):")
for Y in [20, 30, 60, 100, 115, 118]:
    yu = int(round(mm2uy(Y)))
    # left outer silhouette: scan x_u around mm2ux(0) +- 15px for transition from bg 255 to <248 (avoid bracket x< mm2ux(-3))
    x_lo = int(mm2ux(-3)); x_hi = int(mm2ux(6))
    row = gu[yu, x_lo:x_hi]
    # find where shroud interior (~225) begins (last crossing from >248 to <248 going left from inside)
    # find first x where g < 240 for 3 consecutive pixels (sustained shroud, not dark line)
    xs_s = []
    for i in range(len(row)-3):
        if row[i] < 240 and row[i+1] < 240 and row[i+2] < 240:
            xs_s.append(x_lo+i)
    print(f"Y={Y}: left sustained shroud x_u={xs_s[0] if xs_s else None} -> X={u_x2mm(xs_s[0]) if xs_s else None}")
for X in [5, 20, 50, 160, 170, 176]:
    xu = int(round(mm2ux(X)))
    y_lo = int(mm2uy(128)); y_hi = int(mm2uy(115))
    col = gu[y_lo:y_hi, xu]
    ys_s = [y_lo+i for i in range(len(col)-3) if col[i]<242 and col[i+1]<242 and col[i+2]<242]
    # bottom shroud: scan y around mm2uy(11.3) for last shroud pixel before dark PCB (<100) or bg
    yb_lo = int(mm2uy(20)); yb_hi = int(mm2uy(2))
    colb = gu[yb_lo:yb_hi, xu]
    print(f"X={X}: top shroud y_u={ys_s[0] if ys_s else None} -> Y={u_y2mm(ys_s[0]) if ys_s else None:.2f}; bottom profile " + " ".join(f"{y}:{int(gu[y,xu])}" for y in range(yb_lo, yb_hi, 2)))

# Draw mm grid on USER using this registration to verify visually
x0c, y0c, x1c, y1c = 180, 320, 1010, 860
sc = 1.5
crop = im_u.crop((x0c, y0c, x1c, y1c)).resize((int((x1c-x0c)*sc), int((y1c-y0c)*sc)), Image.Resampling.LANCZOS)
d = ImageDraw.Draw(crop)
fnt = font(13)
def tr(x, y): return ((x-x0c)*sc, (y-y0c)*sc)
for X in range(-10, 195, 5):
    colr = (255, 40, 40) if X % 50 == 0 else ((0, 220, 255) if X % 10 == 0 else (0, 150, 180))
    d.line([tr(mm2ux(X), mm2uy(-5)), tr(mm2ux(X), mm2uy(130))], fill=colr, width=2 if X%50==0 else 1)
    if X % 10 == 0:
        d.text((tr(mm2ux(X), mm2uy(128))[0]-8, 4), f"{X}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
for Y in range(0, 135, 5):
    colr = (255, 40, 40) if Y == 0 or Y % 50 == 0 else ((0, 220, 255) if Y % 10 == 0 else (0, 150, 180))
    d.line([tr(mm2ux(-5), mm2uy(Y)), tr(mm2ux(185), mm2uy(Y))], fill=colr, width=2 if Y%50==0 else 1)
    if Y % 10 == 0:
        d.text((2, tr(mm2ux(-5), mm2uy(Y))[1]-7), f"{Y}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
save_cs(crop, "verify/user_registered_mm_grid.png")

json.dump({"a": a, "c": c, "tx": tx, "ty": ty, "m_o": m_o, "b_o": b_o, "y0_o": y0_o}, open(os.path.join(os.path.dirname(__file__), "user_to_mm.json"), "w"), indent=2)
