# 可选往年表。long 列为 question, answer, group, percent，可含 total_n、count。
# item 列为 item, year, prt；wide 列为 item 和各年份。比例 25% 存为 0.25。
HISTORY_FILE = None
HISTORY_LAYOUT = "long"
QA_MAP_FILE = None           # 两列 history_qa, current_qa；相同题目和答案可自动精确匹配
