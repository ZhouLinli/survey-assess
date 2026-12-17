# 共享设置（对应模板 src/0.setup/0_8viz.py）。分步脚本以此为默认；项目可在本项目 0.setup 覆盖。

# 默认导出 Overall（总体）与 Year（最近 5 年趋势，年份范围统一在 0_4history.py 中控制）
CHART_GROUPS = {
    "overall": ("Overall", []),
    "year": ("Year", None),
}

# True 时自动为 7.1tableau.xlsx 中除 Overall / Year 外的每个有效人口/交叉分组生成图表，
# 默认统一收纳在 output/siggroup/<group>/ 下，并汇总为一份总图册 output/siggroup/report_for_siggroup.docx
AUTO_CHART_DEMO_GROUPS = True

# 显著群体差异总目录名（位于 output/ 下）；设为 "" 或 None 则回退为平铺到 output/<group>/
SIGGROUP_DIR = "siggroup"

# 每次重新运行第 8 步出图前，自动清除对应 output 子目录下残留的 .png / .jpg / .jpeg 图片，
# 严格保留 .docx / .xlsx / .pdf / .pptx 等非图片文件
CLEAR_OLD_CHART_IMAGES = True

# 显著分组图筛选：
# - "auto"（默认）：对所有人口/交叉分组自动仅绘制显著差异题（按 SIGGROUP_RULE 判断）
# - []：关闭显著性筛选，为每个分组绘制全部题目
# - 列表（如 ["class_level", "Residency"]）：仅对指定分组启用显著性筛选
SIG_CHARTS_ONLY = "auto"

# 显著差异筛选逻辑（与 step_options.py 的 CHART_MIN_POINTS 默认 10pp 配合）：
# - "either"（默认）：统计显著 (p < 0.01) 或 实际差异 (range_pp >= CHART_MIN_POINTS) 满足其一即入选
# - "both"：同时满足统计显著与实际差异
# - "stat"：仅看统计显著 (p < 0.01)
# - "practical"：仅看实际差异 (range_pp >= CHART_MIN_POINTS)
SIGGROUP_RULE = "either"

# 是否在每个图表输出子目录自动打包 Word 图册（output/<folder>/report_for_<folder>.docx）
CHART_DOC = True

# True 时额外在 output/siggroup/report_for_siggroup.docx 生成汇总全部显著分组差异的一览 Word 图册
SIGGROUP_DOC = True

# False：紧凑连续排布图表；True：每张图单独分页
CHART_DOC_PAGE_BREAK = False
