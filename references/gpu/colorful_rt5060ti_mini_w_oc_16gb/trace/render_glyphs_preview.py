import sys
import json
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
OUT = f"{BASE}/trace"

with open(f"{OUT}/front_logo_glyphs.json", encoding="utf-8") as f:
    data = json.load(f)


def draw_word(draw_img, keys, adv_field, ox, oy_base, px_per_unit, fill, outline=None):
    d = ImageDraw.Draw(draw_img)
    cursor = ox
    for k in keys:
        g = data["glyphs"][k]
        for st in g["strokes"]:
            pp = [(cursor + x * px_per_unit, oy_base - y * px_per_unit) for x, y in st]
            d.polygon(pp, fill=fill, outline=outline)
        cursor += g[adv_field] * px_per_unit
    return cursor


def word_span_px(keys, adv_field, px_per_unit):
    cur = 0.0
    max_x = 0.0
    for k in keys:
        g = data["glyphs"][k]
        max_x = max(max_x, cur + g["w"])
        cur += g[adv_field]
    return max_x * px_per_unit


ref = Image.open(f"{BASE}/measure_text_orient.png").convert("RGB")
ref_r1 = ref.crop((45, 58, 422, 118))   # baseline crop y=50, first M left crop x=19, cap 36px
ref_r2 = ref.crop((55, 136, 510, 206))  # first i left crop x=33, baseline crop y=57.5, cap ~42px

W = 2040
canvas = Image.new("RGB", (W, 1940), (242, 243, 246))
d = ImageDraw.Draw(canvas)
try:
    font_title = ImageFont.truetype("arial.ttf", 26)
    font_label = ImageFont.truetype("arial.ttf", 20)
    font_small = ImageFont.truetype("arial.ttf", 16)
except Exception:
    font_title = ImageFont.load_default()
    font_label = ImageFont.load_default()
    font_small = ImageFont.load_default()

d.text((30, 16), "iGame geometric font trace - reference (measure_text_orient.png) vs our Part.Face polygons", fill=(20, 20, 20), font=font_title)
d.text((30, 60), "1) Direct comparison: left = reference photo strip; right = our traced polygons (on-card pitch adv = 28.6 cap units)", fill=(40, 40, 40), font=font_label)

# Mini row at matched cap height 54 px
sc1 = 1.5
r1_s = ref_r1.resize((int(ref_r1.width * sc1), int(ref_r1.height * sc1)), Image.Resampling.LANCZOS)
p_ref = Image.new("RGB", (640, 125), (255, 255, 255))
p_ref.paste(r1_s, (10, 10))
p_our = Image.new("RGB", (1180, 125), (255, 255, 255))
draw_word(p_our, data["spaces"]["Mini"], "adv", ox=38.5, oy_base=85.0, px_per_unit=5.4, fill=(35, 35, 40))
ImageDraw.Draw(p_ref).line([(0, 85), (640, 85)], fill=(150, 195, 255), width=1)
ImageDraw.Draw(p_our).line([(0, 85), (1180, 85)], fill=(150, 195, 255), width=1)
canvas.paste(p_ref, (30, 95))
canvas.paste(p_our, (700, 95))
d.text((30, 224), "Ref Mini (measure_text_orient row 1)", fill=(80, 80, 80), font=font_small)
d.text((700, 224), "Our Mini with spaces ['M','i_bar','n','i_bar'], adv = 28.6", fill=(80, 80, 80), font=font_small)

# iGame row at matched cap height ~54.5 px
sc2 = 1.3
r2_s = ref_r2.resize((int(ref_r2.width * sc2), int(ref_r2.height * sc2)), Image.Resampling.LANCZOS)
p_ref2 = Image.new("RGB", (640, 125), (255, 255, 255))
p_ref2.paste(r2_s, (10, 10))
p_our2 = Image.new("RGB", (1180, 125), (255, 255, 255))
draw_word(p_our2, data["spaces"]["iGame"], "adv", ox=52.9, oy_base=84.75, px_per_unit=5.45, fill=(35, 35, 40))
ImageDraw.Draw(p_ref2).line([(0, 84.75), (640, 84.75)], fill=(150, 195, 255), width=1)
ImageDraw.Draw(p_our2).line([(0, 84.75), (1180, 84.75)], fill=(150, 195, 255), width=1)
canvas.paste(p_ref2, (30, 255))
canvas.paste(p_our2, (700, 255))
d.text((30, 384), "Ref iGame (measure_text_orient row 2)", fill=(80, 80, 80), font=font_small)
d.text((700, 384), "Our iGame with spaces ['i','G','a','m','e'], adv = 28.6", fill=(80, 80, 80), font=font_small)

