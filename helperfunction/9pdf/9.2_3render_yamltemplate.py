from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from helperfunction import resolve_local_asset


def render_report(notebook, output, title, formats, pdf_template=None, logo=None):
    """
    输入项目第 9 步 ipynb、目标目录、报告标题、格式列表及可选 LaTeX 模板/Logo。
    默认优先级：
    - 模板：显式 pdf_template → local_overrides/assets/report.tex → 内置 assets/report.tex
    - Logo：显式 logo → local_overrides/assets/IR.png → 内置中性占位 assets/IR.png
    需要 Quarto；PDF 另需 LaTeX。输出按标题命名的 PDF/DOCX 路径列表。

    调用位置：template_alchemer/src/9pdf/9.2_3render_yamltemplate.py。
    """
    output.mkdir(parents=True, exist_ok=True)
    paths = []
    for fmt in formats:
        if fmt not in {"docx", "pdf"}:
            raise ValueError(f"Unsupported report format: {fmt!r} (expected 'docx' or 'pdf').")
        filename = re.sub(r"[^\w .-]+", "_", title).strip() + "." + fmt
        with tempfile.TemporaryDirectory(dir=notebook.parent) as tmp:
            dest = Path(tmp) / filename
            command = ["quarto", "render", notebook.name, "--to", fmt, "--output-dir", tmp,
                       "--output", filename, "-M", f"title:{title}", "-M", "echo:false", "--execute"]
            if fmt == "pdf":
                assets = Path(__file__).parent / "assets"
                template = (
                    Path(pdf_template).expanduser().resolve()
                    if pdf_template
                    else resolve_local_asset("report.tex", assets / "report.tex")
                )
                logo_path = (
                    Path(logo).expanduser().resolve()
                    if logo
                    else resolve_local_asset("IR.png", assets / "IR.png")
                )
                command.extend(["--template", str(template), "-V", f"surveylogo:{logo_path}"])
            subprocess.run(command, cwd=notebook.parent, check=True)
            paths.append(Path(shutil.copy2(dest, output / filename)))
    return paths


def run_render_report(p, pdf_template):
    """由项目 src/9pdf/9.2_3render_yamltemplate.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 render_report 说明。
    """
    render_report(
        p.PROJECT / "src/9pdf/9.1_2dynamic.ipynb",
        p.output,
        p.SURVEY_NAME,
        p.REPORT_FORMATS,
        pdf_template,
        getattr(p, "PDF_LOGO", None),
    )
