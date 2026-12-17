# 问卷分析项目验收清单（Project QA Checklist）

每启动一个新问卷项目，建议按以下检查点逐项打勾，确保数据准确、隐私合规、结论可复现。

## 一、初始化与体检
- [ ] 已通过 `survey new <项目名> --raw <原始文件>`（或搭配 `--template` / `--year`）创建干净项目并锁定整数 `YEAR`
- [ ] 已运行 `survey inspect`，对照 `output/0_raw_profile.csv` 与 `output/0_setup_draft.txt` 填写核心配置
- [ ] 已运行 `survey check` 并消除全部 `[FAIL]` 项

## 二、原始数据拆洗与重编码（`survey run --through 1`）
- [ ] 查看 `data/1.1_0select_col_prep.xlsx`：确认主键 `ID` 无空值，多余系统 ID、直接个资列与平台元数据已剔除
- [ ] 查看 `data/1.2_0qualquan_prep.xlsx` 与 `data/1.2qual.csv` / `1.2quan.csv`：确认开放填空题与选择题分流准确
- [ ] 查看 `data/1.3_0recode_prep.xlsx`（`Column_Recode_Audit` 与 `Active_Rule_Sources`）：消除 `ERROR: PARTIAL_BINARY_RECODE`（必要时传 `data/1.3_0ai_recode_prompt.txt` 给 AI 生成 `data/recode_patch.xlsx` 或放入 `local_overrides/recode_map.xlsx` 永久生效），确认需保留原始量表的列已加入 `RECODE_EXCLUDE`
- [ ] 查看 `data/1.4_0rename_col_prep.xlsx`：确认无重名题干或空列名冲突
- [ ] 参考 `data/3.0numeric_candidates.csv` 确认 `0_3.0setup_questions.py` 的 `MULTI` 和 `NUMERIC`

## 三、名册拼接、衍生变量与本年统计（`survey run --through 3`）
- [ ] 如使用人群名册（`0_2population.py`），查看 `data/2.1_2_0merge_gp_prep.xlsx` 核对匹配率、重名字段与未匹配样本
- [ ] 查看 `data/3.0_0setup_prep.xlsx`：确认 `MULTI`/`NUMERIC` 列名无拼写错误、数值列无非法文本
- [ ] 如需新增分组、拆分使用率/满意度、合并互斥列或正向合并占比，已在根目录 `step_options.py` 配置
- [ ] 核对受访者去重（`3.0_3dedupppid`）后的有效样本量 `n` 与回收率

## 四、历年数据接入、排序与 Tableau（`survey run --through 4` → `--through 7`）
- [ ] 如合并往年数据（`0_4history.py`）：已将历史表（如去年 `data/4.3merged.csv`）放入 `data/` 并运行 `survey run --through 4`
- [ ] 如存在未匹配或同年份多对一冲突（`data/4.1_2map_fullqa.xlsx` 置顶 `ERROR`），已手工编辑 `data/4.1_2qa_map_template.xlsx` 或把 `data/4.1_2ai_match_prompt.txt` 传给 AI 生成并下载 `qa_map.xlsx` 放入 `data/`（保持同年份 1 对 1，停用/多余项留空），在 `0_4history.py` 回填 `QA_MAP_FILE` 后重跑通过
- [ ] 检查 `0_5.1nameOrder_sec.py` 的 `SECTIONS` 分组和选项顺序无异常
- [ ] 核对 `0_7tableau.py` 的 `MASK_N`（小样本隐私掩码）、`TEST_GROUPS`（互斥独立人群）、`PRACTICAL_GROUPS`
- [ ] 抽检 `output/7.1tableau.xlsx`：分母 `< MASK_N` 的分组已标 `masked`，95% Wilson 区间与显著性检验（卡方 / Fisher 回退）结果合理

## 五、分组可视化、报告与演示（`survey run --through 8` 及第 9–11 步）
- [ ] 核对各分组图表目录（`output/overall/`、`output/year/`、`output/<group>/`）及 Word 图册（`report_for_<group>.docx`）中标题、图例与百分比标签无截断或重叠
- [ ] 开放题引用（第 11 步）已完成去标识化（不含姓名、邮箱或可反推个人的小群体组合）
- [ ] 编辑完成 `src/9pdf/9.1_2dynamic.ipynb`（报告）或 `src/10ppt/10.1dynamic.ipynb`（幻灯片）后再开启 `REPORT_FORMATS` / `SLIDES`
- [ ] 最终复核所有引用的数字（分子、分母、百分比、同比/组间差）与 `7.1tableau.xlsx` 完全一致

## 六、学生级回归特征准备（可选，`survey reg-prep`）
- [ ] 第 1 轮运行 `survey reg-prep` 后，检查 `output/12_student_regression_ready.xlsx` 的 `Encoding_Audit`：确认量表编码与 `REG_REVERSE_ITEMS` 方向一致
- [ ] 对照 `PCA_Loadings` 与 `High_Corr_Pairs` 在 `step_options.py` 确认命名清晰的 `REG_COMPOSITES` 与 `REG_KEEP_STANDALONE`
- [ ] 第 2 轮重跑 `survey reg-prep`，核查 `Dimension_Reliability`（Cronbach α）与 `Variable_Dictionary`（VIF < 5）
- [ ] 与外部 Enrollment/Retention 表合并时使用 `dtype={"ppid": str}` 与 `how="left", validate="one_to_one"`

> 兼容提示：上述所有 `survey` 子命令均可用原习惯命令 `python run.py` 等价执行。
