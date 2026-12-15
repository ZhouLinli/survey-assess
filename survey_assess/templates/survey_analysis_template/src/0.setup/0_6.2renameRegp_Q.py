YES_QUESTION_TERMS = []    # 指定将含 Yes 的条目拆成题干及选项的题干关键词
ANSWER_PATTERNS = {}          # {问题: [(答案正则, 显示文字)]}
QUESTION_PATTERNS = []        # [(题干正则, 显示文字)]，也用于分组显示名
# 共享默认（helperfunction/0.setup/0_6.defaults.py）：SHORTEN_ANSWERS=True（Very important → Very，原值在 6.1 检查表）。覆盖请注释导入并设字面量。
from helperfunction import SHORTEN_ANSWERS
