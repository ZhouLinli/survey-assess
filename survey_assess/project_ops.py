"""项目级高阶操作：创建新项目、原始问卷画像、开跑前体检、状态查询与流水线执行。

供 `survey` 命令行工具、项目内轻量 `run.py`，以及在 Jupyter / 脚本中直接 `import survey_assess as sa` 调用。
"""
from collections import defaultdict
from datetime import date, datetime
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import shutil
import sys

_IGNORE_DIR_NAMES = {
    ".git",
    "__pycache__",
    ".ipynb_checkpoints",
    ".quarto",
    ".venv",
    "venv",
}
_IGNORE_FILE_NAMES = {".DS_Store", "Thumbs.db"}

_META_PATTERNS = re.compile(
    r"(^|_|\s)(id|ppid|response\s*id|respondent|email|e-mail|start\s*date|end\s*date|"
    r"recorded\s*date|submit|timestamp|status|progress|duration|ip\s*address|"
    r"finished|distribution|language|recipient|external\s*reference|collector)($|_|\s|:)",
    re.IGNORECASE,
)
_QUAL_HINT_PATTERNS = re.compile(
    r"(comment|explain|describe|elaborate|specify|feedback|suggestion|other\s*\(|"
    r"why\b|anything\s+else|share\s+any|建议|意见|原因|说明|补充|其他)",
    re.IGNORECASE,
)


def get_template_dir() -> Path:
    """返回随包内置的极简问卷项目模板路径。"""
    tpl = Path(__file__).resolve().parent / "templates" / "survey_analysis_template"
    if not tpl.is_dir():
        raise FileNotFoundError(f"未找到内置模板目录：{tpl}")
    return tpl


def _load_py(path: Path, name: str):
    spec = spec_from_file_location(name, path)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _resolve_data_file(project: Path, value) -> Path | None:
    if not value:
        return None
    p = Path(value).expanduser()
    return p if p.is_absolute() else (project / "data" / p)


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.1f} MB"


def _infer_year(project_name: str, explicit_year: int | None) -> int:
    if explicit_year is not None:
        return int(explicit_year)
    m = re.search(r"(20\d{2})", project_name)
    if m:
        return int(m.group(1))
    return date.today().year


# ---------------------------------------------------------------------------
# 1. 创建新项目（替代 cp -r / Cookiecutter）
# ---------------------------------------------------------------------------
def new_project(
    name: str,
    raw: str | Path | None = None,
    year: int | None = None,
    dest: str | Path = ".",
    template_dir: str | Path | None = None,
) -> Path:
    """基于内置极简模板在指定目录创建一个干净的新问卷项目。

    参数：
    - name: 新项目文件夹名（如 "2026_student_survey"）
    - raw: 可选，原始问卷数据路径（.xlsx / .csv），自动复制到 data/ 并更新 RAW_FILE
    - year: 可选，调查年份整数（默认从项目名提取四位年份，否则取当年）
    - dest: 目标父目录（默认当前工作目录）
    """
    if any(sep in name for sep in ("/", "\\")) or name in (".", ".."):
        raise ValueError(f"项目名不能包含路径分隔符：{name}")

    src_tpl = Path(template_dir).expanduser().resolve() if template_dir else get_template_dir()
    parent_dir = Path(dest).expanduser().resolve()
    parent_dir.mkdir(parents=True, exist_ok=True)
    target = parent_dir / name
    if target.exists():
        raise FileExistsError(f"目标目录已存在，为避免覆盖已中止：{target}")

    raw_src = None
    if raw:
        raw_src = Path(raw).expanduser().resolve()
        if not raw_src.is_file():
            raise FileNotFoundError(f"--raw 指定的文件不存在：{raw_src}")

    year_val = _infer_year(name, year)

    def _ignore_filter(src_dir: str, names: list[str]) -> set[str]:
        src_path = Path(src_dir)
        ignored = set()
        for item in names:
            if item in _IGNORE_DIR_NAMES or item in _IGNORE_FILE_NAMES:
                ignored.add(item)
            elif item.startswith("._") or item.startswith("~$") or item.endswith(".pyc"):
                ignored.add(item)
            elif src_path in (src_tpl / "data", src_tpl / "output") and item != ".gitkeep":
                ignored.add(item)
        return ignored

    shutil.copytree(src_tpl, target, ignore=_ignore_filter)
    (target / "data").mkdir(exist_ok=True)
    (target / "output").mkdir(exist_ok=True)
    if not (target / "data" / ".gitkeep").exists():
        (target / "data" / ".gitkeep").write_text("", encoding="utf-8")
    if not (target / "output" / ".gitkeep").exists():
        (target / "output" / ".gitkeep").write_text("", encoding="utf-8")

    # 锁定 YEAR 整数，并按需复制原始导出文件
    fp_path = target / "src" / "0.setup" / "0_0filepath.py"
    fp_text = fp_path.read_text(encoding="utf-8")
    fp_text = re.sub(r"^YEAR\s*=.*$", f"YEAR = {year_val}", fp_text, flags=re.MULTILINE)
    if raw_src is not None:
        raw_dst = target / "data" / raw_src.name
        shutil.copy2(raw_src, raw_dst)
        fp_text = re.sub(
            r"^RAW_FILE\s*=.*$",
            f"RAW_FILE = {raw_src.name!r}       # 支持 xlsx 和 csv，Excel 默认第一张工作表",
            fp_text,
            flags=re.MULTILINE,
        )
    fp_path.write_text(fp_text, encoding="utf-8")

    print(f"=== 已创建新问卷项目：{target} ===")
    print(f"  [OK]   已锁定调查年份 YEAR = {year_val}")
    if raw_src is not None:
        print(f"  [OK]   已复制原始数据至 data/{raw_src.name} 并更新 RAW_FILE")
    else:
        print("  [NEXT] 请将原始导出文件放入新项目的 data/ 目录，并核对 src/0.setup/0_0filepath.py 的 RAW_FILE")
    print("\n推荐接下来执行：")
    print(f"  cd {target}")
    print("  survey inspect               # 自动扫描列名并生成配置草稿")
    print("  survey check                 # 开跑前体检")
    print("  survey run --through 7       # 运行到 Tableau 输出（或 python run.py --through 7）")
    return target


