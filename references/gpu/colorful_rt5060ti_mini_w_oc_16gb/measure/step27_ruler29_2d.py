import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from imgutil import load, MEASURE, draw_annots

im = load("extra/_work/raw/chiphell/ch_p3_029.jpg")
arr = np.asarray(im, dtype=float)
g = arr.mean(axis=2)

# Reference origin near ticks at (550, 397) -> use P_ref = (550, 397)
P_ref = np.array([550.0, 397.0])

def lattice_score(alpha, pitch, u0, v0=4.0, vlen=9.0, u_min=-300.0, u_max=350.0):
    u_dir = np.array([np.cos(alpha), np.sin(alpha)])
    v_dir = np.array([-np.sin(alpha), np.cos(alpha)]) # into ruler (down-left-ish, y increases)
    # tick lines at u = u0 + k*pitch; integrate along v in [v0, v0+vlen] from P_ref
    ks = np.arange(int(np.floor((u_min-u0)/pitch)), int(np.ceil((u_max-u0)/pitch)))
    us = u0 + ks*pitch
    vs = np.linspace(v0, v0+vlen, 10)
    # grid of points: shape (len(us), len(vs))
    px = P_ref[0] + us[:,None]*u_dir[0] + vs[None,:]*v_dir[0]
    py = P_ref[1] + us[:,None]*u_dir[1] + vs[None,:]*v_dir[1]
    vals = arr_gray_bilinear(g, px, py)
    return np.mean(vals), len(ks)

def arr_gray_bilinear(img, x, y):
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    fx = x-x0; fy = y-y0
    x1 = np.clip(x0+1, 0, img.shape[1]-1); y1 = np.clip(y0+1, 0, img.shape[0]-1)
    x0c = np.clip(x0,0,img.shape[1]-1); y0c = np.clip(y0,0,img.shape[0]-1)
    return (img[y0c,x0c]*(1-fx)*(1-fy) + img[y0c,x1]*fx*(1-fy) + img[y1c if False else y1,x0c]*(1-fx)*fy + img[y1,x1]*fx*fy)

# coarse search alpha around atan(0.2137) ~ 12.06 deg, pitch around 4.95-5.1 px/mm
best = None
for alpha in np.radians(np.linspace(11.0, 13.5, 51)):
    # FFT for pitch at this alpha quickly on unwrapped band profile:
    u_dir = np.array([np.cos(alpha), np.sin(alpha)])
    v_dir = np.array([-np.sin(alpha), np.cos(alpha)])
    us = np.linspace(-300, 350, 2601) # 0.25 step
    vs = np.linspace(4, 13, 8)
    px = P_ref[0] + us[:,None]*u_dir[0] + vs[None,:]*v_dir[0]
    py = P_ref[1] + us[:,None]*u_dir[1] + vs[None,:]*v_dir[1]
    prof = arr_gray_bilinear(g, px, py).mean(axis=1)
    hp = prof - np.convolve(prof, np.ones(41)/41, mode='same')
    spec = np.abs(np.fft.rfft(hp*np.hanning(len(hp)), n=32768))
    freqs = np.fft.rfftfreq(32768, d=0.25)
    m = (freqs>0.17)&(freqs<0.23)
    pk = np.argmax(spec*m)
    p_est = 1.0/freqs[pk]
    # optimize phase u0 at p_est (and p_est +- 0.01)
    for p in [p_est]:
        for ph in np.linspace(0, p, 40, endpoint=False):
            s, nk = lattice_score(alpha, p, ph, 4.0, 9.0)
            if best is None or s < best[0]:
                best = (s, alpha, p, ph, nk)

s0, a0, p0, ph0, _ = best
print(f"coarse best: alpha={np.degrees(a0):.3f} deg (slope {np.tan(a0):.5f}), pitch={p0:.4f} px/mm, u0={ph0:.3f}, score={s0:.1f}")
# fine search around coarse
best2 = None
for alpha in np.linspace(a0-np.radians(0.15), a0+np.radians(0.15), 61):
    for p in np.linspace(p0*0.997, p0*1.003, 61):
        for ph in np.linspace(ph0-0.5, ph0+0.5, 21):
            s, nk = lattice_score(alpha, p, ph, 4.0, 9.0, -250, 300)
            if best2 is None or s < best2[0]:
                best2 = (s, alpha, p, ph, nk)
s1, a1, p1, ph1, _ = best2
u_dir = np.array([np.cos(a1), np.sin(a1)])
v_dir = np.array([-np.sin(a1), np.cos(a1)])
print(f"fine best: alpha={np.degrees(a1):.4f} deg (slope {np.tan(a1):.6f}), pitch={p1:.5f} px/mm, u0={ph1:.4f}, score={s1:.1f}")

# Find major 10mm ticks by length: integrate darkness from v=3 to v=26 along each tick line and find ticks that stay dark longest (compute dark run length)
us_ticks = []
ks = np.arange(int(np.floor((-350-ph1)/p1)), int(np.ceil((450-ph1)/p1)))
for k in ks:
    u = ph1 + k*p1
    vs = np.linspace(1, 32, 64)
    px = P_ref[0] + u*u_dir[0] + vs*v_dir[0]
    py = P_ref[1] + u*u_dir[1] + vs*v_dir[1]
    vals = arr_gray_bilinear(g, px, py)
    # length until brightness exceeds 160 continuously 2 samples
    dark = vals < 155
    # compute fraction dark in v=14..24 (5mm+ ticks) and v=22..30 (10mm only)
    frac_long = np.mean(dark[(vs>=18)&(vs<=28)])
    us_ticks.append((k, u, frac_long, np.mean(vals[vs<12])))
