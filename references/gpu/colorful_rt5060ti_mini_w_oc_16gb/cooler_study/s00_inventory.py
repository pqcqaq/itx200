import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os
from PIL import Image, ImageDraw, ImageFont

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
OUT = os.path.join(BASE, "cooler_study", "sheets")
os.makedirs(OUT, exist_ok=True)

def font(size=15):
    for p in [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\msyh.ttc"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def list_dir(rel, exts=(".jpg", ".png", ".webp")):
    d = os.path.join(BASE, rel)
    if not os.path.isdir(d):
        return []
    files = sorted(f for f in os.listdir(d) if f.lower().endswith(exts))
    res = []
    for f in files:
        p = os.path.join(d, f)
        try:
            with Image.open(p) as im:
                res.append((p, im.size))
        except Exception as e:
            print("ERR", p, e)
    return res

dirs = [
    "official",
    "expreview_w_1000",
    "expreview_w",
    "ithome_black",
    "extra/_work/raw/chiphell",
    "extra/_work/raw/yunpan",
    "extra/_work/raw/kool_17826",
    "extra/_work/raw/expreview_orig",
    "extra/_work/raw/expreview_103321/large",
    "extra/_work/raw/gcores",
]
with open(os.path.join(BASE, "cooler_study", "image_inventory.txt"), "w", encoding="utf-8") as fp:
    for rel in dirs:
        items = list_dir(rel)
        fp.write(f"=== {rel} ({len(items)}) ===\n")
        for p, sz in items:
            fp.write(f"{os.path.relpath(p, BASE)}  {sz[0]}x{sz[1]}\n")
        print(rel, len(items), items[:2])

def sheet(paths, out_name, cols=4, cell_w=460, cell_h=340):
    rows = (len(paths) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * cell_w, rows * cell_h), (235, 235, 235))
    d = ImageDraw.Draw(canvas)
    f = font(15)
    for i, p in enumerate(paths):
        r, c = divmod(i, cols)
        x0, y0 = c * cell_w, r * cell_h
        try:
            im = Image.open(p).convert("RGB")
            w, h = im.size
            im.thumbnail((cell_w - 12, cell_h - 34))
            canvas.paste(im, (x0 + 6 + (cell_w - 12 - im.width)//2, y0 + 30))
            label = f"{os.path.basename(p)} ({w}x{h})"
        except Exception as e:
            label = f"{os.path.basename(p)} ERR"
        d.text((x0 + 6, y0 + 6), label, fill=(0, 0, 0), font=f)
        d.rectangle((x0, y0, x0 + cell_w - 1, y0 + cell_h - 1), outline=(160, 160, 160))
    out_p = os.path.join(OUT, out_name)
    canvas.save(out_p, quality=90)
    print("saved", out_p, canvas.size)

ch = [os.path.join(BASE, "extra/_work/raw/chiphell", f"ch_p3_{i:03d}.jpg") for i in range(20, 52)]
ch = [p for p in ch if os.path.exists(p)]
sheet(ch[:16], "ch_teardown_1.jpg")
sheet(ch[16:32], "ch_teardown_2.jpg")

yp_dir = os.path.join(BASE, "extra/_work/raw/yunpan")
yp = sorted([os.path.join(yp_dir, f) for f in os.listdir(yp_dir) if f.lower().endswith((".jpg", ".png", ".webp"))])
for k in range(0, len(yp), 16):
    sheet(yp[k:k+16], f"yunpan_{k//16}.jpg")

off = [os.path.join(BASE, "official", f"official_{i:02d}.jpg") for i in range(10)]
off = [p for p in off if os.path.exists(p)]
sheet(off, "official_all.jpg", cols=3, cell_w=600, cell_h=450)

exp1k = [os.path.join(BASE, "expreview_w_1000", f"img_{i:02d}.jpg") for i in range(39)]
sheet(exp1k[:20], "exp1000_1.jpg")
sheet(exp1k[20:], "exp1000_2.jpg")

user_img = r"C:\Users\pqcmm\.kimi-code\sessions\wm_9080c345-8183-468e-8903-edf219774a53\session_903422be-09e1-4e17-9cda-42ba1e6857f0\media\f_410b2b86-65e0-4fa4-973f-5221dc2a292b.jpg"
print("USER_IMG exists:", os.path.exists(user_img))
if os.path.exists(user_img):
    with Image.open(user_img) as im:
        print("USER_IMG size:", im.size)
