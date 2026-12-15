# 全部使用 1.5 清理后的列名。单选题自动取剩余问题。
MULTI = {}                   # 如 {"Clubs": ["Art:Clubs", "Music:Clubs"]}
MULTI_LABEL = False          # 原单元格是 Yes 等通用标签时设 True，在选项前加该值
# 共享默认（helperfunction/0.setup/0_3.defaults.py）：FILL_UNCHECKED、AUTO_OPTIONS、DEDUP_KEEP。覆盖请注释导入并设字面量。
from helperfunction import FILL_UNCHECKED, AUTO_OPTIONS, DEDUP_KEEP
NUMERIC = []                  # 如 ["Weekly hours"]，保留数值以计算均值和中位数
# 默认使用 helperfunction/3.clean_pct/3.5filter_pct.py 的正向展示规则。
# 自定义例外时请保留共享例外，并加入本问卷需要展示的独立类别。
# 第一次运行 --through 1 后，参考 data/3.0numeric_candidates.csv 填写 NUMERIC。
