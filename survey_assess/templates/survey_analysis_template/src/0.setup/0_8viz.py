# 默认导出 Overall（总体）与 Year（本年及前两年趋势；尚无历史或缺少同题项的年份不补零）。
# 若同时配置了人口名册或 GROUP_COLUMNS，AUTO_CHART_DEMO_GROUPS = True 会自动为每个有效人口/交叉分组
# 生成独立的 output/<group>/ 图表与 Word 图册（report_for_<group>.docx）。
CHART_GROUPS = {
    "overall": ("Overall", []),
    "year": ("Year", None),
}
AUTO_CHART_DEMO_GROUPS = True
CLEAR_OLD_CHART_IMAGES = True   # 每次重跑仅清除旧 .png/.jpg/.jpeg，严格保留 .docx/.xlsx/.pdf
SIG_CHARTS_ONLY = []
CHART_DOC = True                # 自动在每个输出子目录生成 Word 图册 report_for_<folder>.docx
CHART_DOC_PAGE_BREAK = False    # False=紧凑连续排布；True=每张图单独分页
