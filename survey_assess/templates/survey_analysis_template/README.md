# 问卷分析项目操作手册（基于 `survey-assess`）

本项目目录是一个**极简配置骨架**（可放在电脑任意位置，不再要求紧挨着 `helperfunction`）：
所有核心算法、共享默认值与方法笔记均由已安装的软件包 **`survey-assess`** 统一提供。

---

## 标准 8 步工作流（Step-by-Step）

```bash
# 1) 扫描原始问卷结构（生成 output/0_raw_profile.csv 列画像 + output/0_setup_draft.txt 配置草稿）
survey inspect

# 2) 对照草稿与下方「逐文件操作表」填写 src/0.setup/ 与 step_options.py（如有花名册，放进 data/ 并配 0_2population.py）

# 3) 开跑前体检 + 执行计划预览（零 [FAIL] 再正式运行）
survey check
survey run --dry-run --through 8

# 4) 清洗与本年统计定型（如遇中断，打开 data/*_prep.xlsx 查看置顶 ERROR 与修复代码）
survey run --through 1        # 原始数据拆洗、定性/定量分流与重编码核查
survey run --through 3        # 名册拼接、衍生变量与本年全部百分比计算

# 5)（可选）接入历年历史数据并匹配新旧题干
#    将历史汇总表（或去年 data/4.3merged.csv）放入 data/，配置 src/0.setup/0_4history.py 后运行：
survey run --through 4        # 未匹配项手工填 4.1_2qa_map_template.xlsx，或传 4.1_2ai_match_prompt.txt 给 AI 生成 qa_map.xlsx 拖入 data/

# 6) 导出 Tableau 宽表与分组 PNG 图表 / Word 图册
survey run --through 7        # 生成 output/7.1tableau.xlsx（小样本掩码 + Wilson 95% CI + Fisher 回退）
survey run --through 8        # 生成分组 PNG 图表与 Word 图册（output/<group>/report_for_<group>.docx）

# 7)（可选）撰写与渲染正式报告 / PPT / 开放题质性整合（需 Quarto；PDF 另需 LaTeX）
#    - 第 9 步：编辑 src/9pdf/9.1_2dynamic.ipynb，在 0_0filepath.py 设 REPORT_FORMATS = ("docx", "pdf") → survey run --through 9
#    - 第 10 步：编辑 src/10ppt/10.1dynamic.ipynb，在 0_0filepath.py 设 SLIDES = True → survey run --through 10
#    - 第 11 步：用 data/1.2qual.csv 在 src/11qual/11.1_1rawtx.txt 提炼匿名原话 → 回填第 9/10 步笔记本 → 重跑 survey run --through 10

# 8)（可选）第 12 步学生级回归准备（两轮制，详见 REG_PREP_GUIDE.md）
survey reg-prep               # 生成 output/12_student_regression_ready.xlsx
survey status                 # 随时查看产出进度与下一步建议
```

> 兼容提示：原习惯命令 `python run.py --inspect / --check / --through 8 / --only-reg-prep` 依然 100% 可用。

---

## 本项目逐文件操作速查表

| 文件 / 目录 | 作用 | 下一步做什么 |
|---|---|---|
| `data/` | 放原始表、名册、历史表、映射表与 `*_prep.xlsx` 诊断表 | 放入数据即可（已被 `.gitignore` 忽略，永不入 Git）。 |
| `output/` | 自动产出列画像、Tableau、分组图册、PDF/PPTX、回归宽表 | 交付前对照 `CHECKLIST.md` 核对数字与掩码。 |
| `src/0.setup/0_0filepath.py` | 原始文件名、固定整数 `YEAR`、主键 `ID` 与阶段开关 | **必查**：确认文件名/年份/主键；需渲染报告/PPT 时开启 `REPORT_FORMATS` / `SLIDES`。 |
| `src/0.setup/0_1contact.py` | *可选*：问卷发放期间催填名单 | 仅催填阶段配置；常规分析留 `None` 自动跳过。 |
| `src/0.setup/0_1.1`–`0_1.3` | 筛列改名、开放题边界、选项重编码与重名题干修复 | 对照 `0_setup_draft.txt` 与第 1 步 `*_prep.xlsx` 调整。 |
| `src/0.setup/0_2population.py` | *可选*：名册横向拼接与分组变量 | 放名册进 `data/`，配置 `POP_FILE`、`POP_KEY`、`POP_COLUMNS`。 |
| `src/0.setup/0_3.0setup_questions.py` | 多选题组 `MULTI` 与连续数值题 `NUMERIC` | 对照 `0_setup_draft.txt` 与 `data/3.0numeric_candidates.csv` 填写。 |
| `src/0.setup/0_4history.py` | *可选*：历年趋势表与新旧题干映射 `QA_MAP_FILE` | 第 1–3 步定型后填 `HISTORY_FILE` 与 `HISTORY_LAYOUT = "auto"`，跑 `--through 4`。 |
| `src/0.setup/0_5.1`–`0_8viz.py` | 分节排序、标签缩短、掩码/显著性分组与分组出图开关 | 按需填 `SECTIONS`、`TEST_GROUPS`、`GROUP_LABELS`；第 8 步默认自动出各分组图册。 |
| `step_options.py` | 派生变量、正向合并、报告母版路径与第 12 步回归维度 | 常规分析保持默认；有进阶规则或第 12 步定稿 `REG_COMPOSITES` 时编辑。 |
| `src/9pdf/9.1_1rawtxt.txt` & `9.1_2dynamic.ipynb` | 第 9 步正式报告草稿与 Quarto 源稿 | 核对第 8 步图表后编辑，开 `REPORT_FORMATS` 跑 `survey run --through 9`。 |
| `src/10ppt/10.1_1rawtxt.txt` & `10.1dynamic.ipynb` | 第 10 步 PPT 逐页草稿与 `slides` 字典 | 填写标题、要点与相对 `output/` 的图路径，开 `SLIDES = True` 跑 `survey run --through 10`。 |
| `src/11qual/11.1_1rawtx.txt` | 第 11 步开放题质性解读与匿名原话底稿 | 从 `data/1.2qual.csv` 提炼主题与原话，回填至第 9/10 步笔记本后重跑 `--through 10`。 |
| `CHECKLIST.md` / `REG_PREP_GUIDE.md` | 验收清单 / 第 12 步回归建模指南 | 交付前逐项核对；做留存建模时按 `REG_PREP_GUIDE.md` 操作。 |

## 特殊项目如何单步覆写算法？
在项目中按原路径新建同名脚本（如 `src/3.clean_pct/3.5filter_pct.py`）并定义 `def run(p): ...`，流水线会自动优先执行本地脚本并在日志中标注 `[local]`。
