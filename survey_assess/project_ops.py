"""项目级高阶操作：创建新项目、原始问卷画像、开跑前体检、状态查询与流水线执行。

供 `survey` 命令行工具、项目内轻量 `run.py`，以及在 Jupyter / 脚本中直接 `import survey_assess as sa` 调用。
"""
import ast
import builtins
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

# --template 规则继承白名单：仅同步纯问卷规则文件与 step_options.py，
# 绝不覆写 0_0filepath.py / 0_1contact.py / 0_2population.py / 0_4history.py / run.py 等骨架与年度路径文件。
_INHERIT_RULE_FILES = (
    "src/0.setup/0_1.1kept_col.py",
    "src/0.setup/0_1.2name_qual.py",
    "src/0.setup/0_1.3recode_options.py",
    "src/0.setup/0_3.0setup_questions.py",
    "src/0.setup/0_5.1nameOrder_sec.py",
    "src/0.setup/0_6.2renameRegp_Q.py",
    "src/0.setup/0_7tableau.py",
    "src/0.setup/0_8viz.py",
    "step_options.py",
)
_OPTIONAL_EXISTING_PATH_VARS = {"PDF_TEMPLATE", "REFERENCE_PPTX"}
_UPPER_VAR_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
_BUILTIN_NAMES = set(dir(builtins))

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
# 规则字典按变量名安全继承（AST 静态解析，不执行旧项目代码）
# ---------------------------------------------------------------------------
def _extract_top_level_vars(tree: ast.Module) -> dict[str, tuple[ast.AST, ast.AST]]:
    """提取模块顶层的大写配置变量：{var_name: (stmt_node, value_node)}。"""
    found: dict[str, tuple[ast.AST, ast.AST]] = {}
    for stmt in tree.body:
        if getattr(stmt, "col_offset", 0) != 0:
            continue
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            name = stmt.targets[0].id
            if _UPPER_VAR_RE.match(name):
                found[name] = (stmt, stmt.value)
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            name = stmt.target.id
            if _UPPER_VAR_RE.match(name):
                found[name] = (stmt, stmt.value)
    return found


def _extract_imported_names(tree: ast.Module) -> set[str]:
    """收集模块中导入的顶层名称（用于判断非字面量表达式如 lambda 是否自包含）。"""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name != "*":
                    names.add(alias.asname or alias.name)
    return names


def _find_free_names(expr: ast.AST, allowed_globals: set[str]) -> set[str]:
    """找出表达式中引用的外部自由变量名（排除 lambda 参数、推导式局部变量、内置名和已导入名）。"""
    bound: set[str] = set()
    loaded: set[str] = set()

    def _collect_target_names(target: ast.AST) -> set[str]:
        out: set[str] = set()
        for n in ast.walk(target):
            if isinstance(n, ast.Name):
                out.add(n.id)
        return out

    def _visit(node: ast.AST, local_bound: set[str]):
        if isinstance(node, ast.Lambda):
            args = node.args
            lam_bound = set(local_bound)
            for a in (*args.posonlyargs, *args.args, *args.kwonlyargs):
                lam_bound.add(a.arg)
            if args.vararg:
                lam_bound.add(args.vararg.arg)
            if args.kwarg:
                lam_bound.add(args.kwarg.arg)
            for d in (*args.defaults, *(d for d in args.kw_defaults if d is not None)):
                _visit(d, local_bound)
            _visit(node.body, lam_bound)
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            comp_bound = set(local_bound)
            for gen in node.generators:
                _visit(gen.iter, comp_bound)
                comp_bound |= _collect_target_names(gen.target)
                for cond in gen.ifs:
                    _visit(cond, comp_bound)
            if isinstance(node, ast.DictComp):
                _visit(node.key, comp_bound)
                _visit(node.value, comp_bound)
            else:
                _visit(node.elt, comp_bound)
            return
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id not in local_bound:
                loaded.add(node.id)
            return
        for child in ast.iter_child_nodes(node):
            _visit(child, local_bound)

    _visit(expr, bound)
    return loaded - _BUILTIN_NAMES - allowed_globals


def _detect_mutated_vars(tree: ast.Module) -> set[str]:
    """检测形如 RECODE.update(...) 或 RECODE[...] = ... 的顶层就地修改，便于提示人工复核。"""
    mutated: set[str] = set()
    for stmt in tree.body:
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            func = stmt.value.func
            if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
                if _UPPER_VAR_RE.match(func.value.id):
                    mutated.add(func.value.id)
        elif isinstance(stmt, (ast.Assign, ast.AugAssign)):
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            for t in targets:
                if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name):
                    if _UPPER_VAR_RE.match(t.value.id):
                        mutated.add(t.value.id)
    return mutated


def _try_literal_eval(node: ast.AST) -> tuple[bool, object]:
    try:
        return True, ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return False, None