# ---------------------------------------------------------------------------
# 2. 原始问卷结构扫描与配置草稿生成（只读）
# ---------------------------------------------------------------------------
def _read_raw_dataframe(raw_path: Path, sheet):
    import pandas as pd

    suffix = raw_path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(raw_path, dtype=object)
    if suffix in (".xlsx", ".xls", ".xlsm"):
        return pd.read_excel(raw_path, sheet_name=sheet, dtype=object)
    raise ValueError(f"暂不支持的文件格式：{suffix}（仅支持 .xlsx / .xls / .csv）")


def _looks_numeric(non_null_series) -> bool:
    import pandas as pd

    if len(non_null_series) == 0:
        return False
    cleaned = non_null_series.astype(str).str.strip()
    cleaned = cleaned[cleaned != ""]
    if len(cleaned) == 0:
        return False
    nums = pd.to_numeric(cleaned, errors="coerce")
    if nums.notna().mean() < 0.85:
        return False
    if cleaned.str.len().mean() >= 8 and cleaned.nunique() / len(cleaned) > 0.9:
        return False
    return True


def inspect_raw(project: str | Path = ".") -> dict:
    """只读扫描项目 data/ 下的 RAW_FILE，导出 output/0_raw_profile.csv 与 output/0_setup_draft.txt。"""
    import pandas as pd

    proj = Path(project).expanduser().resolve()
    fp_path = proj / "src" / "0.setup" / "0_0filepath.py"
    if not fp_path.is_file():
        raise FileNotFoundError(f"未找到项目配置文件：{fp_path}")

    fp = _load_py(fp_path, "_inspect_filepath")
    raw_path = _resolve_data_file(proj, getattr(fp, "RAW_FILE", None))
    sheet = getattr(fp, "SHEET", 0)
    configured_id = getattr(fp, "ID", "ppid")

    if raw_path is None or not raw_path.is_file():
        raise FileNotFoundError(
            f"未找到原始数据文件：{raw_path}。请将导出文件放入 data/ 并在 src/0.setup/0_0filepath.py 填写 RAW_FILE。"
        )

    df = _read_raw_dataframe(raw_path, sheet)
    n_rows, n_cols = df.shape
    print(f"=== 原始问卷结构画像：{raw_path.name} ===")
    print(f"  数据规模：{n_rows} 行 × {n_cols} 列")

    dup_rows = int(df.duplicated().sum())
    if dup_rows > 0:
        print(f"  [WARN] 检测到 {dup_rows} 行完全重复记录")

    # 识别潜在多选题组：同时兼容 Alchemer（"选项:题干"）与 Qualtrics/常规（"题干 - 选项" 或 "题干:选项"）
    suffix_groups: dict[str, list[str]] = defaultdict(list)
    prefix_groups: dict[str, list[str]] = defaultdict(list)
    for col in df.columns:
        col_str = str(col).strip()
        if ":" in col_str:
            left, right = (part.strip() for part in col_str.split(":", 1))
            if right:
                suffix_groups[right].append(col_str)
            if left:
                prefix_groups[left].append(col_str)
        elif " - " in col_str:
            stem = col_str.split(" - ", 1)[0].strip()
            if stem:
                prefix_groups[stem].append(col_str)

    multi_groups: dict[str, list[str]] = {}
    seen_multi_cols: set[str] = set()
    for stem, cols in suffix_groups.items():
        if len(cols) >= 2:
            multi_groups[stem] = cols
            seen_multi_cols.update(cols)
    for stem, cols in prefix_groups.items():
        remaining = [c for c in cols if c not in seen_multi_cols]
        if len(remaining) >= 2:
            multi_groups[stem] = remaining
            seen_multi_cols.update(remaining)
    multi_col_set = {c for cols in multi_groups.values() for c in cols}

    profile_rows = []
    id_candidates, meta_candidates, qual_candidates, numeric_candidates, empty_cols = [], [], [], [], []
    first_question_guess = None

    for idx, col in enumerate(df.columns, start=1):
        col_str = str(col)
        s = df[col]
        s_clean = s.map(lambda v: None if (pd.isna(v) or str(v).strip() == "") else str(v).strip())
        non_null = s_clean.dropna()
        non_null_n = int(len(non_null))
        non_null_pct = round(non_null_n / n_rows * 100, 1) if n_rows else 0.0
        unique_n = int(non_null.nunique()) if non_null_n else 0
        max_len = int(non_null.str.len().max()) if non_null_n else 0
        samples = " | ".join(non_null.unique()[:3].tolist())[:120]

        is_meta = bool(_META_PATTERNS.search(col_str))
        is_id_like = (
            non_null_n > 0
            and non_null_n == n_rows
            and unique_n == n_rows
            and (is_meta or "id" in col_str.lower() or "email" in col_str.lower())
        )
        if is_id_like:
            id_candidates.append(col_str)

        if non_null_n < 2:
            role = "empty_or_low_n"
            empty_cols.append(col_str)
        elif is_meta and idx <= max(15, int(n_cols * 0.25)):
            role = "metadata_or_id"
            meta_candidates.append(col_str)
        elif max_len > 100 or (_QUAL_HINT_PATTERNS.search(col_str) and unique_n > max(10, non_null_n * 0.4)):
            role = "qualitative_candidate"
            qual_candidates.append(col_str)
        elif col_str in multi_col_set:
            role = "multi_candidate"
        elif _looks_numeric(non_null):
            role = "numeric_candidate"
            numeric_candidates.append(col_str)
        else:
            role = "single_or_scale"

        if first_question_guess is None and role not in ("metadata_or_id", "empty_or_low_n"):
            first_question_guess = col_str

        profile_rows.append({
            "col_index": idx,
            "column_name": col_str,
            "non_null_n": non_null_n,
            "non_null_pct": non_null_pct,
            "unique_n": unique_n,
            "max_len": max_len,
            "suggested_role": role,
            "sample_values": samples,
        })

    out_dir = proj / "output"
    out_dir.mkdir(exist_ok=True)
    profile_csv = out_dir / "0_raw_profile.csv"
    profile_df = pd.DataFrame(profile_rows)
    profile_df.to_csv(profile_csv, index=False, encoding="utf-8-sig")

    draft_lines = [
        f"# 自动生成的配置参考草稿（来源：data/{raw_path.name}，共 {n_rows} 行 × {n_cols} 列）",
        "# 请人工核对后，按需复制到 src/0.setup/ 对应文件中。",
        "",
        "## 1) src/0.setup/0_1.1kept_col.py 参考",
        f"FIRST_QUESTION = {first_question_guess!r}",
        f"# 疑似唯一 ID 列（完整且无重复）：{id_candidates}",
        f"# 当前 0_0filepath.py 设置的 ID = {configured_id!r}",
        f"KEEP = {id_candidates[:2]!r}",
        f"EXCLUDE = {[c for c in meta_candidates if c not in id_candidates[:2]]!r}",
        "",
        "## 2) src/0.setup/0_1.2name_qual.py 参考（疑似开放题，建议核对是否混入长选项选择题）",
        f"QUAL_COLUMNS = {qual_candidates!r}",
        "",
        "## 3) src/0.setup/0_3.0setup_questions.py 参考",
        f"NUMERIC = {numeric_candidates!r}",
        "# 疑似多选题组（基于 ':' 或 ' - ' 聚类，注意 1.5 步后列名可能被清理）：",
        f"MULTI = {dict(list(multi_groups.items())[:15])!r}",
        "",
        f"## 4) 近似空列（非空值 < 2，共 {len(empty_cols)} 列，1.1remove_nacol 通常会自动清除）",
        f"# {empty_cols}",
        "",
    ]
    draft_txt = out_dir / "0_setup_draft.txt"
    draft_txt.write_text("\n".join(draft_lines), encoding="utf-8")

    print(f"  疑似唯一 ID 列  ：{id_candidates or '未自动识别（请人工核对 RENAME 映射到 ' + repr(configured_id) + '）'}")
    print(f"  猜测首个问题列  ：{first_question_guess!r}")
    print(f"  疑似元数据列    ：{len(meta_candidates)} 列")
    print(f"  近似空列(<2值)  ：{len(empty_cols)} 列")
    print(f"  疑似开放题      ：{len(qual_candidates)} 列")
    print(f"  疑似数值题      ：{len(numeric_candidates)} 列")
    print(f"  疑似多选题组    ：{len(multi_groups)} 组")
    print("-" * 50)
    print(f"  [OK] 完整列画像已导出：{profile_csv.relative_to(proj)}")
    print(f"  [OK] 配置草稿已导出  ：{draft_txt.relative_to(proj)}")
    print("下一步：对照两份文件填写 src/0.setup/，然后运行 survey check。")
    return {
        "n_rows": n_rows,
        "n_cols": n_cols,
        "id_candidates": id_candidates,
        "first_question_guess": first_question_guess,
        "qual_candidates": qual_candidates,
        "numeric_candidates": numeric_candidates,
        "multi_groups": multi_groups,
        "profile_csv": profile_csv,
        "draft_txt": draft_txt,
        "profile_df": profile_df,
    }


