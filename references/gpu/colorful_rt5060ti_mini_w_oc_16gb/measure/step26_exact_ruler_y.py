import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image
from imgutil import load, MEASURE, grid_crop

rel = "extra/_work/raw/chiphell/ch_p3_029.jpg"
im = load(rel)
g = np.asarray(im.convert("L"), dtype=float)

# Ruler top edge: find strong gradient from dark card/ticks to bright ruler along perpendiculars.
# Approx top edge line through (300, 340) and (800, 448)? From r29_right_detail: at x=600 ruler top ticks start around y=390; at x=800 ticks around y=434.
# In r29_left_detail: at x=140 ticks start y~285 (partially under bracket); at x=300 ticks start y~325.
# Let's sample vertical profiles at x=320..560 (clean ruler area with ticks below bracket/ports) to find ruler top edge (white ruler starts).
top_pts = []
for x in range(315, 560, 5):
    # bracket bottom metal edge ends around y~340-390; ruler top edge is straight line just below? Actually ticks themselves start at ruler top edge!
    # find first y where pixel becomes bright (>175) for a sustained run (>25 of next 35 px bright except thin dark ticks)
    for y in range(320, 430):
        seg = g[y:y+35, x]
        if np.mean(seg > 150) > 0.75 and g[y-2, x] < 130:
            top_pts.append((x, y))
            break
top_pts = np.array(top_pts, dtype=float)
if len(top_pts) > 5:
    mt29, bt29 = np.polyfit(top_pts[:,0], top_pts[:,1], 1)
    top_pts = top_pts[np.abs(top_pts[:,1]-(mt29*top_pts[:,0]+bt29))<4]
    mt29, bt29 = np.polyfit(top_pts[:,0], top_pts[:,1], 1)
else:
    mt29, bt29 = 0.215, 257.0
print(f"ruler29 top edge line: y = {mt29:.5f}x + {bt29:.2f}, n={len(top_pts)}")
print("sample top edge pts:", [(int(x), round(y,1)) for x,y in top_pts[::8]])

ang = np.arctan(mt29)
u_dir = np.array([np.cos(ang), np.sin(ang)]) # along ruler to the right
n_dir = np.array([-np.sin(ang), np.cos(ang)]) # downward into ruler (perp to top edge)
# origin on top edge at x=300
P_org = np.array([300.0, mt29*300.0+bt29])
# unwrap top strip u in [-100..700] (along ruler from P_org), v in [0..45] downward
us = np.arange(-120, 720, 0.25)
vs = np.arange(0, 42, 0.5)
strip = np.zeros((len(vs), len(us)))
for j, v in enumerate(vs):
    pts = P_org[None,:] + (us[:,None]*u_dir[None,:]) + ((v+1.0)*n_dir[None,:])
    xi = np.round(pts[:,0]).astype(int); yi = np.round(pts[:,1]).astype(int)
    valid = (xi>=0)&(xi<im.width)&(yi>=0)&(yi<im.height)
    strip[j, valid] = g[yi[valid], xi[valid]]

# 1mm tick profile: average v=3..10 (short ticks all present here if length >10px)
prof = strip[6:20, :].mean(axis=0) # v from 3 to 10 px
# autocorrelation to find exact period near 5 px (0.25 step -> lag ~20 samples)
p_mean = prof - np.convolve(prof, np.ones(80)/80, mode="same")
ac = []
lags = np.arange(14, 28) # 3.5..7 px in 0.25 steps
for lg in lags:
    ac.append(np.sum(p_mean[:-lg]*p_mean[lg:]))
best_lg = lags[int(np.argmax(ac))]
# refine period via FFT
spec = np.abs(np.fft.rfft(p_mean*np.hanning(len(p_mean)), n=16384))
freqs = np.fft.rfftfreq(16384, d=0.25)
mask = (freqs > 0.16) & (freqs < 0.30)
kmax = np.argmax(spec*mask)
period = 1.0/freqs[kmax]
print(f"ruler29 tick period from FFT = {period:.4f} px (along ruler)")

# Fit lattice u = u0 + m*period over clean region u in [-80..600] maximizing sum of -prof at lattice points
best = None
for m in np.linspace(period*0.997, period*1.003, 121):
    for ph in np.linspace(0, m, 80, endpoint=False):
        # n range covering us
        ns = np.arange(int(np.floor((-80-ph)/m)), int(np.ceil((600-ph)/m)))
        pos = ph + ns*m
        vals = np.interp(pos, us, prof)
        # minimize mean value at ticks (dark minima)
        score = -np.mean(vals)
        if best is None or score > best[0]:
            best = (score, m, ph)
_, pitch_mm, ph = best
# refine phase locally per window via linear regression of local minima around ph+n*pitch_mm
idx_ns = np.arange(int(np.ceil((-80-ph)/pitch_mm)), int(np.floor((600-ph)/pitch_mm)))
centers = []
for n in idx_ns:
    uc = ph + n*pitch_mm
    sel = (us > uc-1.8) & (us < uc+1.8)
    sub_u = us[sel]; sub_p = prof[sel]
    k = int(np.argmin(sub_p))
    # parabolic min
    if 1 <= k < len(sub_p)-1:
        y0,y1,y2 = sub_p[k-1],sub_p[k],sub_p[k+1]
        den = y0-2*y1+y2
        off = 0.5*(y0-y2)/den if abs(den)>1e-6 else 0
    else: off=0
    centers.append(sub_u[k] + np.clip(off,-0.6,0.6)*0.25)
