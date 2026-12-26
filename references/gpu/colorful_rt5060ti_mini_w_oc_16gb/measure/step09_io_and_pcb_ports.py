import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from imgutil import load, grid_crop, draw_annots

# 1) PCB left 4 metal port shells in img_07: measure y edges from vertical profile through bright shell area x=165..200
im = load("expreview_w_1000/img_07.jpg")
g = np.asarray(im.convert("L"), dtype=float)
prof = g[:, 170:200].mean(axis=1)
print("=== img_07 left port shells vertical profile (x=170..200) ===")
# shells are bright (>130) from y=180..520, gaps darker (<100)
in_shell = False
segs = []
for y in range(175, 535):
    bright = prof[y] > 125
    if bright and not in_shell:
        y0 = y; in_shell = True
    elif not bright and in_shell:
        segs.append((y0, y-1, y-y0)); in_shell = False
if in_shell: segs.append((y0, 534, 535-y0))
print("bright shell y segments (thr 125):", segs)
# also print gradient edges near each segment
for y0,y1,_ in segs:
    # refine using half-max crossing
    base_in = np.median(prof[y0+10:y1-10])
    half = (base_in + 50)/2
    ya = y0
    while ya < y0+15 and prof[ya] < half: ya += 1
    yb = y1
    while yb > y1-15 and prof[yb] < half: yb -= 1
    print(f"  refined y {ya-0.5:.1f} .. {yb+0.5:.1f}, height_px={yb-ya+1:.1f}, center={(ya+yb)/2:.2f}")
# shell x extent at middle of each shell
for y0,y1,_ in segs:
    yc = int((y0+y1)/2)
    row = g[yc, 145:225]
    xs = np.where(row > 120)[0] + 145
    if len(xs):
        print(f"  shell at y={yc}: bright x range {xs.min()}..{xs.max()} width={xs.max()-xs.min()+1}px")
pitch_scale = 4.22540
# print port pitch mm
centers = [ (s[0]+s[1])/2 for s in segs ]
print("port y centers px:", centers, "spacings px:", np.diff(centers), "spacings mm (at finger scale):", [round(d/pitch_scale,3) for d in np.diff(centers)])
print("shell heights mm (at finger scale):", [round(s[2]/pitch_scale,3) for s in segs])

# 2) img_03 horizontal profiles through ports and shells
im3 = load("expreview_w_1000/img_03.jpg")
g3 = np.asarray(im3.convert("L"), dtype=float)
# find port rows: dark interiors of ports around y=395..440
prof_row = g3[390:440, :].mean(axis=1)
print("\nimg_03 port dark interior row range (min y):", 390+int(np.argmin(prof_row)), "min val", prof_row.min())
# sample vertical slice at port center x=260 to find y bounds
col = g3[:, 255]
print("img_03 col x=255 values y=370..465:")
for y in range(370, 466, 2):
    print(f"{y}:{col[y]:.0f}", end=" ")
print()
# horizontal profile of port interior at y=415
hrow = g3[410:425, :].mean(axis=0)
dark = hrow < 60
segs_x = []
ind = False
for x in range(150, 800):
    if dark[x] and not ind: x0=x; ind=True
    elif not dark[x] and ind: segs_x.append((x0,x-1,x-x0)); ind=False
print("img_03 dark port interiors x segs (y=410..425, thr<60):", segs_x)
cxs = [(a+b)/2 for a,b,_ in segs_x]
if len(cxs)==4:
    print("port center xs:", cxs, "diffs px:", np.diff(cxs))
# outer metal shell edges via grid crops
grid_crop("expreview_w_1000/img_03.jpg", (180, 370, 760, 455), 3, 10, "img03_ports_grid.png")
grid_crop("expreview_w_1000/img_03.jpg", (60, 160, 990, 360), 2, 50, "img03_windows_grid.png")
grid_crop("extra/_work/raw/kool_17826/k_008.jpg", (270, 295, 970, 520), 2, 25, "k008_full_grid.png")

# 3) official_09 I/O bracket right half
grid_crop("official/official_09.jpg", (575, 330, 1100, 565), 2, 25, "official09_io_grid.png")
# official_09 power top left half
grid_crop("official/official_09.jpg", (45, 315, 560, 560), 2, 25, "official09_pwr_grid.png")
