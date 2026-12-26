from PIL import Image
import numpy as np
from pathlib import Path

base = Path('references/pcie_riser')
it_rgb = np.array(Image.open(base / '_amzimg_it_ds_07.jpg').convert('RGB')).astype(float)
gray = it_rgb.mean(axis=2)
R, G, B = it_rgb[:, :, 0], it_rgb[:, :, 1], it_rgb[:, :, 2]

# --- Find dim line & extension ticks on left 30 / 12 dims ---
def find_dim_and_ticks(box, dim_ang_range, thr=110):
    x0, y0, x1, y1 = box
    sub = gray[y0:y1, x0:x1]
    yy, xx = np.where(sub < thr)
    xx = xx + x0; yy = yy + y0
    best = None
    for ang in np.arange(dim_ang_range[0], dim_ang_range[1] + 1e-6, 0.2):
        th = np.radians(ang)
        rho = -xx * np.sin(th) + yy * np.cos(th)
        rmin = np.floor(rho.min())
        b = np.round(rho - rmin).astype(int)
        c = np.bincount(b)
        i = int(np.argmax(c))
        if best is None or c[i] > best[0]:
            best = (int(c[i]), ang, rmin + i)
    sc, ang, r = best
    th = np.radians(ang)
    u_dir = np.array([np.cos(th), np.sin(th)])  # along dim line
    u_perp = np.array([-np.sin(th), np.cos(th)])  # perpendicular (along extension ticks)
    # compute coords of all dark pixels in a wider box along perpendicular +-40px and along dim line
    # Use points already found plus nearby points: recompute from whole box with larger margin along perp
    s_perp = -xx * np.sin(th) + yy * np.cos(th)
    s_along = xx * np.cos(th) + yy * np.sin(th)
    # tick pixels: dark pixels with |s_perp - r| > 3 and < 35 (away from dim line)
    tick_mask = (np.abs(s_perp - r) > 3.0) & (np.abs(s_perp - r) < 35.0)
    st = s_along[tick_mask]
    # histogram of st in 1px bins -> ticks are sharp peaks
    tmin = np.floor(st.min())
    bins = np.round(st - tmin).astype(int)
    h = np.bincount(bins, minlength=int(bins.max()) + 1)
    # smooth slightly over 3px
    hs = np.convolve(h, np.ones(3), mode='same')
    # find peaks separated by > 15px with high counts
    peaks = []
    for i in range(2, len(hs) - 2):
        if hs[i] >= hs[i - 1] and hs[i] >= hs[i + 1] and hs[i] > 20:
            tpos = tmin + i
            if not peaks or tpos - peaks[-1][0] > 12:
                peaks.append((tpos, int(hs[i])))
            elif hs[i] > peaks[-1][1]:
                peaks[-1] = (tpos, int(hs[i]))
    # convert peak s_along positions to 2D points on dim line: point P satisfies P.u_perp = r and P.u_dir = s
    pts = []
    for s, hcount in peaks:
        # P = s*u_dir + r*u_perp (since u_dir, u_perp orthonormal)
        P = s * u_dir + r * u_perp
        pts.append((round(float(s), 2), round(float(P[0]), 1), round(float(P[1]), 1), hcount))
    return {'ang': round(float(ang), 2), 'score': sc, 'r': r, 'line_dir': u_dir, 'perp_dir': u_perp, 'tick_peaks_on_line': pts}

print('--- IT07 30 dim (leftmost vertical-ish dim) ---')
d30 = find_dim_and_ticks((175, 1060, 245, 1235), (96, 115), 110)
print(d30)
print('--- IT07 12 dim (next to 30, to its right) ---')
d12 = find_dim_and_ticks((225, 1125, 285, 1265), (96, 115), 110)
print(d12)
print('--- IT07 top 16 dim (vertical dim at top-left around x=565..580, y=135..255) ---')
d16 = find_dim_and_ticks((545, 125, 600, 265), (82, 98), 110)
print(d16)

# Compute distances between tick peaks to identify which are the extension ticks of each dim
for name, d in [('30', d30), ('12', d12), ('16', d16)]:
    tps = d['tick_peaks_on_line']
    print(f'{name} dim candidate tick positions along line (s, x, y, strength):', tps)
    if len(tps) >= 2:
        dists = []
        for i in range(len(tps)):
            for j in range(i + 1, len(tps)):
                dists.append((round(tps[j][0] - tps[i][0], 1), i, j))
        print('  pair s-distances px:', sorted(dists))

