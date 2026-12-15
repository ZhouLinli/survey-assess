# 共用替换规则在 helperfunction/1.split_raw/1.3rename_values.py。FIS 将部分量表折为 Yes/No。
# 共享默认（helperfunction/0.setup/0_1.defaults.py）：USE_DEFAULT_RECODE=True。覆盖请注释导入并设字面量。
from helperfunction import USE_DEFAULT_RECODE

RECODE = {}                 # 如 {r"^Excellent$": "High"}；项目规则优先于共享规则
RECODE_EXCLUDE = []         # 清理前的列名，例如需要保留原量表或数值求和的问题
COLUMN_RENAME = {}          # 1.4 额外的精确列名替换
LOGIC_PATTERNS = []         # 1.5 含这些片段的追问题追加前一题题干
RECODE_PROFILE = None       # 可选预设规则集，例如 "example_student_satisfaction"；见共享规则文件

# 按题干指定的精确选项值替换，优先于共享正则规则执行
RECODE_BY_QUESTION = {}     # {原始题干: {原始选项: 新选项}}
