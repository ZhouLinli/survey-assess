"""运行后审阅摘要与前置诊断表（data/*_prep.xlsx）统一扫描器。

服务于两个场景：
1. `survey run --through X` 结束（或中途报错）时：
   - 汇总本次所有动态/自动识别结果（如自动发现的名册/历史文件、自动识别的 ppid 与人口列、
     自动归入开放题的列、自动保护的计数题、自动自然排序题、自动检验分组等）；
   - 明确指出“如果自动识别不对，去哪个配置文件改哪个变量”；
   - 扫描本次涉及的 `data/*_prep.xlsx` 核查表，汇总 ERROR / WARN / SUGGEST 条数并提示打开哪个文件查看 step-by-step 指引；
   - 给出精准的下一步命令建议，并将本次审阅记录保存至 `data/0_last_run_audit.json`。
2. `survey status` 时：
   - 读取 `data/0_last_run_audit.json` 与磁盘上全部 `data/*_prep.xlsx`，展示已完成阶段、
     最近一次运行的动态识别清单、当前仍待核查的 `*_prep.xlsx` 及明确修改位置与下一步指引。
"""
from datetime import datetime
import json
from pathlib import Path
import pandas as pd

# 全部内置前置诊断表注册表（按流水线阶段顺序）
PREP_REGISTRY = (
    {
        "filename": "1.1_0select_col_prep.xlsx",
        "stage": 1,
        "label": "1.1 裁列、自动识别 ppid 与平台元数据剔除",
        "sheet": 0,
        "edit_where": "src/0.setup/0_1.1kept_col.py（RENAME / KEEP / EXCLUDE / PPID_VALUE_PATTERN）",
    },
    {
        "filename": "1.2_0qualquan_prep.xlsx",
        "stage": 1,
        "label": "1.2 定性(开放题/please specify)与定量分流",
        "sheet": 0,
        "edit_where": "src/0.setup/0_1.2name_qual.py（QUAL_COLUMNS / QUANT_COLUMNS / QUAL_PATTERNS）",
    },
    {
        "filename": "1.3_0recode_prep.xlsx",
        "stage": 1,
        "label": "1.3 重编码、自动去 NA 与计数题保护审计",
        "sheet": "Column_Recode_Audit",
        "edit_where": "src/0.setup/0_1.3recode_options.py（RECODE_MAP_FILE / RECODE_BY_QUESTION / RECODE_EXCLUDE / NA_KEEP_VALUES）或 local_overrides/recode_map.xlsx",
    },
    {
        "filename": "1.4_0rename_col_prep.xlsx",
        "stage": 1,
        "label": "1.4 清理后列名与重名题干冲突检查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_1.3recode_options.py（COLUMN_RENAME）或 0_1.2name_qual.py（QUAL_COLUMNS）",
    },
    {
        "filename": "2.1_1_0pop_prep.xlsx",
        "stage": 2,
        "label": "2.1 名册动态列识别、PII 跳过与专业→学院覆盖",
        "sheet": "Pop_Diagnostics",
        "extra_sheets": ("Column_Auto_Detect", "Unmapped_Majors"),
        "edit_where": "src/0.setup/0_2population.py（POP_FILE / POP_KEY / POP_RENAME / POP_COLUMNS / POP_VALUES）或 local_overrides/major_to_school.xlsx",
    },
    {
        "filename": "2.1_2_0merge_gp_prep.xlsx",
        "stage": 2,
        "label": "2.1 名册主键合并率、浮点/前导零与冲突检查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_2population.py（POP_KEY / SURVEY_KEY / EMAIL_KEY / POP_RENAME）",
    },
    {
        "filename": "2.3_0crosstab_gp_prep.xlsx",
        "stage": 2,
        "label": "2.3 问卷内分组候选推荐与 GROUP_COLUMNS 核查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_2population.py（GROUP_COLUMNS / SKIP_QUESTIONS）",
    },
    {
        "filename": "3.0_0setup_prep.xlsx",
        "stage": 3,
        "label": "3.0 MULTI / NUMERIC / ID 配置完整性检查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_3.0setup_questions.py（MULTI / NUMERIC / DEDUP_KEEP）或 0_0filepath.py（ID）",
    },
    {
        "filename": "4.1_1_0history_prep.xlsx",
        "stage": 4,
        "label": "4.1 历史源表格式、重复行与年份重叠检查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_4history.py（HISTORY_FILE / HISTORY_LAYOUT / HISTORY_RECENT_YEARS / HISTORY_EXCLUDE_YEARS）",
    },
    {
        "filename": "4.1_2map_fullqa.xlsx",
        "stage": 4,
        "label": "4.1 历史题干对齐、漏 Recode 与同年冲突审计",
        "sheet": 0,
        "edit_where": "src/0.setup/0_4history.py（QA_MAP_FILE）或 0_1.3recode_options.py（RECODE_MAP_FILE）",
    },
    {
        "filename": "7.1_0group_compare_prep.xlsx",
        "stage": 7,
        "label": "7.1 分组显著性/实际差异配置命中与亚组有效人数",
        "sheet": 0,
        "edit_where": "src/0.setup/0_7tableau.py（TEST_GROUPS / PRACTICAL_GROUPS / GROUP_LABELS / INCLUDE_GROUPS / MASK_N）",
    },
)

