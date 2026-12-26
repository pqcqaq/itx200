import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import json
import numpy as np
from PIL import Image, ImageDraw

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
im = Image.open(BASE + "/expreview_hi1200/backplate_outer_full.jpg").convert("RGB")
W, H = im.size
arr = np.asarray(im).astype(float)
g = arr.mean(axis=2)

# Save grid overlay to read 4 big spring hole centers & perimeter corners visually first
out = im.copy()
d = ImageDraw.Draw(out)
for x in range(0, W, 100):
    d.line([(x, 0), (x, H)], fill=(255, 0, 0), width=1)
    d.text((x+2, 4), str(x), fill=(255, 0, 0))
for y in range(0, H, 100):
    d.line([(0, y), (W, y)], fill=(0, 170, 0), width=1)
    d.text((2, y+2), str(y), fill=(0, 150, 0))
out.save(BASE + "/measure/backplate09_grid.png")

# Find 4 big black circular holes (spring screw clearance holes through backplate)
# They are dark circles (<35) surrounded by black washer ring (<60) on white backplate (>210)
mask = g < 35
# simple connected components BFS pure numpy on downsampled or crop region
Hh, Ww = mask.shape
vis = np.zeros_like(mask, dtype=bool)
blobs = []
from collections import deque
for yy in range(150, 720):
    for xx in range(220, 1050):
        if mask[yy, xx] and not vis[yy, xx]:
            q = deque([(xx, yy)]); vis[yy, xx] = True
            pts = []
            while q:
                cx, cy = q.popleft(); pts.append((cx, cy))
                for nx, ny in ((cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)):
                    if 200<=nx<1080 and 120<=ny<740 and not vis[ny,nx] and mask[ny,nx]:
                        vis[ny,nx]=True; q.append((nx,ny))
            if len(pts) > 80:
                xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                w = max(xs)-min(xs)+1; h = max(ys)-min(ys)+1
                if 0.7 < w/h < 1.4 and w < 70:
                    blobs.append((np.mean(xs), np.mean(ys), w, h, len(pts)))
print("Dark round blobs on backplate09:", len(blobs))
for b in sorted(blobs, key=lambda b: -b[4])[:20]:
    print("  center=(%.1f, %.1f) w=%d h=%d n=%d" % b)
