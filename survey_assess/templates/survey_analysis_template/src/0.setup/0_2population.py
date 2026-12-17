# 可选校内人口名册：默认 "auto" 自动扫描 data/ 下的 population* / roster* 文件（没有则自动跳过）；
# 也可填具体文件名（如 "population_2026.xlsx"）或设 None 显式关闭。
# 默认开启 AUTO_DETECT_POP = True & USE_BUILTIN_MAJOR_MAP = True：
#   - 自动按 ^P0000（或常见 ID 表头）识别 ppid 主键；
#   - 自动重命名并纳入常见人口列（class/gender/res_comm/ethnicity/school/first_gen/international/transfer/pell 等），严防姓名/邮箱等 PII 混入；
#   - 检测到 major/curriculum 列自动加载 3 层专业→学院表（项目 LOOKUP_FILE > local_overrides/major_to_school.xlsx > 包内置 major_to_school.csv），
#     并在 data/2.1_1_0pop_prep.xlsx [Unmapped_Majors] 列出未覆盖专业与猜测学院供复制粘贴持续完善。
POP_FILE = "auto"             # 默认 "auto" 自动发现 data/ 下的名册；也可填具体文件名或 None
POP_KEY = "ppid"              # 经自动识别或 POP_RENAME 改名后的名册主键列
SURVEY_KEY = "ppid"           # Step 1.5 清理后的问卷主键列（对应 data/1.5clear_q.csv）
EMAIL_KEY = False             # 按 ppid 合并保持 False；仅按同机构邮箱匹配 @ 前缀时设 True

# 以下均为可选覆盖：留空即走自动识别，显式填写则以你的配置为准
POP_RENAME = {}               # 如需覆写自动识别，例如 {"Student Code": "ppid", "Dept": "school"}
POP_COLUMNS = []              # 留空自动纳入识别到的人口列（不含 ppid/PII）；显式填写则仅使用所列字段
POP_VALUES = {}               # 单列代码转友好标签，叠加在 USE_POP_DEFAULTS 之上
LOOKUP_FILE = None            # 可选单项目专业→学院对照表；留空自动使用 local_overrides + 包内置 major_to_school.csv
LOOKUP_KEY = "curriculum"     # 名册与对照表共用的连接列（改名后）

# 可选：把问卷内某些背景/切面题也复制为 demo_ 分组变量做交叉对比（需填 Step 1.5 后的列名）
# - 默认 []：Step 2.3 会自动扫描问卷，导出 data/2.3_0crosstab_gp_prep.xlsx 并在终端打印可复制的候选建议（自动排除与名册重复的列）；
# - 设 "auto"：自动启用全部未与名册重复的高置信问卷人口题（如 First gen status、Transfer status）。
GROUP_COLUMNS = []            # 原题仍保留为问卷题；如只想作分组不想单独出题，加进 SKIP_QUESTIONS
SKIP_QUESTIONS = []           # 其他只作元数据/分组、不计入问卷题统计的列

# 共享默认（helperfunction/0.setup/0_2population.py）
from helperfunction import USE_POP_DEFAULTS, AUTO_DETECT_POP, USE_BUILTIN_MAJOR_MAP, AUTO_SUGGEST_GROUP_COLUMNS
POP_DERIVED = {}              # 例如 {"athlete": lambda roster: roster["associations"].str.contains("Basketball|Soccer", na=False).map({True: "Athlete", False: "Non-athlete"})}
