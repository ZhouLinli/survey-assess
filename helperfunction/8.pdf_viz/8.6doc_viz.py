def chart_book(images, output, title):
    """
    输入本次执行的 PNG 路径列表、目标 docx 路径及报告标题。按列表顺序逐图分页，返回 Word 文件路径。空图集跳过。

    调用位置：template_alchemer/src/8.pdf_viz/8.6doc_viz.py。
    """
    if not images:
        return None
    from docx import Document
    from docx.shared import Inches
    doc = Document()
    doc.add_heading(title, 0)
    for i, image in enumerate(images):
        if i:
            doc.add_page_break()
        doc.add_picture(str(image), width=Inches(6))
    doc.save(output)
    return output


def run_chart_book(p):
    """由项目 src/8.pdf_viz/8.6doc_viz.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 chart_book 说明。
    """
    if p.CHART_DOC:
        for folder, images in p.images.items():
            chart_book(images, p.output / folder / f"report_for_{folder}.docx", f"{p.SURVEY_NAME} — {folder}")
