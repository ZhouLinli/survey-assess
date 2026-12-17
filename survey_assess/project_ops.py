"""High-level project operations: scaffold new projects, profile raw exports, preflight checks, status reports, and pipeline runs.

Used by the global `survey` CLI, project-level `run.py`, and direct Python imports (`import survey_assess as sa`).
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

# Allowlist for --template rule inheritance: sync only survey rule files and step_options.py.
# Never overwrite 0_0filepath.py, 0_1contact.py, 0_2population.py, 0_4history.py, or run.py.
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
    """Return the path to the built-in survey project template directory."""
    tpl = Path(__file__).resolve().parent / "templates" / "survey_analysis_template"
    if not tpl.is_dir():
        raise FileNotFoundError(f"Built-in template directory not found: {tpl}")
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
# Safe variable-level rule inheritance via AST static parsing (never executes legacy code)
# ---------------------------------------------------------------------------
def _extract_top_level_vars(tree: ast.Module) -> dict[str, tuple[ast.AST, ast.AST]]:
    """Extract top-level uppercase config variables: {var_name: (stmt_node, value_node)}."""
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
    """Collect top-level imported names to check whether non-literal expressions (e.g., lambdas) are self-contained."""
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
    """Find external free variable names referenced in an expression (excluding lambda params, comprehensions, builtins, and imports)."""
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
    """Detect top-level in-place mutations (e.g., RECODE.update(...) or RECODE[...] = ...) to flag for manual review."""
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
    """Safely merge matching config variables from a prior project into the new template file while preserving comments and new defaults."""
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
        result["warnings"].append(f"{rel_label} has a syntax error in the prior project (line {exc.lineno}); skipped auto-inheritance.")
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
            # Do not overwrite non-empty new defaults with empty legacy values (except booleans)
            if not isinstance(old_val, bool) and old_val in (None, "", [], {}, ()) and new_val not in (None, "", [], {}, ()):
                continue
            # For institutional master template path variables, skip and warn if the old path no longer exists on this machine
            if var_name in _OPTIONAL_EXISTING_PATH_VARS and isinstance(old_val, str) and old_val.strip():
                if not Path(old_val).expanduser().is_file():
                    result["warnings"].append(
                        f"{var_name} in {rel_label} points to a missing path ({old_val}); kept default None."
                    )
                    continue
        else:
            # Non-literal expressions (e.g., lambdas in DERIVED_ITEMS): migrate only if free of undefined external references
            allowed = new_imports | set(new_vars.keys())
            free_names = _find_free_names(old_val_node, allowed)
            if free_names:
                names_str = ", ".join(sorted(free_names))
                result["warnings"].append(
                    f"{var_name} in {rel_label} references custom legacy variable(s) ({names_str}); skipped for safety — copy manually if needed."
                )
                continue

        old_block = "".join(old_lines[old_stmt.lineno - 1 : old_stmt.end_lineno])
        if old_block and not old_block.endswith("\n"):
            old_block += "\n"
        replacements.append((new_stmt.lineno, new_stmt.end_lineno, var_name, old_block))

        if var_name in mutated_vars:
            result["warnings"].append(
                f"{rel_label} applies in-place .update()/subscript edits to {var_name}; inherited base definition — please review dynamic mutations manually."
            )

    if replacements:
        # Apply replacements bottom-up to preserve line numbers
        replacements.sort(key=lambda item: item[0], reverse=True)
        updated_lines = list(new_lines)
        for start_line, end_line, var_name, block in replacements:
            updated_lines[start_line - 1 : end_line] = [block]
            result["inherited"].append(var_name)
        result["inherited"].reverse()
        updated_text = "".join(updated_lines)
        # Validate merged syntax before writing
        ast.parse(updated_text, filename=str(new_path))
        new_path.write_text(updated_text, encoding="utf-8")

    return result


def _inherit_rules_from_project(src_tpl: Path, target: Path) -> dict:
    """Safely inherit allowlisted rule dictionaries from a prior-year project and return a structured report."""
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

    # Read-only reminder if the prior project used a non-default ID (never auto-overwrites 0_0filepath.py)
    old_fp = src_tpl / "src" / "0.setup" / "0_0filepath.py"
    if old_fp.is_file():
        try:
            old_fp_tree = ast.parse(old_fp.read_text(encoding="utf-8"))
            old_fp_vars = _extract_top_level_vars(old_fp_tree)
            if "ID" in old_fp_vars:
                ok, old_id = _try_literal_eval(old_fp_vars["ID"][1])
                if ok and isinstance(old_id, str) and old_id and old_id != "ppid":
                    infos.append(f"Prior project 0_0filepath.py used custom ID = {old_id!r}; kept default 'ppid' — update manually if needed.")
        except SyntaxError:
            pass

    # Read-only reminder if the prior project contained custom step override scripts under src/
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
            suffix = f" ({len(custom_overrides)} total)" if len(custom_overrides) > 5 else ""
            infos.append(f"Prior project has local step override script(s) ({preview}{suffix}) that were not auto-copied; review and copy manually if needed.")

    return {
        "inherited_by_file": inherited_by_file,
        "skipped_legacy": skipped_legacy,
        "warnings": warnings,
        "infos": infos,
    }


# ---------------------------------------------------------------------------
# 1. Create a new project (fresh skeleton + optional safe rule inheritance)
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
    """Create a clean survey project from the built-in template, optionally inheriting rules from a prior project.

    Design principle (skeleton vs. rules decoupling):
    - Always scaffolds from the latest built-in template so 0_0filepath.py, run.py, and step_options.py stay aligned.
    - When template_dir is given, safely inherits matching allowlisted rule dicts/lists via AST parsing and ignores
      deprecated or mismatched legacy variables.

    Args:
    - name: New project folder name (e.g., "2026_student_survey")
    - raw: Optional raw survey export (.xlsx/.csv); copied into data/ and linked in RAW_FILE
    - year: Optional integer survey year (inferred from name or current year by default)
    - dest: Parent directory for the new project (default: current directory)
    - template_dir: Optional prior-year project directory for allowlisted rule inheritance
    """
    if any(sep in name for sep in ("/", "\\")) or name in (".", ".."):
        raise ValueError(f"Project name cannot contain path separators: {name}")

    builtin_tpl = get_template_dir()

    src_rules_dir = None
    if template_dir:
        src_rules_dir = Path(template_dir).expanduser().resolve()
        if not src_rules_dir.is_dir():
            raise FileNotFoundError(f"--template project directory does not exist: {src_rules_dir}")
        if not ((src_rules_dir / "src" / "0.setup").is_dir() or (src_rules_dir / "step_options.py").is_file()):
            raise ValueError(
                f"--template directory is missing src/0.setup/ and step_options.py; pass a prior project root: {src_rules_dir}"
            )

    parent_dir = Path(dest).expanduser().resolve()
    parent_dir.mkdir(parents=True, exist_ok=True)
    target = parent_dir / name
    if target.exists():
        raise FileExistsError(f"Target directory already exists; aborted to prevent overwrite: {target}")
    if src_rules_dir is not None and (target == src_rules_dir or src_rules_dir in target.parents):
        raise ValueError(f"Cannot create a new project inside the template directory; pass an external path via --dest: {target}")

    raw_src = None
    if raw:
        raw_src = Path(raw).expanduser().resolve()
        if not raw_src.is_file():
            raise FileNotFoundError(f"--raw file not found: {raw_src}")

    pop_src = None
    if population:
        pop_src = Path(population).expanduser().resolve()
        if not pop_src.is_file():
            raise FileNotFoundError(f"--population file not found: {pop_src}")

    hist_src = None
    if history:
        hist_src = Path(history).expanduser().resolve()
        if not hist_src.is_file():
            raise FileNotFoundError(f"--history file not found: {hist_src}")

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

    # 1) Always scaffold from the latest built-in template
    shutil.copytree(builtin_tpl, target, ignore=_ignore_filter)
    (target / "data").mkdir(exist_ok=True)
    (target / "output").mkdir(exist_ok=True)
    if not (target / "data" / ".gitkeep").exists():
        (target / "data" / ".gitkeep").write_text("", encoding="utf-8")
    if not (target / "output" / ".gitkeep").exists():
        (target / "output" / ".gitkeep").write_text("", encoding="utf-8")

    # 2) Pin integer YEAR, copy raw export if provided, and update RAW_FILE
    fp_path = target / "src" / "0.setup" / "0_0filepath.py"
    fp_text = fp_path.read_text(encoding="utf-8")
    fp_text = re.sub(r"^YEAR\s*=.*$", f"YEAR = {year_val}", fp_text, flags=re.MULTILINE)
    if raw_src is not None:
        raw_dst = target / "data" / raw_src.name
        shutil.copy2(raw_src, raw_dst)
        fp_text = re.sub(
            r"^RAW_FILE\s*=.*$",
            f"RAW_FILE = {raw_src.name!r}       # Supports .xlsx and .csv (first sheet by default for Excel)",
            fp_text,
            flags=re.MULTILINE,
        )
    fp_path.write_text(fp_text, encoding="utf-8")

    # 2b) Copy optional roster (--population) and prior history (--history) and update setup configs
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
                f"POP_FILE = {pop_dst_name!r}             # Imported via --population",
                pop_cfg_txt,
                flags=re.MULTILINE,
            )
            pop_cfg_path.write_text(pop_cfg_txt, encoding="utf-8")

    hist_dst_name = None
    if hist_src is not None:
        hist_dst_name = hist_src.name
        # Prefix pipeline-numbered filenames (e.g., 4.3merged.csv) with history_ so Step 4.3 will not overwrite the input
        if hist_dst_name.lower() in copied_names or re.match(r"^\d+\.\d+", hist_dst_name):
            hist_dst_name = f"history_{hist_dst_name}"
        shutil.copy2(hist_src, target / "data" / hist_dst_name)
        copied_names.add(hist_dst_name.lower())
        hist_cfg_path = target / "src" / "0.setup" / "0_4history.py"
        if hist_cfg_path.is_file():
            hist_cfg_txt = hist_cfg_path.read_text(encoding="utf-8")
            hist_cfg_txt = re.sub(
                r"^HISTORY_FILE\s*=.*$",
                f"HISTORY_FILE = {hist_dst_name!r}         # Imported via --history",
                hist_cfg_txt,
                flags=re.MULTILINE,
            )
            hist_cfg_path.write_text(hist_cfg_txt, encoding="utf-8")

    # 3) If --template is provided, inherit allowlisted rule dicts and step_options settings
    inherit_report = None
    if src_rules_dir is not None:
        inherit_report = _inherit_rules_from_project(src_rules_dir, target)

    print(f"=== Created New Survey Project: {target} ===")
    print(f"  [OK]   Pinned survey year: YEAR = {year_val}")
    if raw_src is not None:
        print(f"  [OK]   Copied raw export to data/{raw_src.name} and updated RAW_FILE")
    else:
        print("  [NEXT] Place your raw export in data/ and verify RAW_FILE in src/0.setup/0_0filepath.py")
    if pop_dst_name is not None:
        print(f"  [OK]   Copied roster to data/{pop_dst_name} and updated POP_FILE in 0_2population.py")
    else:
        print("  [INFO] 0_2population.py defaults to POP_FILE = 'auto' (drop data/population_*.xlsx to auto-detect, or skip if absent)")
    if hist_dst_name is not None:
        print(f"  [OK]   Copied history table to data/{hist_dst_name} and updated HISTORY_FILE in 0_4history.py")
    else:
        print("  [INFO] 0_4history.py defaults to HISTORY_FILE = 'auto' (drop data/history_*.csv to auto-detect, or skip if absent)")

    if inherit_report is not None:
        print(f"  [OK]   Used latest skeleton and inherited allowlisted rules from {src_rules_dir.name} (0_0filepath.py preserved)")
        if inherit_report["inherited_by_file"]:
            for rel, var_list in inherit_report["inherited_by_file"].items():
                print(f"         - {rel}: {', '.join(var_list)}")
        else:
            print("         - No matching non-empty rule variables detected (migrate custom dicts manually if needed)")
        if inherit_report["skipped_legacy"]:
            preview = ", ".join(inherit_report["skipped_legacy"][:8])
            more = f" ({len(inherit_report['skipped_legacy'])} total)" if len(inherit_report["skipped_legacy"]) > 8 else ""
            print(f"  [INFO] Skipped deprecated/unaligned legacy variable(s): {preview}{more}")
        for info_msg in inherit_report["infos"]:
            print(f"  [INFO] {info_msg}")
        for warn_msg in inherit_report["warnings"]:
            print(f"  [WARN] {warn_msg}")

    print("\n[NEXT] Suggested workflow:")
    print(f"  cd {target}")
    print("  survey inspect               # Profile columns and generate setup draft")
    print("  survey check                 # Run preflight config checks")
    print("  survey run --through 7       # Run through Tableau export (or: python run.py --through 7)")
    return target


# ---------------------------------------------------------------------------
# 2. Read-only raw survey profiling and setup draft generation
# ---------------------------------------------------------------------------
def _read_raw_dataframe(raw_path: Path, sheet):
    import pandas as pd

    suffix = raw_path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(raw_path, dtype=object)
    if suffix in (".xlsx", ".xls", ".xlsm"):
        return pd.read_excel(raw_path, sheet_name=sheet, dtype=object)
    raise ValueError(f"Unsupported file format: {suffix} (expected .xlsx, .xls, or .csv)")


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
    """Read-only scan of RAW_FILE under data/ without modifying any raw data.

    Detects candidate ID columns, first question, open-ended items, numeric items, and multi-select
    groups (supporting both Alchemer "Option:Question" and Qualtrics "Question - Option"), and writes:
    - output/0_raw_profile.csv : Column-level profile (fill rate, nunique, max length, samples, role)
    - output/0_setup_draft.txt : Ready-to-review starter snippet for src/0.setup/

    Example: sa.inspect_raw("./2026_student_survey")
    """
    import pandas as pd

    proj = Path(project).expanduser().resolve()
    fp_path = proj / "src" / "0.setup" / "0_0filepath.py"
    if not fp_path.is_file():
        raise FileNotFoundError(f"Project setup file not found: {fp_path}")

    fp = _load_py(fp_path, "_inspect_filepath")
    raw_path = _resolve_data_file(proj, getattr(fp, "RAW_FILE", None))
    sheet = getattr(fp, "SHEET", 0)
    configured_id = getattr(fp, "ID", "ppid")

    if raw_path is None or not raw_path.is_file():
        raise FileNotFoundError(
            f"Raw data file not found: {raw_path}. Place your export in data/ and set RAW_FILE in src/0.setup/0_0filepath.py."
        )

    df = _read_raw_dataframe(raw_path, sheet)
    n_rows, n_cols = df.shape
    print(f"=== Raw Survey Profile: {raw_path.name} ===")
    print(f"  Dimensions         : {n_rows} rows x {n_cols} columns")

    dup_rows = int(df.duplicated().sum())
    if dup_rows > 0:
        print(f"  [WARN] Detected {dup_rows} exact duplicate row(s)")

    # Detect candidate multi-select groups across Alchemer ("Option:Stem") and Qualtrics ("Stem - Option")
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
        f"# Auto-generated setup draft (source: data/{raw_path.name}, {n_rows} rows x {n_cols} cols)",
        "# Review and copy relevant settings into src/0.setup/ as needed.",
        "",
        "## 1) src/0.setup/0_1.1kept_col.py reference",
        f"FIRST_QUESTION = {first_question_guess!r}",
        f"# Candidate unique ID columns (complete, no duplicates): {id_candidates}",
        f"# Current ID in 0_0filepath.py: {configured_id!r}",
        f"KEEP = {id_candidates[:2]!r}",
        f"EXCLUDE = {[c for c in meta_candidates if c not in id_candidates[:2]]!r}",
        "",
        "## 2) src/0.setup/0_1.2name_qual.py reference (candidate open-ended items; verify no long-option closed items)",
        f"QUAL_COLUMNS = {qual_candidates!r}",
        "",
        "## 3) src/0.setup/0_3.0setup_questions.py reference",
        f"NUMERIC = {numeric_candidates!r}",
        "# Candidate multi-select groups (grouped by ':' or ' - '; note names may be cleaned after Step 1.5):",
        f"MULTI = {dict(list(multi_groups.items())[:15])!r}",
        "",
        f"## 4) Nearly empty columns (< 2 non-null values, {len(empty_cols)} cols; usually dropped by 1.1remove_nacol)",
        f"# {empty_cols}",
        "",
    ]
    draft_txt = out_dir / "0_setup_draft.txt"
    draft_txt.write_text("\n".join(draft_lines), encoding="utf-8")

    print(f"  Candidate ID cols  : {id_candidates or 'Not auto-detected (map manually in RENAME -> ' + repr(configured_id) + ')'}")
    print(f"  First question est.: {first_question_guess!r}")
    print(f"  Metadata cols est. : {len(meta_candidates)}")
    print(f"  Sparse cols (<2)   : {len(empty_cols)}")
    print(f"  Open-ended est.    : {len(qual_candidates)}")
    print(f"  Numeric items est. : {len(numeric_candidates)}")
    print(f"  Multi-select groups: {len(multi_groups)}")
    print("-" * 50)
    print(f"  [OK]   Column profile exported: {profile_csv.relative_to(proj)}")
    print(f"  [OK]   Setup draft exported   : {draft_txt.relative_to(proj)}")
    print("[NEXT] Review both files, update src/0.setup/ as needed, then run: survey check")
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
# 3. Preflight project check
# ---------------------------------------------------------------------------
def check_project(project: str | Path = ".") -> int:
    """Read-only preflight check before running the pipeline (modifies no files).

    Checks Python version, helperfunction import, src/0.setup/ and step_options.py syntax/types,
    input file existence (raw, roster, history, templates), YEAR drift, and Stage 9/10 placeholders.
    Returns 0 if passed (warnings allowed), or 1 if blocking [FAIL] errors are found.
    """
    proj = Path(project).expanduser().resolve()
    errors: list[str] = []
    warnings: list[str] = []
    oks: list[str] = []

    print(f"=== Preflight Check: {proj.name} ===")

    if sys.version_info < (3, 10):
        errors.append(f"Python version too old ({sys.version.split()[0]}); requires >= 3.10.")
    else:
        oks.append(f"Python version: {sys.version.split()[0]}")

    try:
        import helperfunction
        oks.append(f"Connected core package helperfunction: {Path(helperfunction.__file__).resolve().parent}")
        active_overrides = helperfunction.describe_active_local_overrides()
        if active_overrides:
            oks.append("Loaded local private overrides (local_overrides/, gitignored): " + "; ".join(active_overrides))
        loc_m2s_df, loc_m2s_path = helperfunction.load_local_major_to_school()
        if loc_m2s_df is not None and not loc_m2s_df.empty and "review_status" in loc_m2s_df.columns:
            nr_cnt = int(loc_m2s_df["review_status"].astype(str).str.strip().str.casefold().eq("needs review").sum())
            if nr_cnt:
                oks.append(
                    f"Institutional major map ({loc_m2s_path.name}): {len(loc_m2s_df)} rows ({nr_cnt} marked 'Needs Review' — filter in Excel to verify & set 'Approved')"
                )
    except Exception as exc:
        errors.append(f"Failed to import helperfunction: {exc}")

    setup_dir = proj / "src" / "0.setup"
    if not setup_dir.is_dir():
        errors.append(f"Setup directory not found: {setup_dir}")
    loaded: dict[str, object] = {}
    if not errors:
        setup_files = sorted(p for p in setup_dir.glob("*.py") if not p.name.startswith("-"))
        for idx, cfg_path in enumerate(setup_files):
            try:
                loaded[cfg_path.name] = _load_py(cfg_path, f"_preflight_setup_{idx}")
            except Exception as exc:
                errors.append(f"Failed to load config {cfg_path.relative_to(proj)}: {exc}")

        step_opt_path = proj / "step_options.py"
        if step_opt_path.is_file():
            try:
                loaded["step_options.py"] = _load_py(step_opt_path, "_preflight_step_options")
                oks.append("step_options.py syntax and import OK")
            except Exception as exc:
                errors.append(f"Failed to load step_options.py: {exc}")
        else:
            warnings.append("step_options.py not found in project root; steps will use built-in defaults.")

    fp = loaded.get("0_0filepath.py")
    if fp is not None:
        raw_path = _resolve_data_file(proj, getattr(fp, "RAW_FILE", None))
        if raw_path is None:
            errors.append("RAW_FILE is not set in 0_0filepath.py.")
        elif not raw_path.is_file():
            errors.append(f"Raw data file not found: {raw_path}")
        elif raw_path.stat().st_size == 0:
            errors.append(f"Raw data file is empty: {raw_path}")
        else:
            oks.append(f"Raw data ready: {raw_path.name} ({_format_size(raw_path.stat().st_size)})")

        fp_src = (setup_dir / "0_0filepath.py").read_text(encoding="utf-8")
        if "date.today().year" in fp_src:
            warnings.append(
                "YEAR in 0_0filepath.py still uses date.today().year; pin an integer year (e.g., 2026) for reproducible reruns."
            )
        if not getattr(fp, "ID", None):
            errors.append("ID cannot be empty in 0_0filepath.py.")

    contact = loaded.get("0_1contact.py")
    if contact is not None:
        roster = getattr(contact, "CONTACT_ROSTER", None)
        resps = getattr(contact, "CONTACT_RESPONSES", None)
        if bool(roster) != bool(resps):
            warnings.append("Only one of CONTACT_ROSTER / CONTACT_RESPONSES is set in 0_1contact.py; confirm if both are needed.")
        for label, val in [("CONTACT_ROSTER", roster), ("CONTACT_RESPONSES", resps)]:
            p = _resolve_data_file(proj, val)
            if p is not None and not p.is_file():
                errors.append(f"{label} in 0_1contact.py not found: {p}")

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
                    oks.append(f"0_2population.py (POP_FILE='auto') auto-detected roster: data/{found_pop}")
                else:
                    oks.append("0_2population.py (POP_FILE='auto'): no roster file found in data/; will skip automatically")
            except ValueError as exc:
                errors.append(str(exc))
        elif pop_file_cfg:
            p = _resolve_data_file(proj, pop_file_cfg)
            if not p.is_file():
                errors.append(f"POP_FILE in 0_2population.py not found: {p}")
            if not pop_cols:
                if auto_pop:
                    oks.append("0_2population.py has AUTO_DETECT_POP = True; will auto-detect ppid and demographic grouping columns")
                else:
                    warnings.append("POP_FILE is set in 0_2population.py, but POP_COLUMNS is empty and AUTO_DETECT_POP is False (no roster columns will be merged).")
            pop_key = str(getattr(pop, "POP_KEY", "") or "").strip().lower()
            survey_key = str(getattr(pop, "SURVEY_KEY", "") or "").strip().lower()
            email_key = bool(getattr(pop, "EMAIL_KEY", False))
            if email_key and (
                "ppid" in pop_key or "ppid" in survey_key or pop_key == "id" or survey_key == "id"
            ):
                warnings.append("When merging on ppid/ID in 0_2population.py, set EMAIL_KEY = False.")
        gp_cols = getattr(pop, "GROUP_COLUMNS", [])
        if isinstance(gp_cols, str) and gp_cols.strip().lower() == "auto":
            oks.append("0_2population.py has GROUP_COLUMNS = 'auto' (Step 2.3 will auto-enable high-confidence in-survey demographic items)")
        lookup_file = getattr(pop, "LOOKUP_FILE", None)
        if lookup_file:
            p = _resolve_data_file(proj, lookup_file)
            if not p.is_file():
                errors.append(f"LOOKUP_FILE in 0_2population.py not found: {p}")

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
                    oks.append(f"0_4history.py (HISTORY_FILE='auto') auto-detected history file: data/{found_hist}")
                else:
                    oks.append("0_4history.py (HISTORY_FILE='auto'): no history file found in data/; will skip automatically")
            except ValueError as exc:
                errors.append(str(exc))
        elif hist_file_cfg:
            p = _resolve_data_file(proj, hist_file_cfg)
            if p is not None and not p.is_file():
                errors.append(f"HISTORY_FILE in 0_4history.py not found: {p}")
        if isinstance(qa_map_cfg, str) and qa_map_cfg.strip().lower() == "auto":
            try:
                from helperfunction import discover_auto_qa_map_file
                found_qa = discover_auto_qa_map_file(
                    proj,
                    raw_file=raw_fname,
                    exclude_files=(hist_file_cfg, pop_file_cfg),
                )
                if found_qa:
                    oks.append(f"0_4history.py (QA_MAP_FILE='auto') auto-detected QA map: data/{found_qa}")
                else:
                    oks.append("0_4history.py (QA_MAP_FILE='auto'): no drop-in qa_map* found in data/; will use exact + normalized auto-match")
            except ValueError as exc:
                errors.append(str(exc))
        elif qa_map_cfg:
            p = _resolve_data_file(proj, qa_map_cfg)
            if p is not None and not p.is_file():
                errors.append(f"QA_MAP_FILE in 0_4history.py not found: {p}")

    rec_cfg = loaded.get("0_1.3recode_options.py")
    if rec_cfg is not None:
        rmap_cfg = getattr(rec_cfg, "RECODE_MAP_FILE", None)
        if isinstance(rmap_cfg, str) and rmap_cfg.strip().lower() == "auto":
            try:
                from helperfunction import discover_auto_recode_map_file
                found_rmap = discover_auto_recode_map_file(
                    proj,
                    raw_file=raw_fname,
                    exclude_files=(pop_file_cfg, hist_file_cfg, qa_map_cfg),
                )
                if found_rmap:
                    oks.append(f"0_1.3recode_options.py (RECODE_MAP_FILE='auto') auto-detected recode map: data/{found_rmap}")
            except ValueError as exc:
                errors.append(str(exc))
        elif rmap_cfg:
            p = _resolve_data_file(proj, rmap_cfg)
            if p is not None and not p.is_file():
                errors.append(f"RECODE_MAP_FILE in 0_1.3recode_options.py not found: {p}")

    setup_type_rules = [
        ("0_1.1kept_col.py", {"KEEP": list, "EXCLUDE": list, "RENAME": dict, "PROTECTED": list}),
        ("0_1.2name_qual.py", {"QUAL_COLUMNS": list, "QUANT_COLUMNS": list, "QUAL_PATTERNS": list}),
        ("0_1.3recode_options.py", {"RECODE": dict, "RECODE_EXCLUDE": list, "COLUMN_RENAME": dict, "RECODE_BY_QUESTION": dict}),
        ("0_2population.py", {"POP_RENAME": dict, "POP_COLUMNS": list, "POP_VALUES": dict, "GROUP_COLUMNS": (list, str), "SKIP_QUESTIONS": list, "AUTO_APPEND_MAJOR_MAP": bool, "INCLUDE_PROGRAM_GROUP": bool}),
        ("0_3.0setup_questions.py", {"MULTI": dict, "NUMERIC": list}),
        ("0_5.1nameOrder_sec.py", {"SECTIONS": dict}),
        ("0_7tableau.py", {"TEST_GROUPS": (list, str), "PRACTICAL_GROUPS": (list, str), "INCLUDE_GROUPS": list, "GROUP_LABELS": dict, "SIGGROUP_SOURCE": str, "SIGGROUP_BLOCK_DEMO_CROSS": bool, "SIGGROUP_USE_FDR": bool}),
        ("0_8viz.py", {"CHART_GROUPS": dict, "SIG_CHARTS_ONLY": (list, str), "SIGGROUP_DIR": str, "SIGGROUP_RULE": str, "SHOW_COUNT_ON_BAR": bool, "FOREST_PLOT": bool, "FOREST_EFFECT_METRIC": str}),
    ]
    for fname, rules in setup_type_rules:
        mod = loaded.get(fname)
        if mod is None:
            continue
        for attr, expected in rules.items():
            val = getattr(mod, attr, None)
            if val is not None and not isinstance(val, expected):
                exp_label = "/".join(t.__name__ for t in expected) if isinstance(expected, tuple) else expected.__name__
                errors.append(f"{attr} in src/0.setup/{fname} must be {exp_label}, got {type(val).__name__}.")

    enum_rules = [
        ("0_7tableau.py", "SIGGROUP_SOURCE", {"roster_only", "all"}),
        ("0_7tableau.py", "FOREST_MULTICLASS_MODE", {"auto", "one_vs_rest", "ordinal"}),
        ("0_8viz.py", "SIGGROUP_RULE", {"both", "either", "stat", "practical"}),
        ("0_8viz.py", "FOREST_EFFECT_METRIC", {"diff_pp", "or"}),
        ("0_8viz.py", "STACKED_FULL_SORT_MODE", {"tail_anchor_asc", "top_anchor_desc"}),
    ]
    for fname, attr, allowed_vals in enum_rules:
        mod = loaded.get(fname)
        if mod is None:
            continue
        val = getattr(mod, attr, None)
        if isinstance(val, str) and val.strip().lower() not in allowed_vals:
            errors.append(
                f"{attr} in src/0.setup/{fname} must be one of {sorted(allowed_vals)}, got {val!r}."
            )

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
                errors.append(f"{attr} in step_options.py must be {expected.__name__}, got {type(val).__name__}.")

        for attr in ("PDF_TEMPLATE", "REFERENCE_PPTX"):
            val = getattr(opts, attr, None)
            if val:
                p = Path(val).expanduser()
                if not p.is_file():
                    errors.append(f"{attr} file in step_options.py not found: {p}")

    if fp is not None:
        if getattr(fp, "REPORT_FORMATS", ()):
            nb_path = proj / "src" / "9pdf" / "9.1_2dynamic.ipynb"
            if nb_path.is_file() and "[Summarize the target population" in nb_path.read_text(encoding="utf-8"):
                warnings.append("REPORT_FORMATS is enabled, but src/9pdf/9.1_2dynamic.ipynb still contains default placeholder text.")
        if getattr(fp, "SLIDES", False):
            nb_path = proj / "src" / "10ppt" / "10.1dynamic.ipynb"
            if nb_path.is_file() and "Replace with a verified finding" in nb_path.read_text(encoding="utf-8"):
                warnings.append("SLIDES=True, but src/10ppt/10.1dynamic.ipynb still contains default placeholder text.")

    for nb_rel in ("src/9pdf/9.1_2dynamic.ipynb", "src/10ppt/10.1dynamic.ipynb"):
        nb_p = proj / nb_rel
        if nb_p.is_file():
            try:
                json.loads(nb_p.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"Invalid notebook JSON in {nb_rel}: {exc}")

    for msg in oks:
        print(f"  [OK]   {msg}")
    for msg in warnings:
        print(f"  [WARN] {msg}")
    for msg in errors:
        print(f"  [FAIL] {msg}")

    print("-" * 50)
    if errors:
        print(f"[FAIL] Preflight failed: {len(errors)} error(s), {len(warnings)} warning(s). Fix [FAIL] items first.")
        return 1
    if warnings:
        print(f"[PASS] Preflight passed with {len(warnings)} warning(s). Ready to run the pipeline.")
        return 0
    print("[PASS] All preflight checks passed. Ready to run the pipeline.")
    return 0


# ---------------------------------------------------------------------------
# 4. Project status and output progress
# ---------------------------------------------------------------------------
def project_status(project: str | Path = ".") -> int:
    """Display data/ and output/ artifacts, milestone progress, last run audit, and next steps."""
    proj = Path(project).expanduser().resolve()
    data_dir = proj / "data"
    out_dir = proj / "output"

    print(f"=== Project Status: {proj.name} ===")
    for folder_name, folder in (("data", data_dir), ("output", out_dir)):
        print(f"\n[{folder_name}/]")
        if not folder.is_dir():
            print("  (directory not found)")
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
            print("  (no files yet)")
            continue
        for p in files[:40]:
            st = p.stat()
            mtime = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
            print(f"  - {p.relative_to(folder).as_posix():<42} {_format_size(st.st_size):>9}   {mtime}")
        if len(files) > 40:
            print(f"  ... {len(files)} files total (showing first 40)")

    # Detect key outputs by stage
    has_inspect = (out_dir / "0_raw_profile.csv").is_file()
    has_s1 = (data_dir / "1.5clear_q.csv").is_file() or (data_dir / "1.2quan.csv").is_file()
    has_s3 = (data_dir / "3.6sum_pospct.xlsx").is_file() or (data_dir / "3.3full_pct.xlsx").is_file()
    has_s4 = (data_dir / "4.4full_pct.xlsx").is_file() or (data_dir / "4.3merged.csv").is_file()
    has_s7 = (out_dir / "7.1tableau.xlsx").is_file()
    has_s7_effects = (out_dir / "7.2group_effects.xlsx").is_file()
    forest_pngs = sorted(
        p for p in (out_dir / "siggroup" / "_forest").glob("*.png")
        if p.is_file() and not p.name.startswith("._")
    ) if (out_dir / "siggroup" / "_forest").is_dir() else []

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
        milestones.append("0:Profile ✓")
    if has_s1:
        milestones.append("1:Clean ✓")
    if has_s3:
        milestones.append("3:Stats ✓")
    if has_s4:
        milestones.append("4:History ✓")
    if has_s7:
        milestones.append("7:Tableau+Effects ✓" if has_s7_effects else "7:Tableau ✓")
    if has_s8_out:
        milestones.append(f"8:Charts ✓ ({len(chart_pngs)} PNG / {len(chart_docs)} Word)")
    elif stage8_data:
        milestones.append("8:TablesOnly")
    if report_files:
        milestones.append(f"9:Report ✓ ({len(report_files)})")
    if ppt_files:
        milestones.append(f"10:PPT ✓ ({len(ppt_files)})")
    if has_s12:
        milestones.append("12:RegPrep ✓")

    # Load last run audit + live scan of all data/*_prep.xlsx workbooks
    try:
        from helperfunction import load_last_run_audit, scan_prep_diagnostics
        last_audit = load_last_run_audit(proj)
        prep_items = scan_prep_diagnostics(proj)
    except Exception:
        last_audit = None
        prep_items = []

    exec_log_path = out_dir / "execution_log.md"
    if last_audit or exec_log_path.is_file():
        print("\n[Last Run & Execution Log]")
        if last_audit:
            st_lbl = "Failed" if last_audit.get("status") == "failed" else "Completed"
            scope_lbl = "Step 12 (--only-reg-prep)" if last_audit.get("only_reg_prep") else f"--through {last_audit.get('through', '?')}"
            n_notes = len(last_audit.get("notes") or [])
            print(f"  Status : {st_lbl} | {scope_lbl} | {last_audit.get('timestamp', '')} ({n_notes} auto-detection notes)")
            if last_audit.get("failed_step"):
                print(f"  Halted : {last_audit['failed_step']} — {last_audit.get('error_msg', '')[:120]}")
        if exec_log_path.is_file():
            print("  Log    : output/execution_log.md  (VS Code preview: Cmd+Shift+V / Ctrl+Shift+V)")

    if prep_items:
        attn = [x for x in prep_items if x["needs_attention"]]
        clean = [x for x in prep_items if not x["needs_attention"]]
        print("\n[Priority Review — data/*_prep.xlsx]")
        if attn:
            for item in attn[:5]:
                badges = []
                if item["n_err"]:
                    badges.append(f"ERROR: {item['n_err']}")
                if item["n_warn"]:
                    badges.append(f"WARN: {item['n_warn']}")
                if item["unmapped_majors_n"]:
                    badges.append(f"Unmapped Majors: {item['unmapped_majors_n']}")
                if item["n_suggest"]:
                    badges.append(f"SUGGEST: {item['n_suggest']}")
                if item.get("needs_review_majors_n"):
                    badges.append("Needs Review in major_to_school.xlsx")
                top_part = f" ({item['top_flag']})" if item["top_flag"] else ""
                print(f"  • {item['rel_path']}  [{', '.join(badges)}]{top_part} — Edit: {item['edit_where']}")
            if len(attn) > 5:
                print(f"  ... {len(attn) - 5} more item(s) in output/execution_log.md")
        if clean:
            print(f"  ✓ {len(clean)} other diagnostic workbook(s) passed (0 ERROR / 0 WARN)")

    print("\n" + "-" * 50)
    if milestones:
        print("[DONE]   " + " | ".join(milestones))

    if has_s12:
        extra = "" if has_s8_out else " (Or run `survey run --through 8` for subgroup charts and Word chartbooks.)"
        print(
            "[NEXT]   Generated output/12_student_regression_ready.xlsx — ready to merge with Enrollment/Retention tables for modeling."
            + extra
        )
    elif ppt_files:
        names = ", ".join(p.name for p in ppt_files[:3])
        print(
            f"[NEXT]   Step 10 PPTX rendered ({names}). "
            "To add qualitative themes, update src/11qual/11.1_1rawtx.txt, paste into Stage 9/10 notebooks, and re-run `survey run --through 10`; "
            "or run `survey reg-prep` for Stage 12 regression features."
        )
    elif report_files:
        names = ", ".join(p.name for p in report_files[:3])
        print(
            f"[NEXT]   Step 9 report rendered ({names}). "
            "Next: edit src/10ppt/10.1dynamic.ipynb (set SLIDES = True) and run `survey run --through 10`, or run `survey reg-prep`."
        )
    elif has_s8_out:
        doc_preview = ", ".join(p.relative_to(out_dir).as_posix() for p in chart_docs[:3])
        if len(chart_docs) > 3:
            doc_preview += f" ({len(chart_docs)} total)"
        doc_part = f", Word chartbooks: {doc_preview}" if chart_docs else " (no Word chartbook detected; check CHART_DOC in 0_8viz.py)"
        print(
            f"[NEXT]   Step 8 group charts exported ({len(chart_pngs)} PNG{doc_part}). "
            "Next: review charts, edit src/9pdf/9.1_2dynamic.ipynb (set REPORT_FORMATS), and run `survey run --through 9`, "
            "or run `survey reg-prep` for Stage 12."
        )
    elif stage8_data:
        names = ", ".join(p.name for p in stage8_data[:3])
        print(
            f"[NEXT]   Step 8 intermediate tables exist in data/ ({names}), but PNG charts or Word chartbook not yet exported to output/. "
            "Check Steps 8.2-8.6 for errors (or verify CHART_GROUPS / SIG_CHARTS_ONLY in 0_8viz.py), then re-run `survey run --through 8`."
        )
    elif has_s7:
        eff_note = " & output/7.2group_effects.xlsx" if has_s7_effects else ""
        print(f"[NEXT]   Generated output/7.1tableau.xlsx{eff_note}. Run `survey run --through 8` (charts, forest plots & two-part Word chartbook) or `survey reg-prep` (Stage 12).")
    elif has_s4:
        print("[NEXT]   Completed Stage 4 historical alignment. Run `survey run --through 7` to generate output/7.1tableau.xlsx.")
    elif has_s3:
        print("[NEXT]   Completed Stage 3 percentages. Configure src/0.setup/0_4history.py for prior-year trends, or run `survey run --through 7`.")
    elif has_s1:
        print("[NEXT]   Completed Stage 1 cleaning. Review data/1.2qual.csv, 1.2quan.csv, and *_prep.xlsx, then run `survey run --through 3` or `--through 7`.")
    elif has_inspect:
        print("[NEXT]   Completed raw profile. Update src/0.setup/ as needed, then run `survey check` and `survey run --through 1`.")
    else:
        print("[NEXT]   Project initialized. Add your raw export to data/ and run `survey inspect`.")
    return 0


# ---------------------------------------------------------------------------
# 5. Programmatic Python pipeline wrappers
# ---------------------------------------------------------------------------
def list_steps() -> list[str]:
    """Return the ordered list of all pipeline steps."""
    from helperfunction.pipeline import STEPS
    return [s for s in STEPS if not s.startswith("12.")] + ["11qual/11.0note.txt (manual step)"] + [s for s in STEPS if s.startswith("12.")]


def run_pipeline(
    project: str | Path = ".",
    through: int = 11,
    dry_run: bool = False,
    only_reg_prep: bool = False,
):
    """Run the survey pipeline programmatically from Python or Jupyter.

    Args:
    - project: Project directory path (default: ".")
    - through: Final stage to run (1-12; common: 1=clean, 7=Tableau, 8=charts, 12=reg-prep)
    - dry_run: Preview planned steps and sources (built-in vs. local override) without executing
    - only_reg_prep: Skip Stages 1-11 and run only Stage 12 regression feature prep

    Example: sa.run_pipeline("./2026_student_survey", through=7)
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
    """Shortcut: skip Stages 1-11 and run Stage 12 student-level regression prep."""
    return run_pipeline(project=project, dry_run=dry_run, only_reg_prep=True)