us_ticks = np.array(us_ticks)
# print frac_long distribution
print("frac_long percentiles:", np.percentile(us_ticks[:,2], [10,30,50,70,80,90]))
# find ticks with frac_long > 0.8 (long 10mm ticks)
maj = us_ticks[us_ticks[:,2] > 0.75]
print("major tick k values:", maj[:,0].astype(int).tolist())
# group close k? They should be spaced 10
# Identify tick above '100' label: project red label centroid along v_dir to P_ref line
red = (arr[:,:,0]-arr[:,:,1] > 60)
ry, rx = np.where(red[432:482, 575:632])
rx = rx+575; ry = ry+432
# '100' label spans three digits; its tick aligns near center of '1'..'0' block: mean x biased? Use bounding box center of red pixels:
cx_red = 0.5*(rx.min()+rx.max())
cy_red = 0.5*(ry.min()+ry.max())
c_red = np.array([cx_red, cy_red])
u_red = np.dot(c_red - P_ref, u_dir)
maj_u = ph1 + maj[:,0]*p1
knear = int(np.argmin(np.abs(maj_u - u_red)))
k_100 = int(maj[knear,0])
u_100 = ph1 + k_100*p1
print(f"red '100' bbox center=({cx_red:.1f},{cy_red:.1f}), u_red={u_red:.2f} -> k_100={k_100}, u_100={u_100:.2f} (du={u_red-u_100:.2f}px = {(u_red-u_100)/p1:.2f}mm)")
# Check spacing of major ticks near k_100 (should be 10 apart in k):
print("major k near 100:", maj[:,0].astype(int)[np.abs(maj[:,0]-k_100)<35].tolist())

def ruler_mm(pt):
    u = np.dot(np.asarray(pt,dtype=float)-P_ref, u_dir)
    return 100.0 + (u - u_100)/p1

# Project along card Y direction (parallel to bracket long axis) instead of ruler normal? Card Y direction should be parallel to bracket rail (~angle 12.1deg). Compute rail angle precisely first via bright rail line:
rail=[]
for x in range(200,690,8):
    yexp = 255+(x-180)*0.20
    ya,yb=int(yexp)-8,int(yexp)+8
    seg = g[ya:yb,x]
    rail.append((x, ya+int(np.argmax(seg))))
rail=np.array(rail); mr,br = np.polyfit(rail[:,0],rail[:,1],1)
print(f"bracket top shiny rail slope={mr:.5f} (angle {np.degrees(np.arctan(mr)):.2f} deg) vs ruler angle {np.degrees(a1):.2f} deg")

# Also projection along card Y direction onto a reference point: to compare Y positions of features at different X/Z, project along bracket direction (mr,1) onto ruler line through P_ref parallel u_dir -> that's just ruler_mm of the point INTERSECTED with ruler plane? Perpendicular ruler projection is standard ruler reading; also compute projection along bracket rail direction (slope mr) onto ruler tick line:
u_rail = np.array([1.0, mr]); u_rail /= np.linalg.norm(u_rail)
# line of feature point along rail direction intersect line P_ref + t*u_dir:
def ruler_mm_along_rail(pt):
    # pt + s*u_rail = P_ref + t*u_dir -> solve 2x2
    A = np.column_stack([u_rail, -u_dir])
    s, t = np.linalg.solve(A, P_ref - np.asarray(pt,dtype=float))
    u = np.dot((np.asarray(pt)+s*u_rail) - P_ref, u_dir)
    return 100.0 + (u - u_100)/p1

pts_to_read = {
    "bracket leftmost top ear tip (170,256)": (170.0, 256.0),
    "bracket left vertical outer plate line at rail (178,260)": (178.0, 260.0),
    "bracket fork upper prong tip (809,394)": (809.0, 394.0),
    "bracket fork lower prong tip (806,428)": (806.0, 428.0),
    "PCB/finger area far bottom tab (714,343)": (714.0, 343.0),
    "PCB QR tab corner (742,246)": (742.0, 246.0),
    "shroud top-left region sample (155,240)": (155.0, 240.0),
}
print("\nPoint ruler readings:")
for name, pt in pts_to_read.items():
    print(f"  {name}: perp={ruler_mm(pt):.2f} mm, along_rail={ruler_mm_along_rail(pt):.2f} mm")

# Draw verification overlay on ruler with lines from computed mm ticks (every 10mm) and labels
ann_lines=[]
ann_labels=[]
for mm in range(-10, 180, 10):
    u = u_100 + (mm-100)*p1
    pA = P_ref + u*u_dir + 2*v_dir
    pB = P_ref + u*u_dir + 34*v_dir
    col = (255,0,0) if mm%50==0 else (0,200,0)
    ann_lines.append((pA[0],pA[1],pB[0],pB[1],col))
    if mm%20==0:
        ann_labels.append((pB[0], pB[1]+5, f"{mm}", col))
draw_annots("extra/_work/raw/chiphell/ch_p3_029.jpg", "ruler29_verified_overlay.png", lines=ann_lines, labels=ann_labels, crop=(95,240,970,600), scale=1.2)
