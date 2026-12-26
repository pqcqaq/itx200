import os
import re
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.abspath(__file__))
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36", "Referer": "https://news.qq.com/"}

raw = open(os.path.join(BASE, "qq_raw.html"), "rb").read().decode("utf-8", errors="ignore")
raw = raw.replace("\\/", "/")

# Find IMG_n order in article content
items = re.findall(r'"(IMG_\d+)"\s*:\s*\{[^{}]*?"bigOrigUrl"\s*:\s*"(https://inews\.gtimg\.com/om_bt/[^"]+)"', raw)
if not items:
    # fallback: ordered bigOrigUrl unique
    seen = []
    for u in re.findall(r'"bigOrigUrl"\s*:\s*"(https://inews\.gtimg\.com/om_bt/[^"]+)"', raw):
        if u not in seen:
            seen.append(u)
    ordered = seen
else:
    items.sort(key=lambda kv: int(kv[0].split("_")[1]))
    ordered = []
    for k, u in items:
        if u not in ordered:
            ordered.append(u)

print("Unique bigOrigUrl count:", len(ordered))

def dl(pair):
    i, u = pair
    p = os.path.join(BASE, "expreview_w", f"orig_{i:02d}.jpg")
    try:
        req = urllib.request.Request(u, headers=HEADERS)
        data = urllib.request.urlopen(req, timeout=40).read()
        open(p, "wb").write(data)
        from PIL import Image
        im = Image.open(p)
        return i, os.path.basename(p), len(data), im.size
    except Exception as e:
        return i, u, str(e)

with ThreadPoolExecutor(max_workers=8) as ex:
    for r in ex.map(dl, enumerate(ordered)):
        print(r)

# Also inspect official html for product image paths / api urls
of = open(os.path.join(BASE, "official_raw.html"), encoding="utf-8", errors="ignore").read()
for pat in [r"[^\"']*\.(?:jpg|png|webp)", r"/api/[^\"']+", r"product[^\"']{0,80}"]:
    found = re.findall(pat, of, re.I)
    uniq = []
    for f in found:
        if f not in uniq and ("upload" in f or "static" in f or "api" in f or "img" in f):
            uniq.append(f)
    print("OFFICIAL", pat, len(uniq))
    for u in uniq[:40]:
        print("  ", u)
