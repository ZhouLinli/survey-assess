"""项目级步骤参数汇总（可选配置）。

本文件集中管理步骤 2、3、6、7、8、9、10 的全部 13 个项目级参数。
helperfunction/pipeline.py 会自动读取本文件并传给对应内置步骤，不再需要在项目里复制 65 个空壳脚本。

如需在某个特殊项目中彻底自定义某一步逻辑，只需新建 src/<对应步骤路径>.py 并定义 def run(p): ... 即可自动覆写。
"""
try:
    import pandas as pd
except ImportError:
    pd = None

# ---------------------------------------------------------------------------
# 第 2 步：新增变量（src/2.add_var/）
# ---------------------------------------------------------------------------
# 2.0_1mutateVar_gp.py — 按题项构造新的二分类/多分类分组变量
# 示例：[("Connected", "connection", {"Yes": "Connected"}, "Disconnected")]
MUTATE_GROUP_RULES = []

# 2.0_2mutateVar_splitinfo.py — 把“使用率 + 满意度”混合题拆成两题
# 示例：[("Advising", "Advisor use", "Advisor rating", ["Have not met with advisor"])]
SPLIT_USAGE_RULES = []

# 2.2_1cols_multi2one.py — 互斥多列合并为单列 / 数值列求和（各来源列需加 RECODE_EXCLUDE）
# 示例：{"Location": ["Main:Location", "Remote:Location"]}
COMBINE_EXCLUSIVE = {}
# 示例：{"Working hours": ["On campus hours", "Off campus hours"]}
COMBINE_SUMS = {}

# 2.2calc.py — 自定义派生指标或量表计分函数
# 示例：{"Total hours": lambda df: df[["On campus", "Off campus"]].apply(pd.to_numeric).sum(axis=1, min_count=1)}
DERIVED_ITEMS = {}

# ---------------------------------------------------------------------------
# 第 3 步：正向合并占比（src/3.clean_pct/3.6sum_pospct.py）
# ---------------------------------------------------------------------------
# 示例：{"Satisfaction": ["Very satisfied", "Satisfied"]}
POSITIVE_ANSWERS = {}

# ---------------------------------------------------------------------------
# 第 6 步：标签格式化（src/6.format/6.0_1sep_QA.py）
# ---------------------------------------------------------------------------
# FIS 单项肯定回答图可启用 True；普通项目按需调整
YES_AS_QUESTION = True

# ---------------------------------------------------------------------------
# 第 7 步：Tableau 最终导出（src/7.tableau/7.final.tableau.py）
# ---------------------------------------------------------------------------
# DEI 工作簿可设为 True，隐藏只有一个类别的分组明细
REMOVE_SINGLE_DETAIL = False

# ---------------------------------------------------------------------------
# 第 8 步：出图筛选条件（src/8.pdf_viz/8.0pct_group.py）
# ---------------------------------------------------------------------------
# 只用于显著分组图；DEI 项目常用 30
CHART_MIN_COUNT = None
# 最高组与最低组相差至少多少个百分点才选入显著分组图
CHART_MIN_POINTS = None
# 可选题干正则表达式，用于从出图数据中排除特定题目
CHART_EXCLUDE_QUESTION = None

# ---------------------------------------------------------------------------
# 第 9 & 10 步：报告与演示文稿母版（src/9pdf/ & src/10ppt/）
# ---------------------------------------------------------------------------
# 可选机构 .tex 模板绝对路径（9.2_3render_yamltemplate.py）
PDF_TEMPLATE = None
# 可选机构幻灯片母版 .pptx 绝对路径（10.2render_ppttemplate.py）
REFERENCE_PPTX = None

# ---------------------------------------------------------------------------
# 第 12 步：学生级回归特征准备（output/12_student_regression_ready.xlsx）
# 运行方式：python run.py --only-reg-prep（需先跑过 --through 3）或 --through 12
# 详细方法与横向合并留存回归示例见根目录 REG_PREP_GUIDE.md
# ---------------------------------------------------------------------------
# True：优先从 1.2quan.csv 读取未折叠的原始李克特量表值，保留完整 4/5/6 级方差
REG_USE_RAW_LIKERT = True
# 除 ID（ppid）与 SURVEY_KEY（如 email）外，额外保留在学生表中的合并键
REG_EXTRA_KEYS = []
# 与校内官方 Enrollment / GPA / Retention 表横向合并时建议 False，避免重复人口列
REG_INCLUDE_DEMO = False
# 可选自定义量表映射：{列名: {原文本: 数值}} 或全局 {原文本: 数值}
REG_SCALE_MAP = {}
# 需要反向计分的列名（自动按量表首尾反转，使所有题项保持“数值越高=越正向”）
REG_REVERSE_ITEMS = []
# 留空则纳入全部可编码定量题；填写则只使用指定列
REG_INCLUDE_COLS = []
# 从降维与特征合成中排除的列
REG_EXCLUDE_COLS = []
# 有效作答率低于该阈值的题项不参与相关性/PCA 降维
REG_MIN_NONNULL_RATIO = 0.30
# 相关性矩阵方法："spearman"（有序量表推荐）或 "pearson"
REG_CORR_METHOD = "spearman"
# 标出高共线性题对的 |r| 阈值
REG_HIGH_CORR = 0.70
# PCA 提取成分数；None 表示按 Kaiser 特征值>=1 自动决定（上限 REG_MAX_COMPONENTS）
REG_N_COMPONENTS = None
REG_MAX_COMPONENTS = 8
# Varimax 旋转载荷绝对值阈值，用于自动推荐维度归组
REG_LOADING_CUTOFF = 0.45
# ★ 推荐：第 1 轮自动探索后，参考 output/12_reg_prep_guide.txt 填入可解释维度名与题项列表
# 示例：
# REG_COMPOSITES = {
#     "dim_academic_support": ["Advising satisfaction", "Faculty availability", "Course quality"],
#     "dim_campus_belonging": ["Sense of belonging", "Peer connection"],
# }
REG_COMPOSITES = {}
# 维度计分方式："auto"（同量表取原始均分，跨量表取 z 均分）| "raw_mean" | "z_mean"
REG_COMPOSITE_METHOD = "auto"
# 学生在某维度内至少作答该比例题项（3题及以上至少2题）才计算均分，否则留空（绝不静默填 0）
REG_MIN_ITEMS_RATIO = 0.50
# 单独保留进回归宽表的关键单题（如总体满意度、每周学习时长；NUMERIC 题会自动保留）
REG_KEEP_STANDALONE = []
# 是否同时导出正交旋转 PCA 主成分得分："auto"（未填 REG_COMPOSITES 时附带，已填则隐藏）| True | False
REG_INCLUDE_PCA_SCORES = "auto"
