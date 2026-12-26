import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from PIL import Image, ImageDraw

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
PREV = "previews/gpu_5060ti_mini_w_oc"


def trim_white(im, thr=242, pad=15):
    g = im.convert("L")
    w, h = g.size
    px = g.load()
    xs = []
    ys = []
    # bounding box of non-white pixels
    minx, miny, maxx, maxy = w, h, 0, 0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            if px[x, y] < thr:
                if x < minx: minx = x
                if x > maxx: maxx = x
                if y < miny: miny = y
                if y > maxy: maxy = y
    minx = max(0, minx - pad); miny = max(0, miny - pad)
    maxx = min(w, maxx + pad); maxy = min(h, maxy + pad)
    return im.crop((minx, miny, maxx, maxy))


def make_pair(model_path, ref_path, out_name, ref_crop=None, label_l="FreeCAD Model", label_r="Real Photo", cw=1100, ch=800):
    m = trim_white(Image.open(model_path).convert("RGB"))
    r = Image.open(ref_path).convert("RGB")
    if ref_crop:
        r = r.crop(ref_crop)
    # trim dark/non-card background on reference if not specified: keep reference crop as given
    m.thumbnail((cw - 30, ch - 60))
    r.thumbnail((cw - 30, ch - 60))
    sheet = Image.new("RGB", (cw * 2, ch), (250, 250, 250))
    d = ImageDraw.Draw(sheet)
    d.text((20, 16), label_l, fill=(0, 0, 0))
    d.text((cw + 20, 16), label_r, fill=(0, 0, 0))
    sheet.paste(m, ((cw - m.width) // 2, 50 + (ch - 60 - m.height) // 2))
    sheet.paste(r, (cw + (cw - r.width) // 2, 50 + (ch - 60 - r.height) // 2))
    out = f"{BASE}/measure/{out_name}"
    sheet.save(out, quality=92)
    print("Saved", out)

# 1. Front vs official_03 front (crop x=150..1000, y=350..940 from official_03)
make_pair(f"{PREV}/v2_front.png", f"{BASE}/official/official_03.jpg", "cmp_front.png", ref_crop=(150, 350, 1010, 940), label_r="Official front render (official_03)")

# 2. Back vs backplate09 (both gold fingers top, IO left)
make_pair(f"{PREV}/v2_back.png", f"{BASE}/expreview_hi1200/backplate_outer_full.jpg", "cmp_back.png", ref_crop=(150, 60, 1120, 770), label_r="Expreview real backplate (backplate09)")

# 3. Top side vs top_mini_argb_lit (IO left, 8pin right)
make_pair(f"{PREV}/v2_top_side.png", f"{BASE}/expreview_hi1200/top_mini_argb_lit.jpg", "cmp_top_side.png", ref_crop=(40, 230, 1180, 540), label_r="Expreview real top side (top_mini_argb_lit)")

# 4. Front iso vs user product image (user image card area ~ x 195..990, y 320..900)
make_pair(f"{PREV}/v2_iso_front.png", r"C:/Users/pqcmm/.kimi-code/sessions/wm_9080c345-8183-468e-8903-edf219774a53/session_903422be-09e1-4e17-9cda-42ba1e6857f0/media/f_410b2b86-65e0-4fa4-973f-5221dc2a292b.jpg", "cmp_user_front.png", ref_crop=(190, 320, 990, 900), label_r="User supplied photo")

# 5. Orientation check of front emboss: rotate our v2_front by -90 CW and crop left/right text strips
im = Image.open(f"{PREV}/v2_front.png").convert("RGB")
# Before rotation, left text strip x 370..450, y 400..680; right text strip x 1230..1300
l = im.crop((375, 405, 450, 665)).rotate(-90, expand=True)
r = im.crop((1230, 405, 1305, 665)).rotate(-90, expand=True)
out = Image.new("RGB", (320, 140), "white")
out.paste(l, (10, 5)); out.paste(r, (10, 75))
out.resize((640, 280)).save(f"{BASE}/measure/model_emboss_rotcheck.png")
print("Saved model_emboss_rotcheck.png")
