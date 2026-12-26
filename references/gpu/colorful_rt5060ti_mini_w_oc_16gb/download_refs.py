import os
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.abspath(__file__))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Referer": "https://news.qq.com/",
}

EXTS = (".jpg", ".jpeg", ".png", ".webp")


def extract_urls(text):
    urls = []
    for token in re.split(r"[\s\"'<>\\()\[\]]+", text):
        if token.startswith("//"):
            token = "https:" + token
        if not token.startswith("http"):
            continue
        low = token.lower().split("?")[0]
        if low.endswith(EXTS):
            if token not in urls:
                urls.append(token)
    return urls


def download(item):
    url, path = item
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return path, os.path.getsize(path), "cached"
    try:
        h = dict(HEADERS)
        if "ithome" in path:
            h["Referer"] = "https://www.ithome.com/"
        elif "colorful" in path:
            h["Referer"] = "https://www.colorful.cn/"
        req = urllib.request.Request(url, headers=h)
        data = urllib.request.urlopen(req, timeout=40).read()
        with open(path, "wb") as f:
            f.write(data)
        return path, len(data), "ok"
    except Exception as e:
        return path, 0, f"ERR {e}"


tasks = []

# QQ mirror of expreview review (contains original gtimg URLs in JSON content)
qq_txt = open(os.path.join(BASE, "qq_raw.html"), encoding="utf-8", errors="ignore").read()
qq_urls = [u for u in extract_urls(qq_txt) if "gtimg" in u or "qpic" in u]
# Filter out avatars/logos by keeping URLs appearing inside article content if possible
m_start = qq_txt.find("iGame RTX 5060 Ti Mini W OC 16GB")
article_urls = []
for u in qq_urls:
    if "inews.gtimg.com" in u or "qpic.cn" in u:
        if u not in article_urls:
            article_urls.append(u)
print("QQ candidate urls:", len(article_urls))
for i, u in enumerate(article_urls):
    ext = os.path.splitext(u.split("?")[0])[1] or ".jpg"
    tasks.append((u, os.path.join(BASE, "expreview_w", f"qq_{i:03d}{ext}")))

# IT Home images
it_txt = open(os.path.join(BASE, "ithome_raw.html"), encoding="utf-8", errors="ignore").read()
it_urls = [u for u in extract_urls(it_txt) if "ithome" in u and ("image" in u or "img" in u)]
print("ITHome candidate urls:", len(it_urls))
for i, u in enumerate(it_urls):
    ext = os.path.splitext(u.split("?")[0])[1] or ".jpg"
    tasks.append((u, os.path.join(BASE, "ithome_black", f"it_{i:03d}{ext}")))

# Official colorful image urls
of_txt = open(os.path.join(BASE, "official_raw.html"), encoding="utf-8", errors="ignore").read()
of_urls = extract_urls(of_txt)
print("Official candidate urls:", len(of_urls))
for i, u in enumerate(of_urls):
    ext = os.path.splitext(u.split("?")[0])[1] or ".jpg"
    tasks.append((u, os.path.join(BASE, "official", f"of_{i:03d}{ext}")))

with ThreadPoolExecutor(max_workers=10) as ex:
    for res in ex.map(download, tasks):
        print(res)
