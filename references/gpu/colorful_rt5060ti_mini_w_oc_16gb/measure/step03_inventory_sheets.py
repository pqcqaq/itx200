import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, re, html
from PIL import Image, ImageDraw
from imgutil import ROOT, MEASURE, font

def contact_sheet(rel_dir, pattern_fn, out_name, cols=5, tw=300, th=200):
    d = os.path.join(ROOT, rel_dir)
    files = sorted([f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f)) and pattern_fn(f)])
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 10) + 10, rows * (th + 34) + 10), (235, 235, 235))
    dr = ImageDraw.Draw(sheet)
    fnt = font(14)
    for i, f in enumerate(files):
        r, c = divmod(i, cols)
        x = 10 + c * (tw + 10)
        y = 10 + r * (th + 34)
        try:
            im = Image.open(os.path.join(d, f)).convert("RGB")
            im.thumbnail((tw, th))
            sheet.paste(im, (x + (tw - im.width)//2, y + (th - im.height)//2))
            dr.text((x, y + th + 3), f"{f} {Image.open(os.path.join(d,f)).size}", fill=(0, 0, 0), font=fnt)
        except Exception as e:
            dr.text((x, y), f"{f} ERR", fill=(255, 0, 0), font=fnt)
    sheet.save(os.path.join(MEASURE, out_name))
    print("saved", out_name, len(files))

contact_sheet("expreview_w_1000", lambda f: f.endswith(".jpg"), "sheet_exp1000_all.jpg", cols=5)
contact_sheet("expreview_w", lambda f: f.startswith("orig_") and f.endswith(".jpg"), "sheet_exp_orig_all.jpg", cols=5)
contact_sheet("ithome_black", lambda f: f.startswith("it_") and f.endswith(".jpg") and int(f[3:6]) % 2 == 1, "sheet_it_odd_all.jpg", cols=5)
contact_sheet("official", lambda f: f.endswith(".jpg"), "sheet_official_all.jpg", cols=5)

for dp, dn, fn in os.walk(ROOT):
    rel = os.path.relpath(dp, ROOT)
    if rel == "measure" or rel.startswith("measure" + os.sep):
        continue
    if rel not in ("expreview_w_1000", "expreview_w", "ithome_black", "official"):
        imgs = []
        for f in fn:
            p = os.path.join(dp, f)
            try:
                im = Image.open(p)
                if im.width > 50 and im.height > 50:
                    imgs.append((f, im.size))
            except Exception:
                pass
        if imgs:
            print("OTHER IMAGES DIR", rel, len(imgs), imgs[:15])

html_files = []
for dp, dn, fn in os.walk(ROOT):
    if os.path.relpath(dp, ROOT).startswith("measure"):
        continue
    for f in fn:
        if f.endswith(".html"):
            html_files.append(os.path.join(dp, f))

pat = re.compile(r".{0,60}(?:\d+\.?\d*\s*mm|193|138|39\.9|41\.|游标|卡尺|厚度|长度|高度|8pin|8Pin|挡片|挡板|越肩|双槽|显存|热管|铜底|供电相|DrMOS|Dr\.Mos).{0,60}", re.I)
seen_global = set()
out_lines = []
for p in sorted(html_files):
    s = open(p, encoding="utf-8", errors="ignore").read()
    if "\\u" + "4e" in s:
        try:
            s = s.encode("utf-8").decode("unicode_escape")
        except Exception:
            pass
    txt = html.unescape(re.sub(r"<[^>]+>", " ", s))
    txt = re.sub(r"\s+", " ", txt)
    matches = []
    for m in pat.finditer(txt):
        t = m.group(0).strip()
        key = t[20:-20]
        if key in seen_global:
            continue
        if re.search(r"\d", t) or "游标" in t or "卡尺" in t or "越肩" in t or "双槽" in t:
            seen_global.add(key)
            matches.append(t)
    if matches:
        rel = os.path.relpath(p, ROOT)
        out_lines.append("=== " + rel + " ===")
        out_lines.extend(matches[:80])

open(os.path.join(MEASURE, "local_text_notes.txt"), "w", encoding="utf-8").write("\n".join(out_lines))
print("text notes lines:", len(out_lines))
