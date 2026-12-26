import os
import re
import urllib.request
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.abspath(__file__))
of = open(os.path.join(BASE, "official_raw.html"), encoding="utf-8", errors="ignore").read()
idx = of.find("d2168bc9-899d-4412-a931-67e72506cbda")
chunk = of[max(0, idx-3000):idx+25000]
print("=== Official HTML chunk snippet ===")
clean = re.sub(r"<[^>]+>", " ", chunk)
clean = re.sub(r"\s+", " ", clean)
print(clean[:4000])

imgs = list(dict.fromkeys(re.findall(r"/content/upload/Images/[^\"'\\]+?\.(?:png|jpg|jpeg|webp)", chunk, re.I)))
os.makedirs(os.path.join(BASE, "official"), exist_ok=True)
paths = []
for i, u in enumerate(imgs):
    for host in ["https://www.colorful.cn", "https://colorful.cn"]:
        try:
            req = urllib.request.Request(host + u, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                "Referer": "https://www.colorful.cn/home/product?mid=102&id=d2168bc9-899d-4412-a931-67e72506cbda",
                "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
            })
            data = urllib.request.urlopen(req, timeout=30).read()
            ext = os.path.splitext(u)[1]
            p = os.path.join(BASE, "official", f"official_{i:02d}{ext}")
            open(p, "wb").write(data)
            im = Image.open(p)
            print("OK", p, len(data), im.size)
            paths.append((p, im.size))
            break
        except Exception as e:
            print("FAIL", host + u, e)

if paths:
    cols = 2
    cw, ch = 900, 700
    rows = (len(paths) + cols - 1) // cols
    s = Image.new("RGB", (cols * cw, rows * ch), (245, 245, 245))
    d = ImageDraw.Draw(s)
    for j, (p, sz) in enumerate(paths):
        im = Image.open(p).convert("RGB")
        im.thumbnail((cw - 20, ch - 40))
        x = (j % cols) * cw + 10
        y = (j // cols) * ch + 30
        s.paste(im, (x, y))
        d.text(((j % cols) * cw + 10, (j // cols) * ch + 8), f"{j}: {os.path.basename(p)} {sz}", fill=(0, 0, 0))
    for k in range(0, len(paths), 6):
        sub = paths[k:k+6]
        rows = (len(sub) + cols - 1) // cols
        s2 = Image.new("RGB", (cols * cw, rows * ch), (245, 245, 245))
        d2 = ImageDraw.Draw(s2)
        for j, (p, sz) in enumerate(sub):
            im = Image.open(p).convert("RGB")
            im.thumbnail((cw - 20, ch - 40))
            x = (j % cols) * cw + 10
            y = (j // cols) * ch + 30
            s2.paste(im, (x, y))
            d2.text(((j % cols) * cw + 10, (j // cols) * ch + 8), f"{k+j}: {os.path.basename(p)} {sz}", fill=(0, 0, 0))
        s2.save(os.path.join(BASE, f"sheet_official_{k//6}.jpg"), quality=90)
        print("Saved sheet_official", k//6)
