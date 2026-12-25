"""读取项目图片。缩略图从不作为原图参与统计。"""
import hashlib
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / "references" / "user_images"


def metadata():
    for path in sorted(IMAGES.glob("codex-clipboard-*")):
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        with Image.open(path) as im:
            im.verify()
            yield dict(file=path.name, width=im.width, height=im.height, format=im.format,
                       bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    for row in metadata():
        print(*row.values())
