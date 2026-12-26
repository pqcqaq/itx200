import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image
from imgutil import load, grid_crop

def ring_bounds(rel, cx, cy, rmin, rmax, axis, label):
    # sample radial intensity profiles along many angles around (cx,cy), find bright ring peak radius
    im = load(rel)
    g = np.asarray(im.convert("L"), dtype=float)
    rs = np.linspace(rmin, rmax, int((rmax-rmin)*4)+1)
    angles = np.deg2rad(np.arange(0, 360, 5))
    peaks = []
    coords = []
    for a in angles:
        xs = cx + rs*np.cos(a)
        ys = cy + rs*np.sin(a)
        vals = [g[int(round(y)), int(round(x))] for x,y in zip(xs,ys)]
        vals = np.array(vals)
        # smooth
        sm = np.convolve(vals, np.ones(5)/5, mode="same")
        k = int(np.argmax(sm))
        peaks.append(rs[k])
        coords.append((cx+rs[k]*np.cos(a), cy+rs[k]*np.sin(a)))
    coords = np.array(coords)
    # fit circle/ellipse to coords via least squares x^2+y^2 + Dx + Ey + F = 0 (circle) and axis-aligned ellipse separately
    # ellipse fit (general conic) simple algebraic fit
    x, y = coords[:,0], coords[:,1]
    A = np.column_stack([x*x, x*y, y*y, x, y, np.ones_like(x)])
    _,_,vt = np.linalg.svd(A)
    a,b,c,d,e,f = vt[-1]
    # center
    cx_e = (2*c*d - b*e)/(b*b - 4*a*c)
    cy_e = (2*a*e - b*d)/(b*b - 4*a*c)
    # semi axes
    Fp = a*cx_e**2 + b*cx_e*cy_e + c*cy_e**2 + d*cx_e + e*cy_e + f
    # use parametric bounding box of ellipse instead via grid of conic? Simpler fit axis-aligned ellipse x^2/A + y^2/B:
    # direct compute from covariance of ring points for centered ellipse: eigenvalues of 2*cov*? For circle on plane uniform angles -> cov eigenvalues = r^2/2 -> r = sqrt(2*lambda)!
    cov = np.cov(coords.T)
    w = np.linalg.eigvalsh(cov)
    rx, ry = np.sqrt(2*w[1]), np.sqrt(2*w[0]) # major, minor
    print(f"{label}: ring mean r={np.mean(peaks):.2f}px, ellipse center=({cx_e:.1f},{cy_e:.1f}), major semi-axis={rx:.2f}, minor semi-axis={ry:.2f}, minor/major={ry/rx:.4f}")
    return rx, ry

# official_03 hub sticker center visually ~ (590, 628) -> find white hub circle
ring_bounds("official/official_03.jpg", 590, 628, 55, 80, None, "o03 hub sticker")
ring_bounds("official/official_03.jpg", 590, 628, 210, 260, None, "o03 outer fan bezel ring")

# official_02 hub & ring around (560,400)
ring_bounds("official/official_02.jpg", 560, 400, 45, 70, None, "o02 hub sticker")
ring_bounds("official/official_02.jpg", 560, 400, 155, 195, None, "o02 outer fan bezel ring")

# user image hub & ring
grid_crop("USER", (530, 475, 695, 640), 2, 20, "user_hub_grid.png")
ring_bounds("USER", 622, 560, 50, 75, None, "USER hub sticker")
ring_bounds("USER", 622, 560, 170, 215, None, "USER outer fan ring")
