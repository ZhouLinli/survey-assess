# 共享默认（helperfunction/0.setup/0_7tableau.py）：
# - MASK_N=5（分母小于该人数时隐藏并标为 masked）
# - WILSON_UNSTABLE_PP=20.0（95% Wilson 区间宽度超过 20pp 标为不稳定）
# - USE_FISHER_FALLBACK=True（卡方观察或期望频数 <5 时自动改用 Fisher 精确检验）
# 如需本项目覆盖，注释对应导入并设字面量。
from helperfunction import MASK_N, WILSON_UNSTABLE_PP, USE_FISHER_FALLBACK

# 以下配置均对大小写、下划线与空格不敏感（例如 "class" / "Class"、"res_comm" / "Res Comm" / "Res comm" 均可自动命中）
TEST_GROUPS = []              # 仅填由独立、互斥人群组成的分组名，如 ["class", "gender", "res_comm"]
PRACTICAL_GROUPS = []         # 比较各亚组最高与最低比例的百分点差（3/5/10pp 分别标 ' / '' / '''），如 ["class", "res_comm"]
INCLUDE_GROUPS = []           # 空列表导出全部分组（Overall + Year + 全部 demo_ 分组）
GROUP_LABELS = {}             # Tableau 展示名称映射，如 {"class": "Class Level", "res_comm": "Residency"}
