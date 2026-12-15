# 原始表头。填写首个问题列后，从该列到末尾均保留；另列出前面的 ID 等元数据。
# FIRST_QUESTION=None 表示按原样保留全部列。填写 EXCLUDE 可排除日期、系统状态等。
FIRST_QUESTION = None
KEEP = []
EXCLUDE = []
RENAME = {}                 # 如 {"Response ID": "ppid"}，对应 0_0filepath.py 的 ID
PROTECTED = []              # 额外的标识符或原样保留的列
# 共享默认（helperfunction/0.setup/0_1.defaults.py）：MIN_ROW_VALUES=4，MIN_COL_VALUES=2。覆盖请注释导入并设字面量。
from helperfunction import MIN_ROW_VALUES, MIN_COL_VALUES
