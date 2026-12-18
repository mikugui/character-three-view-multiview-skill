#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
save_single_board.py — 单图版设定板落盘 + 记录

用法:
  python save_single_board.py <outdir> <角色名> <图片URL或本地路径> [--title 标题]
        [--prompt "完整提示词"] [--prompt-file 提示词.txt] [--refs URL ...] [--note 说明]

做的事:
  1. 下载（或读取）图片字节，原样写入 <outdir>/<角色名>_横版设定图.<实际格式后缀>
  2. 同名文件已存在时，把旧图移进 <outdir>/历史记录/，不覆盖历史
  3. 用 Pillow 读取实际尺寸与格式，算 sha256
  4. 追加一条记录到 <outdir>/单图记录.json
  5. 若给了提示词，同时更新 <outdir>/提示词.txt
"""
import argparse
import hashlib
import io
import json
import shutil
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image


def read_bytes(src: str) -> bytes:
    if src.startswith("http://") or src.startswith("https://"):
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=180) as resp:
            return resp.read()
    return Path(src).read_bytes()


def main() -> int:
    ap = argparse.ArgumentParser(description="保存单图版横版设定图并写入记录")
    ap.add_argument("outdir", help="工程目录，例如 <项目目录>/<角色名>_单图设定板")
    ap.add_argument("character", help="角色名（用于文件名）")
    ap.add_argument("source", help="生成的 https 链接，或本地图片路径")
    ap.add_argument("--title", default=None, help="板上标题（默认同角色名）")
    ap.add_argument("--prompt", default="", help="完整提示词")
    ap.add_argument("--prompt-file", default=None, help="从文件读提示词")
    ap.add_argument("--refs", nargs="*", default=[], help="参考图 URL 列表")
    ap.add_argument("--note", default="", help="备注")
    args = ap.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    data = read_bytes(args.source)
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = (probe.format or "PNG").upper()
            width, height = probe.size
    except Exception as exc:  # noqa: BLE001
        print(f"[失败] 图片无法解码: {exc}", file=sys.stderr)
        return 2

    suffix = ".png" if fmt == "PNG" else (".jpg" if fmt in ("JPEG", "JPG") else f".{fmt.lower()}")
    stem = f"{args.character}_横版设定图"
    target = outdir / (stem + suffix)

    archived = None
    if target.exists():
        hist = outdir / "历史记录"
        hist.mkdir(parents=True, exist_ok=True)
        archived = hist / f"{stem}_{time.strftime('%Y%m%d_%H%M%S')}{suffix}"
        shutil.move(str(target), str(archived))

    target.write_bytes(data)

    rec_path = outdir / "单图记录.json"
    records = []
    if rec_path.exists():
        try:
            old = json.loads(rec_path.read_text(encoding="utf-8"))
            records = old if isinstance(old, list) else old.get("records", [])
        except Exception:  # noqa: BLE001
            records = []

    version = len(records) + 1
    prompt = args.prompt
    if args.prompt_file:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8").strip()
    prompt_name = ""
    if prompt:
        # 每次生成/修补各存一份提示词；提示词.txt 只保留第 1 条（整图提示词），
        # 后续修补提示词不会覆盖它。
        prompt_name = f"提示词_v{version:02d}.txt"
        (outdir / prompt_name).write_text(prompt, encoding="utf-8")
        if version == 1:
            (outdir / "提示词.txt").write_text(prompt, encoding="utf-8")

    record = {
        "character": args.character,
        "title": args.title or args.character,
        "mode": "single_board",
        "version": version,
        "file": target.name,
        "source_url": args.source if args.source.startswith("http") else "",
        "width": width,
        "height": height,
        "format": fmt,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "references": list(args.refs),
        "prompt": prompt,
        "prompt_file": prompt_name,
        "note": args.note,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    records.append(record)
    rec_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[完成] {target}")
    print(f"       尺寸 {width}x{height}  {len(data)/1024/1024:.2f} MB  sha256 {record['sha256'][:12]}…")
    if archived:
        print(f"       旧图已归档: {archived}")
    print(f"       记录已追加: {rec_path}（共 {len(records)} 条）")
    return 0


if __name__ == "__main__":
    sys.exit(main())