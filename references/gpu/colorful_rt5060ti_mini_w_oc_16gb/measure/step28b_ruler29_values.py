import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, font

im = load("extra/_work/raw/chiphell/ch_p3_029.jpg")
arr = np.asarray(im, dtype=float)
g = arr.mean(axis=2)

alpha = np.radians(10.85)
p1 = 5.09002
ph1 = 4.2007
u_dir = np.array([np.cos(alpha), np.sin(alpha)])
P_ref = np.array([550.0, 397.0])
u_100 = ph1 + 11*p1

def mm_on_ruler(pt):
    u = np.dot(np.asarray(pt,dtype=float) - P_ref, u_dir)
    return 100.0 + (u - u_100)/p1

# 1) Finger bottom line (Y=0): rightmost gold edge in crop
rb = arr[:,:,0]-arr[:,:,2]
fpts = []
for y in range(112, 192, 2):
    row = rb[y, 730:820]
    xs = np.where(row > 35)[0]
    if len(xs) > 2:
        fpts.append((730 + xs.max(), y))
fpts = np.array(fpts, dtype=float)
# x = m*y + b
mf, bf = np.polyfit(fpts[:,1], fpts[:,0], 1)
# line direction along X: dX = (mf, 1) normalized
dX = np.array([mf, 1.0]); dX /= np.linalg.norm(dX)
# perpendicular candidate for card Y (pointing up-left toward bracket top): (-1, -mf)? rotate dX by -90: (dX[1], -dX[0]) -> (positive, negative) up-right; rotate +90: (-dX[1], dX[0]) = (-1, mf) -> x negative (left), y negative (up) -> up-left!
w_perp = np.array([-dX[1], dX[0]]) # (-1, mf)/norm: mf negative? mf~ -0.05 -> (-0.998, -0.05) mostly left slightly up. Check bracket top rail direction was (-1, -0.2157) (up-left steeper)
w_rail = np.array([-1.0, -0.21567]); w_rail /= np.linalg.norm(w_rail)
print(f"dX finger line dir = {dX}, angle={np.degrees(np.arctan2(dX[1],dX[0])):.2f} deg; w_perp angle={np.degrees(np.arctan2(w_perp[1],w_perp[0])):.2f}; w_rail angle={np.degrees(np.arctan2(w_rail[1],w_rail[0])):.2f}")

# Measure bracket direction precisely from shiny top rail (max brightness along rail):
rail = []
for x in range(200, 690, 6):
    yexp = 255 + (x-180)*0.213
    ya, yb = int(yexp)-7, int(yexp)+7
    seg = g[ya:yb, x]
    k = int(np.argmax(seg))
    rail.append((x, ya+k))
rail = np.array(rail)
mrail, brail = np.polyfit(rail[:,0], rail[:,1], 1)
w_rail = np.array([-1.0, -mrail]); w_rail /= np.linalg.norm(w_rail)
print(f"refined shiny rail slope={mrail:.5f}, w_rail angle={np.degrees(np.arctan2(w_rail[1],w_rail[0])):.3f} deg")

# Convert pixel length along w to mm via ruler scale: moving 1mm along w changes u_ruler by (w.u_dir) px -> px_w per mm = p1/(w.u_dir)
def pxw_per_mm(w):
    return p1 / np.dot(w, u_dir)

# Intersect ray P + s*w with finger bottom line x = mf*y + bf:
# P_x + s*wx = mf*(P_y + s*wy) + bf -> s*(wx - mf*wy) = mf*P_y + bf - P_x
def y_above_finger(pt, w):
    px, py = pt
    s = (mf*py + bf - px)/(w[0] - mf*w[1]) # P + s*w = Q on finger line -> s negative if Q is before P along w? If P is toward +w from finger line, P = Q + d*w (d>0) -> Q = P - d*w -> s = -d -> d = -s
    Qx, Qy = px + s*w[0], py + s*w[1]
    # distance from Q to P along w = -s (since Q = P + s*w) -> positive d means P is further along w from finger line
    d_px_along_w = -s # because w is unit vector, |s| = distance along w!
    return d_px_along_w / pxw_per_mm(w), (Qx, Qy)

