# 问卷分析项目（基于 `survey-assess` 软件包）

本项目目录是一个**极简配置骨架**（可放在电脑任意位置，不再要求紧挨着 `helperfunction`）：
所有核心算法、共享默认值与方法笔记均由已安装的本地软件包 **`survey-assess`** 统一提供。

---

## 标准 6 步工作流

```bash
# 1) 扫描原始问卷结构（生成 output/0_raw_profile.csv 列画像 + output/0_setup_draft.txt 配置草稿）
survey inspect

# 2) 对照草稿填写 src/0.setup/ 与根目录 step_options.py（如有花名册，放进 data/ 并配置 0_2population.py）

# 3) 开跑前全量体检 + 执行计划预览
survey check
survey run --dry-run --through 8

# 4) 分阶段清洗并确认今年数据定型（出错时直接查看 data/*_prep.xlsx 置顶 ERROR 与修复建议）
survey run --through 1        # 原始数据拆洗、定性/定量分流与重编码核查
survey run --through 3        # 名册拼接、衍生变量与本年全部百分比计算

# 5)（可选）接入历年历史数据并匹配新旧题干
#    将历史表（或去年 data/4.3merged.csv）放入 data/，配置 src/0.setup/0_4history.py 后运行：
survey run --through 4        # 未匹配项手工填 4.1_2qa_map_template.xlsx，或传 4.1_2ai_match_prompt.txt 给 AI 生成 qa_map.xlsx 拖入 data/

# 6) 导出最终 Tableau 宽表、分组图表 / Word 图册与回归特征宽表（交付前对照 CHECKLIST.md 验收）
survey run --through 7        # 生成 output/7.1tableau.xlsx（小样本掩码 + Wilson 95% CI + Fisher 回退）
survey run --through 8        # 生成分组 PNG 图表与 Word 图册（output/<group>/report_for_<group>.docx）
survey reg-prep               #（可选）生成第 12 步学生级回归宽表 output/12_student_regression_ready.xlsx
survey status                 # 随时查看产出进度与下一步建议
```

> 兼容提示：原习惯命令 `python run.py --inspect / --check / --through 7 / --only-reg-prep` 依然 100% 可用。

---

## 目录一览

```text
2026_MY_SURVEY/
├── run.py                  # 25 行轻量快捷入口（兼容旧习惯）
├── step_options.py         # 步骤 2、3、6、7、8、9、10、12 的项目级可选参数
├── CHECKLIST.md            # 6 阶段质量与隐私掩码验收清单
├── REG_PREP_GUIDE.md       # 第 12 步：问卷降维合成与留存回归横向合并指南
├── data/                   # 放原始导出（.xlsx/.csv）、名册、历史表与诊断核查表（已被 .gitignore 忽略）
├── output/                 # 自动产出：列画像、草稿、Tableau、分组图表/Word 图册、报告、回归宽表
└── src/
    ├── 0.setup/            # 项目主配置
    ├── 9pdf/               # 报告草稿与 Quarto 笔记本
    ├── 10ppt/              # 幻灯片草稿与演示笔记本
    └── 11qual/             # 开放题质性分析记录
```

## 特殊项目如何单步覆写算法？
在项目中按原路径新建同名脚本（如 `src/3.clean_pct/3.5filter_pct.py`）并定义 `def run(p): ...`，流水线会自动优先执行本地脚本并在日志中标注 `[local]`。