STEP_TO_PREP_FILES = {
    "1.split_raw/1.1select_col.py": ("1.1_0select_col_prep.xlsx",),
    "1.split_raw/1.2qualquan.py": ("1.2_0qualquan_prep.xlsx",),
    "1.split_raw/1.3recode_value.py": ("1.3_0recode_prep.xlsx",),
    "1.split_raw/1.4rename_col.py": ("1.4_0rename_col_prep.xlsx",),
    "2.add_var/2.1_1pop_gp.py": ("2.1_1_0pop_prep.xlsx",),
    "2.add_var/2.1_2merge_gp.py": ("2.1_2_0merge_gp_prep.xlsx",),
    "2.add_var/2.3crosstab_gp.py": ("2.3_0crosstab_gp_prep.xlsx",),
    "3.calc_pct/3.0_1SETUP_Q.py": ("3.0_0setup_prep.xlsx",),
    "3.calc_pct/3.0_3dedupppid.py": ("3.0_0setup_prep.xlsx",),
    "4.add_pct/4.1_1prep_history.py": ("4.1_1_0history_prep.xlsx",),
    "4.add_pct/4.1_2prep_fullmap.py": ("4.1_2map_fullqa.xlsx",),
    "4.add_pct/4.2update_history.py": ("4.1_2map_fullqa.xlsx",),
    "7.tableau/7.1_1sigtest.py": ("7.1_0group_compare_prep.xlsx",),
}


def add_run_note(p, stage: str, title: str, detail: str, review_file: str | None = None, edit_where: str | None = None, severity: str = "info") -> None:
    """向 Project 实例追加一条结构化动态识别/审阅记录（兼容无 run_notes 属性的简易测试对象）。"""
    notes = getattr(p, "run_notes", None)
    if not isinstance(notes, list):
        return
    notes.append({
        "stage": str(stage),
        "title": str(title),
        "detail": str(detail),
        "review_file": str(review_file) if review_file else "",
        "edit_where": str(edit_where) if edit_where else "",
        "severity": str(severity),
    })


def _safe_read_prep_sheet(path: Path, sheet):
    try:
        return pd.read_excel(path, sheet_name=sheet)
    except Exception:
        try:
            return pd.read_excel(path, sheet_name=0)
        except Exception:
            return None


def scan_prep_diagnostics(project_dir: Path, max_stage: int | None = None) -> list[dict]:
    """扫描项目 data/ 目录下全部已生成的 *_prep.xlsx 诊断表，统计 ERROR / WARN / SUGGEST 与首要建议。"""
    data_dir = Path(project_dir) / "data"
    if not data_dir.is_dir():
        return []

    results: list[dict] = []
    for meta in PREP_REGISTRY:
        if max_stage is not None and meta["stage"] > max_stage:
            continue
        path = data_dir / meta["filename"]
        if not path.is_file():
            continue
        df = _safe_read_prep_sheet(path, meta["sheet"])
        if df is None or "flag" not in df.columns:
            continue

        flags = df["flag"].fillna("").astype(str).str.strip()
        n_err = int(flags.str.startswith("ERROR:").sum())
        n_warn = int(flags.str.startswith("WARN:").sum())
        n_suggest = int(flags.str.startswith("SUGGEST:").sum())
        n_info = int(flags.str.startswith("INFO:").sum())

        unmapped_majors_n = 0
        if meta["filename"] == "2.1_1_0pop_prep.xlsx":
            um_df = _safe_read_prep_sheet(path, "Unmapped_Majors")
            if um_df is not None and not um_df.empty:
                unmapped_majors_n = int(len(um_df))

        # 提取最重要的一条非 OK 诊断（ERROR > WARN > SUGGEST）
        top_flag = ""
        top_suggestion = ""
        for prefix in ("ERROR:", "WARN:", "SUGGEST:"):
            sub = df.loc[flags.str.startswith(prefix)]
            if not sub.empty:
                row0 = sub.iloc[0]
                top_flag = str(row0.get("flag", "")).strip()
                if "suggestion" in sub.columns and pd.notna(row0.get("suggestion")):
                    top_suggestion = str(row0.get("suggestion", "")).strip()
                break

        results.append({
            "filename": meta["filename"],
            "rel_path": f"data/{meta['filename']}",
            "stage": meta["stage"],
            "label": meta["label"],
            "edit_where": meta["edit_where"],
            "n_err": n_err,
            "n_warn": n_warn,
            "n_suggest": n_suggest,
            "n_info": n_info,
            "unmapped_majors_n": unmapped_majors_n,
            "top_flag": top_flag,
            "top_suggestion": top_suggestion,
            "needs_attention": bool(n_err or n_warn or n_suggest or unmapped_majors_n),
        })
    return results


