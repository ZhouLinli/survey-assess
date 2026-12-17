# 可选校内人口名册，留空（None）则跳过；放入项目 data/ 后填相对文件名。
# 推荐按学生唯一编号 ppid 关联（与 0_0filepath.py 的 ID = "ppid" 保持一致，避免邮箱变更或同名冲突）；
# 如需按邮箱关联，可改为 POP_KEY = "email"、SURVEY_KEY = "email"（同域才考虑 EMAIL_KEY = True）。
POP_FILE = None               # 例如 "population_2026.xlsx" 或 "roster.csv"
POP_KEY = "ppid"              # 经 POP_RENAME 改名后的名册主键列
SURVEY_KEY = "ppid"           # Step 1.5 清理后的问卷主键列（对应 data/1.5clear_q.csv）
EMAIL_KEY = False             # 按 ppid 合并保持 False；仅按同机构邮箱匹配 @ 前缀时设 True

# 先把名册原始表头改成简洁短名（含主键列与待分析分组列）
POP_RENAME = {}               # 例如 {"Student PPID": "ppid", "Class Level": "class", "Residency": "res_comm"}
# 必须显式列出要并入分组对比的名册字段（不要包含主键 ppid，避免把姓名/邮箱带入分组）
POP_COLUMNS = []              # 例如 ["class", "gender", "res_comm", "school"]
# 单列代码转友好标签；如开启 USE_POP_DEFAULTS=True，会先应用共享默认再叠加这里的覆盖规则
POP_VALUES = {}               # 例如 {"class": {"FR": "Freshman", "SR": "Senior"}}

# 可选第二张对照表（如专业 -> 学院）
LOOKUP_FILE = None            # 例如 "major_to_school.xlsx"
LOOKUP_KEY = "curriculum"     # 名册与对照表共用的连接列（改名后）

# 可选：把问卷内某些题目也复制为 demo_ 分组变量做交叉对比（需填 Step 1.5 后的列名）
GROUP_COLUMNS = []            # 原题仍保留为问卷题；如只想作分组不想单独出题，加进 SKIP_QUESTIONS
SKIP_QUESTIONS = []           # 其他只作元数据/分组、不计入问卷题统计的列

# 共享默认（helperfunction/0.setup/0_2population.py）：USE_POP_DEFAULTS=True（class、gender、res_comm、ethnicity 的默认标签）。
# 如需本项目关闭默认替换，注释导入并设 USE_POP_DEFAULTS = False。
from helperfunction import USE_POP_DEFAULTS
POP_DERIVED = {}              # 例如 {"athlete": lambda roster: roster["associations"].str.contains("Basketball|Soccer", na=False).map({True: "Athlete", False: "Non-athlete"})}
