# 共享设置（对应模板 src/0.setup/0_1.3recode_options.py）。共用替换规则见 1.split_raw/1.3rename_values.py。
USE_DEFAULT_RECODE = True   # 启用共享替换规则
RECODE_MAP_FILE = "auto"    # "auto" discovers data/recode_patch* / recode_map* (just drop in recode_patch.xlsx); or set filename / None
USE_AUTO_NA = True          # 自适应剔除非实质作答（Not Applicable / N/A / Prefer not to say / Don't know 等），移出分母
NA_KEEP_VALUES = []         # 可选：本项目需要显式保留在分母中的选项原文（如 ["Unsure"]）

# 自适应非实质选项置空规则（自动在剥离 HTML 标签如 <strong>Not Applicable</strong> 后执行）
# 说明：
# - 绝不误杀实质性回答（"None" / "No" / "Never" / "0" / 5 点量表的 "Neutral" / "Neither agree nor disagree" 默认保留在分母中）
# - 若某问卷希望把某项留在分母中，将其加入项目 0_1.3recode_options.py 的 NA_KEEP_VALUES 即可豁免
DEFAULT_NA_PATTERNS = (
    r"^not\s+applicable\b.*$",
    r"^n\s*/\s*a(?:\b.*)?$",
    r"^.*\b(?:not\s+applicable|n\s*/\s*a)\b.*$",
    r"^(?:does\s+not|doesn['’]?t|did\s+not|didn['’]?t)\s+apply\b.*$",
    r"^(?:prefer|choose|rather)\s+not\s+to\s+(?:say|answer|respond|disclose|specify)\b.*$",
    r"^(?:decline|declined)\s+to\s+(?:say|answer|respond|state|disclose)\b.*$",
    r"^(?:i\s+)?(?:don['’]?t|do\s+not)\s+know\b.*$",
    r"^(?:unsure|not\s+sure|undecided)(?:\s*[/\-–—]\s*(?:n\s*/\s*a|not\s+applicable|don['’]?t\s+know))?[\.\!]*$",
    r"^(?:no\s+opinion|no\s+basis\s+(?:to\s+(?:judge|rate|evaluate))?|unable\s+to\s+(?:rate|evaluate|judge)|cannot\s+(?:rate|evaluate|judge))\b.*$",
    # 含 (Please specify) / Please specify 的自述/其他填空占位选项（如 "Prefer to self-describe, e.g., Questioning, Queer or Pansexual (Please specify):"）
    r"^.*\(\s*(?:please\s+)?specify\s*\)\s*:?\s*$",
    r"^.*\bplease\s+specify\b\s*:?\s*$",
    r"^.*(?:（|\()\s*请(?:具体)?说明\s*(?:）|\))\s*[:：]?\s*$",
    # "Not used" / "Did not use" / "Have not used" / "Not utilized" 等未使用选项默认移出分母，无需单独 Recode
    r"^(?:not\s+used|did\s+not\s+use|didn['’]?t\s+use|have\s+not\s+used|haven['’]?t\s+used|never\s+used|not\s+utilized|have\s+not\s+utilized|haven['’]?t\s+utilized)(?:\s+(?:this|the)\s+(?:service|resource|office|program|center|tool|facility))?(?:\s*[/\-–—]\s*(?:n\s*/\s*a|not\s+applicable))?[\.\!]*$",
)

