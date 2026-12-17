# 默认导出：
# - output/overall/（总体）与 output/year/（近 5 年趋势；年份范围在 0_4history.py 的 HISTORY_RECENT_YEARS 配置）
# - output/siggroup/<group>/（自动筛选全部人口/交叉分组的显著差异题）
# - output/siggroup/report_for_siggroup.docx（一览所有分组显著差异结果的汇总 Word 图册）
CHART_GROUPS = {
    "overall": ("Overall", []),
    "year": ("Year", None),
}
AUTO_CHART_DEMO_GROUPS = True
SIGGROUP_DIR = "siggroup"        # 所有分组子目录收纳于 output/siggroup/<group>/；设为 None 则平铺到 output/<group>/
CLEAR_OLD_CHART_IMAGES = True    # 每次重跑仅清除旧 .png/.jpg/.jpeg，严格保留 .docx/.xlsx/.pdf
SIG_CHARTS_ONLY = "auto"         # "auto"=全部分组仅画显著差异题；[]=画全量题；或填分组名列表如 ["class_level"]
SIGGROUP_RULE = "either"         # "either"=(p<0.01 或 >=10pp)；"both"=同时满足；"stat"=仅p<0.01；"practical"=仅>=10pp
CHART_DOC = True                 # 为 overall / year / 各分组生成 Word 图册
SIGGROUP_DOC = True              # 在 output/siggroup/report_for_siggroup.docx 汇总全部显著分组差异图
CHART_DOC_PAGE_BREAK = False     # False=紧凑连续排布；True=每张图单独分页
