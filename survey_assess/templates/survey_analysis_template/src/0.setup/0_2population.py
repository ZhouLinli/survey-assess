# 可选名册，留空则跳过；列名按原文件大小写。
POP_FILE = None
POP_KEY = "email"             # 原名册键，已应用 POP_RENAME
SURVEY_KEY = "email"          # 1.5 后的问卷键
EMAIL_KEY = False            # True 匹配 @ 前的部分，只适合同一机构的地址
POP_RENAME = {}               # 如 {"Institution email": "email", "Class level": "class"}  # e.g., student@university.edu
POP_COLUMNS = []              # 必须显式列出可用于分析的名册字段，不含键
POP_VALUES = {}               # 每列值替换，如 {"class": {"FR": "Freshman"}}
LOOKUP_FILE = None           # 可选第二张对照表，如专业到学院
LOOKUP_KEY = "curriculum"
GROUP_COLUMNS = []            # 复制为 demo_ 列；原问题仍保留为问题
SKIP_QUESTIONS = []           # 其他元数据、只作分组的变量等
# 共享默认（helperfunction/0.setup/0_2.defaults.py）：USE_POP_DEFAULTS=True（class、gender、res_comm、ethnicity 的 FIS 默认标签）。覆盖请注释导入并设字面量。
from helperfunction import USE_POP_DEFAULTS
POP_DERIVED = {}  # 如 {"athlete": lambda roster: roster["associations"].str.contains("Basketball|Soccer", na=False).map({True: "Athlete", False: "Non-athlete"})}
