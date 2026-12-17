# 共享设置（对应模板 src/0.setup/0_1.3recode_options.py）。共用替换规则见 1.split_raw/1.3rename_values.py。
USE_DEFAULT_RECODE = True   # 启用共享替换规则
RECODE_MAP_FILE = None      # 可选：项目级重编码映射表（如 data/recode_patch.xlsx，含 question/raw_value/new_value）

# 共享替换规则（通用李克特量表、满意度、认同度、意愿、期望、重要性、频率、担忧度、收入分段等）。
# 由 1.3rename_values.rename_values 使用；保留 FIS_RULES 导出名以兼容历史项目。
# 说明：默认按 Top-2-Box 合并通用态度量表以保持跨年/跨群体对比口径一致；
#       若个别核心题需保留原始强度分布，将该列名加入项目 0_1.3recode_options.py 的 RECODE_EXCLUDE 即可；
#       第 12 步回归准备默认直接读取重编码前的 1.2quan.csv，不受此处合并影响。
FIS_RULES = {
    '^(4.0|5.0|6.0|4|5|6|Quite a bit|Very much)$': 'Yes',
    '^(1.0|2.0|3.0|1|2|3|Very little|Very Little|Some)$': 'No',
    (
        '^(Somewhat Important|Very Important|Very Clear to Understand|Clear to Understand|'
        'Registered|Visited|Excellent|Good|Very Influential|Somewhat Influential|'
        'At least once per day|A few times per week|Significantly Better|Better|'
        'Significantly More Personalized|More Personalized|Engaging|Very Engaging|'
        'More Valuable|Very Familiar|Somewhat Familiar|Yes|Positively Impacted|'
        'More than I preferred|Significantly more than I preferred|Just about right|'
        'Yes, an increase in financial aid would have made me more likely to enroll\.|'
        '4.0|5.0|6.0|4|5|6|Quite a bit|Very much)$'
    ): 'Yes',
    (
        '^(Not Important|Not Clear to Understand|Cancelled|Have Not Visited|Poor|Fair|'
        'Not Influential|Rarely or never|Significantly Worse|Worse|'
        'Significantly Less Personalized|Less Personalized|Not Engaging|Less Valuable|'
        'Not Familiar|No|Negatively Impacted|No Impact|'
        'Less than I preferred|Significantly less than I preferred|'
        'No, an increase in financial aid would not have made me more likely to enroll\.|'
        '1.0|2.0|3.0|1|2|3|Very little|Some)$'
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
