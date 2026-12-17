# 共享设置（对应模板 src/0.setup/0_7tableau.py）。
MASK_N = 5                  # 已知分母小于此人数时隐藏；已核对并导入的往年发布值可单列比例
WILSON_UNSTABLE_PP = 20.0   # 95% Wilson 置信区间宽度超过该百分点时标记为不稳定
USE_FISHER_FALLBACK = True  # 当卡方检验单元格观察或期望频数 < 5 时自动改用 Fisher 精确检验
USE_DEFAULT_GROUP_LABELS = True  # 自动将常见规范化分组名映射为友好展示名称（项目 GROUP_LABELS 优先覆盖）

DEFAULT_GROUP_LABELS = {
    "class": "Class Level",
    "res_comm": "Residency",
    "ethnicity": "Race / Ethnicity",
    "school": "School / College",
    "first_gen": "First-Gen Status",
    "international": "International Status",
    "transfer": "Transfer Status",
    "pell": "Pell Status",
    "athlete": "Athlete Status",
}
