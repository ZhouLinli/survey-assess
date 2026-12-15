QUAL_COLUMNS = []          # 强制归为开放题的原始列名（已应用 RENAME）
QUANT_COLUMNS = []          # 例如虽有长答案但仍是选择题的列
QUAL_PATTERNS = []           # 补充题目开头的正则表达式
# 共享默认（helperfunction/0.setup/0_1.defaults.py）：MAX_ANSWER_LENGTH=100。覆盖请注释导入并设字面量。
from helperfunction import MAX_ANSWER_LENGTH