def save_last_run_audit(
    project_dir: Path,
    through: int,
    only_reg_prep: bool,
    total_steps: int,
    elapsed_s: float,
    notes: list[dict],
    failed_step: str | None = None,
    error_msg: str | None = None,
) -> Path:
    """将本次运行的动态识别记录持久化到 data/0_last_run_audit.json，供 survey status 随时查阅。"""
    out_path = Path(project_dir) / "data" / "0_last_run_audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "through": int(through),
        "only_reg_prep": bool(only_reg_prep),
        "total_steps": int(total_steps),
        "elapsed_s": round(float(elapsed_s), 2),
        "status": "failed" if failed_step else "completed",
        "failed_step": failed_step or "",
        "error_msg": error_msg or "",
        "notes": list(notes or []),
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def load_last_run_audit(project_dir: Path) -> dict | None:
    path = Path(project_dir) / "data" / "0_last_run_audit.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _recommend_next_step(through: int, only_reg_prep: bool, prep_items: list[dict], project_dir: Path) -> list[str]:
    has_err = any(item["n_err"] > 0 for item in prep_items)
    has_warn_or_sugg = any(item["n_warn"] > 0 or item["n_suggest"] > 0 or item["unmapped_majors_n"] > 0 for item in prep_items)
    tips: list[str] = []

    if has_err:
        err_files = ", ".join(item["rel_path"] for item in prep_items if item["n_err"] > 0)
        tips.append(f"优先打开 {err_files} 处理置顶 ERROR（按 suggestion 修改对应配置文件），随后重跑 survey run --through {through}。")
        return tips

    if has_warn_or_sugg:
        attn_files = ", ".join(item["rel_path"] for item in prep_items if item["needs_attention"])
        tips.append(f"建议先快速抽查上述标有 ⚠/💡 的核查表（{attn_files}），确认自动识别与分组/专业映射无误；如需微调改完重跑 --through {through}。")

    if only_reg_prep or through >= 12:
        tips.append("已产出 output/12_student_regression_ready.xlsx 与 output/12_reg_prep_guide.txt，可核对维度信度后进入下游建模。")
    elif through == 1:
        tips.append("核对 1.1–1.4 清洗与 Recode 无误后，运行：survey run --through 3（名册合并 + 本年全部百分比统计）")
    elif through in (2, 3):
        tips.append("核对名册匹配率、专业→学院映射与问卷内分组建议无误后，有历史数据运行：survey run --through 4；无历史数据直接运行：survey run --through 7")
    elif through == 4:
        tips.append("历史题干全部对齐后，运行：survey run --through 7（生成 Tableau 统计与显著性检验宽表）或 --through 8（含全部高清 PNG 与 Word 图册）")
    elif through in (5, 6, 7):
        tips.append("抽检 output/7.1tableau.xlsx（掩码、Wilson 区间与分组显著性）后，运行：survey run --through 8（导出各分组 PNG + Word 图册 + 自动预备报告草稿）或 survey reg-prep")
    elif through == 8:
        tips.append("优先打开 output/siggroup/report_for_siggroup.docx（一览全部分组显著差异）、output/overall|year/report_for_*.docx 与 output/9.0_report_draft.ipynb；如需正式 PDF/DOCX/PPTX 报告请进入 Step 9–10，或运行 survey reg-prep 导出第 12 步回归宽表")
    else:
        tips.append("随时运行 survey status 查看全项目最新产出进度与全部诊断表核查清单。")
    return tips