centers = np.array(centers)
A = np.vstack([idx_ns, np.ones_like(idx_ns)]).T
m_fit, b_fit = np.linalg.lstsq(A, centers, rcond=None)[0]
rms = np.std(centers - (m_fit*idx_ns + b_fit))
print(f"refined 1mm pitch = {m_fit:.5f} px, rms={rms:.3f}px ({rms/m_fit:.3f}mm), b(u at n=0)={b_fit:.2f}")

# Find 10mm major ticks (length > 20px -> sample strip v=16..24)
prof_long = strip[60:96, :].mean(axis=0) # v=15..24 px below top edge
# at each lattice n compute darkness in v=15..23
n_all = np.arange(int(np.ceil((-100-b_fit)/m_fit)), int(np.floor((700-b_fit)/m_fit)))
u_all = b_fit + n_all*m_fit
long_dark = []
for u in u_all:
    vals = [np.interp(v, vs, strip[:, int(np.argmin(np.abs(us-u)))]) for v in range(14,24)]
    long_dark.append(np.mean(vals))
long_dark = np.array(long_dark)
# major 10mm ticks have lower brightness (longer lines), 5mm medium, 1mm light at v14..23
# print indices where long_dark < threshold
thr = (np.percentile(long_dark, 10) + np.percentile(long_dark, 60))/2
maj_n = n_all[long_dark < thr]
print("10mm candidate n (mod 10):", sorted(set([int(x)%10 for x in maj_n])), "n diffs:", np.diff(maj_n)[:20], "count", len(maj_n))

# Locate tick above label '100' red digits: red pixels have R-G > 60 in region x=570..635,y=430..480
arr = np.asarray(im, dtype=float)
red = (arr[:,:,0] - arr[:,:,1] > 60)
ry, rx = np.where(red[430:485, 570:635])
rx = rx + 570; ry = ry + 430
# top of red label at y~435; find midpoint x of '100' ~ mean of rx (approx center of digits)
# better: project red centroid onto ruler along normal direction up to top edge
red_c = np.array([np.mean(rx), np.mean(ry)])
# compute u of red_c along u_dir relative P_org
u_red = np.dot(red_c - P_org, u_dir)
# find 10mm major tick nearest u_red
maj_u = b_fit + maj_n*m_fit
k_near = int(np.argmin(np.abs(maj_u - u_red)))
u_100 = maj_u[k_near]
n_100 = maj_n[k_near]
print(f"red '100' centroid x={red_c[0]:.1f}, u_red={u_red:.2f} -> nearest major tick u={u_100:.2f} (n={n_100}), offset px={u_red-u_100:.2f}")
# Also verify '90' and '110' ticks adjacent: spacing m_fit*10 px
# Define function ruler_mm(point): project point onto u axis using u_dir (perpendicular projection to ruler): mm = 100 + (u - u_100)/m_fit
def ruler_mm(pt):
    u = np.dot(np.asarray(pt, dtype=float) - P_org, u_dir)
    return 100.0 + (u - u_100)/m_fit

# Measure endpoints (pixel coords verified from crops):
pts_to_read = {
    "bracket top-left metal ear outer corner (172,255)": (172.0, 255.0),
    "bracket top-left flange bend outer (166,311)": (166.0, 311.0),
    "bracket left outer vertical plate edge mid (176,315)": (176.0, 315.0),
    "bracket fork upper prong tip (809,394)": (809.0, 394.0),
    "bracket fork lower prong tip (806,428)": (806.0, 428.0),
    "bracket main body bottom-right corner before prongs (750,367)": (750.0, 367.0),
    "gold finger insertion edge sample1 (795,130)": (795.0, 130.0),
    "gold finger insertion edge sample2 (793,185)": (793.0, 185.0),
    "PCB QR tab bottom edge (742,246)": (742.0, 246.0),
    "PCB mounting ear tab bottom (714,343)": (714.0, 343.0),
}
print("\nRuler readings (perpendicular projection onto ruler axis):")
for name, pt in pts_to_read.items():
    print(f"  {name}: {ruler_mm(pt):.2f} mm")

# Also compute bracket total span from leftmost metal plate edge to fork tip projected along ruler u:
u_left_plate = np.dot(np.array([169.0,285.0])-P_org, u_dir)
u_fork = np.dot(np.array([808.0,411.0])-P_org, u_dir)
print(f"Bracket span along ruler direction between (169,285) and (808,411): {(u_fork-u_left_plate)/m_fit:.2f} mm")
# Bracket height PCIe standard 120.65mm check between top mounting tab line and fork bottom line:
# Find line of bracket top edge parallel to ruler direction: bracket top outer edge runs from ~(168,257) to ~(720,363)? Actually shiny top rail of bracket runs from (180,255) to (715,358) -> slope (358-255)/(715-180)=0.1925 vs ruler slope mt29! Print direction of shiny bracket top rail!
# Sample bright rail points: along rail around y=255..360 find max brightness >210
rail=[]
for x in range(195, 700, 10):
    yexp = 255 + (x-180)*0.20
    ya,yb = int(yexp)-10, int(yexp)+10
    seg = g[ya:yb, x]
    k = int(np.argmax(seg))
    rail.append((x, ya+k))
rail=np.array(rail)
mr, br = np.polyfit(rail[:,0], rail[:,1], 1)
print(f"bracket shiny top rail line slope={mr:.5f} (ruler slope={mt29:.5f}), angle diff deg={np.degrees(np.arctan(mr)-np.arctan(mt29)):.2f}")