# ---------------------------------------------------------------------------
# 3. 开跑前体检
# ---------------------------------------------------------------------------
def check_project(project: str | Path = ".") -> int:
    """检查项目配置语法、参数类型、数据/母版文件存在性与常见踩坑，返回 0 表示通过、1 表示失败。"""
    proj = Path(project).expanduser().resolve()
    errors: list[str] = []
    warnings: list[str] = []
    oks: list[str] = []

    print(f"=== 问卷项目开跑前体检：{proj.name} ===")

    if sys.version_info < (3, 10):
        errors.append(f"Python 版本过低（当前 {sys.version.split()[0]}），要求 >= 3.10。")
    else:
        oks.append(f"Python 版本：{sys.version.split()[0]}")

    try:
        import helperfunction
        oks.append(f"已连接核心库 helperfunction：{Path(helperfunction.__file__).resolve().parent}")
    except Exception as exc:
        errors.append(f"导入 helperfunction 失败：{exc}")

    setup_dir = proj / "src" / "0.setup"
    if not setup_dir.is_dir():
        errors.append(f"未找到配置目录：{setup_dir}")
    loaded: dict[str, object] = {}
    if not errors:
        setup_files = sorted(p for p in setup_dir.glob("*.py") if not p.name.startswith("-"))
        for idx, cfg_path in enumerate(setup_files):
            try:
                loaded[cfg_path.name] = _load_py(cfg_path, f"_preflight_setup_{idx}")
            except Exception as exc:
                errors.append(f"配置文件加载失败 {cfg_path.relative_to(proj)}：{exc}")

        step_opt_path = proj / "step_options.py"
        if step_opt_path.is_file():
            try:
                loaded["step_options.py"] = _load_py(step_opt_path, "_preflight_step_options")
                oks.append("step_options.py 语法与加载正常")
            except Exception as exc:
                errors.append(f"step_options.py 加载失败：{exc}")
        else:
            warnings.append("根目录未找到 step_options.py，各步骤将使用内置默认值。")

    fp = loaded.get("0_0filepath.py")
    if fp is not None:
        raw_path = _resolve_data_file(proj, getattr(fp, "RAW_FILE", None))
        if raw_path is None:
            errors.append("0_0filepath.py 未填写 RAW_FILE。")
        elif not raw_path.is_file():
            errors.append(f"原始数据文件不存在：{raw_path}")
        elif raw_path.stat().st_size == 0:
            errors.append(f"原始数据文件为空：{raw_path}")
        else:
            oks.append(f"原始数据已就绪：{raw_path.name} ({_format_size(raw_path.stat().st_size)})")

        fp_src = (setup_dir / "0_0filepath.py").read_text(encoding="utf-8")
        if "date.today().year" in fp_src:
            warnings.append(
                "0_0filepath.py 中 YEAR 仍使用 date.today().year；正式分析建议固定为整数年份（如 2026）以防跨年重跑漂移。"
            )
        if not getattr(fp, "ID", None):
            errors.append("0_0filepath.py 中 ID 不能为空。")

    contact = loaded.get("0_1contact.py")
    if contact is not None:
        roster = getattr(contact, "CONTACT_ROSTER", None)
        resps = getattr(contact, "CONTACT_RESPONSES", None)
        if bool(roster) != bool(resps):
            warnings.append("0_1contact.py 中 CONTACT_ROSTER 与 CONTACT_RESPONSES 只填了一项，请确认是否需要配对。")
        for label, val in [("CONTACT_ROSTER", roster), ("CONTACT_RESPONSES", resps)]:
            p = _resolve_data_file(proj, val)
            if p is not None and not p.is_file():
                errors.append(f"0_1contact.py 的 {label} 文件不存在：{p}")

    pop = loaded.get("0_2population.py")
    if pop is not None:
        pop_file = getattr(pop, "POP_FILE", None)
        pop_cols = getattr(pop, "POP_COLUMNS", [])
        if pop_file:
            p = _resolve_data_file(proj, pop_file)
            if not p.is_file():
                errors.append(f"0_2population.py 的 POP_FILE 不存在：{p}")
            if not pop_cols:
                warnings.append("0_2population.py 填写了 POP_FILE，但 POP_COLUMNS 为空（不会并入任何名册字段）。")
        lookup_file = getattr(pop, "LOOKUP_FILE", None)
        if lookup_file:
            p = _resolve_data_file(proj, lookup_file)
            if not p.is_file():
                errors.append(f"0_2population.py 的 LOOKUP_FILE 不存在：{p}")

    hist = loaded.get("0_4history.py")
    if hist is not None:
        for label in ("HISTORY_FILE", "QA_MAP_FILE"):
            p = _resolve_data_file(proj, getattr(hist, label, None))
            if p is not None and not p.is_file():
                errors.append(f"0_4history.py 的 {label} 不存在：{p}")

    setup_type_rules = [
        ("0_1.1kept_col.py", {"KEEP": list, "EXCLUDE": list, "RENAME": dict, "PROTECTED": list}),
        ("0_1.2name_qual.py", {"QUAL_COLUMNS": list, "QUANT_COLUMNS": list, "QUAL_PATTERNS": list}),
        ("0_1.3recode_options.py", {"RECODE": dict, "RECODE_EXCLUDE": list, "COLUMN_RENAME": dict, "RECODE_BY_QUESTION": dict}),
        ("0_3.0setup_questions.py", {"MULTI": dict, "NUMERIC": list}),
        ("0_5.1nameOrder_sec.py", {"SECTIONS": dict}),
        ("0_7tableau.py", {"TEST_GROUPS": list, "PRACTICAL_GROUPS": list, "INCLUDE_GROUPS": list, "GROUP_LABELS": dict}),
        ("0_8viz.py", {"CHART_GROUPS": dict, "SIG_CHARTS_ONLY": list}),
    ]
    for fname, rules in setup_type_rules:
        mod = loaded.get(fname)
        if mod is None:
            continue
        for attr, expected in rules.items():
            val = getattr(mod, attr, None)
            if val is not None and not isinstance(val, expected):
                errors.append(f"src/0.setup/{fname} 中 {attr} 类型应为 {expected.__name__}，当前为 {type(val).__name__}。")

    opts = loaded.get("step_options.py")
    if opts is not None:
        opt_rules = {
            "MUTATE_GROUP_RULES": list,
            "SPLIT_USAGE_RULES": list,
            "COMBINE_EXCLUSIVE": dict,
            "COMBINE_SUMS": dict,
            "DERIVED_ITEMS": dict,
            "POSITIVE_ANSWERS": dict,
            "YES_AS_QUESTION": bool,
            "REMOVE_SINGLE_DETAIL": bool,
            "REG_USE_RAW_LIKERT": bool,
            "REG_INCLUDE_DEMO": bool,
            "REG_SCALE_MAP": dict,
            "REG_REVERSE_ITEMS": list,
            "REG_INCLUDE_COLS": list,
            "REG_EXCLUDE_COLS": list,
            "REG_COMPOSITES": dict,
            "REG_KEEP_STANDALONE": list,
        }
        for attr, expected in opt_rules.items():
            val = getattr(opts, attr, None)
            if val is not None and not isinstance(val, expected):
                errors.append(f"step_options.py 中 {attr} 类型应为 {expected.__name__}，当前为 {type(val).__name__}。")

        for attr in ("PDF_TEMPLATE", "REFERENCE_PPTX"):
            val = getattr(opts, attr, None)
            if val:
                p = Path(val).expanduser()
                if not p.is_file():
                    errors.append(f"step_options.py 的 {attr} 文件不存在：{p}")

    if fp is not None:
        if getattr(fp, "REPORT_FORMATS", ()):
            nb_path = proj / "src" / "9pdf" / "9.1_2dynamic.ipynb"
            if nb_path.is_file() and "[Summarize the target population" in nb_path.read_text(encoding="utf-8"):
                warnings.append("已开启 REPORT_FORMATS，但 src/9pdf/9.1_2dynamic.ipynb 仍包含默认占位文字。")
        if getattr(fp, "SLIDES", False):
            nb_path = proj / "src" / "10ppt" / "10.1dynamic.ipynb"
            if nb_path.is_file() and "Replace with a verified finding" in nb_path.read_text(encoding="utf-8"):
                warnings.append("已开启 SLIDES=True，但 src/10ppt/10.1dynamic.ipynb 仍包含默认占位文字。")

    for nb_rel in ("src/9pdf/9.1_2dynamic.ipynb", "src/10ppt/10.1dynamic.ipynb"):
        nb_p = proj / nb_rel
        if nb_p.is_file():
            try:
                json.loads(nb_p.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"Notebook JSON 格式损坏 {nb_rel}：{exc}")

    for msg in oks:
        print(f"  [OK]   {msg}")
    for msg in warnings:
        print(f"  [WARN] {msg}")
    for msg in errors:
        print(f"  [FAIL] {msg}")

    print("-" * 50)
    if errors:
        print(f"体检未通过：{len(errors)} 项错误，{len(warnings)} 项提醒。请先修复 [FAIL] 项。")
        return 1
    if warnings:
        print(f"体检通过（含 {len(warnings)} 项提醒），可以继续运行流水线。")
        return 0
    print("体检全部通过，可以直接运行流水线！")
    return 0


