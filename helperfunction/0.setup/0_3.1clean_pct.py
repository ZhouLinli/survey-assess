# 共享清洗/展示过滤规则（3.clean_pct）。FIS 3.5 筛除 No/Not，UG 另剔除量表互补回答。
# 仅匹配回答部分；题项文字或人口类别含相同字母时不应误删。
NEGATIVE_ANSWERS = '(?i)\\b(?:no|not|dissatisfied|disagree)\\b|^below expectations$'
KEEP_ANSWERS = ('No courses have discussed internships', 'Nonbinary')
