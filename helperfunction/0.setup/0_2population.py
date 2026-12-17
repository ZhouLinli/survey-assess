# 共享设置（对应模板 src/0.setup/0_2population.py）。
USE_POP_DEFAULTS = True            # class、gender、res_comm、ethnicity 的共享默认标签
AUTO_DETECT_POP = True             # True 时自动识别名册中的 ppid 主键（^P0000 或常见 ID 表头）与常见人口列（class/gender/res_comm/ethnicity/curriculum/school 等）
USE_BUILTIN_MAJOR_MAP = True       # True 时检测到 curriculum/major 列自动加载 3 层专业→学院对照表（项目 LOOKUP_FILE > local_overrides/major_to_school > 包内置 major_to_school.csv）
AUTO_SUGGEST_GROUP_COLUMNS = True  # True 时在 Step 2.3 自动扫描问卷内背景/切面题，导出 data/2.3_0crosstab_gp_prep.xlsx 并在终端打印可复制的 GROUP_COLUMNS / SKIP_QUESTIONS 建议

# 名册常见人口字段的动态表头识别正则（仅匹配标准分析字段，严格排除姓名/邮箱/电话等 PII 列）
POP_AUTO_RENAME_PATTERNS = (
    ("class", r"(?i)^(?:class(?:\s*(?:level|standing|year|rank|code|desc(?:ription)?))?|student\s*level|academic\s*(?:level|standing)|grade\s*level|year\s*in\s*school)$|\bclass\s*(?:level|standing)\b"),
    ("gender", r"(?i)^(?:gender(?:\s*(?:identity|code|desc(?:ription)?))?|sex|legal\s*sex)$|\bgender\b"),
    ("res_comm", r"(?i)^(?:res[_\s/-]*comm(?:uter)?|residency(?:\s*(?:status|code|desc(?:ription)?))?|housing(?:\s*(?:status|type))?|commuter(?:\s*(?:status|flag))?|resident(?:\s*(?:or|/)\s*commuter)?|on[\s/-]*off[\s/-]*campus|living\s*status)$|\bres[_\s/-]*comm\b"),
    ("ethnicity", r"(?i)^(?:ethnicity|race(?:\s*(?:and|&|/)\s*ethnicity)?|ipeds\s*(?:race|ethnicity)|race[_\s/-]*eth(?:nicity)?)$"),
    ("school", r"(?i)^(?:school|college|academic\s*(?:school|college|division|unit)|primary\s*(?:school|college))$"),
    ("curriculum", r"(?i)^(?:curriculum(?:\s*(?:code|desc(?:ription)?|name|title))?|major(?:\s*(?:1|code|name|title|desc(?:ription)?))?|primary\s*major|academic\s*major|program(?:\s*of\s*study)?|degree\s*program|field\s*of\s*study)$|\b(?:curriculum|major)\b"),
    ("first_gen", r"(?i)^(?:first[\s_-]*gen(?:eration)?(?:\s*(?:status|flag|student|indicator))?|fgcs)$"),
    ("international", r"(?i)^(?:international(?:\s*(?:status|student|flag|indicator))?|citizenship(?:\s*status)?|visa\s*status)$"),
    ("transfer", r"(?i)^(?:transfer(?:\s*(?:status|student|flag|indicator))?|admit\s*type|entry\s*type)$"),
    ("pell", r"(?i)^(?:pell(?:\s*(?:eligible|recipient|status|flag|indicator))?)$"),
    ("athlete", r"(?i)^(?:athlete|athletic(?:\s*(?:status|flag|indicator))?|varsity\s*athlete|student[\s_-]*athlete)$"),
    ("associations", r"(?i)^(?:associations?|student\s*organizations?|co[\s_-]*curricular|athletic\s*teams?)$"),
)