# ---------------------------------------------------------------------------
# 4. 查看产出进度
# ---------------------------------------------------------------------------
def project_status(project: str | Path = ".") -> int:
    """列出当前项目 data/ 与 output/ 的产出文件及下一步建议。"""
    proj = Path(project).expanduser().resolve()
    print(f"=== 项目产出进度：{proj.name} ===")
    for folder_name in ("data", "output"):
        folder = proj / folder_name
        print(f"\n[{folder_name}/]")
        if not folder.is_dir():
            print("  (目录不存在)")
            continue
        files = sorted(
            p for p in folder.rglob("*")
            if p.is_file() and p.name != ".gitkeep" and not p.name.startswith("._") and p.name != ".DS_Store"
        )
        if not files:
            print("  (暂无文件)")
            continue
        for p in files[:40]:
            st = p.stat()
            mtime = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
            print(f"  - {p.relative_to(folder).as_posix():<42} {_format_size(st.st_size):>9}   {mtime}")
        if len(files) > 40:
            print(f"  ... 共 {len(files)} 个文件（仅展示前 40 项）")

    tableau = proj / "output" / "7.1tableau.xlsx"
    reg_xlsx = proj / "output" / "12_student_regression_ready.xlsx"
    print("\n" + "-" * 50)
    if reg_xlsx.is_file():
        print("状态提示：已生成 output/12_student_regression_ready.xlsx，可直接横向合并至 Enrollment/Retention 表建模。")
    elif tableau.is_file():
        print("状态提示：已生成 output/7.1tableau.xlsx，可继续运行 survey run --through 8 或 survey reg-prep。")
    elif (proj / "output" / "0_raw_profile.csv").is_file():
        print("状态提示：已完成原始数据画像，建议完善 src/0.setup/ 后运行 survey check 与 survey run --through 1。")
    else:
        print("状态提示：项目刚初始化，建议放入原始数据后先运行 survey inspect。")
    return 0


