from datetime import date
from pathlib import Path

# 路径以复制后的项目为起点。相对路径默认位于 data/ 下，也可以填绝对路径。
PROJECT = Path(__file__).resolve().parents[2]
RAW_FILE = "raw.xlsx"       # 支持 xlsx 和 csv，Excel 默认第一张工作表
SHEET = 0
SURVEY_NAME = PROJECT.name
# ⚠️ 建议新项目启动时改为固定年份整数（如 2026），避免跨年重跑时年份发生漂移
YEAR = date.today().year
ID = "ppid"                 # 清理后的唯一受访者编号，必须每行都有

# 只运行所需的独立阶段；统计步骤 1–7 默认执行。
# 其余步骤级选项（派生变量、正向合并、Tableau、出图阈值、第 12 步回归特征合成）已统一收敛至根目录 step_options.py。
CHARTS = True
REPORT_FORMATS = ()         # 如 ("docx", "pdf")，启用前先编辑 src/9pdf/9.1_2dynamic.ipynb
SLIDES = False              # 启用前先编辑 src/10ppt/10.1dynamic.ipynb
REG_PREP = False            # True 或运行 --through 12 / --only-reg-prep 时导出学生级回归宽表 output/12_student_regression_ready.xlsx
