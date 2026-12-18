#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把生成好的单张素材落盘，并写好拼板脚本要读的生成记录。

用法：
    python record_asset.py <工程目录> <任务id> <图片路径或链接> [选项]

选项：
    --label 文字     覆盖板上的短标签
    --inferred       标记这条属于推定补全（侧背面、被遮挡结构）
    --note 文字      写进记录的补充说明
    --model/--quality 记录实际用的模型与档位；内置工具不知道就留空

第三个参数既可以是本地文件路径，也可以是生图工具返回的 https 链接，脚本会自己下载。
重生成同一个任务时，旧素材与旧记录会移进 00_生成记录/历史记录/，不覆盖不丢失。
脚本只复制字节，不重编码，保证 sha256 与素材完全一致。
"""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def main():
    ap = argparse.ArgumentParser(description="登记单张素材并写生成记录")
    ap.add_argument("project")
    ap.add_argument("task_id")
    ap.add_argument("image")
    ap.add_argument("--label")
    ap.add_argument("--inferred", action="store_true")
    ap.add_argument("--note")
    ap.add_argument("--model", default="image_edit (built-in)")
    ap.add_argument("--quality", default="tool-managed")
    args = ap.parse_args()

    proj = Path(args.project).resolve()
    prompt_path = proj / "00_提示词" / f"{args.task_id}.json"
    if not prompt_path.is_file():
        sys.exit(f"没有这条任务的提示词：{prompt_path}")
    spec = json.loads(prompt_path.read_text(encoding="utf-8"))

    src = Path(args.image)
    if str(args.image).startswith(("http://", "https://")):
        tmp = Path(tempfile.mkdtemp(prefix="sheet_")) / "download.png"
        req = urllib.request.Request(args.image, headers={"User-Agent": "character-sheet-board"})
        with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as f:
            f.write(resp.read())
        src = tmp
        print(f"已下载素材：{src.stat().st_size // 1024} KB")
    src = src.resolve()
    if not src.is_file():
        sys.exit(f"图片不存在：{src}")

    with Image.open(src) as im:
        im.verify()
    with Image.open(src) as im:
        size = list(im.size)
        mode = im.mode
        fmt = (im.format or "PNG").upper()
    ext = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}.get(fmt, src.suffix.lower() or ".png")

    group_dir = proj / spec["group"]
    group_dir.mkdir(parents=True, exist_ok=True)
    record_dir = proj / "00_生成记录"
    history_dir = record_dir / "历史记录"
    record_dir.mkdir(exist_ok=True)

    target = group_dir / f"{args.task_id}{ext}"
    old_record = record_dir / f"{args.task_id}.json"
    if old_record.is_file() or target.is_file():
        history_dir.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if old_record.is_file():
            shutil.move(str(old_record), history_dir / f"{args.task_id}_{stamp}.json")
        if target.is_file():
            shutil.move(str(target), history_dir / f"{args.task_id}_{stamp}{target.suffix}")
        print("旧版本已移入 00_生成记录/历史记录/")

    shutil.copyfile(src, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()

    record = {
        "task_id": args.task_id,
        "status": "success",
        "group": spec["group"],
        "output": f"{spec['group']}/{target.name}",
        "dimensions": size,
        "mode": mode,
        "output_sha256": digest,
        "model": args.model,
        "quality": args.quality,
        "size": spec.get("size", ""),
        "aspect": spec.get("aspect", ""),
        "label": args.label or spec.get("label") or args.task_id.split("_", 2)[-1],
        "inferred_details": bool(args.inferred or spec.get("inferred_details")),
        "note": args.note,
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    (record_dir / f"{args.task_id}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    done = len(list(record_dir.glob("*.json")))
    print(json.dumps(dict(status="ok", task=args.task_id, output=record["output"],
                          dimensions=size, sha256=digest[:12], recorded=done), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())