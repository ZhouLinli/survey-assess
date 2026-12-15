"""留存预测建模项目配置文件（新项目主要修改本文件即可）。

配合 survey_analysis_template 第 12 步产出的 output/12_student_regression_ready.xlsx 使用。
支持：
1. 单学年单问卷横向合并；
2. 多学年纵向叠加（相同 prefix 的多份年度问卷自动纵向拼接，按 [ID_COL, COHORT_YEAR_COL] 精确匹配）；
3. 多份不同问卷横向叠加（不同 prefix 自动加前缀避免重名，如 entry_survey_dim_*、midterm_dim_*）。
"""
from pathlib import Path

PROJECT = Path(__file__).resolve().parent

# ===========================================================================
# 1. 官方主表（Enrollment + 成绩 + Retention）
# ===========================================================================
# 相对路径默认位于 data/ 下，也可填绝对路径
ENROLLMENT_FILE = "enrollment_retention.xlsx"
ENROLLMENT_SHEET = 0

ID_COL = "ppid"                       # 唯一学生编号（强制按文本读取以保留前导零）
COHORT_YEAR_COL = "cohort_year"       # 多学年建模填学年列名（如 "cohort_year"）；仅单学年分析可设为 None
TARGET_COL = "retained_next_fall"     # 结局变量（1/0、Yes/No、True/False 均可，1=留存）

# ===========================================================================
# 2. 待横向合并的问卷特征表（来自各问卷项目的第 12 步产出）
# ===========================================================================
# 说明：
# - 相同 prefix 的多条记录会自动纵向拼接（适合合并 2024/2025/2026 同一份年度调查）。
# - 不同 prefix 的记录会自动横向并入主表（适合同时引入入学初调查 + 期中/年末调查）。
# - keep_cols=None 时自动引入全部合成维度 (dim_*)、多选计数 (multi_cnt_*)、独立单题 (item_*) 与作答完成率。
SURVEY_SOURCES = [
    {
        "prefix": "entry_survey",
        "path": "../2026_student_survey/output/12_student_regression_ready.xlsx",
        "sheet": "Student_Features",
        "id_col": "ppid",
        "year_col": "survey_year",    # 单学年分析且 COHORT_YEAR_COL=None 时可设为 None
        "keep_cols": None,
    },
    # 多学年纵向拼接示例（同 prefix）：
    # {
    #     "prefix": "entry_survey",
    #     "path": "../2025_student_survey/output/12_student_regression_ready.xlsx",
    #     "sheet": "Student_Features",
    #     "id_col": "ppid",
    #     "year_col": "survey_year",
    #     "keep_cols": None,
    # },
]

# ===========================================================================
# 3. 校内基线特征与分学院比较设置
# ===========================================================================
# 数值型基线控制变量（如高中 GPA、首学期 GPA、学分数、未满足助学需求等）
BASELINE_NUMERIC_COLS = ["hs_gpa", "term1_gpa", "credits_attempted", "unmet_need_k"]
# 分类型基线控制变量（如第一代大学生、住校/走读、学院等）
BASELINE_CAT_COLS = ["first_gen", "res_comm", "school"]
# 分学院/分群对比主维度（留 None 则跳过第 5 步分学院对比）
SCHOOL_COL = "school"
# 小样本隐私掩码阈值（与问卷模板 MASK_N 保持一致）
MASK_N = 5

# ===========================================================================
# 4. 缺失处理、LASSO 特征筛选与交叉验证参数
# ===========================================================================
CV_FOLDS = 5                          # 分层 K 折交叉验证折数
RANDOM_STATE = 2026
MISSING_INDICATOR_MIN_RATE = 0.05     # 基线数值列缺失率 >= 5% 时自动生成 *_missing 指示变量
LASSO_C_GRID = [0.05, 0.1, 0.25, 0.5, 1.0, 2.0]  # 正则化强度网格（越小惩罚越严）
LASSO_MIN_ABS_COEF = 0.03             # 标准化 LASSO 系数绝对值达到该阈值视为入选推荐特征

# 强制保留在最终可解释逻辑回归中的核心基线控制变量（无论 LASSO 系数大小）
FORCE_KEEP_IN_FINAL = ["hs_gpa", "first_gen"]
# 可选：手动覆盖最终问卷作答者逻辑回归使用的自变量列表；留空则自动采用 LASSO 筛选 + 强制保留列
MANUAL_FINAL_FEATURES = []

# ===========================================================================
# 5. 输出控制与预警分层阈值
# ===========================================================================
# 是否导出仅供校内学业指导/保留团队使用的个体风险分层表（output/student_risk_scores_INTERNAL.xlsx）
EXPORT_INTERNAL_RISK_SCORES = True
HIGH_RISK_DROPOUT_PROB = 0.35         # 预测流失概率 >= 35% 标为 High Risk
MED_RISK_DROPOUT_PROB = 0.20          # 20%–35% 标为 Medium Risk，其余 Low Risk
