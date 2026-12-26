import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, grid_crop, font

# --- 1) ch_p3_030 vertical ruler across tail thickness ---
rel30 = "extra/_work/raw/chiphell/ch_p3_030.jpg"
im30 = load(rel30)
g30 = np.asarray(im30.convert("L"), dtype=float)
grid_crop(rel30, (470, 0, 655, 500), 2, 20, "ruler30_ticks_grid.png")
# Inspect horizontal bands of ticks: ruler left edge ~ x=486, ticks go right.
for xr in [(487,502),(487,515),(500,520),(620,635),(640,655)]:
    prof = g30[0:490, xr[0]:xr[1]].mean(axis=1)
    # dark tick minima
    mins = []
    for y in range(2, 488):
        if prof[y] < prof[y-1] and prof[y] <= prof[y+1] and prof[y] < 150:
            if not mins or y - mins[-1] > 3:
                mins.append(y)
    print(f"ruler30 x={xr} dark minima count={len(mins)}, first 25: {mins[:25]}")
# card top/bottom edges at x=200 and x=750 (away from ruler): find transitions black (<80) vs white bg (>230)
for x in [160, 220, 300, 720, 790]:
    col = g30[180:490, x]
    # top transition white->black
    top_y = None; bot_y = None
    for i in range(len(col)-1):
        if col[i]>200 and col[i+1]<100 and top_y is None:
            top_y = 180+i + (col[i]-150)/(col[i]-col[i+1])
        if col[i]<100 and col[i+1]>200:
            bot_y = 180+i + (100-col[i])/(col[i+1]-col[i])
    print(f"ch_p3_030 card x={x}: top edge y={top_y:.2f}, bottom edge y={bot_y:.2f}")

# --- 2) ch_p3_028 length ruler: find ruler top edge line and 10mm long ticks ---
rel28 = "extra/_work/raw/chiphell/ch_p3_028.jpg"
im28 = load(rel28)
g28 = np.asarray(im28.convert("L"), dtype=float)
grid_crop(rel28, (430, 200, 620, 500), 2, 10, "ruler28_end_grid.png")
# ruler top edge: bright ruler (~230) vs dark card (~40) on left and white bg on right -> along x=100..450 top edge of ruler is around y=230..300
top_e = []
for x in range(50, 470, 5):
    yexp = 232 + (x-0)*0.15
    ya,yb = int(yexp)-25, int(yexp)+25
    col = g28[ya:yb, x]
    # max positive gradient dark card -> white ruler
    gr = np.diff(col)
    k = int(np.argmax(gr))
    top_e.append((x, ya+k+0.5))
top_e = np.array(top_e)
mt28, bt28 = np.polyfit(top_e[:,0], top_e[:,1], 1)
print(f"\nch_p3_028 ruler top edge: y={mt28:.5f}x+{bt28:.2f}")
# Find 10mm long ticks perpendicular (vertical-ish) below top edge: project darkness along band 0..38px below top edge after rotating/shearing to ruler coords
# build rectified ruler strip: u along ruler x (0..980), v perpendicular downward from top edge (0..50px)
angle = np.arctan(mt28)
u_dir = np.array([np.cos(angle), np.sin(angle)])
n_dir = np.array([-np.sin(angle), np.cos(angle)]) # downward (positive y)
strip = np.zeros((55, 980), dtype=float)
for ui in range(980):
    for vi in range(55):
        p = np.array([0.0, bt28]) + ui*u_dir + (vi+2)*n_dir # origin x=0 on line
        xi, yi = int(round(p[0])), int(round(p[1]))
        if 0<=xi<im28.width and 0<=yi<im28.height:
            strip[vi, ui] = g28[yi, xi]
# sum darkness over v=8..35 (long ticks reach down >25px, short 1mm ticks reach only ~10px)
prof_long = strip[12:34, :].mean(axis=0)
mins = []
for u in range(2, 978):
    if prof_long[u] < prof_long[u-1] and prof_long[u] <= prof_long[u+1] and prof_long[u] < 175:
        if not mins or u-mins[-1] > 15:
            mins.append(u)
        elif prof_long[u] < prof_long[mins[-1]]:
            mins[-1] = u
print("ch_p3_028 long tick candidate u positions:", mins, "diffs:", np.diff(mins))
# Save strip image enlarged for visual reading of ticks & labels
Image.fromarray(strip.astype(np.uint8)).resize((980*2, 55*4)).save(f"{MEASURE}/ruler28_unwrapped.png")
# Find shroud right vertical edge x (outer boundary of card on right around x=512): sample y=60..220 where card meets white bg on right
edge_xs = []
for y in range(40, 210, 5):
    row = g28[y, 480:545]
    # transition dark card (<100) to white bg (>240)
    for i in range(len(row)-1):
        if row[i]<120 and row[i+1]>220:
            edge_xs.append(480+i+0.5)
            break
print("ch_p3_028 shroud right outer edge x samples (y=40..210):", edge_xs[:10], "mean:", np.mean(edge_xs))

# --- 3) ch_p3_029 bracket height ruler ---
rel29 = "extra/_work/raw/chiphell/ch_p3_029.jpg"
im29 = load(rel29)
grid_crop(rel29, (95, 250, 980, 590), 1, 50, "ruler29_full_grid.png")
# unwrap ruler along its direction: ruler top edge passes near (130,285) to (800,360)? Actually ruler long axis from (100,430) to (980,595)? Let's find bright ruler band via crop inspect.
g29 = np.asarray(im29.convert("L"), dtype=float)
# save coarse edge map or print brightness along columns to find ruler top/bottom edges
for x in [150, 300, 500, 700, 850]:
    col = g29[260:600, x]
    # find long bright segment (>170)
    ys = np.where(col>165)[0]+260
    print(f"ch_p3_029 x={x} bright runs min/max y: {ys.min() if len(ys) else None}..{ys.max() if len(ys) else None}")
