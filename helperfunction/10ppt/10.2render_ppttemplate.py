from pathlib import Path
import ast
import json
import re
import shutil
import subprocess
import tempfile
import yaml
from helperfunction import resolve_local_asset


def render_slides(notebook, image_dir, output, reference=None):
    """
    读取 10.1dynamic.ipynb 内的 survey_title、author、author_email、slides 字面值。每页为 {title, points, image}。
    从项目 output 查找图；找不到即报错。用 Quarto 输出可编辑 pptx。
    母版优先级：显式 reference → local_overrides/assets/reference.pptx → 内置中性 assets/reference.pptx。

    调用位置：template_alchemer/src/10ppt/10.2render_ppttemplate.py。
    """
    notebook_data = json.loads(notebook.read_text(encoding="utf-8"))
    config = {}
    for cell in notebook_data["cells"]:
        if cell["cell_type"] != "code":
            continue
        for node in ast.parse("".join(cell["source"])).body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                key = node.targets[0].id
                if key in {"slides", "survey_title", "author", "author_email"}:
                    config[key] = ast.literal_eval(node.value)
    if not config.get("slides"):
        raise ValueError("No slides found. Populate `slides` in src/10ppt/10.1dynamic.ipynb first.")
    title = config["survey_title"]
    filename = re.sub(r"[^\w .-]+", "_", title).strip() + ".pptx"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        ppt = {"incremental": True}
        ref_doc = (
            Path(reference).expanduser().resolve()
            if reference
            else resolve_local_asset("reference.pptx", Path(__file__).parent / "assets/reference.pptx")
        )
        ppt["reference-doc"] = str(ref_doc)
        header = {"title": title, "author": [config[k] for k in ("author", "author_email") if config.get(k)], "format": {"pptx": ppt}}
        content = ["---", yaml.safe_dump(header, allow_unicode=True, sort_keys=False), "---", ""]
        for index, slide in enumerate(config["slides"]):
            content.extend(["", "## " + slide["title"], ""])
            content.extend("- " + point for point in slide["points"])
            if slide.get("image"):
                source = image_dir / slide["image"]
                if not source.is_file():
                    raise FileNotFoundError(
                        f"Slide {index + 1} image not found: {source}. "
                        "Check the `image` path in src/10ppt/10.1dynamic.ipynb (relative to output/, e.g., 'year/regular_1_....png' or 'siggroup/<group>/regular_1_....png')."
                    )
                image_name = f"image_{index}{source.suffix}"
                shutil.copy2(source, work / image_name)
                content.extend(["", f"![]({image_name})"])
        (work / "slides.qmd").write_text("\n".join(content), encoding="utf-8")
        subprocess.run(["quarto", "render", "slides.qmd", "--to", "pptx", "--output", filename], cwd=work, check=True)
        return Path(shutil.copy2(work / filename, output / filename))


def run_render_slides(p, reference_pptx):
    """由项目 src/10ppt/10.2render_ppttemplate.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 render_slides 说明。
    """
    render_slides(p.PROJECT / "src/10ppt/10.1dynamic.ipynb", p.output, p.output, reference_pptx)
