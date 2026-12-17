# 可选往年历史汇总表：默认 "auto" 自动扫描 data/ 下的 history* / historical* / prior* / prev* / trend* 文件（没有则自动跳过）；
# 也可填具体文件名（如 "history_2025.csv"）或设 None 显式关闭。
# long 列为 question, answer, group, percent（可含 total_n、count）；
# item 列为 item, year, prt；wide 列为 item 和各年份。比例支持 0.25 或 "25%"。
HISTORY_FILE = "auto"            # 默认 "auto" 自动发现 data/ 下的历史表；也可填具体文件名或 None
HISTORY_LAYOUT = "auto"          # 自动识别 "long" / "item" / "wide"
QA_MAP_FILE = None               # 两列 history_qa, current_qa；相同题目和答案可自动精确匹配
HISTORY_RECENT_YEARS = None      # 默认 None = 展示全部历史年份；填整数如 3 = 仅保留最近 3 年（含本年）
HISTORY_EXCLUDE_YEARS = []       # 可选：显式剔除指定历史年份，例如 [2022, 2023]
