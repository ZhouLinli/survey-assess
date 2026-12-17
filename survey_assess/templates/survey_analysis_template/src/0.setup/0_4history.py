# 可选往年表。long 列为 question, answer, group, percent，可含 total_n、count。
# item 列为 item, year, prt；wide 列为 item 和各年份。比例支持 0.25 或 "25%"。
HISTORY_FILE = None
HISTORY_LAYOUT = "auto"          # 自动识别 "long" / "item" / "wide"
QA_MAP_FILE = None               # 两列 history_qa, current_qa；相同题目和答案可自动精确匹配
HISTORY_RECENT_YEARS = None      # 默认 None = 展示全部历史年份；填整数如 3 = 仅保留最近 3 年（含本年）
HISTORY_EXCLUDE_YEARS = []       # 可选：显式剔除指定历史年份，例如 [2022, 2023]