# Section 2: individual glyphs
d.text((30, 425), "2) Individual glyph polygons on local grid (y = 0 baseline, y = 10 cap top; red outline = polygon boundary):", fill=(40, 40, 40), font=font_label)
keys_order = ["M", "i", "i_bar", "n", "G", "a", "m", "e"]
panel2 = Image.new("RGB", (W - 60, 255), (255, 255, 255))
p2d = ImageDraw.Draw(panel2)
cell_w = (W - 60) // len(keys_order)
for i, k in enumerate(keys_order):
    g = data["glyphs"][k]
    cx0 = i * cell_w
    if i > 0:
        p2d.line([(cx0, 16), (cx0, 240)], fill=(225, 225, 230), width=1)
    p2d.text((cx0 + 14, 10), f"{k}  (w={g['w']}, {len(g['strokes'])} strokes)", fill=(20, 20, 20), font=font_small)
    sc = 14.5
    ox = cx0 + 22
    oy = 208
    for st in g["strokes"]:
        pp = [(ox + x * sc, oy - y * sc) for x, y in st]
        p2d.polygon(pp, fill=(38, 38, 44), outline=(200, 40, 40))
    p2d.line([(ox - 6, oy), (ox + 15.5 * sc, oy)], fill=(150, 195, 255), width=1)
    p2d.line([(ox - 6, oy - 10 * sc), (ox + 15.5 * sc, oy - 10 * sc)], fill=(150, 195, 255), width=1)
canvas.paste(panel2, (30, 455))

# Section 3: white strip + black hero
d.text((30, 730), "3) Word logo look at compact recommended advance (adv_compact = w + 2.0) and on-card pitch (adv = 28.6):", fill=(40, 40, 40), font=font_label)

w_panel = Image.new("RGB", (W - 60, 175), (255, 255, 255))
wd = ImageDraw.Draw(w_panel)
draw_word(w_panel, data["spaces"]["Mini"], "adv_compact", ox=40, oy_base=125, px_per_unit=9.0, fill=(30, 30, 36))
draw_word(w_panel, data["spaces"]["iGame"], "adv_compact", ox=600, oy_base=125, px_per_unit=9.0, fill=(30, 30, 36))
wd.text((40, 140), "Mini (dark on white, adv_compact)", fill=(110, 110, 110), font=font_small)
wd.text((600, 140), "iGame (dark on white, adv_compact)", fill=(110, 110, 110), font=font_small)
canvas.paste(w_panel, (30, 765))

hero = Image.new("RGB", (W - 60, 940), (16, 16, 20))
hd = ImageDraw.Draw(hero)
hd.text((30, 20), "Black background / white letters - compact advance (adv_compact) vs on-card pitch (adv = 28.6)", fill=(230, 230, 235), font=font_label)

sc_c = 13.0
w_mini_c = word_span_px(data["spaces"]["Mini"], "adv_compact", sc_c)
w_ig_c = word_span_px(data["spaces"]["iGame"], "adv_compact", sc_c)
ox_m = 60
ox_i = ox_m + w_mini_c + 120
end_i = ox_i + w_ig_c
print(f"Hero compact row: mini w={w_mini_c:.0f}, iGame w={w_ig_c:.0f}, end={end_i:.0f} (hero width {hero.width})")
draw_word(hero, data["spaces"]["Mini"], "adv_compact", ox=ox_m, oy_base=235, px_per_unit=sc_c, fill=(255, 255, 255))
draw_word(hero, data["spaces"]["iGame"], "adv_compact", ox=ox_i, oy_base=235, px_per_unit=sc_c, fill=(255, 255, 255))
hd.text((ox_m, 258), "Mini (compact adv_compact, cap=130px)", fill=(175, 175, 185), font=font_small)
hd.text((ox_i, 258), "iGame (compact adv_compact, cap=130px)", fill=(175, 175, 185), font=font_small)

sc_r = 10.0
w_mini_r = word_span_px(data["spaces"]["Mini"], "adv", sc_r)
w_ig_r = word_span_px(data["spaces"]["iGame"], "adv", sc_r)
ox_mr = 60
ox_ir = 60
print(f"Hero real-pitch rows: mini w={w_mini_r:.0f}, iGame w={w_ig_r:.0f} (hero width {hero.width})")
draw_word(hero, data["spaces"]["Mini"], "adv", ox=ox_mr, oy_base=545, px_per_unit=sc_r, fill=(245, 245, 248))
hd.text((ox_mr, 570), "Mini (on-card pitch adv=28.6, cap=100px)", fill=(175, 175, 185), font=font_small)
draw_word(hero, data["spaces"]["iGame"], "adv", ox=ox_ir, oy_base=830, px_per_unit=sc_r, fill=(245, 245, 248))
hd.text((ox_ir, 855), "iGame (on-card pitch adv=28.6, cap=100px)", fill=(175, 175, 185), font=font_small)

canvas.paste(hero, (30, 960))
hero.save(f"{OUT}/front_logo_glyphs_hero.png")
canvas.save(f"{OUT}/front_logo_glyphs_preview.png")
print("Saved preview and hero images")