def _inherit_single_rule_file(old_path: Path, new_path: Path, rel_label: str) -> dict:
    """将旧项目规则文件中与新版同名的配置变量安全合并进新文件（保留新文件全部注释与新增默认项）。"""
    result = {
        "inherited": [],
        "skipped_legacy": [],
        "warnings": [],
    }
    if not old_path.is_file() or not new_path.is_file():
        return result

    old_text = old_path.read_text(encoding="utf-8")
    new_text = new_path.read_text(encoding="utf-8")
    try:
        old_tree = ast.parse(old_text, filename=str(old_path))
    except SyntaxError as exc:
        result["warnings"].append(f"{rel_label} 在旧项目中存在语法错误（第 {exc.lineno} 行），已跳过自动继承。")
        return result

    new_tree = ast.parse(new_text, filename=str(new_path))
    old_vars = _extract_top_level_vars(old_tree)
    new_vars = _extract_top_level_vars(new_tree)
    new_imports = _extract_imported_names(new_tree)
    mutated_vars = _detect_mutated_vars(old_tree)

    old_lines = old_text.splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)

    replacements: list[tuple[int, int, str, str]] = []  # (start_line, end_line, var_name, new_block)

    for var_name, (old_stmt, old_val_node) in old_vars.items():
        if var_name not in new_vars:
            result["skipped_legacy"].append(var_name)
            continue

        new_stmt, new_val_node = new_vars[var_name]
        old_is_lit, old_val = _try_literal_eval(old_val_node)
        new_is_lit, new_val = _try_literal_eval(new_val_node)

        if old_is_lit and new_is_lit:
            if old_val == new_val:
                continue
            # 避免用旧项目的空值覆盖新版非空默认值（布尔开关除外）
            if not isinstance(old_val, bool) and old_val in (None, "", [], {}, ()) and new_val not in (None, "", [], {}, ()):
                continue
            # 对机构母版路径类变量，若旧路径在当前电脑已不存在则跳过并提醒
            if var_name in _OPTIONAL_EXISTING_PATH_VARS and isinstance(old_val, str) and old_val.strip():
                if not Path(old_val).expanduser().is_file():
                    result["warnings"].append(
                        f"{rel_label} 的 {var_name} 指向不存在的路径（{old_val}），已保留默认值 None。"
                    )
                    continue
        else:
            # 非字面量表达式（如 DERIVED_ITEMS 中的 lambda）：确认无未定义外部依赖才安全迁移
            allowed = new_imports | set(new_vars.keys())
            free_names = _find_free_names(old_val_node, allowed)
            if free_names:
                names_str = ", ".join(sorted(free_names))
                result["warnings"].append(
                    f"{rel_label} 的 {var_name} 引用了旧文件自定义变量（{names_str}），为防报错已跳过，请按需手动复制。"
                )
                continue

        old_block = "".join(old_lines[old_stmt.lineno - 1 : old_stmt.end_lineno])
        if old_block and not old_block.endswith("\n"):
            old_block += "\n"
        replacements.append((new_stmt.lineno, new_stmt.end_lineno, var_name, old_block))

        if var_name in mutated_vars:
            result["warnings"].append(
                f"{rel_label} 在旧项目中对 {var_name} 有额外 .update()/下标修改，已继承主定义，请手动复核动态修改部分。"
            )

    if replacements:
        # 从文件底部向上替换，避免行号偏移
        replacements.sort(key=lambda item: item[0], reverse=True)
        updated_lines = list(new_lines)
        for start_line, end_line, var_name, block in replacements:
            updated_lines[start_line - 1 : end_line] = [block]
            result["inherited"].append(var_name)
        result["inherited"].reverse()
        updated_text = "".join(updated_lines)
        # 写入前先校验合并后的语法
        ast.parse(updated_text, filename=str(new_path))
        new_path.write_text(updated_text, encoding="utf-8")

    return result


