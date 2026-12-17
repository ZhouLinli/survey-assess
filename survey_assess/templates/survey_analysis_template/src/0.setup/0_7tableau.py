# 共享默认（helperfunction/0.setup/0_7tableau.py）：
# - MASK_N=5（分母小于该人数时隐藏并标为 masked）
# - WILSON_UNSTABLE_PP=20.0（95% Wilson 区间宽度超过 20pp 标为不稳定）
# - USE_FISHER_FALLBACK=True（卡方观察或期望频数 <5 时自动改用 Fisher 精确检验）
# - USE_DEFAULT_GROUP_LABELS=True（自动将 class/res_comm/first_gen/school 等映射为友好名称）
from helperfunction import MASK_N, WILSON_UNSTABLE_PP, USE_FISHER_FALLBACK, USE_DEFAULT_GROUP_LABELS

# 支持 "auto"（自动对除 Overall/Year 外的全部人口/交叉分组执行检验），或显式填写分组名列表（大小写及 _/空格不敏感）
TEST_GROUPS = "auto"          # 若含非互斥分组，请改为显式列表如 ["class", "gender", "res_comm", "school"]
PRACTICAL_GROUPS = "auto"     # 自动比较各亚组最高与最低比例的百分点差（>=3/5/10pp 分别标 ' / '' / '''）
INCLUDE_GROUPS = []           # 空列表导出全部分组（Overall + Year + 全部 demo_ 分组）
GROUP_LABELS = {}             # 额外或覆盖默认的 Tableau 显示名称映射，如 {"res_comm": "Housing Status"}
