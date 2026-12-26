import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw
from imgutil import load, MEASURE, font, grid_crop

im = load("extra/_work/raw/chiphell/ch_p3_029.jpg")
arr = np.asarray(im, dtype=float)
g = arr.mean(axis=2)

alpha = np.radians(10.85)
p1 = 5.09002
ph1 = 4.2007
u_dir = np.array([np.cos(alpha), np.sin(alpha)])
v_dir = np.array([-np.sin(alpha), np.cos(alpha)]) # perpendicular to ruler pointing into ruler (down-left)
P_ref = np.array([550.0, 397.0])
u_100 = ph1 + 11*p1

def mm_perp(pt):
    u = np.dot(np.asarray(pt,dtype=float) - P_ref, u_dir)
    return 100.0 + (u - u_100)/p1

# Verify anchor by drawing iso-mm lines on image and checking they pass over tick marks!
vis = im.copy()
dr = ImageDraw.Draw(vis)
fnt = font(14)
for mm in range(0, 160, 10):
    u = u_100 + (mm-100)*p1
    # iso-u line runs along v_dir starting near tick top line (v=-5 to v=32)
    pA = P_ref + u*u_dir + (-6)*v_dir
    pB = P_ref + u*u_dir + 32*v_dir
    col = (255,0,0) if mm%50==0 else (0,220,0)
    dr.line([tuple(pA), tuple(pB)], fill=col, width=1)
    dr.text((pB[0]+2, pB[1]), f"{mm}", fill=col, font=fnt)
vis.crop((95,240,975,595)).save(f"{MEASURE}/ruler29_iso_mm_check.png")

# 1) Gold finger insertion bottom edge (Y=0): gold region in x=730..815, y=105..200 -> rightmost gold boundary
rb = arr[:,:,0]-arr[:,:,2]
fpts = []
for y in range(112, 192, 2):
    row = rb[y, 730:820]
    xs = np.where(row > 35)[0]
    if len(xs) > 2:
        xmax = 730 + xs.max()
        fpts.append((xmax, y))
fpts = np.array(fpts, dtype=float)
mf29, bf29 = np.polyfit(fpts[:,1], fpts[:,0], 1) # x = mf*y + bf
print(f"finger insertion edge line x = {mf29:.5f}*y + {bf29:.2f}, n={len(fpts)}, rms={np.std(fpts[:,0]-(mf29*fpts[:,1]+bf29)):.2f}px")
# mean u along finger edge -> mm position of Y=0 on ruler:
u_finger_vals = []
for x,y in fpts:
    u_finger_vals.append(mm_perp((x,y)))
mm_Y0_on_ruler = np.mean(u_finger_vals)
print(f"Y=0 (finger bottom) mean ruler reading = {mm_Y0_on_ruler:.3f} mm (spread along line std={np.std(u_finger_vals):.2f}mm)")

# Also compute Y positions using projection along CARD Y direction: card Y direction is parallel to bracket!
# Find card Y direction from vertical-ish edges of PCB/bracket in image? Bracket top shiny rail slope was 0.2157 (angle 12.17deg) vs ruler u_dir angle 10.85 deg -> angle between card Y and ruler is ~1.3deg!
# Project a point along card Y direction (unit vector w_dir = normalize([1, 0.2137])? No card Y is along bracket from fork bottom to bracket top: from fork (808,411) toward bracket top ear (175,260): vector (-633,-151) -> direction (0.972, 0.232) angle 13.43deg! Let's measure bracket direction directly from TWO bracket parallel long edges (top shiny rail and bottom edge of silver plate):
# Bracket top shiny rail slope mr from step27 ~0.2157 -> angle 12.17 deg. Use w_dir = normalize([1, mr]) pointing from fork toward bracket top = (-1, -mr) normalized.
mr = 0.21567
w_dir = np.array([-1.0, -mr]); w_dir /= np.linalg.norm(w_dir) # pointing UP along card Y (toward card top, left in image)

