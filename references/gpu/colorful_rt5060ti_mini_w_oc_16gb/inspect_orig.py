import os
import re
import json
import urllib.request
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.abspath(__file__))
raw = open(os.path.join(BASE, "qq_raw.html"), "rb").read().decode("utf-8", errors="ignore").replace("\\/", "/")

# Parse full IMG entries via balanced braces from '"IMG_n":{'
entries = []
for m in re.finditer(r'"(IMG_\d+)"\s*:\s*\{', raw):
    start = m.end() - 1
    depth = 0
    in_str = False
    esc = False
    end = None
    for i in range(start, min(len(raw), start + 5000)):
        c = raw[i]
        if esc:
            esc = False
            continue
        if c == "\\":
            esc = True
            continue
        if c == '"':
            in_str = not in_str
        if not in_str:
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
    if end:
        try:
            obj = json.loads(raw[start:end])
            obj["_key"] = m.group(1)
            entries.append(obj)
        except Exception as e:
            print("parse err", m.group(1), e)

print("Parsed IMG entries:", len(entries))
info = []
for e in entries:
    info.append({k: e.get(k) for k in ("_key", "width", "height", "bigOrigUrl", "imgurl0", "imgurl1000", "compressUrl", "desc")})
    print(e.get("_key"), e.get("width"), e.get("height"), e.get("bigOrigUrl"), e.get("desc", "")[:40])

with open(os.path.join(BASE, "qq_img_meta.json"), "w", encoding="utf-8") as f:
    json.dump(info, f, ensure_ascii=False, indent=2)

# Download imgurl1000 (often 1000px wide or original)
import concurrent.futures
os.makedirs(os.path.join(BASE, "expreview_w_1000"), exist_ok=True)
def dl(item):
    i, e = item
    u = e.get("imgurl1000") or e.get("imgurl0") or e.get("bigOrigUrl")
    if not u:
        return None
    p = os.path.join(BASE, "expreview_w_1000", f"img_{i:02d}.jpg")
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://news.qq.com/"})
        data = urllib.request.urlopen(req, timeout=30).read()
        open(p, "wb").write(data)
        im = Image.open(p)
        return i, p, im.size
    except Exception as ex:
        return i, str(ex), None

with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
    res = list(ex.map(dl, enumerate(entries)))

for r in res:
    print("DL", r[0], r[2], os.path.basename(str(r[1])))

# Sheets of downloaded 1000px images
files = [(os.path.join(BASE, "expreview_w_1000", f"img_{i:02d}.jpg"), r[2]) for i, r in enumerate(res) if r and r[2]]
def sheet(sub, name, cols=3, cw=640, ch=450):
    rows = (len(sub) + cols - 1) // cols
    s = Image.new("RGB", (cols * cw, rows * ch), (250, 250, 250))
    d = ImageDraw.Draw(s)
    for j, (p, sz) in enumerate(sub):
        im = Image.open(p).convert("RGB")
        im.thumbnail((cw - 12, ch - 36))
        x = (j % cols) * cw + 6
        y = (j // cols) * ch + 30
        s.paste(im, (x, y))
        d.text(((j % cols) * cw + 6, (j // cols) * ch + 8), f"{j} (idx {int(os.path.basename(p)[4:6])}) {sz}", fill=(0, 0, 0))
    s.save(os.path.join(BASE, name), quality=90)
    print("Sheet", name, s.size)

for k in range(0, len(files), 12):
    sheet(files[k:k+12], f"sheet_qq1000_{k//12}.jpg")

# Official product detail images: find all /content/upload/Images URLs and look for product id nearby
of = open(os.path.join(BASE, "official_raw.html"), encoding="utf-8", errors="ignore").read()
idx = of.find("d2168bc9-899d-4412-a931-67e72506cbda")
print("Official product id pos:", idx, "len:", len(of))
if idx >= 0:
    chunk = of[max(0, idx-2000):idx+15000]
    imgs = re.findall(r"/content/upload/Images/[^\"'\\]+?\.(?:png|jpg|jpeg|webp)", chunk, re.I)
    print("Nearby official imgs:", len(imgs))
    for u in dict.fromkeys(imgs):
        print("  ", u)
# Find script srcs to find API endpoints
scripts = re.findall(r'src="([^"]+\.js[^"]*)"', of)
print("Official JS files:", scripts[-10:])