# 共享替换规则（通用李克特量表、满意度、认同度、意愿、期望、重要性、频率、担忧度、收入分段等）。
# 由 1.3rename_values.rename_values 使用；保留 FIS_RULES 导出名以兼容历史项目。
# 方法论说明（二元 Recode 的适用边界）：
# - 适合：双极/有序态度与评价量表（认同度、满意度、重要性、质量评价、意愿、期望、纯 1–5/1–6 评分量表）；
# - 不适合：计数/数量分布题（如 "How many faculty..." 的 None / 1 / 2 / 3 / 4 or more）、区间分段与分类题；
#   因此纯数字 1–6 的二元折叠不再放入盲目全局正则，而是交由 1.3recode_value.py 在列级上下文确认
#   “整列全部为 1–6 纯数字且非计数题” 后才执行，彻底避免误将 1/2/3 改为 No 后被 3.5 过滤。
# - 若个别核心态度题需保留原始多级分布，将其加入项目 0_1.3recode_options.py 的 RECODE_EXCLUDE 即可；
# - 第 12 步回归准备默认直接读取重编码前的 1.2quan.csv，不受此处合并影响。
FIS_RULES = {
    '^(Quite a bit|Very much)$': 'Yes',
    '^(Very little|Very Little|Some)$': 'No',
    (
        '^(Somewhat Important|Very Important|Very Clear to Understand|Clear to Understand|'
        'Registered|Visited|Excellent|Good|Very Influential|Somewhat Influential|'
        'At least once per day|A few times per week|Significantly Better|Better|'
        'Significantly More Personalized|More Personalized|Engaging|Very Engaging|'
        'More Valuable|Very Familiar|Somewhat Familiar|Yes|Positively Impacted|'
        'More than I preferred|Significantly more than I preferred|Just about right|'
        'Yes, an increase in financial aid would have made me more likely to enroll\.|'
        'Quite a bit|Very much)$'
    ): 'Yes',
    (
        '^(Not Important|Not Clear to Understand|Cancelled|Have Not Visited|Poor|Fair|'
        'Not Influential|Rarely or never|Significantly Worse|Worse|'
        'Significantly Less Personalized|Less Personalized|Not Engaging|Less Valuable|'
        'Not Familiar|No|Negatively Impacted|No Impact|'
        'Less than I preferred|Significantly less than I preferred|'
        'No, an increase in financial aid would not have made me more likely to enroll\.|'
        'Very little|Some)$'
    ): 'No',
    # 通用满意度 / 认同度 / 意愿 / 质量评价 / 期望 / 兴趣 / 舒适度默认合并（独立键值，不会被 local_overrides 旧大正则键覆盖）
    '^(Strongly Agree|Agree|Somewhat Agree)$': 'Agree',
    '^(Strongly Disagree|Disagree|Somewhat Disagree)$': 'Disagree',
    '^(Extremely Satisfied|Very Satisfied|Satisfied|Somewhat Satisfied)$': 'Satisfied',
    '^(Extremely Dissatisfied|Very Dissatisfied|Dissatisfied|Somewhat Dissatisfied)$': 'Dissatisfied',
    '^(Definitely|Probably)$': 'Yes',
    '^(Definitely not|Probably not|Acceptable)$': 'No',
    '^(Better than I expected|Much better than I expected)$': 'Above expectations',
    '^(Worse than I expected|Much worse than I expected)$': 'Below expectations',
    '^(Moderately interested|Very interested|Extremely interested)$': 'Interested',
    '^(Not at all interested|Slightly interested)$': 'Not interested',
    '^(Very comfortable|Comfortable)$': 'Comfortable',
    '^(Very uncomfortable|Uncomfortable)$': 'Not Comfortable',
    '^(Unsure|Not sure|About the Same|The Same Value)$': None,
    '^(\$20,000)$': '$20K',
    '^(\$30,000)$': '$30K',
    '^(\$40,000)$': '$40K',
    '^(\$50,000|\$60,000|\$70,000|\$80,000\+)$': '>$50K',
    '^(\$150K-\$200K|\$250K-\$500K|>\$500k)$': '>$150K',
    '^(Often true|Sometimes true)$': 'Yes',
    '^Never true$': 'No',
    '^1-6 days$': 'Not >7 days',
    '^(7-12 days|13-18 days|19-24 days|25-30 days)$': '> 7 days',
    '^(Extremely concerned|Very concerned|A very big concern|A big concern)$': 'Concerned',
    '^(Somewhat concerned|A moderate concern|Slight concerned|Not concerned at all|A small concern|No concern at all)$': 'Not concerned',
    '^(Moderately important|Slightly important)$': 'Not important',
    '^(Not very confident|Not at all confident)$': 'Not confident',
    '^(Not sure at all|Still exploring)$': 'Not certain',
    '^(Less appealing|No change)$': 'Not more appealing',
    '^(Unlikely|Not at all likely)$': 'Not likely',
    '^(No difference|I am not considering private institutions)$': 'No',
    '^(Less likely to enroll|No impact)$': 'Not more likely',
    '^(Maybe|Not really|Not at all|No)$': 'No',
    'I do not plan on attending college': 'Planning to not attend college',
    'I have already applied/deposited at an institution': 'Already applied/deposited',
}

# 可选自定义规则集示例（在项目 src/0.setup/0_1.3recode_options.py 中设 RECODE_PROFILE = "example_student_satisfaction" 即可启用）
EARLIER_ADDITIONS = {
    'example_student_satisfaction': {
        '^(Extremely Satisfied|Very Satisfied|Satisfied|Somewhat Satisfied)$': 'Satisfied',
        '^(Extremely Dissatisfied|Very Dissatisfied|Dissatisfied|Somewhat Dissatisfied)$': 'Dissatisfied',
        '^(Strongly Agree|Agree|Somewhat Agree)$': 'Agree',
        '^(Strongly Disagree|Disagree|Somewhat Disagree)$': 'Disagree',
        '^(Better than I expected|Much better than I expected)$': 'Above expectations',
        '^(Worse than I expected|Much worse than I expected)$': 'Below expectations',
        '^(Moderately interested|Very interested|Extremely interested)$': 'Interested',
        '^(Not at all interested|Slightly interested)$': 'Not interested',
        '^(Very comfortable|Comfortable)$': 'Comfortable',
        '^(Very uncomfortable|Uncomfortable)$': 'Not Comfortable',
        '^(Prefer not to say|Prefer not to say\.|Prefer not to answer|Not applicable|N/A, do not use|Neutral|Unsure|Not sure)$': None,
    },
}