# To find Y coordinate of a feature relative to finger bottom Y=0 in mm, project feature point along w_dir (card Y) to intersect the finger-bottom 3D line? Simpler: compute signed distance along w_dir between two parallel lines!
# Since w_dir is parallel to Y axis, the Y difference (in pixels along card Y) between feature point P and finger bottom line = solve P + t*w_dir = Q_f on finger line (x = mf29*y+bf29):
# Convert pixel distance along w_dir to mm using local scale at that region. Better: use ruler as calibrated scale by projecting onto u_dir AND correcting for angle between w_dir and u_dir!
# If P_f is on finger line with same X? No: moving along w_dir from P to finger line changes u coordinate by t*(w_dir.u_dir). The TRUE Y distance in mm along w_dir = (perpendicular distance between iso-Y line and finger line along w_dir) / (mm pixel scale along w_dir).
# mm pixel scale along w_dir from ruler: ruler scale along u_dir is p1 px/mm; along w_dir (angle beta to u_dir), 1 mm of card Y corresponds to pixel vector L_px*w_dir such that its projection on u_dir? Only if ruler reads along w_dir! Since ruler is offset from card by distance along v_dir, projecting along w_dir from feature to ruler line gives exact ruler reading free of parallax IN THE PLANE OF CARD -> project along w_dir onto RULER TICK LINE, then read mm!
# Find ruler tick line position: ticks lie along v_dir through u = const -> line of constant mm is P_ref + u*v? No, line of constant mm IS parallel to v_dir: points P with dot(P-P_ref, u_dir) = const! So intersecting ray from P along w_dir with iso-u line of finger bottom? We want ruler reading of P after moving along w_dir to a reference iso-u plane... Actually u coordinate of P + s*w_dir changes with s by s*(w_dir·u_dir). If we project P along w_dir onto the FINGER BOTTOM LINE (Y=0 plane) we get point Q on finger line, and u(Q) is well-defined (independent of which s because all Q on finger line have nearly same u if finger line ⟂ u_dir)! For exact 3D Y difference without shear, compute the 2D affine coordinate system on card plane:
# Card plane basis: eY_img = w_dir (along card Y in image), eX_img = direction of finger bottom line (along card X in image)! Then for any point P on card plane, its Y coordinate relative to finger bottom line in mm = (component perpendicular to eX_img) measured in units calibrated by ruler!
# Calibrate pixel-to-mm along w_dir using two KNOWN Y planes from PCIe/PCB? Circular — instead use ruler scale along u_dir and project along w_dir to ruler line: iso-u lines of ruler ARE lines of constant mm ON RULER. Projecting P along w_dir (parallel to card Y) to ruler means moving along Y only -> changes Y, so lands at a different Y on ruler -> gives Y coordinate of intersection ON RULER, which corresponds to Y position of plane through P parallel to... no, line through P parallel to w_dir (card Y) intersects ruler at point R; all points on line(P, w_dir) are collinear along card Y direction. The intersection R's mm on ruler equals P's mm IF AND ONLY IF ruler mm coordinate is measured along lines parallel to w_dir (card Y)! Since ruler lines of constant mm are parallel to v_dir (not w_dir, differing by ~1.3–2°), projecting along w_dir to ruler gives EXACTLY the mm mark on ruler that lies on line(P, w_dir) — which IS the standard correct way to read a ruler when object edge is projected along card Y (drop line parallel to Y axis to ruler)! That is exact: Y(P) - Y(reference) = mm(R) - mm(R_ref) as long as ruler is parallel to card Y (within 1.3°, scale error cos(1.3°)=0.9997 negligible!). So use `ruler_mm_along_w(P)` = intersect line `P + s*w_dir` with **tick-top line**? No — intersect with ANY fixed iso-u line? mm value is defined for every point in plane by u coordinate: `mm_of_u(dot(Q,u_dir))` — for Q = P + s*w_dir, `u(Q)` varies with s! To find which mm mark line(P,w_dir) hits ON RULER, intersect line(P,w_dir) with **the line along which tick numbers sit or the physical ruler plane line** — the ruler is a 2D surface in image; line(P,w_dir) crosses ruler surface at many points (a chord across ruler width) — it crosses the **tick line (edge of ruler where ticks are drawn)** at ONE specific point whose mm is read! So intersect line(P, w_dir) with **tick line** = line of tick origins (parallel to u_dir passing through tick starts, e.g., point `P_tick0` on top edge of ruler)! Let's compute tick line start points from lattice: each lattice tick k has line `P_k(v) = P_ref + u_k*u_dir + v*v_dir` — those lines ARE iso-u lines (parallel v_dir)! Their intersection with line(P, w_dir) at `u = u_k` gives mm = mm_perp of that intersection point? The intersection point Q of line(P,w_dir) with line(u=u_k) has u(Q)=u_k -> `ruler_mm(Q)` = mm of that tick! Solving `u(P + s*w_dir) = u_k` -> we want the mm of the tick hit at a FIXED reference line? I overthought: tick lines are parallel to v_dir and indexed by u_k. Line through P parallel to w_dir crosses ALL tick lines at different v positions; it crosses tick k at ONE point — which k does it cross AT A SPECIFIC v (e.g., v=10 mid-tick)? Choose v = v_read (a specific point along ticks, say v=10px below tick origin line) -> intersect line(P, w_dir) with iso-v line? A point's tick label is determined by WHICH tick line (u=u_k) it intersects when traveling along w_dir from a fixed point on the card (like finger bottom line)!
YES — clean physical definition: Starting from finger bottom line (Y=0), travel along w_dir (card Y direction) from a point Q0 on finger line until reaching P. The vector traveled is `P - Q0` decomposed in basis `(w_dir, u_perp_cardX)`: its component along w_dir is TRUE card Y displacement (in pixels along w_dir). Convert pixels along w_dir to mm using ruler's pixel/mm scale projected appropriately: since ruler is parallel to w_dir within 1.3°, 1 mm of card Y equals `p1 / (w_dir·u_dir)` pixels along w_dir!! Because along w_dir, the change in ruler u coordinate per unit length of w_dir is `(w_dir·u_dir)` px_u per px_w, and `p1` px_u = 1 mm on ruler -> so `px_per_mm_along_w = p1 / (w_dir·u_dir)`! That's exact and simple!
So: for ANY point P on card plane, find its Y distance (in mm along w_dir) above finger bottom line by computing intersection `Q` of line `(P, w_dir)` with finger bottom line `x = mf29*y + bf29` -> vector `P - Q` -> length along w_dir = `dot(P - Q, w_dir)` (positive if P is further along w_dir, i.e., toward card top) -> `Y_mm_above_finger = dot(P - Q, w_dir) / (p1 / np.dot(w_dir, u_dir))`!

Let's compute this `Y_above_finger_mm(P)` for all key features — it uses ONLY finger bottom line (Y=0), direction w_dir (card Y parallel), and ruler 1mm scale (5.090 px/mm projected) — completely self-consistent and physically exact on the plane!

Compute w_dir accurately first: card Y direction in image is parallel to bracket long edges. Measure bracket bottom edge line (silver bracket lower long edge) and top shiny rail -> average slope. From step27 shiny rail slope `mr=0.21567` -> w_dir = `(-1, -mr)` normalized (pointing toward card top = left-up in image). Verify w_dir perpendicular to finger bottom line? Finger bottom line `x = mf29*y + bf29` direction in image `(mf29, 1)` -> dot with w_dir should be ~0 if w_dir ⟂ X! Check: w_dir = (-0.977, -0.211) normalized; finger line dir = (mf29, 1) normalized -> compute dot! If dot not ~0, adjust w_dir to be perpendicular to finger bottom line (`w_dir` = rotate finger line direction by 90° pointing left-up) — in 3D card Y ⟂ card X, and if camera views card plane slightly obliquely, image angles aren't exactly 90°, but near-orthographic they are close. Compute both and compare!

Let's run script to get all these ground-truth Y values!