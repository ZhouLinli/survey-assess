from datetime import date
from pathlib import Path
import re


def _natural_sort_key(path):
    name = Path(path).name
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", name)]


def chart_book(images, output, title, page_break=False):
    """
    输入本次生成的 PNG 路径列表、目标 docx 路径及报告标题。
    按文件名自然顺序（regular_2 排在 regular_10 之前）插入 Word 图册并返回保存路径。空图集跳过。

    调用位置：template_alchemer/src/8.pdf_viz/8.6doc_viz.py。
    """
    valid_images = [Path(img) for img in images if Path(img).is_file()]
    if not valid_images:
        return None
    try:
        from docx import Document
        from docx.shared import Inches
    except ImportError as exc:
        raise ImportError(
            '生成 Word 图册 (.docx) 需要 python-docx，请先执行：pip install "survey-assess[viz]"'
        ) from exc

    ordered = sorted(valid_images, key=_natural_sort_key)
    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    doc.add_heading(title, 0)
    for idx, image in enumerate(ordered):
        if idx and page_break:
            doc.add_page_break()
        doc.add_picture(str(image), width=Inches(6))
    doc.save(out_path)
    return out_path


def run_chart_book(p):
    """由项目 src/8.pdf_viz/8.6doc_viz.py 调用。p 为本次项目状态。"""
    if not getattr(p, "CHART_DOC", True):
        return
    today = date.today().strftime("%Y-%m-%d")
    page_break = getattr(p, "CHART_DOC_PAGE_BREAK", False)
    created = []
    for folder, images in p.images.items():
        target = p.output / folder / f"report_for_{folder}.docx"
        heading = f"Draft Survey Report: {p.SURVEY_NAME} — {folder} ({today})"
        saved = chart_book(images, target, heading, page_break=page_break)
        if saved is not None:
            created.append(f"output/{folder}/{saved.name} ({len(images)} 张图)")
    if created:
        print(f" [已生成 Word 图册: {', '.join(created)}]", end="", flush=True)
