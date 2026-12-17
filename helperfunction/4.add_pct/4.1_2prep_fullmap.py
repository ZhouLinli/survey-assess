from difflib import SequenceMatcher, get_close_matches
from pathlib import Path
import re
import pandas as pd


_EXCLUDE_PLACEHOLDERS = {
    "none",
    "n/a",
    "na",
    "null",
    "retired",
    "excluded",
    "exclude",
    "no match",
    "none / retired",
    "-",
    "—",
    "--",
    "无",
    "停用",
    "已停用",
    "排除",
}

# 按长度降序排列，避免 "Not satisfied" 被截成 "Satisfied"
_BINARY_HISTORY_ENDINGS = sorted(
    [
        "Above expectations",
        "Below expectations",
        "Not more appealing",
        "Not more likely",
        "More appealing",
        "Not concerned",
        "Not interested",
        "Not Comfortable",
        "Not important",
        "Not confident",
        "Not certain",
        "More likely",
        "Not likely",
        "Dissatisfied",
        "Comfortable",
        "Interested",
        "Satisfied",
        "Concerned",
        "Important",
        "Confident",
        "Disagree",
        "Certain",
        "Likely",
        "Agree",
        "Yes",
        "No",
    ],
    key=len,
    reverse=True,
)


def _norm_qa_key(text) -> str:
    """大小写、空格、NBSP 与标点不敏感的归一化匹配键（兼容往年题干末尾带 `?`/`:` 与今年去掉标点的差异）。"""
    s = str(text).replace("\xa0", " ").strip().lower()
    s = re.sub(r"[^\w\u4e00-\u9fff]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _split_history_binary_ending(hqa: str) -> tuple[str, str] | None:
    """若 history_qa 以常见二元重编码标签结尾（如 '... would you enroll here Yes'），返回 (题干, 目标标签)。"""
    s = str(hqa).strip()
    low = s.lower()
    for ending in _BINARY_HISTORY_ENDINGS:
        el = ending.lower()
        if low.endswith(" " + el):
            stem = s[: len(s) - len(ending)].strip()
            if stem:
                return stem, ending
    return None


def _detect_recode_mismatch_target(
    hqa: str,
    current_by_norm_q: dict[str, tuple[str, list[str]]],
) -> tuple[str, str, list[str]] | None:
    """检测往年已二元重编码但本年漏重编码的题目。
    返回 (本年题干, 往年目标标签, 本年未合并选项列表) 或 None。
    """
    split_res = _split_history_binary_ending(hqa)
    if not split_res:
        return None
    hist_stem, hist_target = split_res
    nk = _norm_qa_key(hist_stem)

    matched_entry = current_by_norm_q.get(nk)
    if matched_entry is None and current_by_norm_q:
        near = get_close_matches(nk, list(current_by_norm_q.keys()), n=1, cutoff=0.86)
        if near:
            matched_entry = current_by_norm_q[near[0]]
    if matched_entry is None:
        return None

    cur_q, cur_answers = matched_entry
    cur_ans_low = {str(a).strip().casefold() for a in cur_answers}
    if hist_target.casefold() in cur_ans_low:
        return None
    if len(cur_answers) >= 2:
        return cur_q, hist_target, cur_answers
    # 单一残留项且非二元（如仅保留了 Definitely）
    if len(cur_answers) == 1 and next(iter(cur_ans_low)) not in {e.lower() for e in _BINARY_HISTORY_ENDINGS}:
        return cur_q, hist_target, cur_answers
    return None


def build_ai_match_prompt(
    unmatched_history: list[str],
    current_qas: list[str],
    *,
    unmatched_years: dict[str, list[str]] | None = None,
    claimed_by_year: dict[str, list[str]] | None = None,
) -> str:
    """生成可直接上传或粘贴给 AI 的历史题答匹配提示词：
    1) 要求 AI 直接生成可下载的 qa_map.xlsx 供拖入 data/；
    2) 显式注入同年份 1 对 1 防冲突规则与已占用题单，避免触发 4.2 同年多对一冲突。
    """
    hist_block = "\n".join(f"- {h}" for h in unmatched_history)
    curr_block = "\n".join(f"- {c}" for c in current_qas)

    year_context_section = ""
    if unmatched_years or claimed_by_year:
        parts = [
            "=== year_context_for_collision_check (REFERENCE ONLY — DO NOT copy `[years: ...]` tags into the Excel file) ==="
        ]
        if unmatched_years:
            parts.append("# Years present for each item in unmatched_history_qa:")
            for h in unmatched_history:
                yrs = unmatched_years.get(h, [])
                if yrs:
                    parts.append(f"- {h}  [years: {', '.join(yrs)}]")
        if claimed_by_year:
            parts.append("\n# current_qa targets ALREADY CLAIMED by auto-matched items (DO NOT reuse these in the listed years):")
            for cqa in sorted(claimed_by_year):
                yrs = claimed_by_year[cqa]
                if yrs:
                    parts.append(f"- {cqa}  [already claimed in: {', '.join(yrs)}]")
        year_context_section = "\n\n" + "\n".join(parts) + "\n"

    return (
        "Task: Match every item in `unmatched_history_qa` to its corresponding item in `current_qa`, "
        "and generate a ready-to-download Excel file named `qa_map.xlsx` so I can drop it directly into my `data/` folder.\n\n"
        "Output format (REQUIRED):\n"
        "- Generate and provide a downloadable Excel file named `qa_map.xlsx` (first sheet).\n"
        "  (If your environment cannot export `.xlsx`, provide a downloadable `qa_map.csv` instead.)\n"
        "- Required exact column headers: `history_qa` and `current_qa`.\n"
        "- Optional 3rd column: `notes` (briefly flag uncertain matches, retired items, or items skipped to avoid same-year collisions; "
        "`survey-assess` automatically ignores extra columns).\n"
        "- Also print a short summary in chat highlighting any ambiguous, retired, or skipped-due-to-collision items so I can double-check before running.\n\n"
        "Strict matching rules (CRITICAL — violations will halt Stage 4.2):\n"
        "1. Include EVERY item from `unmatched_history_qa` exactly once (no omissions, no duplicate `history_qa` rows).\n"
        "2. Copy every string STRICTLY verbatim from the lists below (do NOT alter capitalization, spacing, quotes, or punctuation, and NEVER copy `[years: ...]` tags).\n"
        "3. Every non-blank `current_qa` MUST be copied verbatim from `current_qa` below (never invent new strings).\n"
        "4. STRICT 1-TO-1 PER YEAR (NO SAME-YEAR MANY-TO-ONE COLLISIONS):\n"
        "   - NEVER map two different `history_qa` items that share the same year to the SAME `current_qa`.\n"
        "   - NEVER map an `unmatched_history_qa` to a `current_qa` that is ALREADY CLAIMED in any of that item's years (see `already claimed in` below).\n"
        "   - Common trap: if a prior year kept separate scale levels (e.g., 'Strongly Agree' and 'Agree') or two sub-items while this year only has one combined `current_qa`, do NOT map both rows to the same `current_qa` — leave the uncomparable/extra row(s) COMPLETELY BLANK and explain in `notes` (e.g., 'Uncollapsed prior-year option; would collide in 2025 — aggregate in history file first or exclude').\n"
        "5. If a historical item was retired, has no true 1-to-1 equivalent this year, or would cause a same-year collision, leave the `current_qa` cell COMPLETELY BLANK "
        "(do NOT write 'None', 'N/A', 'Retired', or '-').\n"
        "6. Only match items that measure the same question stem AND the same response option/direction.\n\n"
        f"=== unmatched_history_qa ({len(unmatched_history)} items — copy `history_qa` verbatim from here) ===\n{hist_block}\n\n"
        f"=== current_qa ({len(current_qas)} items — copy `current_qa` verbatim from here) ===\n{curr_block}\n"
        f"{year_context_section}"
    )


def build_history_recode_prompt(mismatches: list[dict]) -> str:
    """针对第 4 步发现的「往年已二元重编码、本年未合并」题项，生成可直接传给 AI 输出 recode_patch.xlsx 的提示词。"""
    blocks = []
    for item in mismatches:
        raw_line = (
            f"  Full raw options in 1.2quan.csv (incl. negative/neutral): {item['raw_options']}\n"
            if item.get("raw_options")
            else ""
        )
        blocks.append(
            f"- Question (this year): {item['current_question']}\n"
            f"  Historical target answer(s): {item['history_targets']}\n"
            f"  Current displayed option(s) in Stage 4: {item['current_answers']}\n"
            f"{raw_line}".rstrip()
        )
    body = "\n".join(blocks)
    return (
        "Task: The survey questions below were collapsed to binary labels in prior years (e.g., `Yes` / `Agree` / `Satisfied`), "
        "but this year's responses are still uncollapsed (e.g., `Definitely`, `Probably`, `Probably not`). "
        "Generate a ready-to-download Excel file named `recode_patch.xlsx` so I can drop it into `data/` "
        "(auto-detected automatically when `RECODE_MAP_FILE = 'auto'`), "
        "OR drop it into `local_overrides/recode_map.xlsx` to apply permanently across all future projects.\n\n"
        "Output format (REQUIRED):\n"
        "- Generate and provide a downloadable Excel file named `recode_patch.xlsx` (first sheet).\n"
        "  (If your environment cannot export `.xlsx`, provide a downloadable `recode_patch.csv` instead.)\n"
        "- Required exact column headers: `question`, `raw_value`, `new_value`, `notes`.\n"
        "  - `question`: copy `Question (this year)` verbatim if the mapping is question-specific, "
        "OR leave BLANK if the rule is universal across surveys (e.g., `Definitely -> Yes`, `Definitely not -> No`).\n"
        "  - `raw_value`: copy EVERY raw option (both positive AND negative/neutral) verbatim.\n"
        "  - `new_value`: target binary label matching `Historical target answer(s)` for positive options, its natural binary opposite (`No` / `Disagree` / `Dissatisfied`) for negative options, "
        "or leave COMPLETELY BLANK to drop/exclude non-substantive options (e.g., `Unsure`, `Not applicable`, `Neutral`).\n"
        "  - `notes`: brief rationale for human review.\n"
        "- In chat, also provide a 2-line Python `RECODE` / `RECODE_BY_QUESTION` alternative snippet.\n\n"
        f"=== Questions needing Stage 1.3 recode alignment ({len(mismatches)} questions) ===\n{body}\n"
    )


def _find_same_year_collisions(history: pd.DataFrame, mapped_keys: pd.DataFrame) -> dict[str, list[str]]:
    """检测同一历史年份(group)下多个不同 history_qa 映射到同一个 current_qa 的冲突。"""
    matched = mapped_keys.loc[mapped_keys["match_status"].eq("matched"), ["history_qa", "current_qa"]].copy()
    if matched.empty or "group" not in history.columns:
        return {}
    merged = history[["history_qa", "group"]].drop_duplicates().merge(matched, on="history_qa", how="inner")
    if merged.empty:
        return {}

    collisions: dict[str, list[str]] = {}
    for (cqa, grp), sub in merged.groupby(["current_qa", "group"], sort=True):
        hqas = sorted(sub["history_qa"].astype(str).unique().tolist())
        if len(hqas) > 1:
            for h in hqas:
                peers = [x for x in hqas if x != h]
                collisions.setdefault(h, []).append(f"[{grp}] -> {cqa!r} (colliding with: {peers})")
    return collisions


def prep_fullmap(current, history, mapping=None):
    """
    把历史题答键连接到本年题答，分三层自动匹配：
    1. 用户在 QA_MAP_FILE 提供的显式映射（current_qa 为空表示显式排除该往年题）；
    2. 精确字符串匹配；
    3. 大小写/空格/标点归一化唯一匹配（自动解决轻微措辞或大小写漂移）。
    同时前置检测：
    - 本年漏重编码导致与历史二元标签口径不一致 (`ERROR: RECODE_MISMATCH_WITH_HISTORY`)；
    - 未匹配项 (`ERROR: UNMATCHED_HISTORY_QA`)；
    - 手工/AI 映射指向不存在的 `current_qa` (`ERROR: INVALID_MAPPED_CURRENT_QA`)；
    - 同年份多个历史题答映射到同一 `current_qa` (`ERROR: DUPLICATE_TARGET_SAME_YEAR`)。

    调用位置：template_alchemer/src/4.add_pct/4.1_2prep_fullmap.py。
    """
    keys = history[["history_qa"]].drop_duplicates().copy()
    keys["history_qa"] = keys["history_qa"].astype(str).str.strip()
    keys = keys.drop_duplicates(subset=["history_qa"]).reset_index(drop=True)
    keys["current_qa"] = pd.NA
    keys["match_method"] = ""

    current_keys = current[["current_qa", "question", "answer", "question_type"]].drop_duplicates().copy()
    current_keys["current_qa"] = current_keys["current_qa"].astype(str).str.strip()
    current_keys = current_keys.drop_duplicates(subset=["current_qa"]).reset_index(drop=True)
    exact_set = set(current_keys["current_qa"].dropna().astype(str))

    norm_buckets: dict[str, list[str]] = {}
    for cqa in exact_set:
        norm_buckets.setdefault(_norm_qa_key(cqa), []).append(cqa)
    unique_norm_map = {k: vals[0] for k, vals in norm_buckets.items() if len(vals) == 1}

    # 按归一化题干索引本年每道题下的所有展示答案，供反向检测漏重编码
    current_by_norm_q: dict[str, tuple[str, list[str]]] = {}
    for q_str, sub in current_keys.groupby("question", sort=False):
        ans_list = [str(a).strip() for a in sub["answer"].dropna().unique().tolist() if str(a).strip()]
        if ans_list:
            current_by_norm_q[_norm_qa_key(q_str)] = (str(q_str), ans_list)

    override_dict = {}
    if mapping is not None:
        m = mapping.copy()
        m.columns = [str(c).strip() for c in m.columns]
        if "history_qa" not in m.columns and "item" in m.columns:
            m = m.rename(columns={"item": "history_qa"})
        if "history_qa" not in m.columns or "current_qa" not in m.columns:
            raise ValueError("QA_MAP_FILE must contain `history_qa` and `current_qa` columns.")
        m = m[["history_qa", "current_qa"]].dropna(subset=["history_qa"]).copy()
        m["history_qa"] = m["history_qa"].astype(str).str.strip()
        m = m.loc[m["history_qa"].ne("")].copy()

        dup_hqa = m.loc[m.duplicated("history_qa", keep=False), "history_qa"].drop_duplicates().tolist()
        if dup_hqa:
            raise ValueError(
                f"QA_MAP_FILE contains {len(dup_hqa)} duplicate `history_qa` row(s) (samples: {dup_hqa[:5]}). "
                "Each `history_qa` may appear only once; remove duplicates and re-run."
            )

        cleaned_targets = []
        for raw_val in m["current_qa"]:
            if pd.isna(raw_val):
                cleaned_targets.append(pd.NA)
                continue
            s = str(raw_val).strip()
            if not s:
                cleaned_targets.append(pd.NA)
            elif s in exact_set:
                cleaned_targets.append(s)
            elif s.lower() in _EXCLUDE_PLACEHOLDERS:
                cleaned_targets.append(pd.NA)
            else:
                nk = _norm_qa_key(s)
                cleaned_targets.append(unique_norm_map.get(nk, s))
        m["current_qa"] = cleaned_targets
        override_dict = dict(zip(m["history_qa"], m["current_qa"]))

    for idx, row in keys.iterrows():
        hqa = str(row["history_qa"])
        if hqa in override_dict:
            target = override_dict[hqa]
            keys.at[idx, "current_qa"] = target
            keys.at[idx, "match_method"] = "excluded_by_map" if pd.isna(target) else "manual_map"
        elif hqa in exact_set:
            keys.at[idx, "current_qa"] = hqa
            keys.at[idx, "match_method"] = "exact"
        else:
            nk = _norm_qa_key(hqa)
            if nk in unique_norm_map:
                keys.at[idx, "current_qa"] = unique_norm_map[nk]
                keys.at[idx, "match_method"] = "normalized_auto"
            else:
                keys.at[idx, "current_qa"] = hqa
                keys.at[idx, "match_method"] = "unmatched"

    out = keys.merge(current_keys, how="left", on="current_qa", validate="many_to_one")
    out["match_status"] = "matched"
    out.loc[out.question.isna(), "match_status"] = "unmatched"
    out.loc[out.match_method.eq("excluded_by_map"), "match_status"] = "excluded"

    hist_clean_keys = history.copy()
    hist_clean_keys["history_qa"] = hist_clean_keys["history_qa"].astype(str).str.strip()
    collisions = _find_same_year_collisions(hist_clean_keys, out)

    all_current = sorted(exact_set)
    flags, suggestions, best_cands, sims, sevs = [], [], [], [], []
    recode_mismatch_map: dict[str, tuple[str, str, list[str]]] = {}

    for _, row in out.iterrows():
        st = row["match_status"]
        method = row["match_method"]
        hqa = str(row["history_qa"])
        if st == "unmatched":
            query_str = str(row["current_qa"]) if method == "manual_map" and pd.notna(row["current_qa"]) else hqa
            near = get_close_matches(query_str, all_current, n=2, cutoff=0.45)
            top = near[0] if near else ""
            sim = round(SequenceMatcher(None, _norm_qa_key(query_str), _norm_qa_key(top)).ratio(), 2) if top else 0.0
            best_cands.append(top)
            sims.append(sim)

            if method == "manual_map":
                flags.append("ERROR: INVALID_MAPPED_CURRENT_QA")
                suggestions.append(
                    f"Step 1 [OPEN]: data/4.0current.xlsx ({row['current_qa']!r} not found" + (f"; closest: {top!r}" if top else "") + "). Step 2 [EDIT]: Update qa_map.xlsx to exact verbatim current_qa (or leave blank to exclude). Step 3 [RERUN]: survey run --through 4."
                )
            else:
                rm = _detect_recode_mismatch_target(hqa, current_by_norm_q)
                if rm is not None:
                    cur_q, hist_target, cur_ans = rm
                    recode_mismatch_map[hqa] = rm
                    flags.append("ERROR: RECODE_MISMATCH_WITH_HISTORY")
                    suggestions.append(
                        f"Step 1 [OPEN]: data/4.1_2ai_recode_prompt.txt (prior year used binary {hist_target!r}, current year is uncollapsed {cur_ans}). "
                        "Step 2 [EDIT]: Drop data/recode_patch.xlsx into data/ (auto-detected by RECODE_MAP_FILE='auto'; or add to local_overrides/recode_map.xlsx). "
                        "Step 3 [RERUN]: survey run --through 4."
                    )
                else:
                    flags.append("ERROR: UNMATCHED_HISTORY_QA")
                    if near:
                        suggestions.append(
                            f"Step 1 [OPEN]: data/4.1_2qa_map_template.xlsx. Step 2 [EDIT]: Set current_qa to {top!r} (other close: {near[1:]}; leave blank if retired), save as data/qa_map.xlsx (auto-detected by QA_MAP_FILE='auto'; no config edit needed). Step 3 [RERUN]: survey run --through 4."
                        )
                    else:
                        suggestions.append(
                            "Step 1 [OPEN]: data/4.0current.xlsx or data/4.1_2ai_match_prompt.txt (no close auto-match). Step 2 [EDIT]: Save data/qa_map.xlsx (leave retired items blank; auto-detected by QA_MAP_FILE='auto'). Step 3 [RERUN]: survey run --through 4."
                        )
            sevs.append(0)
        elif hqa in collisions:
            best_cands.append(str(row["current_qa"]))
            sims.append(1.0)
            flags.append("ERROR: DUPLICATE_TARGET_SAME_YEAR")
            detail = "; ".join(collisions[hqa])
            suggestions.append(
                f"Step 1 [OPEN]: data/4.1_2map_fullqa.xlsx (same-year collision: {detail}). "
                "Step 2 [EDIT]: Keep 1-to-1 match in qa_map.xlsx and leave extra/retired rows blank (or aggregate equal-denominator options in the source history file first). Step 3 [RERUN]: survey run --through 4."
            )
            sevs.append(0)
        elif st == "excluded":
            best_cands.append("")
            sims.append(pd.NA)
            flags.append("OK (excluded)")
            suggestions.append("")
            sevs.append(1)
        else:
            best_cands.append(str(row["current_qa"]))
            sims.append(1.0)
            flags.append("OK" if method != "normalized_auto" else "OK (normalized auto-match)")
            suggestions.append("")
            sevs.append(2)

    out["suggested_current_qa"] = best_cands
    out["similarity"] = sims
    out["flag"] = flags
    out["suggestion"] = suggestions
    out["_sev"] = sevs
    from helperfunction import annotate_prep_impacts
    res = out.sort_values(["_sev", "history_qa"], kind="stable").drop(columns="_sev").reset_index(drop=True)
    res.attrs["recode_mismatch_map"] = recode_mismatch_map
    return annotate_prep_impacts(res, "4.1_2map_fullqa.xlsx")


def _lookup_raw_options_from_quan(project_dir, question_stem: str) -> list[str]:
    """若项目 data/1.2quan.csv 存在，补充该题在 Step 3.5 过滤前的完整原始选项列表供 AI 一次性写全正负向 Recode。"""
    quan_path = project_dir / "data" / "1.2quan.csv"
    if not quan_path.is_file():
        return []
    try:
        df = pd.read_csv(quan_path, dtype=str)
    except Exception:
        return []
    target_norm = _norm_qa_key(question_stem)
    for col in df.columns:
        c_norm = _norm_qa_key(col)
        if c_norm == target_norm or (":" in str(col) and _norm_qa_key(str(col).split(":", 1)[1]) == target_norm):
            vals = df[col].dropna().astype(str).str.strip()
            vals = vals[vals.ne("")]
            return sorted(vals.unique().tolist())
    return []


def discover_auto_qa_map_file(
    project_dir: Path,
    raw_file: str | None = None,
    exclude_files=(),
) -> str | None:
    """When QA_MAP_FILE == 'auto', auto-discover a drop-in QA mapping file in data/ (e.g. qa_map.xlsx).

    Matches qa_map* / qa-map* / map_qa* / history_map* / question_map* / fullmap* (.xlsx/.xls/.xlsm/.csv),
    strictly ignoring pipeline-numbered artifacts (e.g. 4.1_2qa_map_template.xlsx, 4.1_2map_fullqa.xlsx),
    Excel lockfiles (~$*), raw_file, rosters, and recode patch maps.
    """
    data_dir = Path(project_dir) / "data"
    if not data_dir.is_dir():
        return None
    excluded = {
        Path(str(f)).name.lower()
        for f in (raw_file, *(exclude_files or ()))
        if f and str(f).strip().lower() != "auto"
    }
    candidates = []
    for item in sorted(data_dir.iterdir()):
        if not item.is_file() or item.suffix.lower() not in {".xlsx", ".xls", ".xlsm", ".csv"}:
            continue
        low = item.name.lower()
        if low in excluded or low.startswith(("~$", ".")) or re.match(r"^\d+\.\d+", low):
            continue
        if re.search(r"(?:^|[_\-\s])(?:pop|population|roster|recode|major[_\-\s]?to[_\-\s]?school|map[_\-\s]?curriculum)", low):
            continue
        if re.search(r"(?:^|[_\-\s])(?:qa[_\-\s]?map|map[_\-\s]?qa|history[_\-\s]?map|question[_\-\s]?map|fullmap)", low):
            candidates.append(item.name)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        raise ValueError(
            f"QA_MAP_FILE='auto' found multiple candidate QA map files in data/: {candidates}. "
            "Keep only one QA map file in data/ or set an explicit QA_MAP_FILE filename (or None) in src/0.setup/0_4history.py."
        )
    return None


def run_prep_fullmap(p):
    """Pipeline runner for Step 4.1_2: supports QA_MAP_FILE='auto' drop-in discovery and logs alignment audit."""
    if p.HISTORY_FILE:
        qa_map_cfg = getattr(p, "QA_MAP_FILE", None)
        auto_detected_qa_map = False
        if isinstance(qa_map_cfg, str) and qa_map_cfg.strip().lower() == "auto":
            qa_map_cfg = discover_auto_qa_map_file(
                p.PROJECT,
                raw_file=getattr(p, "RAW_FILE", None),
                exclude_files=(
                    getattr(p, "HISTORY_FILE", None),
                    getattr(p, "POP_FILE", None),
                    getattr(p, "RECODE_MAP_FILE", None),
                    getattr(p, "LOOKUP_FILE", None),
                ),
            )
            p.QA_MAP_FILE = qa_map_cfg
            auto_detected_qa_map = bool(qa_map_cfg)
            if qa_map_cfg:
                print(f" [Auto-detected QA map: {qa_map_cfg}]", end="", flush=True)

        mapping = p.read(p.QA_MAP_FILE) if p.QA_MAP_FILE else None
        p.fullmap = p.record("4.1_2map_fullqa.xlsx", prep_fullmap(p.current, p.history, mapping))
        unmatched = p.fullmap.loc[p.fullmap["match_status"].eq("unmatched")]
        recode_mis = p.fullmap.loc[p.fullmap["flag"].eq("ERROR: RECODE_MISMATCH_WITH_HISTORY")]
        collisions = p.fullmap.loc[p.fullmap["flag"].eq("ERROR: DUPLICATE_TARGET_SAME_YEAR")]
        n_unmatched = int(len(unmatched))
        n_recode_mis = int(len(recode_mis))
        n_collision = int(len(collisions))

        if n_unmatched or n_collision:
            tpl = p.fullmap[
                ["history_qa", "current_qa", "suggested_current_qa", "similarity", "match_status", "flag", "suggestion"]
            ].copy()
            tpl.loc[tpl["match_status"].eq("unmatched"), "current_qa"] = ""
            p.record("4.1_2qa_map_template.xlsx", tpl)

        # 若存在「往年已二元重编码、本年漏重编码」的题项，单独生成 data/4.1_2ai_recode_prompt.txt
        if n_recode_mis:
            rm_map = p.fullmap.attrs.get("recode_mismatch_map", {})
            grouped: dict[str, dict] = {}
            for hqa in recode_mis["history_qa"].astype(str).tolist():
                if hqa not in rm_map:
                    continue
                cur_q, hist_target, cur_ans = rm_map[hqa]
                entry = grouped.setdefault(
                    cur_q,
                    {
                        "current_question": cur_q,
                        "history_targets": [],
                        "current_answers": cur_ans,
                        "raw_options": _lookup_raw_options_from_quan(p.PROJECT, cur_q),
                    },
                )
                if hist_target not in entry["history_targets"]:
                    entry["history_targets"].append(hist_target)
            if grouped:
                rc_prompt = build_history_recode_prompt(list(grouped.values()))
                (p.PROJECT / "data" / "4.1_2ai_recode_prompt.txt").write_text(rc_prompt, encoding="utf-8")

        # 其余未匹配项生成 data/4.1_2ai_match_prompt.txt（供题干改写对齐）
        non_recode_unmatched = unmatched.loc[~unmatched["flag"].eq("ERROR: RECODE_MISMATCH_WITH_HISTORY")]
        if not non_recode_unmatched.empty:
            hist_df = p.history.copy()
            hist_df["history_qa"] = hist_df["history_qa"].astype(str).str.strip()
            hist_df["_yr"] = hist_df["group"].astype(str).str.replace(r"(?i)^year:\s*", "", regex=True).str.strip()

            unmatched_list = non_recode_unmatched["history_qa"].astype(str).tolist()
            unmatched_set = set(unmatched_list)
            unmatched_years: dict[str, list[str]] = {}
            for hqa, sub in hist_df.loc[hist_df["history_qa"].isin(unmatched_set)].groupby("history_qa"):
                unmatched_years[str(hqa)] = sorted(sub["_yr"].dropna().unique().tolist())

            matched_df = p.fullmap.loc[p.fullmap["match_status"].eq("matched"), ["history_qa", "current_qa"]]
            claimed_by_year: dict[str, list[str]] = {}
            if not matched_df.empty:
                m_hist = hist_df[["history_qa", "_yr"]].merge(matched_df, on="history_qa", how="inner")
                for cqa, sub in m_hist.groupby("current_qa"):
                    claimed_by_year[str(cqa)] = sorted(sub["_yr"].dropna().unique().tolist())

            prompt_txt = build_ai_match_prompt(
                unmatched_list,
                sorted(p.current["current_qa"].dropna().astype(str).unique().tolist()),
                unmatched_years=unmatched_years,
                claimed_by_year=claimed_by_year,
            )
            (p.PROJECT / "data" / "4.1_2ai_match_prompt.txt").write_text(prompt_txt, encoding="utf-8")

        notices = []
        if n_recode_mis:
            notices.append(f"{n_recode_mis} missed recode(s) -> data/4.1_2ai_recode_prompt.txt")
        if not non_recode_unmatched.empty:
            notices.append(
                f"{len(non_recode_unmatched)} unmatched -> data/4.1_2qa_map_template.xlsx & data/4.1_2ai_match_prompt.txt"
            )
        if n_collision:
            notices.append(f"{n_collision} same-year collision(s) -> data/4.1_2map_fullqa.xlsx")
        if notices:
            print(f" [Stage 4.1_2: {'; '.join(notices)}]", end="", flush=True)

        if hasattr(p, "add_note"):
            n_matched = int(p.fullmap["match_status"].eq("matched").sum())
            n_excl = int(p.fullmap["match_status"].eq("excluded").sum())
            map_src = (
                f"QA_MAP_FILE={p.QA_MAP_FILE}" + (" (auto-detected from data/)" if auto_detected_qa_map else "")
                if p.QA_MAP_FILE
                else "QA_MAP_FILE='auto' (no drop-in qa_map* in data/; exact + normalized auto-match)"
            )
            detail_parts = [f"{map_src}; matched={n_matched}, excluded={n_excl}, unmatched={n_unmatched}"]
            if n_recode_mis:
                detail_parts.append(f"missed recode(s)={n_recode_mis} -> data/4.1_2ai_recode_prompt.txt")
            if n_collision:
                detail_parts.append(f"same-year collision(s)={n_collision}")
            p.add_note(
                "4.1_2",
                "Historical QA Alignment & QA Map",
                "; ".join(detail_parts),
                review_file="data/4.1_2map_fullqa.xlsx",
                edit_where="Drop data/qa_map.xlsx (auto-detected by QA_MAP_FILE='auto') or edit src/0.setup/0_4history.py",
                severity="warn" if (n_unmatched or n_recode_mis or n_collision) else "info",
            )
