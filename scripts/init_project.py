#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""初始化一个角色设定板工程：建目录、写 制作清单.json、写逐条提示词。

用法：
    # 1) 生成空白配置模板（22 条标准素材 / 12 条精简素材）
    python init_project.py --skeleton <工程目录> --character "通义千问娘" [--lite]

    # 2) 照配置正式建工程（会覆盖同名清单与提示词）
    python init_project.py <工程目录> --config <工程目录>/角色配置.json

配置文件的分工很明确：你只写「身份段」和每条素材的 draw / must / avoid 三小段，
共用约束段、画面比例、清单字段、文件名由本脚本统一补齐。
"""
import argparse
import json
import re
import sys
from pathlib import Path

GROUPS = ["01_三视图", "02_表情", "03_服装", "04_道具细节"]

SECTION_DEFAULT = {
    "01_三视图": ("01  三视图", "正面 / 侧面 / 背面 · 中性站姿"),
    "02_表情": ("02  表情拆分", "同一机位与脸型基准"),
    "03_服装": ("03  服装设计", "脱下摆放的单品"),
    "04_道具细节": ("04  道具与饰品细节", "独立原图"),
}

CONSTRAINTS = (
    "沿用原图精细日系二次元绘画风格，清晰线稿、柔和薄涂与明亮高光，细节完整；"
    "不改成照片、3D 渲染或塑料玩偶。纯白无纹理背景，柔和均匀光，"
    "不加环境场景，不加文字、标尺、水印、Logo 文字，不生成拼贴、网格、多个视图或小插图。"
    "每张图只绘制本任务指定的一个对象或视图。"
)

STANDARD = [
    ("A01_三视图_正面", "01_三视图", "正面", "竖版"),
    ("A02_三视图_侧面", "01_三视图", "侧面", "竖版"),
    ("A03_三视图_背面", "01_三视图", "背面", "竖版"),
    ("B01_表情_自然微笑", "02_表情", "自然微笑", "方图"),
    ("B02_表情_平静", "02_表情", "平静", "方图"),
    ("B03_表情_惊讶", "02_表情", "惊讶", "方图"),
    ("B04_表情_害羞", "02_表情", "害羞", "方图"),
    ("B05_表情_鼓腮", "02_表情", "鼓腮", "方图"),
    ("B06_表情_闭眼轻笑", "02_表情", "闭眼轻笑", "方图"),
    ("B07_表情_认真", "02_表情", "认真", "方图"),
    ("B08_表情_委屈", "02_表情", "委屈", "方图"),
    ("C01_服装_上衣", "03_服装", "上衣", "方图"),
    ("C02_服装_外层", "03_服装", "外层", "方图"),
    ("C03_服装_下装", "03_服装", "下装", "方图"),
    ("C04_服装_鞋袜", "03_服装", "鞋袜", "方图"),
    ("D01_道具_徽记", "04_道具细节", "徽记", "方图"),
    ("D02_道具_头饰", "04_道具细节", "头饰", "方图"),
    ("D03_道具_挂饰", "04_道具细节", "挂饰", "方图"),
    ("D04_道具_饰品甲", "04_道具细节", "饰品甲", "方图"),
    ("D05_道具_饰品乙", "04_道具细节", "饰品乙", "方图"),
    ("D06_道具_饰品丙", "04_道具细节", "饰品丙", "方图"),
    ("D07_道具_发型", "04_道具细节", "发型", "方图"),
]

LITE = [
    ("A01_三视图_正面", "01_三视图", "正面", "竖版"),
    ("A02_三视图_侧面", "01_三视图", "侧面", "竖版"),
    ("A03_三视图_背面", "01_三视图", "背面", "竖版"),
    ("B01_表情_自然微笑", "02_表情", "自然微笑", "方图"),
    ("B02_表情_惊讶", "02_表情", "惊讶", "方图"),
    ("B03_表情_害羞", "02_表情", "害羞", "方图"),
    ("B04_表情_认真", "02_表情", "认真", "方图"),
    ("C01_服装_上衣", "03_服装", "上衣", "方图"),
    ("C02_服装_下装", "03_服装", "下装", "方图"),
    ("C03_服装_鞋袜", "03_服装", "鞋袜", "方图"),
    ("D01_道具_徽记", "04_道具细节", "徽记", "方图"),
    ("D02_道具_头饰", "04_道具细节", "头饰", "方图"),
    ("D03_道具_挂饰", "04_道具细节", "挂饰", "方图"),
    ("D04_道具_饰品甲", "04_道具细节", "饰品甲", "方图"),
    ("D05_道具_饰品乙", "04_道具细节", "饰品乙", "方图"),
    ("D06_道具_饰品丙", "04_道具细节", "饰品丙", "方图"),
    ("D07_道具_发型", "04_道具细节", "发型", "方图"),
]

SIZE_NOTE = {
    "竖版": "画面比例为 3:5 竖构图，头顶与脚底（穿鞋则为鞋底）各留少量白边，主体占画面高度约 92%。",
    "方图": "画面比例为 1:1 方构图，主体居中，四周留出均匀白边，不裁到主体。",
}


def safe_slug(text: str) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "", text) or "角色"


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def skeleton(char: str, lite: bool) -> dict:
    rows = LITE if lite else STANDARD
    return {
        "character": char,
        "board_title": f"{char} · 横版完整设定图",
        "accent": "#7B5CD6",
        "layout": "grid" if lite else "compact",
        "references": [f"参考原图/{char}_立绘.png"],
        "identity": "（必填）角色身份唯一来自所给原始立绘。逐项写：体型、发色与渐变、瞳色"
                    "（异色瞳写清画面左右各是什么颜色）、标志性配件、服装层次与配色、"
                    "贯穿全身的核心纹样。只写立绘上真实存在的部件。",
        "unseen_design": "（必填）写明哪些结构属于推定补全，例如 A02 侧面轮廓、A03 背面、"
                         "被遮挡的配件连接方式。",
        "footnote": "（可选）底部小字，用来说明推定范围、审定重点或版权归属。",
        "palette": [{"name": "主色", "hex": "#7B5CD6"}, {"name": "辅色", "hex": "#FFFFFF"}],
        "design_highlights": ["（可选）核对要点一", "（可选）核对要点二"],
        "sections": [{"group": g, "title": SECTION_DEFAULT[g][0], "note": SECTION_DEFAULT[g][1]}
                     for g in GROUPS if any(r[1] == g for r in rows)],
        "tasks": [{"id": r[0], "group": r[1], "label": r[2], "size": r[3],
                   "draw": "本次只绘制……（写清画的是什么、什么视角、什么姿态）",
                   "must": "……（必须还原的具体部件与形状）",
                   "avoid": "不要画……（明确排除容易画错的东西）"} for r in rows],
    }


def build(proj: Path, cfg: dict) -> dict:
    char = cfg.get("character") or "角色"
    tasks = cfg["tasks"]
    sections = cfg.get("sections") or [
        {"group": g, "title": SECTION_DEFAULT[g][0], "note": SECTION_DEFAULT[g][1]}
        for g in GROUPS if any(t["group"] == g for t in tasks)]

    ids = [t["id"] for t in tasks]
    dup = {i for i in ids if ids.count(i) > 1}
    assert not dup, f"任务 id 重复：{sorted(dup)}"
    known = {s["group"] for s in sections}
    stray = {t["group"] for t in tasks} - known
    assert not stray, f"这些分组没有在 sections 里定义：{sorted(stray)}"

    layout = cfg.get("layout", "compact")
    counts = {g: sum(1 for t in tasks if t["group"] == g) for g in known}
    want = {"01_三视图": 3, "02_表情": 8, "03_服装": 4, "04_道具细节": 7}
    mismatch = [f"{g} 需要 {want[g]} 条、实际 {counts.get(g, 0)} 条"
                for g in want if counts.get(g, 0) != want[g]]
    if layout == "compact" and mismatch:
        print("⚠ 紧致布局要求 3/8/4/7 齐全，已自动回退到逐行布局：" + "；".join(mismatch))
        layout = "grid"

    for d in GROUPS + ["00_生成记录", "00_提示词", "05_横版设定板", "06_便于查看", "07_原图切片", "参考原图"]:
        (proj / d).mkdir(parents=True, exist_ok=True)

    refs = cfg.get("references") or []
    missing = [r for r in refs if not (proj / r).is_file()]
    if missing:
        print("⚠ 参考图还不在工程里（拼板时右下「参考原图」面板会留空）：" + "、".join(missing))

    slug = safe_slug(char)
    identity = (cfg.get("identity") or "").strip()
    constraints = (cfg.get("constraints") or CONSTRAINTS).strip()

    for t in tasks:
        header = f"{identity}\n\n{constraints}\n\n【本次任务】{t.get('draw','').strip()}"
        if t.get("must"):
            header += f"\n【必须还原】{t['must'].strip()}"
        if t.get("avoid"):
            header += f"\n【不要画】{t['avoid'].strip()}"
        header += f"\n【画面】{SIZE_NOTE.get(t.get('size','方图'), SIZE_NOTE['方图'])}"
        prompt = dict(
            id=t["id"], group=t["group"], label=t.get("label") or t["id"].split("_", 2)[-1],
            model="image_edit (built-in)", quality="tool-managed",
            size=t.get("size", "方图"), aspect="3:5" if t.get("size") == "竖版" else "1:1",
            refs=t.get("refs") or refs, inferred_details=bool(t.get("inferred", False)),
            prompt=header,
        )
        write_json(proj / "00_提示词" / f"{t['id']}.json", prompt)

    manifest = {
        "character": char,
        "primary_reference": refs[0] if refs else "",
        "extra_references": refs[1:],
        "orientation": "landscape",
        "board_title": cfg.get("board_title") or f"{char} · 横版完整设定图",
        "board_subtitle": cfg.get("board_subtitle") or
                          f"{len(tasks)} 张独立素材  /  分区横向并排  /  输出原生像素 1:1 拼接  /  v01",
        "native_name": f"{slug}_横版完整设定图_原像素.png",
        "preview_name": f"{slug}_横版完整设定图_浏览预览.jpg",
        "accent": cfg.get("accent", "#7B5CD6"),
        "footnote": cfg.get("footnote") or "侧背面与遮挡结构为推定补全，请人工审定。",
        "workflow": "独立三视图 -> 独立表情 -> 独立服装 -> 独立道具细节 -> 横版 1:1 拼接",
        "unseen_design": cfg.get("unseen_design", ""),
        "sections": [dict(s) for s in sections],
        "tasks": ids,
        "selections": {},
    }
    if layout == "compact":
        manifest["layout_mode"] = "compact"
    for key in ("design_highlights", "source_credit", "rights", "board_reference_image"):
        if cfg.get(key):
            manifest[key] = cfg[key]
    # 色卡：拼板脚本读 name/hex，这里同时兼容 label 写法
    palette = [dict(name=it.get("name") or it.get("label") or "色样", hex=it["hex"])
               for it in (cfg.get("palette") or []) if it.get("hex")]
    if palette:
        manifest["palette"] = palette
    write_json(proj / "制作清单.json", manifest)

    return dict(status="ok", project=str(proj), character=char, layout=layout,
                tasks=len(tasks), groups=counts, manifest=str(proj / "制作清单.json"))


def main():
    ap = argparse.ArgumentParser(description="初始化角色设定板工程")
    ap.add_argument("project", help="角色工程目录")
    ap.add_argument("--config", help="角色配置.json 路径")
    ap.add_argument("--skeleton", action="store_true", help="只写一份空白配置模板")
    ap.add_argument("--character", default="角色", help="角色名，用于模板与文件名")
    ap.add_argument("--lite", action="store_true", help="模板只给 12 条精简素材")
    args = ap.parse_args()

    proj = Path(args.project).resolve()
    proj.mkdir(parents=True, exist_ok=True)

    if args.skeleton:
        cfg_path = proj / "角色配置.json"
        if cfg_path.exists():
            sys.exit(f"已有配置，先备份再重来：{cfg_path}")
        write_json(cfg_path, skeleton(args.character, args.lite))
        for d in GROUPS + ["00_生成记录", "00_提示词", "05_横版设定板", "06_便于查看", "07_原图切片", "参考原图"]:
            (proj / d).mkdir(parents=True, exist_ok=True)
        print(json.dumps(dict(status="ok", config=str(cfg_path),
                              tasks=len(skeleton(args.character, args.lite)["tasks"]),
                              hint="填好 identity 与每条 draw/must/avoid，再带 --config 跑一次"),
                         ensure_ascii=False, indent=2))
        return 0

    if not args.config:
        sys.exit("需要 --config 指向角色配置.json（或用 --skeleton 先生成模板）")
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    print(json.dumps(build(proj, cfg), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())