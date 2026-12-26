import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance
from imgutil import ROOT, MEASURE, load, font

def lattice_analyze(rel, ya, yb, xa, xb, p_init, out_img):
    im = load(rel)
    arr = np.asarray(im, dtype=float)
    sig = arr[ya:yb, :, 0].mean(axis=0)
    # high-pass
    base = np.convolve(sig, np.ones(25)/25, mode="same")
    hp = sig - base
    best = None
    for p in np.linspace(p_init*0.995, p_init*1.005, 401):
        for ph in np.linspace(0, p, 100, endpoint=False):
            # score comb contrast at first ~80 slots starting near xa
            xs = ph + np.arange(-5, 120)*p
            vals = np.interp(xs, np.arange(len(hp)), hp)
            # maximize variance-weighted alignment: use mean of top? Use negative min of |x - xn| alignment:
            # score = sum of squared hp at points? Contacts alternate bright copper and dark gap at pitch!
            score = np.sum(vals * np.cos(0.0)) # placeholder
            # Use autocorrelation phase score: sum of (hp(x))^2 is phase independent, instead correlate with cosine at freq
            score = (np.sum(hp[int(xa):int(xb)] * np.cos(2*np.pi*(np.arange(int(xa),int(xb))-ph)/p)))**2 + \
                    (np.sum(hp[int(xa):int(xb)] * np.sin(2*np.pi*(np.arange(int(xa),int(xb))-ph)/p)))**2
            if best is None or score > best[0]:
                best = (score, p, ph)
    _, p, ph = best
    # refine phase to align with bright contact centers
    xs_dense = np.arange(int(xa)-10, int(xb)+10, 0.1)
    interp_hp = np.interp(xs_dense, np.arange(len(hp)), hp)
    # find phase near ph maximizing mean value at lattice points
    best_ph = ph
    best_v = -1e18
    for p2 in np.linspace(p-0.002, p+0.002, 81):
        for ph2 in np.linspace(ph-p/2, ph+p/2, 201):
            # choose integer n so points inside [xa,xb]
            n0 = int(np.ceil((xa - ph2)/p2))
            n1 = int(np.floor((xb - ph2)/p2))
            ns = np.arange(n0, n1+1)
            pts = ph2 + ns*p2
            v = np.sum(np.interp(pts, xs_dense, interp_hp))
            if v > best_v:
                best_v = v
                best_ph, best_p = ph2, p2
    # re-find best p with local phase windows to avoid phase drift
    # linear regression of local maxima to lattice index
    n0 = int(np.ceil((xa - best_ph)/best_p))
    n1 = int(np.floor((xb - best_ph)/best_p))
    centers = []
    ns = []
    for n in range(n0, n1+1):
        cx = best_ph + n*best_p
        lo, hi = int(round(cx-1.5)), int(round(cx+1.5))+1
        if lo < 0 or hi > len(sig):
            continue
        sub = sig[lo:hi]
        k = int(np.argmax(sub))
        # only accept if max not at boundary and contrast over neighbor midpoint sufficient
        mx = lo + k
        # parabolic refine on raw sig around mx
        if 1 <= mx < len(sig)-1:
            d0, d1, d2 = sig[mx-1], sig[mx], sig[mx+1]
            den = d0 - 2*d1 + d2
            off = 0.5*(d0-d2)/den if abs(den) > 1e-6 else 0.0
            off = max(-0.6, min(0.6, off))
        else:
            off = 0.0
        centers.append(mx + off)
        ns.append(n)
    centers = np.array(centers)
    ns = np.array(ns)
    # fit line centers = a*n + b
    A = np.vstack([ns, np.ones_like(ns)]).T
    m, b = np.linalg.lstsq(A, centers, rcond=None)[0]
    resid = centers - (m*ns + b)
    print(f"=== {rel} ===")
    print(f"refined pitch px = {m:.5f}, intercept b = {b:.3f}, rms residual = {np.sqrt(np.mean(resid**2)):.3f} px, max|resid|={np.max(np.abs(resid)):.3f}")
    # print slot brightness relative to local baseline at integer slots from xa to xb
    print("n | x_slot | raw_sig | hp")
    slots = []
    n_start = int(np.floor((xa - b)/m))
    n_end = int(np.ceil((xb - b)/m))
    for n in range(n_start, n_end+1):
        xs = b + n*m
        val = float(np.interp(xs, np.arange(len(sig)), sig))
        basev = float(np.interp(xs, np.arange(len(sig)), base))
        slots.append((n, xs, val, val-basev))
    # determine active contact threshold from bimodal distribution of hp
    hps = np.array([s[3] for s in slots])
    thr = (np.percentile(hps, 20) + np.percentile(hps, 80)) / 2.0
    print(f"hp percentiles 20/50/80: {np.percentile(hps,20):.1f} {np.percentile(hps,50):.1f} {np.percentile(hps,80):.1f}, thr={thr:.1f}")
    active = [s for s in slots if s[3] > thr]
    # group consecutive n
    groups = []
    for s in active:
        if not groups or s[0] != groups[-1][-1][0] + 1:
            groups.append([s])
        else:
            groups[-1].append(s)
    for gi, g in enumerate(groups):
        print(f"group {gi}: count={len(g)}, n={g[0][0]}..{g[-1][0]}, x={g[0][1]:.2f}..{g[-1][1]:.2f}, span_centers_mm={(g[-1][0]-g[0][1])/m:.3f}")
    for i in range(len(groups)-1):
        g0, g1 = groups[i], groups[i+1]
        print(f"gap {gi}->{gi+1}: missing slots={g1[0][0]-g0[-1][0]-1}, center-to-center dist mm={(g1[0][1]-g0[-1][1])/m:.3f}")
    # save annotated crop with slot lines color coded active/inactive
    x0i, x1i = int(xa)-5, int(xb)+5
    crop = im.crop((x0i, ya-12, x1i, yb+10))
    sc = 4
    crop = crop.resize((crop.width*sc, crop.height*sc), Image.Resampling.NEAREST)
    crop = ImageEnhance.Contrast(crop).enhance(1.5)
    dr = ImageDraw.Draw(crop)
    f = font(11)
    for n, xs, val, hv in slots:
        px = (xs - x0i)*sc
        col = (0, 255, 0) if hv > thr else (255, 0, 255)
        dr.line([(px, 12*sc), (px, 12*sc + (yb-ya)*sc)], fill=col, width=1)
        if (n - n_start) % 5 == 0:
            dr.text((px-6, 0), str(n), fill=(255,255,0), font=f)
    crop.save(os.path.join(MEASURE, out_img))
    return m, groups

lattice_analyze("expreview_w_1000/img_07.jpg", 580, 587, 342, 706, 4.227, "img07_lattice.png")
lattice_analyze("expreview_w/orig_15.jpg", 697, 705, 410, 848, 5.072, "orig15_lattice.png")