def _inherit_rules_from_project(src_tpl: Path, target: Path) -> dict:
    """从往年项目按白名单安全继承规则字典，并输出清晰报告。"""
    inherited_by_file: dict[str, list[str]] = {}
    skipped_legacy: list[str] = []
    warnings: list[str] = []
    infos: list[str] = []

    for rel in _INHERIT_RULE_FILES:
        old_p = src_tpl / rel
        new_p = target / rel
        res = _inherit_single_rule_file(old_p, new_p, rel)
        if res["inherited"]:
            inherited_by_file[rel] = res["inherited"]
        for name in res["skipped_legacy"]:
            skipped_legacy.append(f"{rel}:{name}")
        warnings.extend(res["warnings"])

    # 只读提示：如果旧项目自定义了非默认 ID（不自动覆盖 0_0filepath.py，但贴心提醒）
    old_fp = src_tpl / "src" / "0.setup" / "0_0filepath.py"
    if old_fp.is_file():
        try:
            old_fp_tree = ast.parse(old_fp.read_text(encoding="utf-8"))
            old_fp_vars = _extract_top_level_vars(old_fp_tree)
            if "ID" in old_fp_vars:
                ok, old_id = _try_literal_eval(old_fp_vars["ID"][1])
                if ok and isinstance(old_id, str) and old_id and old_id != "ppid":
                    infos.append(f"旧项目 0_0filepath.py 使用了自定义 ID = {old_id!r}；新项目保留默认 'ppid'，如需沿用请手动修改。")
        except SyntaxError:
            pass

    # 只读提示：如果旧项目存在本地单步覆写脚本（src/ 下非 0.setup / 9pdf / 10ppt / 11qual 的 .py）
    old_src = src_tpl / "src"
    if old_src.is_dir():
        standard_dirs = {"0.setup", "9pdf", "10ppt", "11qual"}
        custom_overrides = sorted(
            p.relative_to(src_tpl).as_posix()
            for p in old_src.rglob("*.py")
            if p.relative_to(old_src).parts[0] not in standard_dirs and not p.name.startswith("._")
        )
        if custom_overrides:
            preview = ", ".join(custom_overrides[:5])
            suffix = f" 等共 {len(custom_overrides)} 个" if len(custom_overrides) > 5 else ""
            infos.append(f"旧项目包含本地单步覆写脚本（{preview}{suffix}），未自动复制；如需沿用请人工核对后手动拷入。")

    return {
        "inherited_by_file": inherited_by_file,
        "skipped_legacy": skipped_legacy,
        "warnings": warnings,
        "infos": infos,
    }


