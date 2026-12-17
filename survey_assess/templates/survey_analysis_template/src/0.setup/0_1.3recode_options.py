# 共享重编码规则在 helperfunction/0.setup/0_1.3recode_options.py（FIS_RULES）；
# 本机机构持久化规则可放 local_overrides/recode_rules.py 或 local_overrides/recode_map.xlsx（对所有项目自动生效）。
from helperfunction import USE_DEFAULT_RECODE

RECODE = {}                 # 正则替换，如 {r"^Excellent$": "High"}；项目规则优先于共享规则
RECODE_EXCLUDE = []         # 清理前的列名，例如需要保留原量表或数值求和的问题
COLUMN_RENAME = {}          # 1.4 额外的精确列名替换
LOGIC_PATTERNS = []         # 1.5 含这些片段的追问题追加前一题题干
RECODE_PROFILE = None       # 可选预设规则集，例如 "example_student_satisfaction"；见共享规则文件

# 按题干指定的精确选项值替换，优先于共享正则规则执行
RECODE_BY_QUESTION = {}     # {原始题干: {原始选项: 新选项}}

# 可选：由第 1.3 步或第 4 步 AI 提示词生成的重编码映射表（放入 data/ 后填文件名，如 "recode_patch.xlsx"）
# 表格需含 raw_value, new_value（可选 question 留空表示全局规则；new_value 留空表示剔除该选项）
RECODE_MAP_FILE = None

# 自动把 Not Applicable / N/A / Prefer not to say / Don't know 等移出分母；
# 如某题需把其中某项留在分母中，列入下方列表即可豁免（5 点量表 Neutral 默认已保留在分母中）
NA_KEEP_VALUES = []
