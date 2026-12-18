#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把工程里已登记的素材拼成几张带标签的审图印样，供逐张目检。

用法：
    python contact_sheet.py <工程目录> [--per-sheet 12] [--tile 560]

产出写入 06_便于查看/审图印样_01.jpg、02……
底色为白。这一点很关键：素材常带柔性 alpha，直接 convert('RGB') 会变黑底加噪点，
必须先 alpha 合成到白底再转 RGB。
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

Image.MAX_IMAGE_PIXELS = None
COLS = 4
LABEL_H = 52
PAD = 14


def load_font(size: int):
    import os
    win = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for cand in [win / "msyh.ttc",
                 Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
                 Path("/System/Library/Fonts/PingFang.ttc")]:
        if cand.is_file():
            return ImageFont.truetype(str(cand), size)
    return ImageFont.load_default()


def flatten(path: Path) -> Image.Image:
    with Image.open(path) as im:
        im.load()
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGBA", im.size, "white")
            bg.alpha_composite(im)
            return bg.convert("RGB")
        return im.convert("RGB")


def main():
    ap = argparse.ArgumentParser(description="生成审图接触印样")
    ap.add_argument("project")
    ap.add_argument("--per-sheet", type=int, default=12)
    ap.add_argument("--tile", type=int, default=560)
    args = ap.parse_args()

    proj = Path(args.project).resolve()
    manifest = json.loads((proj / "制作清单.json").read_text(encoding="utf-8"))
    record_dir = proj / "00_生成记录"
    out_dir = proj / "06_便于查看"
    out_dir.mkdir(exist_ok=True)

    items, missing = [], []
    for tid in manifest["tasks"]:
        rec_path = record_dir / f"{tid}.json"
        if not rec_path.is_file():
            missing.append(tid)
            continue
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        p = proj / rec["group"] / Path(rec["output"]).name
        if not p.is_file() or rec.get("status") != "success":
            missing.append(tid)
            continue
        items.append((tid, rec.get("label") or tid, p))

    if not items:
        sys.exit("还没有任何已登记素材，先用 record_asset.py 落盘")

    font = load_font(30)
    tile = args.tile
    cell_h = tile + LABEL_H
    written = []
    for page in range(0, len(items), args.per_sheet):
        chunk = items[page:page + args.per_sheet]
        rows = (len(chunk) + COLS - 1) // COLS
        W = COLS * tile + (COLS + 1) * PAD
        H = rows * cell_h + (rows + 1) * PAD
        sheet = Image.new("RGB", (W, H), "white")
        draw = ImageDraw.Draw(sheet)
        for i, (tid, label, path) in enumerate(chunk):
            r, c = divmod(i, COLS)
            x = PAD + c * (tile + PAD)
            y = PAD + r * (cell_h + PAD)
            im = flatten(path)
            native = im.size
            im.thumbnail((tile, tile), Image.Resampling.LANCZOS)
            sheet.paste(im, (x + (tile - im.width) // 2, y + (tile - im.height) // 2))
            draw.rectangle([x, y, x + tile - 1, y + tile - 1], outline="#DDDDDD")
            text = f"{tid}  {label}  {native[0]}x{native[1]}"
            draw.text((x + 4, y + tile + 10), text, font=font, fill="#333333")
        out = out_dir / f"审图印样_{page // args.per_sheet + 1:02d}.jpg"
        sheet.save(out, quality=90, subsampling=0)
        written.append(out.name)

    print(json.dumps(dict(status="ok", registered=len(items), missing=missing,
                          sheets=[str(out_dir / n) for n in written]), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())