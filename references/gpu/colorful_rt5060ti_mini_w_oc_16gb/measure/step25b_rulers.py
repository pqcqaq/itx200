import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image
from imgutil import load, MEASURE, grid_crop

rel30 = "extra/_work/raw/chiphell/ch_p3_030.jpg"
im30 = load(rel30)
g30 = np.asarray(im30.convert("L"), dtype=float)

# 1mm ticks from left edge of ruler: find left edge x of ruler first (white ruler on white bg hard, but tick start x has dark pixels)
# From previous minima at x=487..502 every 6.1px -> ticks start around x=487. Fit lattice over y=5..205 (above card top y~217, unobstructed!)
prof = g30[0:212, 488:503].mean(axis=1)
mins = []
for y in range(2, 210):
    if prof[y] < prof[y-1] and prof[y] <= prof[y+1] and prof[y] < 175:
        if not mins or y - mins[-1] > 3.5:
            mins.append(y)
mins = np.array(mins, dtype=float)
# linear fit y = a + b*n
n = np.arange(len(mins))
b30, a30 = np.polyfit(n, mins, 1)
print(f"ch_p3_030 1mm tick lattice: y = {a30:.3f} + {b30:.4f}*n (n=0..{len(mins)-1}), rms={np.std(mins-(a30+b30*n)):.3f}px")

# Long 10mm ticks: sample further right where only 10mm ticks (and 5mm?) reach. Find for each tick its horizontal length by scanning right from x=487 at y=a30+b30*n
lengths = []
for i in range(len(mins)):
    y = int(round(a30+b30*i))
    # darkness run from x=487 rightwards
    row = g30[y, 486:650]
    dark_xs = np.where(row < 155)[0]
    # find contiguous run starting near 0..3
    length = 0
    for dx in range(0, 80):
        if g30[y, 486+dx] < 160:
            length = dx
        elif dx - length > 3:
            break
    lengths.append((i, a30+b30*i, length))
print("tick (index, y, length_px) first 30:", [(i, round(y,1), l) for i,y,l in lengths[:30]])

# Identify 10mm ticks by length > threshold (inspect max lengths)
lens = np.array([l for _,_,l in lengths])
print("length percentiles:", np.percentile(lens, [10,25,50,75,90,95,100]))
# group ticks with length > 22 (10mm major ticks likely ~30px, 5mm ~20px)
for thr in [18, 22, 26]:
    maj = [(i,y) for i,y,l in lengths if l >= thr]
    if len(maj) >= 3:
        diffs = np.diff([m[0] for m in maj])
        print(f"thr={thr}: major tick indices diffs={diffs[:15]}, first indices {[m[0] for m in maj[:10]]}")

# Card top & bottom edge y at clean x columns (card ~70-90, bg ~245)
tops, bots = [], []
for x in list(range(140, 480, 5)) + list(range(650, 800, 5)):
    col = g30[190:480, x]
    # find crossing of 165 from white (>220) to card (<110)
    ty = by = None
    for i in range(len(col)-1):
        if ty is None and col[i] > 180 and col[i+1] < 130:
            ty = 190 + i + (col[i]-180)/(col[i]-col[i+1]+1e-9) if False else 190+i + (col[i]-155)/(col[i]-col[i+1]+1e-9)
        if by is None and col[i] < 130 and col[i+1] > 180:
            by = 190 + i + (155-col[i])/(col[i+1]-col[i]+1e-9)
    if ty is not None and by is not None and 15 < by-ty < 270:
        tops.append(ty); bots.append(by)
print(f"ch_p3_030 card top y median={np.median(tops):.2f}, bottom y median={np.median(bots):.2f}, height px={np.median(bots)-np.median(tops):.2f}")
# scale mm from b30: mm = (y - y0)/b30 -> thickness = (bot - top)/b30 mm (independent of zero offset!)
print(f"=> Direct ruler-scale thickness (bottom - top)/px_per_mm = {(np.median(bots)-np.median(tops))/b30:.2f} mm!")

