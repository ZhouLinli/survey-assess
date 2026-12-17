# 问卷分析项目操作手册（基于 `survey-assess`）

本项目目录是一个**极简配置骨架**（可放在电脑任意位置，不再要求紧挨着 `helperfunction`）：
所有核心算法、共享默认值与方法笔记均由已安装的软件包 **`survey-assess`** 统一提供。

---

## 标准工作流（Step 编号与 `src/`、`data/`、`--through N` 严格一致）

```bash
# Step 0：扫描原始表头、微调 src/0.setup/ 并体检
survey inspect                # 生成 output/0_raw_profile.csv 与 output/0_setup_draft.txt
survey check                  # 确认零 [FAIL]
survey run --dry-run --through 8

# Step 1–3：数据拆洗、名册拼接与本年统计（出错直接看 data/*_prep.xlsx 置顶 ERROR 与修复代码）
survey run --through 1        # Step 1：拆洗、定性/定量分流与 1.3_0recode_prep.xlsx 重编码审计
survey run --through 3        # Step 2–3：名册拼接、衍生变量与本年全部百分比计算

# Step 4（可选）：接入历年历史数据并匹配新旧题干
#    将历史汇总表（或去年 data/4.3merged.csv）放入 data/，配置 src/0.setup/0_4history.py 后运行：
survey run --through 4        # 漏 Recode 看 4.1_2ai_recode_prompt.txt；未匹配传 4.1_2ai_match_prompt.txt 给 AI 生成 qa_map.xlsx

# Step 5–8：导出 Tableau 宽表、分组图册与自动预备 Step 9/10 草稿和 AI 提示词
survey run --through 7        # 生成 output/7.1tableau.xlsx（小样本掩码 + Wilson 95% CI + Fisher 回退）
survey run --through 8        # 生成分组 PNG/Word 图册 + output/9.0_report_draft.ipynb + data/9.0 & 10.0 AI 提示词
survey status                 # 随时查看已完成阶段、产出进度与下一步建议

# Step 9–11（可选）：正式报告 / 管理层 PPT / 开放题质性整合（Step 9–10 需 Quarto；PDF 另需 LaTeX）
#    - Step 9 ：Step 8 已自动预填 src/9pdf/9.1_2dynamic.ipynb（或传 data/9.0_ai_report_prompt.txt 给 AI 下载覆盖）
#               在 0_0filepath.py 设 REPORT_FORMATS = ("docx", "pdf") → survey run --through 9
#    - Step 10：传 data/10.0_ai_ppt_prompt.txt 给 AI 下载 10.1dynamic.ipynb 放入 src/10ppt/
#               在 0_0filepath.py 设 SLIDES = True → survey run --through 10
#    - Step 11：从 data/1.2qual.csv 提炼匿名原话到 src/11qual/11.1_1rawtx.txt → 回填两份笔记本 → 重跑 survey run --through 10

# Step 12（可选）：学生级回归准备（两轮制，详见 REG_PREP_GUIDE.md）
survey reg-prep               # 生成 output/12_student_regression_ready.xlsx
```

> 兼容提示：原习惯命令 `python run.py --inspect / --check / --through 8 / --only-reg-prep` 依然 100% 可用。

---

<details>
<summary><strong>点击展开：本项目逐文件操作速查表</strong></summary>

| 文件 / 目录 | 对应 Step | 作用 | 下一步做什么 |
|---|---|---|---|
| `data/` | 全局 | 原始表、名册、历史表、映射表与 `*_prep.xlsx` 诊断表 | 放入数据即可（已被 `.gitignore` 忽略，永不入 Git）。 |
| `output/` | 全局 | 列画像、Tableau、分组图册、PDF/PPTX、回归宽表 | 交付前对照 `CHECKLIST.md` 核对数字与掩码。 |
| `src/0.setup/0_0filepath.py` | Step 0 / 全局 | 原始文件名、固定整数 `YEAR`、主键 `ID` 与阶段开关 | **必查**：确认文件名/年份/主键；需渲染报告/PPT 时开启 `REPORT_FORMATS` / `SLIDES`。 |
| `src/0.setup/0_1contact.py` | Step 1（催填） | *可选*：发放期间催填名单 | 仅催填阶段配置；常规分析留 `None` 跳过。 |
| `src/0.setup/0_1.1`–`0_1.3` | Step 1 | 筛列改名、开放题边界、重编码与 `RECODE_MAP_FILE` | 对照 `0_setup_draft.txt` 与 `1.1_0`–`1.4_0` 诊断表调整。 |
| `src/0.setup/0_2population.py` | Step 2 | *可选*：名册横向拼接与分组变量 | 放名册进 `data/`，配置 `POP_FILE`、`POP_KEY`、`POP_COLUMNS`。 |
| `src/0.setup/0_3.0setup_questions.py` | Step 3 | 多选题组 `MULTI` 与连续数值题 `NUMERIC` | 对照 `0_setup_draft.txt` 与 `data/3.0numeric_candidates.csv` 填写。 |
| `src/0.setup/0_4history.py` | Step 4 | *可选*：历年趋势表、年份筛选与 `QA_MAP_FILE` | Step 1–3 定型后填 `HISTORY_FILE` 与 `HISTORY_LAYOUT = "auto"`，跑 `--through 4`。 |
| `src/0.setup/0_5.1`–`0_8viz.py` | Step 5–8 | 分节排序、标签缩短、掩码/显著性分组与分组出图开关 | 按需填 `SECTIONS`、`TEST_GROUPS`、`GROUP_LABELS`；Step 8 默认自动出各分组图册。 |
| `step_options.py` | 2/3/6–10/12 | 派生变量、正向合并、母版路径与 Step 12 回归维度 | 常规分析保持默认；有进阶规则或定稿 `REG_COMPOSITES` 时编辑。 |
| `src/9pdf/9.1_1rawtxt.txt` & `9.1_2dynamic.ipynb` | Step 9 | 正式报告草稿与 Quarto 源稿 | 核对 Step 8 图表后编辑，开 `REPORT_FORMATS` 跑 `survey run --through 9`。 |
| `src/10ppt/10.1_1rawtxt.txt` & `10.1dynamic.ipynb` | Step 10 | PPT 逐页草稿与 `slides` 字典 | 填写标题、要点与相对 `output/` 的图路径，开 `SLIDES = True` 跑 `survey run --through 10`。 |
| `src/11qual/11.1_1rawtx.txt` | Step 11 | 开放题质性解读与匿名原话底稿 | 从 `data/1.2qual.csv` 提炼匿名原话，回填 Step 9/10 笔记本后重跑 `--through 10`。 |
| `CHECKLIST.md` / `REG_PREP_GUIDE.md` | 验收 / Step 12 | 验收清单 / Step 12 回归建模指南 | 交付前逐项核对；做留存建模时按 `REG_PREP_GUIDE.md` 操作。 |

</details>

## 特殊项目如何单步覆写算法？
在项目中按原路径新建同名脚本（如 `src/3.clean_pct/3.5filter_pct.py`）并定义 `def run(p): ...`，流水线会自动优先执行本地脚本并在日志中标注 `[local]`。