# ---------------------------------------------------------------------------
# 5. Python 函数式调用流水线（免命令行参数拼接）
# ---------------------------------------------------------------------------
def list_steps() -> list[str]:
    """返回完整流水线步骤列表。"""
    from helperfunction.pipeline import STEPS
    return [s for s in STEPS if not s.startswith("12.")] + ["11qual/11.0note.txt（人工步骤）"] + [s for s in STEPS if s.startswith("12.")]


def run_pipeline(
    project: str | Path = ".",
    through: int = 11,
    dry_run: bool = False,
    only_reg_prep: bool = False,
):
    """在 Python 脚本或 Jupyter Notebook 中直接运行项目流水线。"""
    from helperfunction.pipeline import main as pipeline_main

    proj = Path(project).expanduser().resolve()
    argv = []
    if only_reg_prep:
        argv.append("--only-reg-prep")
    else:
        argv.extend(["--through", str(int(through))])
    if dry_run:
        argv.append("--dry-run")

    old_argv = sys.argv[:]
    try:
        sys.argv = ["survey", *argv]
        pipeline_main(proj)
    finally:
        sys.argv = old_argv


def run_reg_prep(project: str | Path = ".", dry_run: bool = False):
    """快捷函数：跳过前 11 步，直接执行第 12 步学生级回归准备。"""
    return run_pipeline(project=project, dry_run=dry_run, only_reg_prep=True)