# ---------------------------------------------------------------------------
# 1. 创建新项目（新骨架 + 可选安全规则继承）
# ---------------------------------------------------------------------------
def new_project(
    name: str,
    raw: str | Path | None = None,
    year: int | None = None,
    dest: str | Path = ".",
    template_dir: str | Path | None = None,
    population: str | Path | None = None,
    history: str | Path | None = None,
) -> Path:
    """基于内置最新版模板创建干净的新问卷项目；可选通过 template_dir 从往年项目安全继承规则字典。

    设计原则（骨架与规则解耦）：
    - 始终使用当前 survey-assess 包内置的最新模板创建项目骨架（保证 0_0filepath.py、run.py、
      step_options.py 参数结构与文档 100% 对齐，绝不引入老版本缺字段或旧路径）。
    - 当传入 template_dir 时，仅按白名单解析往年项目的规则文件（0_1.1 / 0_1.2 / 0_1.3 / 0_3.0 /
      0_5.1 / 0_6.2 / 0_7 / 0_8 与 step_options.py），将同名且已配置的字典/列表参数注入新项目，
      自动忽略旧项目里不对齐或已废弃的变量。

    参数：
    - name: 新项目文件夹名（如 "2026_student_survey"）
    - raw: 可选，原始问卷数据路径（.xlsx / .csv），自动复制到 data/ 并更新 RAW_FILE
    - year: 可选，调查年份整数（默认从项目名提取四位年份，否则取当年）
    - dest: 目标父目录（默认当前工作目录）
    - template_dir: 可选，往年同类项目根目录，用于按白名单安全继承规则字典
    """
    if any(sep in name for sep in ("/", "\\")) or name in (".", ".."):
        raise ValueError(f"项目名不能包含路径分隔符：{name}")

    builtin_tpl = get_template_dir()

    src_rules_dir = None
    if template_dir:
        src_rules_dir = Path(template_dir).expanduser().resolve()
        if not src_rules_dir.is_dir():
            raise FileNotFoundError(f"--template 指定的项目目录不存在：{src_rules_dir}")
        if not ((src_rules_dir / "src" / "0.setup").is_dir() or (src_rules_dir / "step_options.py").is_file()):
            raise ValueError(
                f"--template 目录未找到 src/0.setup/ 或 step_options.py，请传入往年问卷项目根目录：{src_rules_dir}"
            )

    parent_dir = Path(dest).expanduser().resolve()
    parent_dir.mkdir(parents=True, exist_ok=True)
    target = parent_dir / name
    if target.exists():
        raise FileExistsError(f"目标目录已存在，为避免覆盖已中止：{target}")
    if src_rules_dir is not None and (target == src_rules_dir or src_rules_dir in target.parents):
        raise ValueError(f"新项目不能创建在模板目录内部，请使用 --dest 指定外部目录：{target}")

    raw_src = None
    if raw:
        raw_src = Path(raw).expanduser().resolve()
        if not raw_src.is_file():
            raise FileNotFoundError(f"--raw 指定的文件不存在：{raw_src}")

    pop_src = None
    if population:
        pop_src = Path(population).expanduser().resolve()
        if not pop_src.is_file():
            raise FileNotFoundError(f"--population 指定的文件不存在：{pop_src}")

    hist_src = None
    if history:
        hist_src = Path(history).expanduser().resolve()
        if not hist_src.is_file():
            raise FileNotFoundError(f"--history 指定的文件不存在：{hist_src}")

    year_val = _infer_year(name, year)

    def _ignore_filter(src_dir: str, names: list[str]) -> set[str]:
        src_path = Path(src_dir)
        ignored = set()
        for item in names:
            if item in _IGNORE_DIR_NAMES or item in _IGNORE_FILE_NAMES:
                ignored.add(item)
            elif item.startswith("._") or item.startswith("~$") or item.endswith(".pyc"):
                ignored.add(item)
            elif src_path in (builtin_tpl / "data", builtin_tpl / "output") and item != ".gitkeep":
                ignored.add(item)
        return ignored

    # 1) 始终基于内置最新模板生成干净骨架
    shutil.copytree(builtin_tpl, target, ignore=_ignore_filter)
    (target / "data").mkdir(exist_ok=True)
    (target / "output").mkdir(exist_ok=True)
    if not (target / "data" / ".gitkeep").exists():
        (target / "data" / ".gitkeep").write_text("", encoding="utf-8")
    if not (target / "output" / ".gitkeep").exists():
        (target / "output" / ".gitkeep").write_text("", encoding="utf-8")

    # 2) 锁定 YEAR 整数，并按需复制原始导出文件与更新 RAW_FILE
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

    # 2b) 按需复制人口名册 (--population) 与历史表 (--history) 并更新对应配置文件
    copied_names = {raw_src.name.lower()} if raw_src is not None else set()
    pop_dst_name = None
    if pop_src is not None:
        pop_dst_name = pop_src.name
        if pop_dst_name.lower() in copied_names or re.match(r"^\d+\.\d+", pop_dst_name):
            pop_dst_name = f"population_{pop_dst_name}"
        shutil.copy2(pop_src, target / "data" / pop_dst_name)
        copied_names.add(pop_dst_name.lower())
        pop_cfg_path = target / "src" / "0.setup" / "0_2population.py"
        if pop_cfg_path.is_file():
            pop_cfg_txt = pop_cfg_path.read_text(encoding="utf-8")
            pop_cfg_txt = re.sub(
                r"^POP_FILE\s*=.*$",
                f"POP_FILE = {pop_dst_name!r}             # 已通过 --population 导入",
                pop_cfg_txt,
                flags=re.MULTILINE,
            )
            pop_cfg_path.write_text(pop_cfg_txt, encoding="utf-8")

    hist_dst_name = None
    if hist_src is not None:
        hist_dst_name = hist_src.name
        # 若用户直接传入去年 data/4.3merged.csv 等流水线产物名，自动加 history_ 前缀防止 Step 4.3 覆盖原输入
        if hist_dst_name.lower() in copied_names or re.match(r"^\d+\.\d+", hist_dst_name):
            hist_dst_name = f"history_{hist_dst_name}"
        shutil.copy2(hist_src, target / "data" / hist_dst_name)
        copied_names.add(hist_dst_name.lower())
        hist_cfg_path = target / "src" / "0.setup" / "0_4history.py"
        if hist_cfg_path.is_file():
            hist_cfg_txt = hist_cfg_path.read_text(encoding="utf-8")
            hist_cfg_txt = re.sub(
                r"^HISTORY_FILE\s*=.*$",
                f"HISTORY_FILE = {hist_dst_name!r}         # 已通过 --history 导入",
                hist_cfg_txt,
                flags=re.MULTILINE,
            )
            hist_cfg_path.write_text(hist_cfg_txt, encoding="utf-8")

    # 3) 若指定了 --template，仅按白名单继承规则字典与 step_options 参数
    inherit_report = None
    if src_rules_dir is not None:
        inherit_report = _inherit_rules_from_project(src_rules_dir, target)

    print(f"=== 已创建新问卷项目：{target} ===")
    print(f"  [OK]   已锁定调查年份 YEAR = {year_val}")
    if raw_src is not None:
        print(f"  [OK]   已复制原始数据至 data/{raw_src.name} 并更新 RAW_FILE")
    else:
        print("  [NEXT] 请将原始导出文件放入新项目的 data/ 目录，并核对 src/0.setup/0_0filepath.py 的 RAW_FILE")
    if pop_dst_name is not None:
        print(f"  [OK]   已复制人口名册至 data/{pop_dst_name} 并更新 0_2population.py 的 POP_FILE")
    else:
        print("  [INFO] 0_2population.py 默认 POP_FILE = 'auto'（后续直接拖入 data/population_*.xlsx 即可自动识别，无名册则自动跳过）")
    if hist_dst_name is not None:
        print(f"  [OK]   已复制历史汇总表至 data/{hist_dst_name} 并更新 0_4history.py 的 HISTORY_FILE")
    else:
        print("  [INFO] 0_4history.py 默认 HISTORY_FILE = 'auto'（后续直接拖入 data/history_*.csv 即可自动识别，无历史则自动跳过）")

    if inherit_report is not None:
        print(f"  [OK]   已使用最新包骨架，并从 {src_rules_dir.name} 安全继承规则字典（未覆写 0_0filepath.py 与年度路径文件）")
        if inherit_report["inherited_by_file"]:
            for rel, var_list in inherit_report["inherited_by_file"].items():
                print(f"         - {rel}：{', '.join(var_list)}")
        else:
            print("         - 未检测到与新版对齐的非空规则变量（若为极早期旧项目，请参考 README 手动迁移字典）")
        if inherit_report["skipped_legacy"]:
            preview = ", ".join(inherit_report["skipped_legacy"][:8])
            more = f" 等共 {len(inherit_report['skipped_legacy'])} 项" if len(inherit_report["skipped_legacy"]) > 8 else ""
            print(f"  [INFO] 已自动跳过旧项目中不对齐/已废弃的变量：{preview}{more}")
        for info_msg in inherit_report["infos"]:
            print(f"  [INFO] {info_msg}")
        for warn_msg in inherit_report["warnings"]:
            print(f"  [WARN] {warn_msg}")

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
    """只读扫描项目 data/ 下的 RAW_FILE，不修改任何原始数据。

    自动识别疑似唯一 ID 列、首题位置、开放题、数值题与多选题组（同时兼容 Alchemer
    的 "选项:题干" 与 Qualtrics 的 "题干 - 选项"），并导出：
    - output/0_raw_profile.csv : 全量列画像（非空率、唯一值数、最大字符长、样例值、建议角色）
    - output/0_setup_draft.txt : 可直接对照粘贴到 src/0.setup/ 的配置草稿

    示例：sa.inspect_raw("./2026_student_survey")
    """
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

    # 识别潜在多选题组：采用共同结尾模式兼容 Alchemer（含冒号选项如 "Friday: 5:00-9:00 p.m.:题干"）与 Qualtrics（"题干 - 选项"）
    from helperfunction import split_option_question_map
    raw_col_strs = [str(c).strip() for c in df.columns]
    colon_map = split_option_question_map(raw_col_strs)
    suffix_groups: dict[str, list[str]] = defaultdict(list)
    prefix_groups: dict[str, list[str]] = defaultdict(list)
    for col_str in raw_col_strs:
        if col_str in colon_map:
            left, right = colon_map[col_str]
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
    """开跑前全量体检（只读检查，不修改任何文件）。

    检查项包括：Python 版本、helperfunction 连通性、src/0.setup/ 与 step_options.py 语法与
    参数类型、RAW_FILE/名册/历史表/母版文件存在性、动态 YEAR 漂移预警、以及第 9/10 步
    Notebook 是否仍保留默认占位文字。
    返回 0 表示体检通过（允许含 WARN 提醒），返回 1 表示存在必须先修复的 FAIL 错误。
    """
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
        active_overrides = helperfunction.describe_active_local_overrides()
        if active_overrides:
            oks.append("已自动加载本地私有覆写（local_overrides/，已受 .gitignore 隔离）：" + "; ".join(active_overrides))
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

    raw_fname = getattr(fp, "RAW_FILE", None) if fp is not None else None
    hist = loaded.get("0_4history.py")
    hist_file_cfg = getattr(hist, "HISTORY_FILE", None) if hist is not None else None
    qa_map_cfg = getattr(hist, "QA_MAP_FILE", None) if hist is not None else None

    pop = loaded.get("0_2population.py")
    pop_file_cfg = getattr(pop, "POP_FILE", None) if pop is not None else None
    if pop is not None:
        pop_cols = getattr(pop, "POP_COLUMNS", [])
        auto_pop = bool(getattr(pop, "AUTO_DETECT_POP", True))
        if isinstance(pop_file_cfg, str) and pop_file_cfg.strip().lower() == "auto":
            try:
                from helperfunction import discover_auto_pop_file
                found_pop = discover_auto_pop_file(
                    proj,
                    raw_file=raw_fname,
                    exclude_files=(hist_file_cfg, qa_map_cfg, getattr(pop, "LOOKUP_FILE", None)),
                )
                if found_pop:
                    oks.append(f"0_2population.py (POP_FILE='auto') 自动发现名册：data/{found_pop}")
                else:
                    oks.append("0_2population.py (POP_FILE='auto')：data/ 暂未发现名册文件，运行时自动跳过")
            except ValueError as exc:
                errors.append(str(exc))
        elif pop_file_cfg:
            p = _resolve_data_file(proj, pop_file_cfg)
            if not p.is_file():
                errors.append(f"0_2population.py 的 POP_FILE 不存在：{p}")
            if not pop_cols:
                if auto_pop:
                    oks.append("0_2population.py 启用了 AUTO_DETECT_POP = True，运行时将自动识别名册中的 ppid 与常见人口分组列")
                else:
                    warnings.append("0_2population.py 填写了 POP_FILE，但 POP_COLUMNS 为空且关闭了 AUTO_DETECT_POP（不会并入任何名册字段）。")
            pop_key = str(getattr(pop, "POP_KEY", "") or "").strip().lower()
            survey_key = str(getattr(pop, "SURVEY_KEY", "") or "").strip().lower()
            email_key = bool(getattr(pop, "EMAIL_KEY", False))
            if email_key and (
                "ppid" in pop_key or "ppid" in survey_key or pop_key == "id" or survey_key == "id"
            ):
                warnings.append("0_2population.py 按 ppid/ID 合并名册时，建议设置 EMAIL_KEY = False。")
        gp_cols = getattr(pop, "GROUP_COLUMNS", [])
        if isinstance(gp_cols, str) and gp_cols.strip().lower() == "auto":
            oks.append("0_2population.py 已启用 GROUP_COLUMNS = 'auto'（Step 2.3 自动启用高置信问卷人口题并排除名册重复列）")
        lookup_file = getattr(pop, "LOOKUP_FILE", None)
        if lookup_file:
            p = _resolve_data_file(proj, lookup_file)
            if not p.is_file():
                errors.append(f"0_2population.py 的 LOOKUP_FILE 不存在：{p}")

    if hist is not None:
        if isinstance(hist_file_cfg, str) and hist_file_cfg.strip().lower() == "auto":
            try:
                from helperfunction import discover_auto_history_file
                found_hist = discover_auto_history_file(
                    proj,
                    raw_file=raw_fname,
                    exclude_files=(pop_file_cfg, qa_map_cfg),
                )
                if found_hist:
                    oks.append(f"0_4history.py (HISTORY_FILE='auto') 自动发现历史表：data/{found_hist}")
                else:
                    oks.append("0_4history.py (HISTORY_FILE='auto')：data/ 暂未发现历史文件，运行时自动跳过")
            except ValueError as exc:
                errors.append(str(exc))
        elif hist_file_cfg:
            p = _resolve_data_file(proj, hist_file_cfg)
            if p is not None and not p.is_file():
                errors.append(f"0_4history.py 的 HISTORY_FILE 文件不存在：{p}")
        if qa_map_cfg:
            p = _resolve_data_file(proj, qa_map_cfg)
            if p is not None and not p.is_file():
                errors.append(f"0_4history.py 的 QA_MAP_FILE 文件不存在：{p}")

    setup_type_rules = [
        ("0_1.1kept_col.py", {"KEEP": list, "EXCLUDE": list, "RENAME": dict, "PROTECTED": list}),
        ("0_1.2name_qual.py", {"QUAL_COLUMNS": list, "QUANT_COLUMNS": list, "QUAL_PATTERNS": list}),
        ("0_1.3recode_options.py", {"RECODE": dict, "RECODE_EXCLUDE": list, "COLUMN_RENAME": dict, "RECODE_BY_QUESTION": dict}),
        ("0_2population.py", {"POP_RENAME": dict, "POP_COLUMNS": list, "POP_VALUES": dict, "GROUP_COLUMNS": (list, str), "SKIP_QUESTIONS": list}),
        ("0_3.0setup_questions.py", {"MULTI": dict, "NUMERIC": list}),
        ("0_5.1nameOrder_sec.py", {"SECTIONS": dict}),
        ("0_7tableau.py", {"TEST_GROUPS": (list, str), "PRACTICAL_GROUPS": (list, str), "INCLUDE_GROUPS": list, "GROUP_LABELS": dict}),
        ("0_8viz.py", {"CHART_GROUPS": dict, "SIG_CHARTS_ONLY": (list, str), "SIGGROUP_DIR": str, "SIGGROUP_RULE": str}),
    ]
    for fname, rules in setup_type_rules:
        mod = loaded.get(fname)
        if mod is None:
            continue
        for attr, expected in rules.items():
            val = getattr(mod, attr, None)
            if val is not None and not isinstance(val, expected):
                exp_label = "/".join(t.__name__ for t in expected) if isinstance(expected, tuple) else expected.__name__
                errors.append(f"src/0.setup/{fname} 中 {attr} 类型应为 {exp_label}，当前为 {type(val).__name__}。")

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
    """列出当前项目 data/ 与 output/ 的产出文件、各阶段完成情况及下一步建议。"""
    proj = Path(project).expanduser().resolve()
    data_dir = proj / "data"
    out_dir = proj / "output"

    print(f"=== 项目产出进度：{proj.name} ===")
    for folder_name, folder in (("data", data_dir), ("output", out_dir)):
        print(f"\n[{folder_name}/]")
        if not folder.is_dir():
            print("  (目录不存在)")
            continue
        files = sorted(
            p for p in folder.rglob("*")
            if p.is_file()
            and p.name != ".gitkeep"
            and not p.name.startswith("._")
            and not p.name.startswith("~$")
            and p.name != ".DS_Store"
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

    # 识别各阶段核心产出
    has_inspect = (out_dir / "0_raw_profile.csv").is_file()
    has_s1 = (data_dir / "1.5clear_q.csv").is_file() or (data_dir / "1.2quan.csv").is_file()
    has_s3 = (data_dir / "3.6sum_pospct.xlsx").is_file() or (data_dir / "3.3full_pct.xlsx").is_file()
    has_s4 = (data_dir / "4.4full_pct.xlsx").is_file() or (data_dir / "4.3merged.csv").is_file()
    has_s7 = (out_dir / "7.1tableau.xlsx").is_file()

    stage8_data = sorted(
        p for p in data_dir.glob("8.*.xlsx")
        if p.is_file() and not p.name.startswith(("._", "~$"))
    ) if data_dir.is_dir() else []
    chart_pngs = sorted(
        p for p in out_dir.rglob("*.png")
        if p.is_file() and not p.name.startswith("._")
    ) if out_dir.is_dir() else []
    chart_docs = sorted(
        (
            p for p in out_dir.rglob("report_for_*.docx")
            if p.is_file() and not p.name.startswith(("._", "~$"))
        ),
        key=lambda p: (0 if p.name == "report_for_siggroup.docx" else 1, p.relative_to(out_dir).as_posix()),
    ) if out_dir.is_dir() else []
    has_s8_out = bool(chart_pngs or chart_docs)

    report_files = sorted(
        p for p in out_dir.iterdir()
        if p.is_file()
        and p.suffix.lower() in {".pdf", ".docx"}
        and not p.name.startswith(("._", "~$"))
    ) if out_dir.is_dir() else []
    ppt_files = sorted(
        p for p in out_dir.iterdir()
        if p.is_file()
        and p.suffix.lower() == ".pptx"
        and not p.name.startswith(("._", "~$"))
    ) if out_dir.is_dir() else []
    has_s12 = (out_dir / "12_student_regression_ready.xlsx").is_file()

    milestones = []
    if has_inspect:
        milestones.append("0画像 ✓")
    if has_s1:
        milestones.append("1拆洗 ✓")
    if has_s3:
        milestones.append("3统计 ✓")
    if has_s4:
        milestones.append("4历年 ✓")
    if has_s7:
        milestones.append("7Tableau ✓")
    if has_s8_out:
        milestones.append(f"8图册 ✓ ({len(chart_pngs)} PNG / {len(chart_docs)} Word)")
    elif stage8_data:
        milestones.append("8中间表(未出图)")
    if report_files:
        milestones.append(f"9报告 ✓ ({len(report_files)})")
    if ppt_files:
        milestones.append(f"10PPT ✓ ({len(ppt_files)})")
    if has_s12:
        milestones.append("12回归宽表 ✓")

    # 读取最近一次运行记录（动态识别摘要）+ 实时扫描全部 data/*_prep.xlsx 诊断表
    try:
        from helperfunction import load_last_run_audit, scan_prep_diagnostics
        last_audit = load_last_run_audit(proj)
        prep_items = scan_prep_diagnostics(proj)
    except Exception:
        last_audit = None
        prep_items = []

    if last_audit:
        st_lbl = "失败中断" if last_audit.get("status") == "failed" else "已完成"
        scope_lbl = "Step 12 (--only-reg-prep)" if last_audit.get("only_reg_prep") else f"--through {last_audit.get('through', '?')}"
        print(f"\n[最近一次运行动态识别摘要] ({last_audit.get('timestamp', '')} | {scope_lbl} | {st_lbl})")
        if last_audit.get("failed_step"):
            print(f"  ✗ 上次中断于：{last_audit['failed_step']} — {last_audit.get('error_msg', '')[:120]}")
        notes = last_audit.get("notes") or []
        if notes:
            for n in notes:
                icon = "⚠" if n.get("severity") == "warn" else ("💡" if n.get("severity") == "suggest" else "•")
                print(f"  {icon} [{n.get('stage', '')}] {n.get('title', '')}：{n.get('detail', '')}")
                extras = []
                if n.get("review_file"):
                    extras.append(f"核查：{n['review_file']}")
                if n.get("edit_where"):
                    extras.append(f"如需修改：{n['edit_where']}")
                if extras:
                    print(f"      └─ {' | '.join(extras)}")
        else:
            print("  (无动态自动识别记录)")

    if prep_items:
        attn = [x for x in prep_items if x["needs_attention"]]
        clean = [x for x in prep_items if not x["needs_attention"]]
        print("\n[重点核查清单 — data/*_prep.xlsx]")
        if attn:
            for item in attn:
                badges = []
                if item["n_err"]:
                    badges.append(f"✗ {item['n_err']} ERROR")
                if item["n_warn"]:
                    badges.append(f"⚠ {item['n_warn']} WARN")
                if item["unmapped_majors_n"]:
                    badges.append(f"⚠ {item['unmapped_majors_n']} 未映射专业")
                if item["n_suggest"]:
                    badges.append(f"💡 {item['n_suggest']} SUGGEST")
                print(f"  • 请打开 {item['rel_path']}  [{', '.join(badges)}] — {item['label']}")
                if item["top_flag"]:
                    short_sugg = item["top_suggestion"][:115] + ("..." if len(item["top_suggestion"]) > 115 else "")
                    print(f"      └─ 首条：{item['top_flag']}" + (f" -> {short_sugg}" if short_sugg else ""))
                print(f"      └─ 修改位置：{item['edit_where']}")
        if clean:
            ok_names = ", ".join(x["filename"] for x in clean)
            print(f"  ✓ 其余 {len(clean)} 份诊断表全部通过（0 ERROR / 0 WARN）：{ok_names}")

    print("\n" + "-" * 50)
    if milestones:
        print("已完成阶段：" + " | ".join(milestones))

    if has_s12:
        extra = "" if has_s8_out else "（如需分组图表与 Word 图册，也可运行 survey run --through 8）"
        print(
            "状态提示：已生成 output/12_student_regression_ready.xlsx，可直接横向合并至 Enrollment/Retention 表建模。"
            + extra
        )
    elif ppt_files:
        names = "、".join(p.name for p in ppt_files[:3])
        print(
            f"状态提示：已完成第 10 步 PPTX 渲染（{names}）。"
            "如需补充开放题质性解读，请在 src/11qual/11.1_1rawtx.txt 整理后回填第 9/10 步笔记本并重跑 survey run --through 10；"
            "如需学生级回归宽表，可运行 survey reg-prep。"
        )
    elif report_files:
        names = "、".join(p.name for p in report_files[:3])
        print(
            f"状态提示：已完成第 9 步正式报告渲染（{names}）。"
            "下一步可编辑 src/10ppt/10.1dynamic.ipynb（设 SLIDES = True）运行 survey run --through 10，或运行 survey reg-prep。"
        )
    elif has_s8_out:
        doc_preview = "、".join(p.relative_to(out_dir).as_posix() for p in chart_docs[:3])
        if len(chart_docs) > 3:
            doc_preview += f" 等 {len(chart_docs)} 份"
        doc_part = f"，Word 图册：{doc_preview}" if chart_docs else "（未检测到 Word 图册，可检查 0_8viz.py 中 CHART_DOC）"
        print(
            f"状态提示：已完成第 8 步分组图表导出（共 {len(chart_pngs)} 张 PNG{doc_part}）。"
            "下一步可核对图表后编辑 src/9pdf/9.1_2dynamic.ipynb（设 REPORT_FORMATS）运行 survey run --through 9，"
            "或运行 survey reg-prep 生成第 12 步回归宽表。"
        )
    elif stage8_data:
        names = "、".join(p.name for p in stage8_data[:3])
        print(
            f"状态提示：检测到 data/ 已有第 8 步中间表（{names}），但 output/ 中尚未生成 PNG 图表或 Word 图册。"
            "请检查第 8.2–8.6 步是否中途报错（或 0_8viz.py 的 CHART_GROUPS / SIG_CHARTS_ONLY 过滤为空），修复后重跑 survey run --through 8。"
        )
    elif has_s7:
        print("状态提示：已生成 output/7.1tableau.xlsx，可继续运行 survey run --through 8（分组图表与 Word 图册）或 survey reg-prep（第 12 步回归准备）。")
    elif has_s4:
        print("状态提示：已完成第 4 步历年对齐，可继续运行 survey run --through 7 生成 output/7.1tableau.xlsx。")
    elif has_s3:
        print("状态提示：已完成第 3 步百分比计算。如需接入往年数据请配置 src/0.setup/0_4history.py 后运行 survey run --through 4；否则可直接运行 survey run --through 7。")
    elif has_s1:
        print("状态提示：已完成第 1 步原始数据拆洗，核对 data/1.2qual.csv、1.2quan.csv 与 *_prep.xlsx 后可运行 survey run --through 3 或 --through 7。")
    elif has_inspect:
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
    """在 Python 脚本或 Jupyter Notebook 中直接驱动项目流水线。

    参数：
    - project: 项目文件夹路径（默认当前目录 "."）
    - through: 运行到第几阶段（1–12，常用 1=拆洗检查、7=Tableau 表、8=含图表、12=含回归准备）
    - dry_run: True 时仅打印本次执行计划及每步来源（内置共享 / 本地覆写），不实际运行
    - only_reg_prep: True 时跳过前 11 步，直接基于已生成的检查表运行第 12 步学生级回归准备

    示例：sa.run_pipeline("./2026_student_survey", through=7)
    """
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