# ---------------------------------------------------------------------------
# 6. 10-second end-to-end synthetic demo (60 students + roster)
# ---------------------------------------------------------------------------
def run_demo(
    dest: str | Path = "./demo_survey_run",
    n_students: int = 60,
    seed: int = 2026,
    run_stages: bool = True,
) -> Path:
    """Generate a synthetic survey + roster and run Stages 1-7 (Wilson 95% CI + Fisher fallback) + Stage 12.

    Args:
    - dest: Target demo project directory (aborts if it already exists)
    - n_students: Number of synthetic students (default 60, includes a small subgroup for MASK_N=5 & Fisher demo)
    - seed: Random seed for full reproducibility
    - run_stages: When True, runs inspect -> check -> run(--through 7) -> reg-prep
    """
    import numpy as np
    import pandas as pd

    target = Path(dest).expanduser().resolve()
    project_name = target.name
    parent_dir = target.parent
    project = new_project(name=project_name, year=2026, dest=parent_dir)

    rng = np.random.default_rng(seed)
    n = int(n_students)

    # 1) Generate synthetic roster (includes 4 Non-Matriculants to demonstrate MASK_N=5 and Fisher exact fallback)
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

    # 2) Generate two latent factors for clean Stage 12 PCA, Cronbach alpha, and correlation structure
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

    # Multi-select items (Alchemer "Option:Question" format)
    club_art = np.where(rng.random(n) < 0.38, "Art", None)
    club_sports = np.where(rng.random(n) < (0.52 * (res_comm == "R") + 0.22 * (res_comm == "C")), "Sports", None)
    club_vol = np.where(rng.random(n) < 0.44, "Volunteering", None)

    # Continuous numeric item
    study_hours = np.clip(np.round(14 + 3.2 * f_acad + rng.normal(0, 2.5, size=n)), 3, 35).astype(int)

    # Open-ended qualitative feedback (with realistic missingness)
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

    # 3) Pre-populate ready-to-run src/0.setup/* and step_options.py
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

    print(f"\n=== Generated Synthetic {n}-Student Demo Project: {project} ===")
    print(f"  [OK]   data/raw.xlsx ({n} synthetic students: 6 Likert items + 1 multi-select + 1 numeric + 1 open-ended)")
    print("  [OK]   data/roster.xlsx (synthetic roster with small subgroup for MASK_N=5 and Fisher fallback)")

    if run_stages:
        inspect_raw(project)
        rc = check_project(project)
        if rc != 0:
            raise RuntimeError("Demo preflight check failed; review output above.")
        run_pipeline(project, through=7)
        run_reg_prep(project)
        print("\n=== 10-Second Demo Complete! Key Outputs ===")
        print(f"  - Raw column profile : {project / 'output' / '0_raw_profile.csv'}")
        print(f"  - Tableau workbook   : {project / 'output' / '7.1tableau.xlsx'} (Wilson 95% CI + Fisher fallback + BH-FDR)")
        print(f"  - Group effects      : {project / 'output' / '7.2group_effects.xlsx'} (Δpp + 95% Newcombe-Wilson CI + OR)")
        print(f"  - Reg-prep guide     : {project / 'output' / '12_reg_prep_guide.txt'}")
        print(f"  - Regression Excel   : {project / 'output' / '12_student_regression_ready.xlsx'}")
        print(f"  - Regression CSV     : {project / 'output' / '12_student_features.csv'}")

    return project
