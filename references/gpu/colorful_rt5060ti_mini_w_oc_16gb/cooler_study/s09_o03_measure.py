import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, math
import numpy as np
from PIL import Image, ImageDraw
from cs_util import BASE, CS, load_rel, save_cs, font

im = load_rel("official/official_03.jpg")
g = np.asarray(im.convert("L"), dtype=float)
arr = np.asarray(im, dtype=float)
prof = g[898:912, :].mean(axis=0)
n_list = np.array(list(range(0, 11)) + list(range(13, 84)), dtype=float)
mid_ns = np.concatenate([np.arange(0,10)+0.5, np.arange(13,83)+0.5])
xs_grid = np.arange(len(prof), dtype=float)
best = None
for m in np.linspace(4.312, 4.324, 121):
    bs = np.linspace(399.5, 401.0, 76)
    pos_c = bs[:,None] + (n_list*m)[None,:]
    pos_g = bs[:,None] + (mid_ns*m)[None,:]
    vc = np.interp(pos_c.ravel(), xs_grid, prof).reshape(pos_c.shape).mean(axis=1)
    vg = np.interp(pos_g.ravel(), xs_grid, prof).reshape(pos_g.shape).mean(axis=1)
    sc = vc - vg
    i = int(np.argmax(sc))
    if best is None or sc[i] > best[0]:
        best = (float(sc[i]), float(m), float(bs[i]))
_, m, b = best
# Y=0: gold finger bottom line y at x=b (measured 913.053 with slope 0.000005)
y_bot = 913.05
def x2mm(x): return (x - b)/m + 45.13
def y2mm(y): return (y_bot - y)/m
def mm2x(X): return b + (X - 45.13)*m
def mm2y(Y): return y_bot - Y*m
print(f"o03 final calib: m={m:.5f}, b={b:.3f}, y_bot={y_bot:.3f}, contrast={best[0]:.2f}")
print(f"X=0 at x={mm2x(0):.2f}, X=128.78 at x={mm2x(128.78):.2f}, X=44.48 at x={mm2x(44.48):.2f}")

# --- Shroud outer edges ---
# Scan top edge y around 375..405 for x in clean ranges (left of fan, right of fan, near middle)
print("\n--- Shroud outer top/bottom/left/right edge profiles ---")
for Xmm in [0, 5, 15, 25, 165, 172, 176]:
    xp = int(round(mm2x(Xmm)))
    seg = g[375:410, xp]
    # print values compactly
    print(f"top profile X={Xmm} (x={xp}): " + " ".join(f"{375+i}:{v:.0f}" for i, v in enumerate(seg[::2])))

for Xmm in [0, 5, 15, 25, 165, 172, 176]:
    xp = int(round(mm2x(Xmm)))
    seg = g[845:885, xp]
    print(f"bot profile X={Xmm} (x={xp}): " + " ".join(f"{845+i}:{v:.0f}" for i, v in enumerate(seg[::2])))

for Ymm in [30, 50, 70, 90, 110]:
    yp = int(round(mm2y(Ymm)))
    seg = g[yp, 175:220]
    print(f"left profile Y={Ymm} (y={yp}): " + " ".join(f"{175+i}:{v:.0f}" for i, v in enumerate(seg)))
    seg = g[yp, 965:1000]
    print(f"right profile Y={Ymm} (y={yp}): " + " ".join(f"{965+i}:{v:.0f}" for i, v in enumerate(seg)))

# Bracket extent in o03: left metal bracket below/left of shroud
print("\n--- Bracket / PCB extent below shroud (y 880..1010) ---")
for y in [920, 940, 960, 980, 1000]:
    row = g[y, 160:320]
    # print transitions
    print(f"y={y} (Y={y2mm(y):.1f}) x=160..215 gray:", [int(v) for v in row[:56:2]])
# Gold finger bottom is Y=0 at y=913.05. Where is bracket bottom tip? Scan left bracket x~185..205 down to y=1060
for x in [185, 190, 195, 200, 205]:
    col = g[900:1060, x]
    # find last non-bg pixel (bg in lower half? below card is light gray gradient bg ~235)
    ys = np.where(col < 215)[0] + 900
    print(f"bracket col x={x}: last y with g<215 = {ys.max() if len(ys) else None} -> Y={y2mm(ys.max()) if len(ys) else None:.2f}, last<180 = {(np.where(col<180)[0]+900).max() if len(np.where(col<180)[0]) else None}")

# Also bracket top (mounting tab above shroud?): check above shroud top y 340..390 around x 175..215
for x in [175, 180, 185, 190, 195, 200]:
    col = g[330:400, x]
    ys = np.where(col < 215)[0] + 330
    print(f"bracket top col x={x}: first y<215 = {ys.min() if len(ys) else None} -> Y={y2mm(ys.min()) if len(ys) else None}")

# Draw annotated mm grid over full top card (including bracket) so we can read everything visually with exact mm
x0c, y0c, x1c, y1c = 155, 345, 1005, 1035
sc = 1.5
crop = im.crop((x0c, y0c, x1c, y1c)).resize((int((x1c-x0c)*sc), int((y1c-y0c)*sc)), Image.Resampling.LANCZOS)
d = ImageDraw.Draw(crop)
fnt = font(13)
def tr(x, y): return ((x-x0c)*sc, (y-y0c)*sc)
for X in range(-15, 195, 5):
    colr = (255, 40, 40) if X % 50 == 0 else ((0, 220, 255) if X % 10 == 0 else (0, 150, 180))
    d.line([tr(mm2x(X), mm2y(-20)), tr(mm2x(X), mm2y(145))], fill=colr, width=2 if X%50==0 else 1)
    if X % 10 == 0:
        d.text((tr(mm2x(X), mm2y(142))[0]-8, 4), f"{X}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
for Y in range(-20, 146, 5):
    colr = (255, 40, 40) if Y in (0,) or Y % 50 == 0 else ((0, 220, 255) if Y % 10 == 0 else (0, 150, 180))
    d.line([tr(mm2x(-10), mm2y(Y)), tr(mm2x(190), mm2y(Y))], fill=colr, width=2 if Y%50==0 else 1)
    if Y % 10 == 0:
        d.text((2, tr(mm2x(-10), mm2y(Y))[1]-7), f"{Y}", fill=(255,255,0), font=fnt, stroke_width=2, stroke_fill=(0,0,0))
save_cs(crop, "verify/o03_top_mm_grid_clean.png")

json.dump({"m": m, "b": b, "y_bot": y_bot}, open(os.path.join(CS, "o03_calib.json"), "w"), indent=2)
