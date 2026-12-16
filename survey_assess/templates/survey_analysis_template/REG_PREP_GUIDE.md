# 学生级回归准备指南（Stage 12 · Regression Prep）

用于将数十道原始问卷题**精简为少数可解释、低共线性的学生级变量**，生成每位学生一行（`ppid` 唯一）的 `output/12_student_regression_ready.xlsx`，直接横向合并（`left join`）至校内 **Enrollment / GPA / Retention** 表做回归预测。

---

## 两轮标准流程（强烈推荐）

### 第 1 轮：自动探索与生成维度草稿
前提：已跑过至少第 3 步（`survey run --through 3` 或 `--through 7`）。

```bash
survey reg-prep
```

打开生成的两份文件查看：
1. **`output/12_student_regression_ready.xlsx`**（8 个页签）：
   - `Encoding_Audit`：检查每个题项的数值编码是否正确；若有未自动识别的特殊文案，填入 `step_options.py` 的 `REG_SCALE_MAP`；若有反向题（如压力/担忧），填入 `REG_REVERSE_ITEMS`。
   - `PCA_Variance`：查看抽样适当性 **KMO**（建议 ≥ 0.60）与 **Bartlett p 值**（应 < 0.05）。
   - `PCA_Loadings`：查看 **Varimax 正交旋转载荷**，哪些题项高载荷聚在同一主成分。
   - `High_Corr_Pairs`：查看 $|r| \ge 0.70$ 的高相关题对，识别冗余项。
   - `Dimension_Reliability`：查看自动推荐维度的 **Cronbach's α**（≥ 0.70 优良，0.60–0.69 可接受）。
2. **`output/12_reg_prep_guide.txt`**：已自动整理好可直接复制的 Python 配置草稿。

### 第 2 轮：人工命名可解释维度并导出定稿宽表
在项目根目录 **`step_options.py`** 中填入经过业务确认的 `REG_COMPOSITES` 与 `REG_KEEP_STANDALONE`：

```python
REG_COMPOSITES = {
    "dim_academic_support": ["Advising satisfaction", "Faculty availability", "Course quality"],
    "dim_campus_belonging": ["Sense of belonging", "Peer connection", "Campus community"],
}
REG_REVERSE_ITEMS = ["Financial stress concern"]
REG_KEEP_STANDALONE = ["Weekly study hours", "Overall satisfaction"]
```

重新运行（跳过前 11 步，约 1 秒完成）：

```bash
survey reg-prep
```

> 兼容提示：也可使用 `python run.py --only-reg-prep` 运行。

核查 `Variable_Dictionary` 页签中所有预测变量的 **VIF < 5** 以及 `Dimension_Reliability` 中的 **Cronbach's α**，无误即可直接用于下游合并建模！

---

## 横向合并与留存预测回归代码模板（Python）

如需直接开箱体验完整的多学年留存建模流程（含无回答偏差检验、5 折分层 LASSO 交叉验证、OR/AME 逻辑回归与分学院协变量标准化对比），可直接参考仓库内的 **`examples/retention_modeling/`** 模板；也可按下方最小脚本快速接入：

```python
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

# 1) 读取官方 Enrollment / GPA / Retention 表（以全员名册为左表！）
enroll = pd.read_excel("enrollment_retention_2026.xlsx", dtype={"ppid": str})
enroll["ppid"] = enroll["ppid"].str.strip()

# 2) 读取本模板产出的学生级回归特征表（务必指定 dtype={"ppid": str} 保留前导零）
survey = pd.read_excel(
    "output/12_student_regression_ready.xlsx",
    sheet_name="Student_Features",
    dtype={"ppid": str},
)
survey["ppid"] = survey["ppid"].str.strip()

# 3) 横向 Left Join（严格一对一校验，避免行倍增）
df = enroll.merge(survey, on="ppid", how="left", validate="one_to_one")
df["survey_responded"] = df["survey_completion_rate"].notna().astype(int)

# 4A) 全员留存模型：检验“是否参与问卷”+ 学业/背景 对留存的预测力
m_all = smf.logit(
    "retained_next_fall ~ survey_responded + hs_gpa + first_gen + C(school)",
    data=df.dropna(subset=["retained_next_fall", "hs_gpa", "first_gen", "school"]),
).fit()

# 4B) 问卷作答者留存模型：加入可解释问卷维度 + 行为特征
resp = df.loc[df["survey_responded"] == 1].dropna(
    subset=["retained_next_fall", "dim_academic_support", "dim_campus_belonging", "hs_gpa"]
)
m_ret = smf.logit(
    "retained_next_fall ~ dim_academic_support + dim_campus_belonging + survey_completion_rate + hs_gpa + first_gen",
    data=resp,
).fit()

# 输出更易向校领导解释的 Odds Ratio（胜算比）与 95% 置信区间
summary = pd.DataFrame({
    "OR": np.exp(m_ret.params),
    "OR_lower": np.exp(m_ret.conf_int()[0]),
    "OR_upper": np.exp(m_ret.conf_int()[1]),
    "p_value": m_ret.pvalues,
})
print(summary.round(3))
```

> 更多方法论细节（包括缺失值处理原则、与官方人口列去重建议、R 语言对应思路）请见 `survey-assess` 仓库内的 `helperfunction/12.reg_prep/12.0note_reg_prep.txt`。
