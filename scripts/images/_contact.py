"""按目录顺序建立两张缩略图总览，原图文件保持不变。"""
import csv
from PIL import Image, ImageDraw, ImageFont
from _imgmeta import IMAGES

with (IMAGES / "IMAGE_CATALOG.csv").open(encoding="utf-8-sig", newline="") as stream:
    rows = list(csv.DictReader(stream))

for name, width, height, columns in [
    ("contact_sheet_all.png", 280, 238, 5),
    ("contact_sheet_labeled.jpg", 420, 360, 4),
]:
    detailed = name.endswith(".jpg")
    lines = (len(rows) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * width, lines * height), "#e5ecf2")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=19 if detailed else 15)
    small = ImageFont.load_default(size=15)
    box_h = height - (85 if detailed else 58)
    for i, row in enumerate(rows):
        x, y = (i % columns) * width, (i // columns) * height
        draw.rectangle((x+5, y+5, x+width-6, y+height-6), fill="white")
        with Image.open(IMAGES / row["file"]) as src:
            img = src.convert("RGBA")
            img.thumbnail((width-26, box_h))
            sheet.paste(img, (x+(width-img.width)//2, y+12+(box_h-img.height)//2), img)
        yy = y+box_h+23
        draw.text((x+15, yy), row["number"]+"   "+row["key"], fill="#162f4a", font=font)
        tag, color = {"对话附件": ("CHAT", "#137369"), "本地补充": ("LOCAL", "#7052a2"),
                      "同图副本": ("= "+row["original"], "#94602f")}[row["origin"]]
        draw.text((x+width-18, yy), tag, fill=color, font=font, anchor="ra")
        if detailed:
            detail = f'{row["width"]} x {row["height"]} px   /   {row["format"]}   /   {int(row["bytes"]):,} bytes'
            draw.text((x+15, yy+26), detail, fill="#435a73", font=small)
    sheet.save(IMAGES / name, quality=94)
    print(name, sheet.size)
