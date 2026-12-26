import os
import re
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.abspath(__file__))
H = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Referer": "https://www.colorful.cn/home/product?mid=102&id=d2168bc9-899d-4412-a931-67e72506cbda",
    "X-Requested-With": "XMLHttpRequest",
}
pid = "d2168bc9-899d-4412-a931-67e72506cbda"

for name, url in [
    ("attr", f"https://www.colorful.cn/Home/GetAttrbute?mid=102"),
    ("attrval", f"https://www.colorful.cn/Home/GetAttrbuteValue?mid=102&id={pid}"),
    ("albums", f"https://www.colorful.cn/Home/GetArticleAlbums?mid=102&id={pid}"),
]:
    try:
        req = urllib.request.Request(url, headers=H)
        data = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", errors="ignore")
        open(os.path.join(BASE, f"official_{name}.json"), "w", encoding="utf-8").write(data)
        print(name, len(data), data[:500])
    except Exception as e:
        print(name, "ERR", e)

# Decode attr + attrval
try:
    attrs = json.load(open(os.path.join(BASE, "official_attr.json"), encoding="utf-8"))
    vals = json.load(open(os.path.join(BASE, "official_attrval.json"), encoding="utf-8"))
    amap = {a["id"]: a["title"] for a in attrs}
    print("=== OFFICIAL ATTR VALUES ===")
    for v in vals:
        print(v.get("typeid"), amap.get(v.get("attribute_id"), v.get("attribute_id")), "=>", v.get("content"))
except Exception as e:
    print("attr decode err", e)

# Download album images
try:
    albums = json.load(open(os.path.join(BASE, "official_albums.json"), encoding="utf-8"))
    os.makedirs(os.path.join(BASE, "official_albums"), exist_ok=True)
    urls = []
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, str) and ("/content/upload/" in v or v.lower().endswith((".jpg", ".png", ".webp"))):
                    urls.append(v)
                else:
                    walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(albums)
    urls = list(dict.fromkeys(urls))
    print("Album urls:", len(urls))
    def dl(item):
        i, u = item
        if u.startswith("/"):
            u = "https://www.colorful.cn" + u
        ext = os.path.splitext(u.split("?")[0])[1] or ".jpg"
        p = os.path.join(BASE, "official_albums", f"alb_{i:03d}{ext}")
        try:
            req = urllib.request.Request(u, headers=H)
            data = urllib.request.urlopen(req, timeout=30).read()
            open(p, "wb").write(data)
            im = Image.open(p)
            return p, im.size
        except Exception as ex:
            return u, str(ex)
    with ThreadPoolExecutor(max_workers=8) as ex:
        res = list(ex.map(dl, enumerate(urls)))
    for r in res:
        print("ALB", r)
    ok = [(r[0], r[1]) for r in res if isinstance(r[1], tuple)]
    if ok:
        for k in range(0, len(ok), 12):
            sub = ok[k:k+12]
            cols, cw, ch = 3, 640, 480
            rows = (len(sub) + cols - 1) // cols
            s = Image.new("RGB", (cols*cw, rows*ch), (245,245,245))
            d = ImageDraw.Draw(s)
            for j, (p, sz) in enumerate(sub):
                im = Image.open(p).convert("RGB")
                im.thumbnail((cw-12, ch-36))
                s.paste(im, ((j%cols)*cw+6, (j//cols)*ch+30))
                d.text(((j%cols)*cw+6, (j//cols)*ch+8), f"{k+j}: {os.path.basename(p)} {sz}", fill=(0,0,0))
            s.save(os.path.join(BASE, f"sheet_album_{k//12}.jpg"), quality=90)
except Exception as e:
    print("album err", e)

# Chiphell parse
ch = open(os.path.join(BASE, "chiphell_raw.html"), encoding="utf-8", errors="ignore").read()
print("Chiphell len", len(ch))
# Find message content
for pat in [r'data/attachment/forum/[^"\'\s<>]+', r'forum\.php\?mod=attachment&amp;aid=[^"\'\s<>]+', r'aid=(\d+)']:
    found = list(dict.fromkeys(re.findall(pat, ch)))
    print("CH pattern", pat, len(found), found[:30])
clean = re.sub(r"<[^>]+>", " ", ch)
clean = re.sub(r"\s+", " ", clean)
ix = clean.find("Mini")
print("CH text sample:", clean[max(0,ix-200):ix+3000])
