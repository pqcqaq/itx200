import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, json
from PIL import Image, ImageDraw
from imgutil import ROOT, MEASURE, font

def sheet_for(rel_dir, out_prefix, min_w=450, cols=5, tw=300, th=210, per=25):
    d = os.path.join(ROOT, rel_dir)
    files = []
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        if not os.path.isfile(p):
            continue
        try:
            im = Image.open(p)
            if im.width >= min_w and im.height >= 250:
                files.append((f, im.size))
        except Exception:
            pass
    fnt = font(13)
    for page in range(0, len(files), per):
        chunk = files[page:page+per]
        rows = (len(chunk) + cols - 1) // cols
        out = Image.new("RGB", (cols*(tw+10)+10, rows*(th+36)+10), (235,235,235))
        dr = ImageDraw.Draw(out)
        for i, (f, sz) in enumerate(chunk):
            r, c = divmod(i, cols)
            x, y = 10 + c*(tw+10), 10 + r*(th+36)
            im = Image.open(os.path.join(d, f)).convert("RGB")
            im.thumbnail((tw, th))
            out.paste(im, (x + (tw-im.width)//2, y + (th-im.height)//2))
            dr.text((x, y+th+2), f"{f} {sz[0]}x{sz[1]}", fill=(0,0,0), font=fnt)
        fn_out = f"{out_prefix}_{page//per}.jpg"
        out.save(os.path.join(MEASURE, fn_out))
        print("saved", fn_out, len(chunk))

cap_path = os.path.join(ROOT, "extra/_work/raw/chiphell/captions.json")
if os.path.exists(cap_path):
    caps = json.load(open(cap_path, encoding="utf-8"))
    print("captions type", type(caps), len(caps))
    lines = []
    if isinstance(caps, list):
        for i, c in enumerate(caps):
            lines.append(f"{i}: {json.dumps(c, ensure_ascii=False)[:400]}")
    elif isinstance(caps, dict):
        for k, v in caps.items():
            lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)[:400]}")
    open(os.path.join(MEASURE, "chiphell_captions_readable.txt"), "w", encoding="utf-8").write("\n".join(lines))

sheet_for("extra/_work/raw/chiphell", "sheet_chiphell", min_w=600, per=30)
sheet_for("extra/_work/raw/kool_17826", "sheet_koolw", min_w=600, per=25)
sheet_for("extra/_work/raw/yunpan", "sheet_yunpan", min_w=900, per=25)
sheet_for("extra/_work/raw/gcores", "sheet_gcores", min_w=600, per=25)
