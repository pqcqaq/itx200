import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from imgutil import load, grid_crop

def measure_front(rel, approx, label):
    im = load(rel)
    g = np.asarray(im.convert("L"), dtype=float)
    x0,x1,y0,y1 = approx['x0'], approx['x1'], approx['y0'], approx['y1']
    # vertical edges: average columns profile over clean y bands avoiding fan ring & text (e.g. near top y0+10..y0+40 or corners)
    # Use outer boundary detection via gradient along rows in specified clean strips
    print(f"\n=== {label} ({rel}, size {im.size}) ===")
    for tag, (ya,yb) in approx['left_strips']:
        prof = g[ya:yb, x0-20:x0+20].mean(axis=1) if False else g[ya:yb, x0-20:x0+20].mean(axis=0)
        gr = np.diff(prof)
        k = int(np.argmax(np.abs(gr)))
        print(f"left strip y={ya}..{yb}: edge at x≈{x0-20+k}..{x0-20+k+1}, grad={gr[k]:.1f}, vals around: {[round(v,1) for v in prof[max(0,k-2):k+4]]}")
    for tag, (ya,yb) in approx['right_strips']:
        prof = g[ya:yb, x1-20:x1+20].mean(axis=0)
        gr = np.diff(prof)
        k = int(np.argmax(np.abs(gr)))
        print(f"right strip y={ya}..{yb}: edge at x≈{x1-20+k}..{x1-20+k+1}, grad={gr[k]:.1f}, vals around: {[round(v,1) for v in prof[max(0,k-2):k+4]]}")
    for tag, (xa,xb) in approx['top_strips']:
        prof = g[y0-20:y0+25, xa:xb].mean(axis=1)
        gr = np.diff(prof)
        k = int(np.argmax(np.abs(gr)))
        print(f"top strip x={xa}..{xb}: edge at y≈{y0-20+k}..{y0-20+k+1}, grad={gr[k]:.1f}, vals: {[round(v,1) for v in prof[max(0,k-2):k+4]]}")
    for tag, (xa,xb) in approx['bot_strips']:
        prof = g[y1-20:y1+25, xa:xb].mean(axis=1)
        gr = np.diff(prof)
        k = int(np.argmax(np.abs(gr)))
        print(f"bot strip x={xa}..{xb}: edge at y≈{y1-20+k}..{y1-20+k+1}, grad={gr[k]:.1f}, vals: {[round(v,1) for v in prof[max(0,k-2):k+4]]}")

# Generate grid crops first for exact reading of edges on USER and orig_38 and k_002
grid_crop("USER", (240, 325, 300, 375), 5, 5, "user_tl.png")
grid_crop("USER", (950, 325, 1000, 375), 5, 5, "user_tr.png")
grid_crop("USER", (240, 760, 310, 910), 3, 10, "user_bl_bracket.png")
grid_crop("USER", (440, 775, 830, 840), 2, 10, "user_fingers_strip.png")
grid_crop("expreview_w/orig_38.jpg", (0,0,1200,800), 1, 100, "orig38_full_grid.png")

# USER quick profiles at guessed locations
g_user = np.asarray(load("USER").convert("L"), dtype=float)
# print vertical profiles at x=350 (shroud top/bottom) and horizontal profiles at y=400 (left/right shroud)
for x in [320, 360, 920, 950]:
    col = g_user[325:360, x]
    print(f"USER top col x={x} y=325..359:", [int(v) for v in col])
for x in [320, 360, 920, 950]:
    col = g_user[760:800, x]
    print(f"USER bottom col x={x} y=760..799:", [int(v) for v in col])
for y in [370, 420, 750]:
    row = g_user[y, 245:280]
    print(f"USER left row y={y} x=245..279:", [int(v) for v in row])
    row2 = g_user[y, 960:995]
    print(f"USER right row y={y} x=960..994:", [int(v) for v in row2])
# finger bottom rows profile averaged over long finger segment
prof_f = g_user[780:840, 510:760].mean(axis=1)
print("USER finger area rows y=780..839 mean L:", [round(v,1) for v in prof_f])
# bracket lowest points: search non-white pixels near x=245..275, y=820..910 (background is 255 white)
for y in range(820, 905):
    row = g_user[y, 240:280]
    mn = row.min()
    if y%2==0 or mn < 200:
        print(f"USER bracket y={y} min={mn:.0f} at x={240+int(np.argmin(row))}", end=" | ")
print()
