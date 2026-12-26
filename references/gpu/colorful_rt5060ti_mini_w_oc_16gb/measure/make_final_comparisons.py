import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT")
REF = ROOT / "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
EXP = REF / "expreview_hi1200"
OUT = ROOT / "previews/gpu_5060ti_mini_w_oc"

FONT = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 24)
FONT_SM = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 20)


def fit(im, box_w, box_h, bg=(245, 245, 247)):
    im = im.convert("RGB")
    r = min(box_w / im.width, box_h / im.height)
    nw, nh = max(1, int(im.width * r)), max(1, int(im.height * r))
    im = im.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGB", (box_w, box_h), bg)
    canvas.paste(im, ((box_w - nw) // 2, (box_h - nh) // 2))
    return canvas


def make_grid(name, title, rows, cell_w=900, cell_h=620):
    pad = 20
    head_h = 64
    label_h = 40
    W = cell_w * 2 + pad * 3
    H = head_h + len(rows) * (cell_h + label_h + pad) + pad
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(canvas)
    d.rectangle([0, 0, W, head_h], fill=(32, 36, 44))
    d.text((pad, 16), title, font=FONT, fill=(255, 255, 255))
    y = head_h + pad
    for l_ref, im_ref, l_mod, im_mod in rows:
        d.text((pad, y + 6), l_ref, font=FONT_SM, fill=(20, 20, 20))
        d.text((pad * 2 + cell_w, y + 6), l_mod, font=FONT_SM, fill=(20, 20, 20))
        y += label_h
        canvas.paste(fit(im_ref, cell_w, cell_h), (pad, y))
        canvas.paste(fit(im_mod, cell_w, cell_h), (pad * 2 + cell_w, y))
        d.rectangle([pad, y, pad + cell_w - 1, y + cell_h - 1], outline=(200, 200, 200), width=2)
        d.rectangle([pad * 2 + cell_w, y, pad * 2 + cell_w * 2 - 1, y + cell_h - 1], outline=(200, 200, 200), width=2)
        y += cell_h + pad
    out_path = OUT / name
    canvas.save(out_path, quality=95)
    print("saved", out_path, canvas.size)


off3 = Image.open(REF / "official/official_03.jpg")
off3_crop = off3.crop((110, 370, 1025, 1010))

make_grid(
    "comparison_front.png",
    "RTX 5060 Ti Mini W OC 16GB - Front Shroud & Fan Comparison (Reference vs FreeCAD Model)",
    [
        ("Reference: Colorful official front render (official_03.jpg)", off3_crop,
         "Model: final_front.png (orthographic, +Z)", Image.open(OUT / "final_front.png")),
        ("Reference: expreview white front photo (front_view_w.jpg)", Image.open(EXP / "front_view_w.jpg"),
         "Model: final_iso_front.png (isometric front)", Image.open(OUT / "final_iso_front.png")),
    ],
)

make_grid(
    "comparison_back_io.png",
    "Backplate & IO Bracket Comparison (Reference vs FreeCAD Model)",
    [
        ("Reference: expreview backplate outer (backplate_outer_full.jpg)", Image.open(EXP / "backplate_outer_full.jpg"),
         "Model: final_back.png (orthographic, -Z)", Image.open(OUT / "final_back.png")),
        ("Reference: expreview IO bracket (io_bracket_ports.jpg)", Image.open(EXP / "io_bracket_ports.jpg"),
         "Model: final_io_bracket.png", Image.open(OUT / "final_io_bracket.png")),
    ],
)

make_grid(
    "comparison_top_cooler.png",
    "Top Edge & Cooler Contact Pads Comparison (Reference vs FreeCAD Model)",
    [
        ("Reference: expreview top edge (top_mini_argb_lit.jpg)", Image.open(EXP / "top_mini_argb_lit.jpg"),
         "Model: final_top_side.png", Image.open(OUT / "final_top_side.png")),
        ("Reference: heatsink bottom pads (heatsink_bottom_pads.jpg)", Image.open(EXP / "heatsink_bottom_pads.jpg"),
         "Model: internal_cooler_bottom_pads.png", Image.open(OUT / "internal_cooler_bottom_pads.png")),
    ],
)

make_grid(
    "comparison_pcb.png",
    "PCB Front & Back Component Layout Comparison (Reference vs FreeCAD Model)",
    [
        ("Reference: bare PCB front (pcb_front_full.jpg, fingers down)", Image.open(EXP / "pcb_front_full.jpg"),
         "Model: internal_pcb_front.png (X right, Y up, fingers down)", Image.open(OUT / "internal_pcb_front.png")),
        ("Reference: bare PCB back (pcb_back_full.jpg, fingers down)", Image.open(EXP / "pcb_back_full.jpg"),
         "Model: internal_pcb_back.png (from -Z, fingers down)", Image.open(OUT / "internal_pcb_back.png")),
    ],
)
