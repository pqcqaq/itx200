import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json, shutil
from PIL import Image, ImageDraw, ImageFont

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
OUT = os.path.join(BASE, "cooler_study", "sheets")
FONT = r"C:\Windows\Fonts\arial.ttf"
f = ImageFont.truetype(FONT, 15)

def sheet(paths, out_name, cols=4, cw=460, ch=340):
    rows = (len(paths) + cols - 1) // cols
    c = Image.new("RGB", (cols*cw, rows*ch), (235,235,235))
    d = ImageDraw.Draw(c)
    for i, p in enumerate(paths):
        r, col = divmod(i, cols)
        x0, y0 = col*cw, r*ch
        im = Image.open(p).convert("RGB")
        sz = im.size
        im.thumbnail((cw-12, ch-34))
        c.paste(im, (x0+6+(cw-12-im.width)//2, y0+30))
        d.text((x0+6, y0+6), f"{os.path.basename(p)} {sz[0]}x{sz[1]}", fill=(0,0,0), font=f)
        d.rectangle((x0,y0,x0+cw-1,y0+ch-1), outline=(160,160,160))
    p_out = os.path.join(OUT, out_name)
    c.save(p_out, quality=90)
    print("saved", p_out)

expw = [os.path.join(BASE, "extra/_work/exp_real_w", f"expw_{i:02d}.jpg") for i in range(41)]
expw = [p for p in expw if os.path.exists(p)]
sheet(expw[:20], "expw_0.jpg")
sheet(expw[20:], "expw_1.jpg")

for n in [3, 15, 16, 17, 19, 22, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]:
    for ext in (".jpg", ".png"):
        p = os.path.join(BASE, "ithome_black", f"it_{n:03d}{ext}")
        if os.path.exists(p):
            print(f"it_{n:03d}{ext}", Image.open(p).size)

it_paths = [os.path.join(BASE, "ithome_black", f"it_{i:03d}.jpg") for i in range(0, 40)]
it_paths = [p for p in it_paths if os.path.exists(p)]
sheet(it_paths[:20], "it_0.jpg")
sheet(it_paths[20:], "it_1.jpg")

u = r"C:\Users\pqcmm\.kimi-code\sessions\wm_9080c345-8183-468e-8903-edf219774a53\session_903422be-09e1-4e17-9cda-42ba1e6857f0\media\f_410b2b86-65e0-4fa4-973f-5221dc2a292b.jpg"
shutil.copyfile(u, os.path.join(OUT, "user_img_copy.jpg"))
