# 共享默认（helperfunction/0.setup/0_7tableau.py）：
# - MASK_N=5（分母小于该人数时隐藏）
# - WILSON_UNSTABLE_PP=20.0（95% Wilson 区间宽度超过 20pp 标为不稳定）
# - USE_FISHER_FALLBACK=True（卡方观察或期望频数 <5 时自动改用 Fisher 精确检验）
# 如需本项目覆盖，注释对应导入并设字面量。
from helperfunction import MASK_N, WILSON_UNSTABLE_PP, USE_FISHER_FALLBACK

TEST_GROUPS = []             # 仅填由独立、互斥人群组成的 group_sec，如 ["Class"]
PRACTICAL_GROUPS = []        # 比较这些分组最高与最低比例的百分点差
INCLUDE_GROUPS = []          # 空列表导出全部分组
GROUP_LABELS = {}            # Tableau 中的分组显示名称映射