# Determine absolute ruler zero y0: find label '10','20'.. positions via OCR-ish or use major tick spacing. Major 10mm tick y should align with center of number labels: print maj ticks with length>25 and their n index mod 10
for i,y,l in lengths:
    if l >= 25 and i < 80:
        print(f"  long tick n={i}, y={y:.1f}, len={l}", end="")
print()
# Also ticks visible BELOW card bottom (y>459) if any: check rows 460..490 in x=488..520
prof_b = g30[455:500, 488:503].mean(axis=1)
print("rows 455..499 tick profile minima:", [455+i for i in range(1,len(prof_b)-1) if prof_b[i]<prof_b[i-1] and prof_b[i]<=prof_b[i+1] and prof_b[i]<170])

# --- ch_p3_028 length ruler ---
rel28 = "extra/_work/raw/chiphell/ch_p3_028.jpg"
im28 = load(rel28)
g28 = np.asarray(im28.convert("L"), dtype=float)
top_e = []
for x in range(50, 470, 5):
    yexp = 232 + x*0.15
    ya,yb = int(yexp)-25, int(yexp)+25
    col = g28[ya:yb, x]
    gr = np.diff(col)
    k = int(np.argmax(gr))
    top_e.append((x, ya+k+0.5))
top_e = np.array(top_e)
mt28, bt28 = np.polyfit(top_e[:,0], top_e[:,1], 1)
top_e = top_e[np.abs(top_e[:,1]-(mt28*top_e[:,0]+bt28))<2.0]
mt28, bt28 = np.polyfit(top_e[:,0], top_e[:,1], 1)
print(f"\nch_p3_028 ruler top edge line: y={mt28:.5f}x+{bt28:.2f}")
angle = np.arctan(mt28)
u_dir = np.array([np.cos(angle), np.sin(angle)])
n_dir = np.array([-np.sin(angle), np.cos(angle)]) # down-left? for angle>0 (line slopes down-right), normal pointing down-right is (-sin, cos): x decreases, y increases -> perpendicular down-left of line; verify point inside ruler (x=500, y=400) side
# ensure n_dir points into ruler (toward increasing y roughly): n_dir = ( -sin, cos ) has cos>0 so y increases -> downward into ruler yes
strip = np.full((70, 980), 255.0)
for ui in range(980):
    for vi in range(70):
        p = np.array([0.0, bt28]) + ui*u_dir + (vi+1)*n_dir
        xi, yi = int(round(p[0])), int(round(p[1]))
        if 0<=xi<im28.width and 0<=yi<im28.height:
            strip[vi, ui] = g28[yi, xi]
# save strip at 2x width with grid every 50 u
from PIL import ImageDraw
sim = Image.fromarray(strip.astype(np.uint8)).resize((980*2, 70*4)).convert("RGB")
dr = ImageDraw.Draw(sim)
for u in range(0, 980, 20):
    px = u*2
    dr.line([(px,0),(px,15)], fill=(255,0,0), width=1)
    if u%100==0: dr.text((px+2,0), str(u), fill=(255,0,0))
sim.save(f"{MEASURE}/ruler28_unwrapped.png")

# long ticks (10mm) detection in strip v=10..32
prof_l = strip[10:32, :].mean(axis=0)
cand = []
for u in range(2, 978):
    if prof_l[u] <= prof_l[u-1] and prof_l[u] < prof_l[u+1] and prof_l[u] < 180:
        if not cand or u-cand[-1] > 15:
            cand.append(u)
        elif prof_l[u] < prof_l[cand[-1]]:
            cand[-1] = u
print("long tick u candidates:", cand, "diffs:", np.diff(cand))

# shroud right outer edge x (card -> white bg) for y=30..210:
exs=[]
for y in range(25, 215, 5):
    row = g28[y, 470:550]
    for i in range(len(row)-1):
        if row[i]<140 and row[i+1]>225:
            exs.append(470+i + (140-row[i])/(140-row[i+1]+1e-9)*0 + 0.5)
            break
print("shroud right edge x median:", np.median(exs), "mean:", np.mean(exs), "min/max:", min(exs), max(exs))

# --- ch_p3_029 height ruler ---
grid_crop("extra/_work/raw/chiphell/ch_p3_029.jpg", (95, 250, 980, 590), 1, 50, "ruler29_full_grid.png")
