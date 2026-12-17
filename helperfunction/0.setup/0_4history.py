# 共享设置（对应模板 src/0.setup/0_4history.py）。
# 默认不限制历史年份（显示历史表中的全部年份）；可在项目 src/0.setup/0_4history.py 中覆盖。
HISTORY_FILE = None
HISTORY_LAYOUT = "auto"
QA_MAP_FILE = None
HISTORY_RECENT_YEARS = None      # 默认 None = 显示全部历史年份；填整数如 3 = 仅保留最近 3 年（含本年）
HISTORY_EXCLUDE_YEARS = []       # 可选：显式剔除指定历史年份，例如 [2020, 2021]