# ---------------------------------------------------------------------------
# 6. 10 秒一键体验：纯合成 60 人模拟问卷 + 名册（免真实数据端到端跑通）
# ---------------------------------------------------------------------------
def run_demo(
    dest: str | Path = "./demo_survey_run",
    n_students: int = 60,
    seed: int = 2026,
    run_stages: bool = True,
) -> Path:
    """生成纯合成模拟问卷与名册并跑通第 1–7 步（含 Wilson 95% 区间与 Fisher 回退）+ 第 12 步回归降维。

    参数：
    - dest: 演示项目输出目录（若已存在将自动中止以免误覆盖）
    - n_students: 合成学生人数（默认 60 人，含小样本亚组以演示掩码与 Fisher 回退）
    - seed: 随机种子（确保可完全复现）
    - run_stages: True 时自动执行 inspect → check → run(--through 7) → reg-prep
    """
    import numpy as np
    import pandas as pd

    target = Path(dest).expanduser().resolve()
    project_name = target.name
    parent_dir = target.parent
    project = new_project(name=project_name, year=2026, dest=parent_dir)

    rng = np.random.default_rng(seed)
    n = int(n_students)

    # 1) 生成纯合成名册（含 4 名 Non-Matriculant 小样本亚组以触发 MASK_N=5 与 Fisher 精确检验）
    ppids = [f"{1001 + i:06d}" for i in range(n)]
    emails = [f"student{1001 + i:04d}@university.edu" for i in range(n)]

    n_nm = min(4, max(2, n // 15))
    rem = n - n_nm
    classes = list(rng.choice(["FR", "SO", "JR", "SR"], size=rem, p=[0.32, 0.26, 0.22, 0.20])) + ["NM"] * n_nm
    rng.shuffle(classes)
    genders = rng.choice(["F", "M"], size=n, p=[0.54, 0.46])
    res_comm = rng.choice(["R", "C"], size=n, p=[0.62, 0.38])

    roster_df = pd.DataFrame({
        "Institution email": emails,
        "Class level": classes,
        "Gender": genders,
        "Residency": res_comm,
    })
    roster_path = project / "data" / "roster.xlsx"
    roster_df.to_excel(roster_path, index=False)

    # 2) 生成两因子潜变量，使第 12 步 PCA / Cronbach alpha / 相关性矩阵具有清晰结构
    f_acad = rng.normal(0.0, 1.0, size=n) + np.where(res_comm == "R", 0.35, -0.25)
    f_belong = rng.normal(0.0, 1.0, size=n) + np.where(res_comm == "R", 0.65, -0.55)

    def _to_likert5(latent, labels):
        z = latent + rng.normal(0.0, 0.45, size=n)
        bins = np.digitize(z, [-1.2, -0.35, 0.35, 1.15])
        return [labels[int(b)] for b in bins]

    sat_labels = ["Very Dissatisfied", "Dissatisfied", "Neutral", "Satisfied", "Very Satisfied"]
    agree_labels = ["Strongly Disagree", "Disagree", "Neutral", "Agree", "Strongly Agree"]

    q_advising = _to_likert5(f_acad, sat_labels)
    q_faculty = _to_likert5(f_acad + 0.15, sat_labels)
    q_courses = _to_likert5(f_acad - 0.10, sat_labels)

    q_belong = _to_likert5(f_belong, agree_labels)
    q_peers = _to_likert5(f_belong + 0.10, agree_labels)
    q_welcome = _to_likert5(f_belong - 0.05, agree_labels)

    # 多选题（Alchemer 风格 "选项:题干"）
    club_art = np.where(rng.random(n) < 0.38, "Art", None)
    club_sports = np.where(rng.random(n) < (0.52 * (res_comm == "R") + 0.22 * (res_comm == "C")), "Sports", None)
    club_vol = np.where(rng.random(n) < 0.44, "Volunteering", None)

    # 连续数值题
    study_hours = np.clip(np.round(14 + 3.2 * f_acad + rng.normal(0, 2.5, size=n)), 3, 35).astype(int)

    # 开放题（定性评论，部分留空）
    sample_comments = [
        "Academic advising sessions were clear and helped me plan my degree roadmap.",
        "More evening tutoring hours and quiet study rooms in the library would help commuters.",
        "Faculty members are approachable and provide timely feedback on coursework.",
        "Weekend campus events make it easier to meet peers and feel connected.",
        "Parking availability near academic buildings could be improved for commuter students.",
        "Orientation workshops gave me a strong start to the semester.",
    ]
    open_feedback = [
        sample_comments[i % len(sample_comments)] if rng.random() < 0.72 else None
        for i in range(n)
    ]

    raw_df = pd.DataFrame({
        "Response ID": ppids,
        "Student Email": emails,
        "Advising satisfaction": q_advising,
        "Faculty support satisfaction": q_faculty,
        "Course quality satisfaction": q_courses,
        "Sense of campus belonging": q_belong,
        "Peer connection on campus": q_peers,
        "Campus feels welcoming": q_welcome,
        "Art:Campus clubs": club_art,
        "Sports:Campus clubs": club_sports,
        "Volunteering:Campus clubs": club_vol,
        "Weekly study hours": study_hours,
        "Open feedback": open_feedback,
    })
    raw_path = project / "data" / "raw.xlsx"
    raw_df.to_excel(raw_path, index=False)

    # 3) 预填可直接跑通的 src/0.setup/* 与 step_options.py
    setup = project / "src" / "0.setup"

    (setup / "0_0filepath.py").write_text(
        """from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
RAW_FILE = "raw.xlsx"
SHEET = 0
SURVEY_NAME = PROJECT.name
YEAR = 2026
ID = "ppid"

CHARTS = False
REPORT_FORMATS = ()
SLIDES = False
REG_PREP = True
""",
        encoding="utf-8",
    )

    (setup / "0_1.1kept_col.py").write_text(
        """FIRST_QUESTION = "Advising satisfaction"
KEEP = ["Response ID", "Student Email"]
EXCLUDE = []
RENAME = {"Response ID": "ppid", "Student Email": "email"}
PROTECTED = ["email"]
from helperfunction import MIN_ROW_VALUES, MIN_COL_VALUES
""",
        encoding="utf-8",
    )

    (setup / "0_1.2name_qual.py").write_text(
        """QUAL_COLUMNS = ["Open feedback"]
QUANT_COLUMNS = []
QUAL_PATTERNS = []
from helperfunction import MAX_ANSWER_LENGTH
""",
        encoding="utf-8",
    )

    (setup / "0_1.3recode_options.py").write_text(
        """from helperfunction import USE_DEFAULT_RECODE

RECODE = {}
RECODE_EXCLUDE = []
COLUMN_RENAME = {}
LOGIC_PATTERNS = []
RECODE_PROFILE = "example_student_satisfaction"
RECODE_BY_QUESTION = {}
""",
        encoding="utf-8",
    )

    (setup / "0_2population.py").write_text(
        """POP_FILE = "roster.xlsx"
POP_KEY = "email"
SURVEY_KEY = "email"
EMAIL_KEY = True
POP_RENAME = {
    "Institution email": "email",
    "Class level": "class",
    "Gender": "gender",
    "Residency": "res_comm",
}
POP_COLUMNS = ["class", "gender", "res_comm"]
POP_VALUES = {}
LOOKUP_FILE = None
LOOKUP_KEY = "curriculum"
GROUP_COLUMNS = []
SKIP_QUESTIONS = ["email"]
from helperfunction import USE_POP_DEFAULTS
POP_DERIVED = {}
""",
        encoding="utf-8",
    )

    (setup / "0_3.0setup_questions.py").write_text(
        """MULTI = {
    "Campus clubs": ["Art:Campus clubs", "Sports:Campus clubs", "Volunteering:Campus clubs"],
}
MULTI_LABEL = False
from helperfunction import FILL_UNCHECKED, AUTO_OPTIONS, DEDUP_KEEP
NUMERIC = ["Weekly study hours"]
""",
        encoding="utf-8",
    )

    (setup / "0_5.1nameOrder_sec.py").write_text(
        """from helperfunction import ANSWER_ORDER, GROUP_ORDER, SUBANSWER_ORDER
SECTIONS = {
    "1.Academic Support": ["advising", "faculty", "course", "study"],
    "2.Campus Belonging": ["belonging", "peer", "welcoming", "clubs"],
}
""",
        encoding="utf-8",
    )

    (setup / "0_7tableau.py").write_text(
        """from helperfunction import MASK_N, WILSON_UNSTABLE_PP, USE_FISHER_FALLBACK

TEST_GROUPS = ["Res Comm", "Class"]
PRACTICAL_GROUPS = ["Res Comm", "Class"]
INCLUDE_GROUPS = []
GROUP_LABELS = {"Res Comm": "Residency", "Class": "Class Level"}
""",
        encoding="utf-8",
    )

    opts_path = project / "step_options.py"
    opts_txt = opts_path.read_text(encoding="utf-8")
    opts_txt = opts_txt.replace(
        "REG_COMPOSITES = {}",
        """REG_COMPOSITES = {
    "dim_academic_support": [
        "Advising satisfaction",
        "Faculty support satisfaction",
        "Course quality satisfaction",
    ],
    "dim_campus_belonging": [
        "Sense of campus belonging",
        "Peer connection on campus",
        "Campus feels welcoming",
    ],
}""",
    )
    opts_path.write_text(opts_txt, encoding="utf-8")

    print(f"\n=== 已生成纯合成 60 人模拟演示项目：{project} ===")
    print("  [OK]   data/raw.xlsx (60 名合成学生：6 个李克特量表题 + 1 组多选题 + 1 个数值题 + 1 个开放题)")
    print("  [OK]   data/roster.xlsx (合成学生名册：含小样本亚组以验证 MASK_N=5 与 Fisher 回退)")

    if run_stages:
        inspect_raw(project)
        rc = check_project(project)
        if rc != 0:
            raise RuntimeError("Demo 体检未通过，请检查上方输出。")
        run_pipeline(project, through=7)
        run_reg_prep(project)
        print("\n=== 10 秒快速体验已完成！核心产出如下 ===")
        print(f"  - 原始列画像与草稿  : {project / 'output' / '0_raw_profile.csv'}")
        print(f"  - Tableau 统计宽表  : {project / 'output' / '7.1tableau.xlsx'} (含 Wilson 95% 区间 + Fisher 回退)")
        print(f"  - 降维与信度诊断指南: {project / 'output' / '12_reg_prep_guide.txt'}")
        print(f"  - 学生级回归宽表    : {project / 'output' / '12_student_regression_ready.xlsx'}")
        print(f"  - 学生级回归 CSV    : {project / 'output' / '12_student_features.csv'}")

    return project
