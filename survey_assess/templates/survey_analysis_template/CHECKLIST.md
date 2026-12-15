# 问卷分析项目验收清单（Project QA Checklist）

每复制一次模板开新项目，建议按以下检查点逐项打勾，确保数据准确、隐私合规、结论可复现。

## 一、初始化与体检
- [ ] 已通过 `python run.py --new <项目名> --raw <原始文件>` 创建干净项目（或手动复制后固定 `YEAR` 为整数并放入 `data/`）
- [ ] 已运行 `python run.py --inspect`，对照 `output/0_raw_profile.csv` 与 `output/0_setup_draft.txt` 填写核心配置
- [ ] 已运行 `python run.py --check` 并消除全部 `[FAIL]` 项

## 二、原始数据拆洗与重编码（`--through 1`）
- [ ] 检查 `FIRST_QUESTION` / `KEEP` / `EXCLUDE` / `RENAME`，确认受访者唯一 `ID` 无空值
- [ ] 检查开放题与定量题拆分结果（`0_1.2name_qual.py`），确认长选项选择题未被误归为开放题
- [ ] 抽查重编码前后对照（`0_1.3recode_options.py`），确认需保留原量表或求和的列已加入 `RECODE_EXCLUDE`
- [ ] 参考 `data/3.0numeric_candidates.csv` 确认 `0_3.0setup_questions.py` 的 `MULTI` 和 `NUMERIC`

## 三、名册拼接与衍生变量（第 2–3 步）
- [ ] 如使用人群名册（`0_2population.py`），核对匹配率与未匹配样本，确认 `POP_COLUMNS` 无遗漏
- [ ] 如需新增分组、拆分使用率/满意度、合并互斥列或正向合并占比，已在根目录 `step_options.py` 配置
- [ ] 核对受访者去重（`3.0_3dedupppid`）后的有效样本量 `n` 与回收率

## 四、历史合并、排序与 Tableau（`--through 7`）
- [ ] 如合并往年数据（`0_4history.py`），核对 `QA_MAP_FILE` 映射是否完整、比例格式是否为小数（如 `0.25`）
- [ ] 检查 `0_5.1nameOrder_sec.py` 的 `SECTIONS` 分组和选项顺序无异常
- [ ] 核对 `0_7tableau.py` 的 `MASK_N`（小样本隐私掩码）、`TEST_GROUPS`（互斥独立人群）、`PRACTICAL_GROUPS`
- [ ] 抽检 `output/7.1tableau.xlsx`：分母 `< MASK_N` 的分组已掩码，显著性标记与实际差异一致

## 五、可视化、报告与演示（`--through 8` 及第 9–11 步）
- [ ] 核对图表目录（`output/`）中的标题、图例、百分比标签无截断或重叠
- [ ] 开放题引用（第 11 步）已完成去标识化（不含姓名、邮箱或可反推个人的小群体组合）
- [ ] 编辑完成 `src/9pdf/9.1_2dynamic.ipynb`（报告）或 `src/10ppt/10.1dynamic.ipynb`（幻灯片）后再开启 `REPORT_FORMATS` / `SLIDES`
- [ ] 最终复核所有引用的数字（分子、分母、百分比、同比/组间差）与 Tableau 导出完全一致

## 六、学生级回归特征准备（可选，`--only-reg-prep` / `--through 12`）
- [ ] 检查 `output/12_student_regression_ready.xlsx` 的 `Encoding_Audit`：确认量表编码与 `REG_REVERSE_ITEMS` 方向一致
- [ ] 对照 `PCA_Loadings` 与 `High_Corr_Pairs` 在 `step_options.py` 确认命名清晰的 `REG_COMPOSITES` 与 `REG_KEEP_STANDALONE`
- [ ] 重跑 `python run.py --only-reg-prep`，核查 `Dimension_Reliability`（Cronbach α）与 `Variable_Dictionary`（VIF < 5）
- [ ] 与外部 Enrollment/Retention 表合并时使用 `dtype={"ppid": str}` 与 `how="left", validate="one_to_one"`
