# 共享设置（对应模板 src/0.setup/0_8viz.py）。分步脚本以此为默认；项目可在本项目 0.setup 覆盖。

# 默认导出 Overall（总体）与 Year（全部可用年份趋势，年份范围统一在 0_4history.py 中控制）
CHART_GROUPS = {
    "overall": ("Overall", []),
    "year": ("Year", None),
}

# True 时自动为 7.1tableau.xlsx 中除 Overall / Year 外的每个有效人口/交叉分组生成独立子目录图表与 Word 图册
AUTO_CHART_DEMO_GROUPS = True

# 每次重新运行第 8 步出图前，自动清除对应 output 子目录下残留的 .png / .jpg / .jpeg 图片，
# 严格保留 .docx / .xlsx / .pdf / .pptx 等非图片文件
CLEAR_OLD_CHART_IMAGES = True

# 需要仅绘制显著差异题的文件夹名列表（如 ["class_level"]）
SIG_CHARTS_ONLY = []

# 是否在每个图表输出子目录自动打包 Word 图册（output/<folder>/report_for_<folder>.docx）
CHART_DOC = True

# False：紧凑连续排布图表；True：每张图单独分页
CHART_DOC_PAGE_BREAK = False
