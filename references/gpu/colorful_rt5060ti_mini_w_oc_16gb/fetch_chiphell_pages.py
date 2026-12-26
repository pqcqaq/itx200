import os
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw

BASE = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

# Official main product image
try:
    u = "https://www.colorful.cn/content/upload/form/102/202601/4be1c66a-1e16-4259-968d-7dc873a7e892.jpg"
    req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": "https://www.colorful.cn/"})
    data = urllib.request.urlopen(req, timeout=30).read()
    p = os.path.join(BASE, "official", "official_main_white.jpg")
    open(p, "wb").write(data)
    print("Official main:", Image.open(p).size)
except Exception as e:
    print("Official main err:", e)

os.makedirs(os.path.join(BASE, "chiphell"), exist_ok=True)
ch_urls = {}
all_imgs = []
for page in range(1, 7):
    url = f"https://www.chiphell.com/portal.php?mod=view&aid=34492&look=1&page={page}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.chiphell.com/"})
        raw = urllib.request.urlopen(req, timeout=30).read()
        txt = raw.decode("gb18030", errors="ignore")
        open(os.path.join(BASE, "chiphell", f"page_{page}.html"), "w", encoding="utf-8").write(txt)
        # Extract img tags
        tags = re.findall(r"<img\b[^>]*>", txt, re.I)
        page_imgs = []
        for t in tags:
            for attr in ("file", "zoomfile", "src"):
                m = re.search(attr + r'\s*=\s*["\']([^"\']+)["\']', t, re.I)
                if m:
                    u = m.group(1)
                    if u.startswith("./"):
                        u = "https://www.chiphell.com/" + u[2:]
                    elif u.startswith("/"):
                        u = "https://www.chiphell.com" + u
                    if any(k in u for k in ("attachment", "album", "forum", "data/")) and "avatar" not in u and "logo" not in u and "icon" not in u:
                        page_imgs.append(u)
        page_imgs = list(dict.fromkeys(page_imgs))
        # Also direct urls in text (external image hosts)
        for u in re.findall(r'https?://[^\s"\'<>]+\.(?:jpg|jpeg|png)', txt, re.I):
            if "chiphell" not in u and u not in page_imgs:
                page_imgs.append(u)
        print(f"Page {page}: {len(page_imgs)} imgs")
        clean = re.sub(r"<script.*?</script>", " ", txt, flags=re.S)
        clean = re.sub(r"<[^>]+>", " ", clean)
        clean = re.sub(r"\s+", " ", clean)
        ix = clean.find("产品外观")
        if ix < 0: ix = clean.find("拆解")
        if ix < 0: ix = 1000
        print("  text:", clean[ix:ix+1200])
        for u in page_imgs:
            if u not in all_imgs:
                all_imgs.append(u)
    except Exception as e:
        print(f"Page {page} err:", e)

print("Total unique CH images:", len(all_imgs))

def dl(item):
    i, u = item
    p = os.path.join(BASE, "chiphell", f"ch_{i:03d}.jpg")
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": "https://www.chiphell.com/portal.php?mod=view&aid=34492"})
        data = urllib.request.urlopen(req, timeout=40).read()
        # Could be webp or png despite .jpg
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            p = p[:-4] + ".webp"
        elif data[:4] == b"\x89PNG":
            p = p[:-4] + ".png"
        open(p, "wb").write(data)
        im = Image.open(p)
        return i, p, im.size
    except Exception as e:
        return i, u, str(e)

with ThreadPoolExecutor(max_workers=8) as ex:
    res = list(ex.map(dl, enumerate(all_imgs)))

for r in res:
    print("CH", r[0], r[2], os.path.basename(str(r[1])))

ok = [(r[1], r[2]) for r in res if isinstance(r[1], str) and isinstance(r[2], tuple) and r[2][0] >= 400]
for k in range(0, len(ok), 12):
    sub = ok[k:k+12]
    cols, cw, ch = 3, 640, 450
    rows = (len(sub) + cols - 1) // cols
    s = Image.new("RGB", (cols*cw, rows*ch), (245,245,245))
    d = ImageDraw.Draw(s)
    for j, (p, sz) in enumerate(sub):
        im = Image.open(p).convert("RGB")
        im.thumbnail((cw-12, ch-36))
        s.paste(im, ((j%cols)*cw+6, (j//cols)*ch+30))
        d.text(((j%cols)*cw+6, (j//cols)*ch+8), f"{k+j}: {os.path.basename(p)} {sz}", fill=(0,0,0))
    s.save(os.path.join(BASE, "chiphell", f"sheet_ch_{k//12}.jpg"), quality=90)
print("CH sheets:", (len(ok)+11)//12)
