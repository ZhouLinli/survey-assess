from difflib import SequenceMatcher, get_close_matches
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


def _norm_qa_key(text) -> str:
    """大小写、空格、NBSP 与标点不敏感的归一化匹配键（兼容往年题干末尾带 `?`/`:` 与今年去掉标点的差异）。"""
    s = str(text).replace("\xa0", " ").strip().lower()
    s = re.sub(r"[^\w\u4e00-\u9fff]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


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


def _find_same_year_collisions(history: pd.DataFrame, mapped_keys: pd.DataFrame) -> dict[str, list[str]]:
    """检测同一历史年份(group)下多个不同 history_qa 映射到同一个 current_qa 的冲突。
    返回 {history_qa: [冲突描述字符串, ...]}。
    """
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
                collisions.setdefault(h, []).append(f"[{grp}] -> {cqa!r}（同组冲突项：{peers}）")
    return collisions


def prep_fullmap(current, history, mapping=None):
    """
    把历史题答键连接到本年题答，分三层自动匹配：
    1. 用户在 QA_MAP_FILE 提供的显式映射（current_qa 为空表示显式排除该往年题）；
    2. 精确字符串匹配；
    3. 大小写/空格/标点归一化唯一匹配（自动解决轻微措辞或大小写漂移）。
    同时前置检测：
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

    override_dict = {}
    if mapping is not None:
        m = mapping.copy()
        m.columns = [str(c).strip() for c in m.columns]
        if "history_qa" not in m.columns and "item" in m.columns:
            m = m.rename(columns={"item": "history_qa"})
        if "history_qa" not in m.columns or "current_qa" not in m.columns:
            raise ValueError("QA_MAP_FILE 必须包含两列：history_qa 与 current_qa")
        m = m[["history_qa", "current_qa"]].dropna(subset=["history_qa"]).copy()
        m["history_qa"] = m["history_qa"].astype(str).str.strip()
        m = m.loc[m["history_qa"].ne("")].copy()

        dup_hqa = m.loc[m.duplicated("history_qa", keep=False), "history_qa"].drop_duplicates().tolist()
        if dup_hqa:
            raise ValueError(
                f"QA_MAP_FILE 中存在 {len(dup_hqa)} 个重复的 history_qa 行（示例：{dup_hqa[:5]}）。"
                "每个 history_qa 在映射表中只能出现一次，请删除重复行后重跑。"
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
                # 容错恢复：AI/Excel 轻微弯引号、多余空格或标点差异自动归一化回精确 current_qa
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

    # 检测同年份多对一冲突（多个 history_qa 映射到同一个 current_qa）
    hist_clean_keys = history.copy()
    hist_clean_keys["history_qa"] = hist_clean_keys["history_qa"].astype(str).str.strip()
    collisions = _find_same_year_collisions(hist_clean_keys, out)

    all_current = sorted(exact_set)
    flags, suggestions, best_cands, sims, sevs = [], [], [], [], []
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
                    f"QA_MAP_FILE 中填写的 {row['current_qa']!r} 不在本年 current_qa 清单中"
                    + (f"（最相近：{top!r}）；请改为精确原文或留空排除" if top else "；请对照 data/4.0current.xlsx 修正或留空排除")
                )
            else:
                flags.append("ERROR: UNMATCHED_HISTORY_QA")
                if near:
                    suggestions.append(
                        f"打开 data/4.1_2qa_map_template.xlsx 将该行 current_qa 改为 {top!r}（其他相近：{near[1:]}；若今年已停用则留空），另存后在 0_4history.py 配置 QA_MAP_FILE"
                    )
                else:
                    suggestions.append(
                        "未找到高相似项；对照 data/4.0current.xlsx 或将 data/4.1_2ai_match_prompt.txt 传给 AI 直接生成可下载的 data/qa_map.xlsx（停用题留空表示排除）"
                    )
            sevs.append(0)
        elif hqa in collisions:
            best_cands.append(str(row["current_qa"]))
            sims.append(1.0)
            flags.append("ERROR: DUPLICATE_TARGET_SAME_YEAR")
            detail = "; ".join(collisions[hqa])
            suggestions.append(
                f"同年份多对一冲突：{detail}。解决方式：1) 若其中某条为停用/多余项，在 qa_map.xlsx 仅保留 1 条匹配、其余行 current_qa 留空（排除）；"
                "2) 若往年将同一题拆为多级选项（如 Strongly Agree + Agree）而今年合并，须先在历史表中核对相同分母并合并后再运行。"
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
    return out.sort_values(["_sev", "history_qa"], kind="stable").drop(columns="_sev").reset_index(drop=True)


def run_prep_fullmap(p):
    """由项目 src/4.add_pct/4.1_2prep_fullmap.py 调用。p 为本次项目状态。"""
    if p.HISTORY_FILE:
        mapping = p.read(p.QA_MAP_FILE) if p.QA_MAP_FILE else None
        p.fullmap = p.record("4.1_2map_fullqa.xlsx", prep_fullmap(p.current, p.history, mapping))
        unmatched = p.fullmap.loc[p.fullmap["match_status"].eq("unmatched")]
        collisions = p.fullmap.loc[p.fullmap["flag"].eq("ERROR: DUPLICATE_TARGET_SAME_YEAR")]
        n_unmatched = int(len(unmatched))
        n_collision = int(len(collisions))

        if n_unmatched or n_collision:
            tpl = p.fullmap[
                ["history_qa", "current_qa", "suggested_current_qa", "similarity", "match_status", "flag", "suggestion"]
            ].copy()
            tpl.loc[tpl["match_status"].eq("unmatched"), "current_qa"] = ""
            p.record("4.1_2qa_map_template.xlsx", tpl)

        if n_unmatched:
            hist_df = p.history.copy()
            hist_df["history_qa"] = hist_df["history_qa"].astype(str).str.strip()
            hist_df["_yr"] = hist_df["group"].astype(str).str.replace(r"(?i)^year:\s*", "", regex=True).str.strip()

            unmatched_list = unmatched["history_qa"].astype(str).tolist()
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
            prompt_path = p.PROJECT / "data" / "4.1_2ai_match_prompt.txt"
            prompt_path.write_text(prompt_txt, encoding="utf-8")

        notices = []
        if n_unmatched:
            notices.append(f"{n_unmatched} 条未匹配 -> 已生成 data/4.1_2qa_map_template.xlsx 与 data/4.1_2ai_match_prompt.txt")
        if n_collision:
            notices.append(f"{n_collision} 条同年份多对一冲突 -> 详见 data/4.1_2map_fullqa.xlsx 置顶 ERROR")
        if notices:
            print(f" [发现 {'；'.join(notices)}]", end="", flush=True)