# Step 2.3 问卷内可作分组对比的候选列识别规则：(canonical_type, tier, pattern)
# - tier="high"：人口/身份/学籍背景题（GROUP_COLUMNS="auto" 时自动启用，名册已覆盖则跳过防重复）
# - tier="medium"：常见场景切面题（仅在诊断表和终端打印建议，供人工按需选用）
GROUP_COL_CANDIDATE_PATTERNS = (
    ("first_gen", "high", r"(?i)\b(?:first[\s_-]*gen(?:eration)?|fgcs)\b"),
    ("transfer", "high", r"(?i)\b(?:transfer\s*(?:student|status|admit|entry)|admit\s*type|entry\s*type)\b|^transfer$"),
    ("international", "high", r"(?i)\b(?:international\s*(?:student|status)|citizenship\s*status|visa\s*status)\b|^international$"),
    ("class", "high", r"(?i)\b(?:class\s*(?:level|standing|year)|student\s*level|academic\s*(?:level|standing)|year\s*in\s*(?:school|college))\b|^class$"),
    ("gender", "high", r"(?i)\b(?:gender(?:\s*identity)?|legal\s*sex)\b|^sex$"),
    ("ethnicity", "high", r"(?i)\b(?:race\s*(?:and|&|/)\s*ethnicity|ethnicity|racial\s*identity)\b|^race$"),
    ("res_comm", "high", r"(?i)\b(?:res[_\s/-]*comm(?:uter)?|residency\s*(?:status|type)?|commuter\s*status|housing\s*(?:status|type)|live\s*on[\s-]*campus|living\s*on[\s-]*campus|on[\s/-]*off[\s/-]*campus)\b"),
    ("school", "high", r"(?i)\b(?:academic\s*(?:school|college|division)|which\s+(?:school|college)|your\s+(?:school|college))\b|^(?:school|college)$"),
    ("curriculum", "high", r"(?i)\b(?:primary\s*major|academic\s*major|your\s*major|degree\s*program|program\s*of\s*study)\b|^(?:major|curriculum)$"),
    ("athlete", "high", r"(?i)\b(?:student[\s_-]*athlete|varsity\s*athlete|athletic\s*status|intercollegiate\s*sport)\b|^athlete$"),
    ("veteran", "high", r"(?i)\b(?:veteran|military\s*(?:status|affiliated|service))\b"),
    ("financial_aid", "high", r"(?i)\b(?:pell\s*(?:eligible|recipient|status|grant)|financial\s*aid\s*(?:status|recipient))\b"),
    ("enrollment_status", "high", r"(?i)\b(?:enrollment\s*status|full[\s-]*time\s*(?:or|/)\s*part[\s-]*time|part[\s-]*time\s*status)\b"),
    ("honors", "high", r"(?i)\b(?:honors\s*(?:program|college|student|status))\b"),
    ("age", "high", r"(?i)\b(?:age\s*(?:group|range|bracket|category))\b|^age$"),
    ("disability", "high", r"(?i)\b(?:disability\s*status|accessibility\s*services|registered\s*for\s*accommodations)\b"),
    ("modality", "medium", r"(?i)\b(?:course\s*(?:modality|format)|learning\s*modality|instruction\s*format|online\s*(?:or|/)\s*in[\s-]*person|hybrid)\b|^modality$"),
    ("campus", "medium", r"(?i)\b(?:primary\s*campus|campus\s*location|which\s*campus|home\s*campus)\b|^(?:campus|location)$"),
    ("employment", "medium", r"(?i)\b(?:employment\s*status|work\s*status|working\s*(?:on|off)[\s-]*campus|job\s*status)\b"),
    ("living_arrangement", "medium", r"(?i)\b(?:living\s*arrangement|where\s*do\s*you\s*live|residence\s*hall)\b"),
    ("program_type", "medium", r"(?i)\b(?:degree\s*type|program\s*type|undergraduate\s*(?:or|/)\s*graduate|student\s*type)\b"),
)

# 名册默认值替换（FIS 标签）。use_defaults 启用时用于 prepare_population。
DEFAULT_POP_VALUES = {
    'class': {
        'FR': 'Freshman',
        'SO': 'Sophomore',
        'JR': 'Junior',
        'SR': 'Senior',
        'GR': 'Graduate',
        'NM': 'Non-Matriculant',
    },
    'ethnicity': {
        'Black or African American': 'Black',
        'Native Hawaiian or Other Pacific Islander': 'Native',
        'Race and Ethnicity Unknown': 'Race Unknown',
        'Two or more Races': '2+ Races',
    },
    'gender': {
        'F': 'Female',
        'M': 'Male',
        'U': 'Gender Unknown',
    },
    'res_comm': {
        'C': 'Commuter',
        'R': 'Resident',
    },
}

# Append-only institutional major_to_school automation & two-tier program_group support
STRICT_INSTITUTIONAL_SCHOOLS = "auto"   # "auto" (strict when institutional map has >=10 rows or >=3 schools) | True | False
AUTO_APPEND_MAJOR_MAP = True            # Append-only: auto-adds unmapped curricula to local_overrides/major_to_school.xlsx as "Needs Review" (never overwrites existing rows)
AUTO_APPEND_USE_GUESSED_IMMEDIATELY = True  # Use constrained guessed school/program_group immediately on the same run (except Unknown)
INCLUDE_PROGRAM_GROUP = True            # Automatically create demo_program_group alongside demo_school when lookup contains program_group
PROGRAM_GROUP_MIN_N = 10                # Small-cell rollup threshold for demo_program_group (<10 collapses to "{school} - Other"); set None/0 to disable