def print_post_run_summary(
    project_dir: Path,
    p,
    through: int,
    only_reg_prep: bool,
    total_steps: int,
    elapsed_s: float,
) -> None:
    """在 `survey run --through X` 结束后打印清晰、可审阅的运行摘要、动态识别明细、诊断表清单与下一步指引。"""
    notes = list(getattr(p, "run_notes", []) or [])
    max_stage = 12 if only_reg_prep else through
    prep_items = scan_prep_diagnostics(project_dir, max_stage=max_stage)
    save_last_run_audit(project_dir, through, only_reg_prep, total_steps, elapsed_s, notes)

    stage_label = "Step 12 (--only-reg-prep)" if only_reg_prep else f"Step 1–{through}"
    print(f"\n{'=' * 68}", flush=True)
    print(f"运行审阅摘要（{project_dir.name} | {stage_label} | {total_steps} 步 / {elapsed_s:.2f}s）", flush=True)
    print(f"{'=' * 68}", flush=True)

    # 1) 动态/自动识别明细（让用户一眼核对每个 auto 决策及修改位置）
    if notes:
        print("\n[1] 本次自动/动态识别明细（请快速核对；如有不符按右侧位置修改）：", flush=True)
        for n in notes:
            icon = "⚠" if n["severity"] == "warn" else ("💡" if n["severity"] == "suggest" else "•")
            print(f"  {icon} [{n['stage']}] {n['title']}：{n['detail']}", flush=True)
            extras = []
            if n.get("review_file"):
                extras.append(f"核查：{n['review_file']}")
            if n.get("edit_where"):
                extras.append(f"如需修改：{n['edit_where']}")
            if extras:
                print(f"      └─ {' | '.join(extras)}", flush=True)

    # 2) 前置诊断核查表汇总（data/*_prep.xlsx）
    if prep_items:
        attn = [x for x in prep_items if x["needs_attention"]]
        clean = [x for x in prep_items if not x["needs_attention"]]
        print(f"\n[2] 前置诊断核查表状态（data/*_prep.xlsx，含详细 flag 与 step-by-step suggestion）：", flush=True)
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
            print(f"  • {item['rel_path']}  [{', '.join(badges)}] — {item['label']}", flush=True)
            if item["top_flag"]:
                short_sugg = item["top_suggestion"][:115] + ("..." if len(item["top_suggestion"]) > 115 else "")
                print(f"      └─ 首条：{item['top_flag']}" + (f" -> {short_sugg}" if short_sugg else ""), flush=True)
            print(f"      └─ 修改位置：{item['edit_where']}", flush=True)
        if clean:
            ok_names = ", ".join(x["filename"] for x in clean)
            print(f"  ✓ 其余 {len(clean)} 份诊断表全部通过（0 ERROR / 0 WARN）：{ok_names}", flush=True)

    # 3) 下一步建议
    print("\n[3] 下一步建议：", flush=True)
    for tip in _recommend_next_step(through, only_reg_prep, prep_items, project_dir):
        print(f"  ▶ {tip}", flush=True)
    print("  ▶ 随时可运行 `survey status` 查看全部产出、动态识别摘要与待核查清单。", flush=True)
    print(f"{'=' * 68}", flush=True)


def print_failure_guidance(
    project_dir: Path,
    p,
    relative_step: str,
    exc: Exception,
    through: int,
    only_reg_prep: bool,
    completed_steps: int,
    elapsed_s: float,
) -> None:
    """流水线在某步骤中断时，立即保存审阅记录并指明应打开哪张 data/*_prep.xlsx 查看 ERROR 与修复步骤。"""
    notes = list(getattr(p, "run_notes", []) or [])
    save_last_run_audit(
        project_dir,
        through,
        only_reg_prep,
        completed_steps,
        elapsed_s,
        notes,
        failed_step=relative_step,
        error_msg=str(exc),
    )

    prep_names = STEP_TO_PREP_FILES.get(relative_step, ())
    all_preps = {item["filename"]: item for item in scan_prep_diagnostics(project_dir)}
    matched_preps = [all_preps[nm] for nm in prep_names if nm in all_preps]

    print(f"\n[ERROR] 流水线在步骤 {relative_step} 中断。", flush=True)
    if matched_preps:
        for item in matched_preps:
            print(f"  ▶ 请先打开诊断表：{item['rel_path']}（已将 ERROR 置顶并附 step-by-step suggestion）", flush=True)
            if item["top_flag"]:
                print(f"    - 置顶问题：{item['top_flag']}", flush=True)
            if item["top_suggestion"]:
                print(f"    - 修复指引：{item['top_suggestion']}", flush=True)
            print(f"    - 修改位置：{item['edit_where']}", flush=True)
    else:
        print("  ▶ 请先核对上方报错与该步输入检查表，也可运行 `survey status` 查看已有 *_prep.xlsx 诊断汇总。", flush=True)
