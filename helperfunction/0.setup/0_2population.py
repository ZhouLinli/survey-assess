# 共享设置（对应模板 src/0.setup/0_2population.py）。
USE_POP_DEFAULTS = True        # class、gender、res_comm、ethnicity 的共享默认标签
AUTO_DETECT_POP = True         # True 时自动识别名册中的 ppid 主键（^P0000 或常见 ID 表头）与常见人口列（class/gender/res_comm/ethnicity/curriculum/school 等）
USE_BUILTIN_MAJOR_MAP = True   # True 时检测到 curriculum/major 列自动加载 3 层专业→学院对照表（项目 LOOKUP_FILE > local_overrides/major_to_school > 包内置 major_to_school.csv）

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