# --- Ribbon 80 measurement: print 2D local std column profile averaged over bundle height ---
from numpy.lib.stride_tricks import sliding_window_view
# In it07 ribbons are slanted parallel to u (angle ~9.5 deg? Actually bottom hole u angle = 9.08 deg, 80 dim line angle = 9.5 deg — bundles run along direction from bottom slot UP to top male, which is roughly VERTICAL in image (angle ~ -80 deg, i.e. perpendicular to 80 dim line)!)
# Yes! 80 line is perpendicular to ribbon run direction! Ribbons run along n80 = (0.165, -0.986) (up-right slightly), and 80 measures across their WIDTHS along u80!
# So sample along u80 (across bundles) integrating over a long length ALONG ribbon direction (perpendicular to u80) -> strands are parallel to n80, so integrating along n80 smooths out strand grooves? NO! If strands run along n80, brightness variation ACROSS u80 is the strand pattern! Integrating along n80 (over 80px length along strands) PRESERVES strand peaks and averages noise!
u80 = np.array([np.cos(np.radians(9.5)), np.sin(np.radians(9.5))])
n80 = np.array([-u80[1], u80[0]]) # points up-right (-y in screen? u80=(0.986,0.165) -> -u80[1]=-0.165, u80[0]=0.986 -> ( -0.165, 0.986) points DOWN-left! Use -n80 = (0.165,-0.986) pointing UP toward top!)
n80_up = np.array([u80[1], -u80[0]]) # (0.165, -0.986) points UP toward top end
p1 = np.array([518.9, 713.4]); p2 = np.array([914.5, 779.6])
s80_px_per_mm = np.linalg.norm(p2 - p1) / 80.0

# Sample along u80 at s_mm from -15 to +95 (step 0.1mm) and average grayscale along ribbon direction n80_up from d=0 to +120 px (well inside ribbon straight span above 80 line)
ss_mm = np.arange(-15, 95, 0.1)
ds = np.arange(-20, 160, 2.0) # along n80_up from 20px below 80 line to 160px above
prof = np.zeros(len(ss_mm))
for j, dpx in enumerate(ds):
    pts = p1[None, :] + (ss_mm * s80_px_per_mm)[:, None] * u80[None, :] + dpx * n80_up[None, :]
    xi = np.clip(np.round(pts[:, 0]).astype(int), 0, gray.shape[1] - 1)
    yi = np.clip(np.round(pts[:, 1]).astype(int), 0, gray.shape[0] - 1)
    prof += gray[yi, xi]
prof /= len(ds)
# compute local std along ss (window 7px = 1.4mm) to measure strand stripe contrast -> high on ribbons, ~0 on smooth background gaps!
win = np.lib.stride_tricks.sliding_window_view(prof, 21) # 2.1mm window
lstd = win.std(axis=1)
lstd_x = ss_mm[10:-10]
# print profile every 1mm
print('\nIT07 ribbon contrast along 80-axis (s_mm rel to 80 left endpoint : local std over 2.1mm, mean brightness):')
out = []
for target in range(-10, 92, 2):
    idx = int(np.argmin(np.abs(lstd_x - target)))
    out.append(f'{lstd_x[idx]:5.1f}:{lstd[idx]:4.1f}/{prof[idx+10]:3.0f}')
print(' '.join(out))

# Determine bundle intervals where lstd > threshold (half of median ribbon plateau)
plateau = np.percentile(lstd, 85)
thr = plateau * 0.55
on = lstd > thr
runs = []
st = None
for i, v in enumerate(on):
    if v and st is None: st = i
    if (not v or i == len(on) - 1) and st is not None:
        e = i if not v else i + 1
        if lstd_x[e - 1] - lstd_x[st] > 2.0:
            runs.append((round(float(lstd_x[st]), 2), round(float(lstd_x[e - 1]), 2), round(float(lstd_x[e - 1] - lstd_x[st]), 2)))
        st = None
print('IT07 ribbon bundle intervals along 80mm axis (mm from 80 line left endpoint, thr=%.1f):' % thr, runs)

# Also check what lies OUTSIDE [0,80]: intervals from -15 to +95 shows if narrow leftmost cable is included
# Measure strand pitch inside each bundle via FFT autocorrelation of prof (not smoothed) restricted to interior of each bundle
for a, b, w in runs:
    sel = (lstd_x > a + 2) & (lstd_x < b - 2)
    seg = prof[sel] - prof[sel].mean()
    if len(seg) < 50: continue
    # sample spacing of lstd_x is ~0.109mm? Actually ss_mm step was 0.1mm so lstd_x step = 0.1mm!
    step_mm = float(np.median(np.diff(lstd_x)))
    nfft = 1 << (2 * len(seg)).bit_length()
    F = np.fft.rfft(seg, nfft)
    ac = np.fft.irfft(F * np.conj(F), nfft)[:len(seg)]
    # strand pitch expected 0.8..2.5 mm -> lags in samples = 8..25
    lo = int(0.7 / step_mm); hi = int(2.5 / step_mm)
    lag = lo + int(np.argmax(ac[lo:hi]))
    # refine parabolic peak around lag
    if 0 < lag < len(ac) - 1:
        y0, y1, y2 = ac[lag - 1], ac[lag], ac[lag + 1]
        denom = (y0 - 2 * y1 + y2)
        delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-9 else 0.0
        lag_f = (lag + delta) * step_mm
    else:
        lag_f = lag * step_mm
    print(f'  bundle {a}..{b} (w={w}mm): strand pitch = {lag_f:.3f} mm (ac={ac[lag]/ac[0]:.2f}), est strands = {w/lag_f:.1f} (or interior span {w:.1f}/pitch)')

# Now with proper sy from 30 dim, compute bottom feature Y levels & X positions:
# Pick the two main tick peaks of d30 separated by ~30mm (check d30 output above). We'll compute sy automatically once we know correct pair.
