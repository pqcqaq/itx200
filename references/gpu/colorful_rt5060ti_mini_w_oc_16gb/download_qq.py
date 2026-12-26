import os
import re
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.abspath(__file__))
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}

raw = open(os.path.join(BASE, "qq_raw.html"), "rb").read().decode("utf-8", errors="ignore")
# Unescape JSON slashes and unicode escapes
unesc = raw.replace("\\/", "/").replace("\\u002F", "/")
urls = []
for m in re.finditer(r"https?://[A-Za-z0-9._~:/?#@!$&*+,;=%-]+", unesc):
    u = m.group(0)
    if ("gtimg.com" in u or "qpic.cn" in u) and any(ext in u.lower() for ext in (".jpg", ".png", ".jpeg", ".webp")):
        if u not in urls:
            urls.append(u)

print("Found gtimg urls:", len(urls))
for i, u in enumerate(urls):
    print(i, u)

# Filter to news images (inews.gtimg.com/newsapp_bt/... usually article body)
body_urls = [u for u in urls if "inews.gtimg.com" in u and "newsapp_bt" in u]
if not body_urls:
    body_urls = [u for u in urls if "inews.gtimg.com" in u]

def dl(pair):
    i, u = pair
    # strip size suffix like /0 or /1000 if needed, keep original
    ext = ".jpg"
    m = re.search(r"\.(jpg|png|jpeg|webp)", u, re.I)
    if m:
        ext = "." + m.group(1).lower()
    p = os.path.join(BASE, "expreview_w", f"qq_{i:03d}{ext}")
    try:
        req = urllib.request.Request(u, headers={**HEADERS, "Referer": "https://news.qq.com/"})
        data = urllib.request.urlopen(req, timeout=40).read()
        open(p, "wb").write(data)
        return p, len(data)
    except Exception as e:
        return u, str(e)

with ThreadPoolExecutor(max_workers=8) as ex:
    for r in ex.map(dl, enumerate(body_urls)):
        print(r)

# Also fetch kimi-web-img cached images from the FetchURL extraction
kimi_ids = [
    "509c19e511b67a32aabd4bbc4c7c5041",
    "8ef91e28bc0009f97a1a03f3cf592acb",
    "8d22db54bdd21b51a347a3ceda25485c",
    "c336611740323fa8c44a5d9e13afec8d",
    "545950077315c77904eb4b0715c09fad",
    "0e155868e80b8297817bce48fdd734e7",
    "34009eba69c559a6c8138743d46a2b32",
    "14c3c7318c905e3647f5e5774db2ee76",
    "d3d14d5f7050d6dd441be6459aff3d1e",
    "5ea44ebc109afc52820b257af6c2a5f4",
    "c400b857bac795a7af563fe8f8c4a028",
    "8f2c5fef230a4ac0c1129333c9484b1e",
    "48caf312be5384954fc7a9d9d0816350",
    "2b967067d476638410fe503be654adb8",
    "90d62460089fb8d3223b21309c27165a",
    "80e7bed96543b561f2cf5282f7c98644",
    "032c03fabacd2f22993b57e3f8330ef1",
    "c8ca7d7b0bfcc89225de6eb7762f756b",
]

def dl_kimi(pair):
    i, kid = pair
    u = f"https://kimi-web-img.kimi.ai/prod-data/online-image/search-upload/{kid}"
    p = os.path.join(BASE, "expreview_w", f"kimi_{i:02d}_{kid[:6]}.img")
    try:
        req = urllib.request.Request(u, headers=HEADERS)
        data = urllib.request.urlopen(req, timeout=40).read()
        # detect type
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            p = p[:-4] + ".webp"
        elif data[:2] == b"\xff\xd8":
            p = p[:-4] + ".jpg"
        elif data[:4] == b"\x89PNG":
            p = p[:-4] + ".png"
        open(p, "wb").write(data)
        return p, len(data)
    except Exception as e:
        return u, str(e)

with ThreadPoolExecutor(max_workers=8) as ex:
    for r in ex.map(dl_kimi, enumerate(kimi_ids)):
        print("KIMI", r)
