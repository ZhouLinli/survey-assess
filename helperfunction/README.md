# `helperfunction/` — 共享分析引擎与默认配置

本目录是 **`survey-assess`** 的核心 12 阶段共享分析引擎（包含全部步骤算法、前置诊断表 `*_prep.xlsx`、共享默认值 `0.setup/` 及通用脱敏笔记）。

> **单一完整操作手册**：所有安装、Step 0–12 实操指南、`helperfunction/0.setup/` 共享默认值速查表、机构私有覆写（`local_overrides/`）与排错 FAQ 已统一整合至仓库根目录主文档：
> - **[中文完整操作手册（`README_zh.md`）](../README_zh.md)**
> - **[English Operational Manual (`README.md`)](../README.md)**

## 架构速览（3 层配置优先级）

1. **具体项目（最高优先级）**：`src/0.setup/`、`step_options.py` 及单步 `[local]` 脚本覆盖。
2. **机构私有覆写（本机全部项目生效，已被 `.gitignore` 忽略）**：`local_overrides/assets/`、`local_overrides/recode_map.xlsx`、`local_overrides/recode_rules.py`。
3. **本目录共享默认（`helperfunction/0.setup/`）**：可编辑安装（`pip install -e ".[all,dev]"`）下修改保存即对本机所有项目生效；模块懒加载注册表位于 `helperfunction/__init__.py`，步骤编排位于 `helperfunction/pipeline.py`。