# Also ruler direct mm of features projected along w onto ruler line? Compare Y_above_finger for w_rail and w_perp:
features = [
    ("shroud top candidate point A (145,232)", (145.0,232.0)),
    ("shroud top candidate point B (175,222)", (175.0,222.0)),
    ("bracket metal top-left ear tip (172,255)", (172.0,255.0)),
    ("bracket left vertical plate mid (172,295)", (172.0,295.0)),
    ("bracket leftmost bend outer (165,312)", (165.0,312.0)),
    ("bracket fork upper prong tip (809,395)", (809.0,395.0)),
    ("bracket fork lower prong tip (807,428)", (807.0,428.0)),
    ("PCB mounting ear tab edge (714,343)", (714.0,343.0)),
    ("PCB QR tab edge (742,246)", (742.0,246.0)),
]
for nm, pt in features:
    y_r, _ = y_above_finger(pt, w_rail)
    y_p, _ = y_above_finger(pt, w_perp)
    m_r = mm_on_ruler(pt)
    print(f"{nm}: Y_above_finger via w_rail = {y_r:.2f} mm, via w_perp = {y_p:.2f} mm; perp ruler reading = {m_r:.2f} mm")

# Draw iso-ruler-mm lines with CORRECT u_100 anchor to verify visually on ticks
vis = im.copy()
dr = ImageDraw.Draw(vis)
fnt = font(13)
for mm in range(0, 160, 10):
    u = u_100 + (mm-100)*p1
    pA = P_ref + u*u_dir + (-8)*np.array([-np.sin(alpha), np.cos(alpha)])
    pB = P_ref + u*u_dir + 30*np.array([-np.sin(alpha), np.cos(alpha)])
    col = (255,0,0) if mm%50==0 else (0,200,0)
    dr.line([tuple(pA), tuple(pB)], fill=col, width=1)
    dr.text((pB[0]-8, pB[1]+2), f"{mm}", fill=(255,0,0) if mm%50==0 else (0,120,0), font=fnt)
vis.crop((95,235,975,595)).save(f"{MEASURE}/ruler29_iso_mm_check.png")

# Find dark port interiors along bracket to get port centers in pixel and their Y_above_finger:
# From r29_left_detail & full grid, ports sit in band below shiny rail (rail y ~255..360), port interiors below rail by ~30-60px
# Sample band at fixed perpendicular offset from rail line: for each point along rail parameter t (x from 190 to 690), offset downward (+y by ~45..80) find dark boxes (<60)
centers = []
# Instead threshold dark regions in polygon of port band: x=200..680, y between rail+25 and rail+85
mask = np.zeros_like(g, dtype=bool)
for x in range(195, 680):
    yr = mrail*x + brail
    ya, yb = int(yr+28), int(yr+82)
    mask[ya:yb, x] = g[ya:yb, x] < 65
# column projection of dark port interiors: average over band following rail
prof_x = []
xs_range = np.arange(195, 680)
for x in xs_range:
    yr = mrail*x + brail
    ya, yb = int(yr+32), int(yr+72)
    prof_x.append(np.mean(g[ya:yb, x] < 70))
prof_x = np.array(prof_x)
# find contiguous runs where prof_x > 0.5 (dark ports)
runs = []
in_r = False
for i,v in enumerate(prof_x):
    if v>0.5 and not in_r: r0=i; in_r=True
    elif v<=0.5 and in_r:
        if i-r0 > 12: runs.append((xs_range[r0], xs_range[i-1]))
        in_r=False
print("dark port x runs:", runs)
for x0,x1 in runs:
    xc = 0.5*(x0+x1)
    # find vertical center of port dark interior at xc
    yr = mrail*xc + brail
    ys = np.where(g[int(yr+15):int(yr+95), int(xc)] < 80)[0] + int(yr+15)
    yc = np.mean(ys) if len(ys) else yr+50
    y_r, _ = y_above_finger((xc,yc), w_rail)
    y_p, _ = y_above_finger((xc,yc), w_perp)
    print(f"port x=[{x0},{x1}] center=({xc:.1f},{yc:.1f}): Y_above_finger rail={y_r:.2f}mm, perp={y_p:.2f}mm, ruler_perp_mm={mm_on_ruler((xc,yc)):.2f}")
