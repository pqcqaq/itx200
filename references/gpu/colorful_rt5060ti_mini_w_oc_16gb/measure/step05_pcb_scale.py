import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os
import numpy as np
from PIL import Image, ImageDraw
from imgutil import ROOT, MEASURE, load, grid_crop, font

for rel, yband in [("expreview_w_1000/img_07.jpg", (580, 589)), ("expreview_w/orig_15.jpg", None)]:
    im = load(rel)
    arr = np.asarray(im, dtype=float)
    print("===", rel, im.size, "===")
    # locate gold band by R-B
    rb = arr[:, :, 0] - arr[:, :, 2]
    prof_y = rb[500:750, int(im.width*0.4):int(im.width*0.65)].mean(axis=1)
    yg0 = 500 + int(np.argmax(prof_y > 40)) if np.any(prof_y > 40) else (yband[0] if yband else 690)
    if yband:
        ya, yb = yband
    else:
        # find band near max
        ymax = 500 + int(np.argmax(prof_y))
        ya, yb = ymax - 10, ymax + 2
    print("using y band", ya, yb, "ymax", 500 + int(np.argmax(prof_y)))
    sig = arr[ya:yb, :, 0].mean(axis=0) - 0.5 * arr[ya:yb, :, 2].mean(axis=0)
    # print local maxima in finger zone
    x0 = int(im.width * 0.30)
    x1 = int(im.width * 0.78)
    s = sig[x0:x1]
    # detrend
    k = 15
    smooth = np.convolve(s, np.ones(k)/k, mode="same")
    d = s - smooth
    peaks = []
    for i in range(2, len(d)-2):
        if d[i] > d[i-1] and d[i] >= d[i+1] and d[i] > 3 and s[i] > 90:
            # parabolic subpixel
            denom = d[i-1] - 2*d[i] + d[i+1]
            off = 0.5*(d[i-1]-d[i+1])/denom if abs(denom)>1e-6 else 0
            px = x0 + i + off
            if not peaks or px - peaks[-1] > 2.5:
                peaks.append(px)
    diffs = np.diff(peaks)
    print("num peaks found:", len(peaks))
    print("first 15 peaks:", [round(p,2) for p in peaks[:15]])
    print("diffs first 20:", [round(x,2) for x in diffs[:20]])
    long_diffs = [dd for dd in diffs if 3.5 < dd < 8.0]
    if long_diffs:
        print("median pitch px:", float(np.median(long_diffs)), "mean:", float(np.mean(long_diffs)))
    # FFT on x range of long segment
    seg = sig[int(im.width*0.42):int(im.width*0.69)]
    seg = seg - np.convolve(seg, np.ones(31)/31, mode="same")
    n = len(seg)*16
    spec = np.abs(np.fft.rfft(seg*np.hanning(len(seg)), n=n))
    freqs = np.fft.rfftfreq(n)
    mask = (freqs > 0.12) & (freqs < 0.3)
    idx = np.argmax(spec * mask)
    period = 1.0 / freqs[idx]
    print("FFT fine period px:", round(period, 4), "freq", round(freqs[idx],5))
    # list gaps > 8 px between consecutive peaks
    gaps = [(round(peaks[i],1), round(peaks[i+1],1), round(diffs[i],1)) for i in range(len(diffs)) if diffs[i] > 8]
    print("large gaps (px):", gaps)
    if yband:
        grid_crop(rel, (335, 565, 425, 605), 8, 5, "img07_seg1_8x.png", True)
        grid_crop(rel, (680, 565, 725, 605), 8, 5, "img07_segright_8x.png", True)
        # save peak overlay
        vis = im.crop((330, 565, 715, 605)).resize((385*4, 40*4), Image.Resampling.NEAREST)
        dr = ImageDraw.Draw(vis)
        for p in peaks:
            if 330 <= p <= 715:
                px = (p - 330)*4
                dr.line([(px, 0), (px, 159)], fill=(255, 0, 0), width=1)
        vis.save(os.path.join(MEASURE, "img07_finger_peaks.png"))
