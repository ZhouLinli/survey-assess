"""本地私有覆写自动解析器（单仓库双隔离架构）。

用于在同一个开源仓库中无缝接入本机构私有资产与规则，而无需维护两套代码库：
- 所有追踪进 Git 的默认文件均为中性占位与通用规则；
- 私有文件放入仓库根目录 `local_overrides/`（默认已被 `.gitignore` 与 `MANIFEST.in` 忽略，
  绝不会被 `git push` 或 `pip wheel` 打包发布），或通过环境变量 `SURVEY_ASSESS_LOCAL_DIR` 指定。

支持自动加载的本地覆写项（存在则优先，不存在则回退至公开默认）：
1. `local_overrides/assets/IR.png`         → 第 9 步 PDF 报告机构 Logo
2. `local_overrides/assets/report.tex`     → 第 9 步 PDF 自定义 LaTeX 模板
3. `local_overrides/assets/reference.pptx` → 第 10 步 PPTX 机构母版
4. `local_overrides/recode_rules.py`       → 扩展/覆盖共享重编码正则规则与历史项目 profile
   （可定义 `LOCAL_RULES` / `FIS_RULES` 与 `LOCAL_PROFILES` / `EARLIER_ADDITIONS`）
5. `local_overrides/recode_map.xlsx`（或 `.csv`）→ 机构持久化 Excel/CSV 重编码映射表（所有本机项目自动生效）
6. `local_overrides/notes/`                → 存放机构内部操作笔记、提示词等参考文本
"""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import pandas as pd


def get_local_overrides_dir() -> Path | None:
    """返回生效中的本地覆写目录（优先读取环境变量 SURVEY_ASSESS_LOCAL_DIR，其次检查仓库根目录 local_overrides/）。"""
    env_dir = os.environ.get("SURVEY_ASSESS_LOCAL_DIR", "").strip()
    if env_dir:
        p = Path(env_dir).expanduser().resolve()
        return p if p.is_dir() else None
    repo_local = Path(__file__).resolve().parent.parent / "local_overrides"
    return repo_local if repo_local.is_dir() else None


def resolve_local_asset(filename: str, fallback: Path) -> Path:
    """按优先级解析机构资产文件：local_overrides/assets/<filename> → fallback。"""
    local_dir = get_local_overrides_dir()
    if local_dir is not None:
        candidate = local_dir / "assets" / filename
        if candidate.is_file():
            return candidate.resolve()
    return Path(fallback).resolve()


def load_local_recode_overrides() -> tuple[dict, dict]:
    """若存在 local_overrides/recode_rules.py，返回 (extra_rules, extra_profiles)；否则返回 ({}, {})。"""
    local_dir = get_local_overrides_dir()
    if local_dir is None:
        return {}, {}
    rules_file = local_dir / "recode_rules.py"
    if not rules_file.is_file():
        return {}, {}
    spec = spec_from_file_location("_survey_assess_local_recode_rules", rules_file)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    extra_rules = {}
    for attr in ("FIS_RULES", "LOCAL_RULES"):
        val = getattr(mod, attr, None)
        if isinstance(val, dict):
            extra_rules.update(val)
    extra_profiles = {}
    for attr in ("EARLIER_ADDITIONS", "LOCAL_PROFILES"):
        val = getattr(mod, attr, None)
        if isinstance(val, dict):
            extra_profiles.update(val)
    return extra_rules, extra_profiles


def find_local_recode_map_path() -> Path | None:
    """查找 local_overrides/ 下的机构持久化重编码表（优先 recode_map.xlsx，其次 recode_map.csv）。"""
    local_dir = get_local_overrides_dir()
    if local_dir is None:
        return None
    for fname in ("recode_map.xlsx", "recode_map.csv"):
        candidate = local_dir / fname
        if candidate.is_file():
            return candidate.resolve()
    return None


def load_local_recode_map() -> tuple[pd.DataFrame | None, Path | None]:
    """若存在 local_overrides/recode_map.xlsx（或 .csv），读取并返回 (DataFrame, Path)；否则 (None, None)。"""
    path = find_local_recode_map_path()
    if path is None:
        return None, None
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    else:
        df = pd.read_excel(path, dtype=object, keep_default_na=False)
    return df, path


def find_local_major_to_school_path() -> Path | None:
    """查找 local_overrides/ 下的机构持久化专业→学院对照表（优先 major_to_school.xlsx，其次 .csv）。"""
    local_dir = get_local_overrides_dir()
    if local_dir is None:
        return None
    for fname in ("major_to_school.xlsx", "major_to_school.csv", "map_curriculum_school.xlsx", "map_curriculum_school.csv"):
        candidate = local_dir / fname
        if candidate.is_file():
            return candidate.resolve()
    return None


def load_local_major_to_school() -> tuple[pd.DataFrame | None, Path | None]:
    """若存在 local_overrides/major_to_school.xlsx（或 .csv），读取并返回 (DataFrame, Path)；否则 (None, None)。"""
    path = find_local_major_to_school_path()
    if path is None:
        return None, None
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    else:
        df = pd.read_excel(path, dtype=object, keep_default_na=False)
    return df, path


def load_builtin_major_to_school() -> tuple[pd.DataFrame | None, Path | None]:
    """读取工具包内置的通用专业→学院基线对照表 helperfunction/0.setup/major_to_school.csv（或同目录 .xlsx）。"""
    setup_dir = Path(__file__).resolve().parent / "0.setup"
    for fname in ("major_to_school.xlsx", "major_to_school.csv"):
        candidate = setup_dir / fname
        if candidate.is_file():
            if candidate.suffix.lower() == ".csv":
                df = pd.read_csv(candidate, dtype=str, keep_default_na=False)
            else:
                df = pd.read_excel(candidate, dtype=object, keep_default_na=False)
            return df, candidate.resolve()
    return None, None


def describe_active_local_overrides() -> list[str]:
    """列出当前生效的本地覆写项（供 survey check 与 1.3_0recode_prep.xlsx 展示，不暴露任何敏感内容）。"""
    local_dir = get_local_overrides_dir()
    if local_dir is None:
        return []
    active = []
    for rel, label in [
        ("assets/IR.png", "PDF Logo (local_overrides/assets/IR.png)"),
        ("assets/report.tex", "PDF LaTeX Template (local_overrides/assets/report.tex)"),
        ("assets/reference.pptx", "PPTX Slide Master (local_overrides/assets/reference.pptx)"),
        ("recode_rules.py", "Custom Recode Rules/Profiles (local_overrides/recode_rules.py)"),
        ("recode_map.xlsx", "Persistent Institutional Recode Map (local_overrides/recode_map.xlsx)"),
        ("recode_map.csv", "Persistent Institutional Recode Map (local_overrides/recode_map.csv)"),
        ("major_to_school.xlsx", "Persistent Major-to-School Map (local_overrides/major_to_school.xlsx)"),
        ("major_to_school.csv", "Persistent Major-to-School Map (local_overrides/major_to_school.csv)"),
        ("map_curriculum_school.xlsx", "Persistent Major-to-School Map (local_overrides/map_curriculum_school.xlsx)"),
    ]:
        if (local_dir / rel).is_file():
            active.append(label)
    notes_dir = local_dir / "notes"
    if notes_dir.is_dir():
        note_files = [p for p in notes_dir.iterdir() if p.is_file() and not p.name.startswith(".")]
        if note_files:
            active.append(f"Private Notes ({len(note_files)} files in local_overrides/notes/)")
    return active
