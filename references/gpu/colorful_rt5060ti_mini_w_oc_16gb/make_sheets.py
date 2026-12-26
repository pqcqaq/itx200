import os
import glob
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))


def list_valid(folder, min_kb=20):
    files = []
    for p in sorted(glob.glob(os.path.join(folder, "*"))):
        if p.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) and os.path.getsize(p) >= min_kb * 1024:
            try:
                im = Image.open(p)
                im.load()
                if im.width >= 300 and im.height >= 200:
                    files.append((p, im.size))
            except Exception:
                pass
    return files


def make_sheet(files, out_path, cols=3, cell_w=640, cell_h=440):
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (245, 245, 245))
    draw = ImageDraw.Draw(sheet)
    for i, (p, size) in enumerate(files):
        im = Image.open(p).convert("RGB")
        im.thumbnail((cell_w - 16, cell_h - 40))
        x = (i % cols) * cell_w + 8
        y = (i // cols) * cell_h + 32
        sheet.paste(im, (x, y))
        label = f"{i}: {os.path.basename(p)} ({size[0]}x{size[1]})"
        draw.text(((i % cols) * cell_w + 8, (i // cols) * cell_h + 8), label, fill=(0, 0, 0))
    sheet.save(out_path, quality=92)
    print("Saved sheet", out_path, sheet.size, "count", len(files))


w_files = list_valid(os.path.join(BASE, "expreview_w"))
make_sheet(w_files[:9], os.path.join(BASE, "sheet_w_1.jpg"))
make_sheet(w_files[9:], os.path.join(BASE, "sheet_w_2.jpg"))

it_files = list_valid(os.path.join(BASE, "ithome_black"), min_kb=100)
for i, (p, s) in enumerate(it_files):
    print(i, os.path.basename(p), s)
make_sheet(it_files[:18], os.path.join(BASE, "sheet_it_1.jpg"))
make_sheet(it_files[18:36], os.path.join(BASE, "sheet_it_2.jpg"))
make_sheet(it_files[36:], os.path.join(BASE, "sheet_it_3.jpg"))

# Inspect raw qq html for image domains
txt = open(os.path.join(BASE, "qq_raw.html"), encoding="utf-8", errors="ignore").read()
import re
for kw in ["inews", "gtimg", "qpic", "om_bt", "newsapp"]:
    idxs = [m.start() for m in re.finditer(kw, txt)]
    print(kw, len(idxs))
    for ix in idxs[:3]:
        print("  ", txt[max(0, ix-60):ix+120])
