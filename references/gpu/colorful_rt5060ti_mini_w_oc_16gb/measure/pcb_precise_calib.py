import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw

p = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb/expreview_w_1000/img_07.jpg"
im = Image.open(p).convert("RGB")
arr = np.asarray(im).astype(float)
yel = arr[:, :, 0] - arr[:, :, 2]

# 1D template for pin centers: x_mm = [0..10] + [13..83] -> 82 pins
pins_x = np.array(list(range(0, 11)) + list(range(13, 84)), dtype=float)
# Build ideal pad comb sampled at 0.05 px resolution for profile x=338..708 at y=579..587
band_yel = yel[579:587, :].mean(axis=0)
xs = np.arange(len(band_yel), dtype=float)

def score_comb(x0, pitch):
    # gaussian bumps width sigma=1.15px (pad width 0.7mm*4.22=2.95px -> sigma ~1.0)
    centers = x0 + pins_x * pitch
    val = 0.0
    # correlate mean intensity at centers minus midpoint between centers
    c_val = np.interp(centers, xs, band_yel).mean()
    gaps = centers[:-1] + 0.5 * np.diff(centers)
    g_val = np.interp(gaps, xs, band_yel).mean()
    return c_val - 0.7 * g_val

best = (-1e9, 0, 0)
for pitch in np.linspace(4.18, 4.27, 451):
    # rough x0 search
    for x0 in np.linspace(345.5, 348.5, 121):
        sc = score_comb(x0, pitch)
        if sc > best[0]:
            best = (sc, x0, pitch)
# refine
_, x0_b, p_b = best
for pitch in np.linspace(p_b - 0.005, p_b + 0.005, 101):
    for x0 in np.linspace(x0_b - 0.5, x0_b + 0.5, 101):
        sc = score_comb(x0, pitch)
        if sc > best[0]:
            best = (sc, x0, pitch)
sc, x0_px, px_mm_x = best
print(f"Template fit X: pin1_center_x = {x0_px:.3f} px, px_per_mm_x = {px_mm_x:.5f}, score={sc:.2f}")
# Predicted notch center x in mm = 11.5 -> px
print(f"Notch center predicted x_px = {x0_px + 11.5*px_mm_x:.2f}; tab left (pin1-0.65mm) = {x0_px-0.65*px_mm_x:.2f}, tab right (pin1+84.3-0.65) = {x0_px+83.65*px_mm_x:.2f}")

# Vertical profile: average yel along expected pad interiors (pin 2..10, 13..80, excluding 1 and 81 short pins)
cols = []
for xm in list(range(1, 10)) + list(range(13, 83)):
    cx = int(round(x0_px + xm * px_mm_x))
    cols.append(yel[:, cx-1:cx+1].mean(axis=1))
vprof = np.mean(cols, axis=0)
# Pads length 4.3mm centered at y_mm=0 -> y from -2.15 to +2.15. Bottom of card at +3.45 (y_mm).
# Search y_center (y_mm=0) and pitch_y by matching bright window of width 4.3*py between yc-2.15py and yc+2.15py
ys = np.arange(len(vprof), dtype=float)
def vscore(yc, py):
    a = yc - 2.15 * py
    b = yc + 2.15 * py
    inside = np.interp(np.linspace(a, b, 40), ys, vprof).mean()
    above = np.interp(np.linspace(a - 2.0*py, a - 0.4*py, 20), ys, vprof).mean()
    below = np.interp(np.linspace(b + 0.4*py, b + 1.4*py, 12), ys, vprof).mean()
    return inside - 0.5*(above + below)
bestv = (-1e9, 0, 0)
for py in np.linspace(3.9, 4.6, 351):
    for yc in np.linspace(582.0, 590.0, 321):
        v = vscore(yc, py)
        if v > bestv[0]:
            bestv = (v, yc, py)
_, yc_px, px_mm_y = bestv
print(f"Template fit Y: pad_center_y = {yc_px:.3f} px, px_per_mm_y = {px_mm_y:.5f}, score={bestv[0]:.2f}")
print(f"Pad top predicted y_px = {yc_px - 2.15*px_mm_y:.2f}, pad bottom = {yc_px + 2.15*px_mm_y:.2f}, card bottom edge (y_mm=3.45) = {yc_px + 3.45*px_mm_y:.2f}")

# Check scale isotropy: px_mm_x vs px_mm_y
print(f"Anisotropy ratio py/px = {px_mm_y/px_mm_x:.4f}")

# Draw mm grid with origin at card bottom edge and pin1 center X?
# Let's use local drawing mm coords: u = (x_px - x0_px)/px_mm_x, v_up = (y_card_bottom_px - y_px)/px_mm_y where y_card_bottom_px = yc_px + 3.45*px_mm_y
y_bottom_px = yc_px + 3.45 * px_mm_y
out = im.resize((2000, 1334), Image.Resampling.LANCZOS)
d = ImageDraw.Draw(out)
for u_mm in range(-45, 135, 5):
    xx = (x0_px + u_mm * px_mm_x) * 2
    col = (255, 60, 60) if u_mm % 10 == 0 else (0, 200, 200)
    d.line([(xx, 180), (xx, 1210)], fill=col, width=1)
    if u_mm % 10 == 0:
        d.text((xx + 2, 182), str(u_mm), fill=(255, 255, 0))
# v_up in KiCad: card bottom edge y_kicad = +3.45 -> v_up = 3.45 - y_kicad. Let's label v_up = (y_bottom_px - y_px)/px_mm_y directly (mm above card bottom tip)
for v_mm in range(0, 135, 5):
    yy = (y_bottom_px - v_mm * px_mm_y) * 2
    col = (255, 60, 60) if v_mm % 10 == 0 else (0, 200, 200)
    d.line([(270, yy), (1740, yy)], fill=col, width=1)
    if v_mm % 10 == 0:
        d.text((1745, yy - 6), str(v_mm), fill=(255, 255, 0))
out.save("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/measure/pcb_precise_mm_grid.png")

# Also save clean 3x upscaled crops of PCB quadrants for visual feature reading
im.crop((150, 90, 510, 400)).resize((1080, 930), Image.Resampling.LANCZOS).save("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/measure/pcb_quad_TL.png")
im.crop((480, 90, 870, 400)).resize((1170, 930), Image.Resampling.LANCZOS).save("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/measure/pcb_quad_TR.png")
im.crop((150, 370, 520, 605)).resize((1110, 705), Image.Resampling.LANCZOS).save("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/measure/pcb_quad_BL.png")
im.crop((480, 370, 870, 605)).resize((1170, 705), Image.Resampling.LANCZOS).save("references/gpu/colorful_rt5060ti_mini_w_oc_16gb/measure/pcb_quad_BR.png")
print("Saved grid and quadrant crops.")
