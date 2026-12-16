from difflib import SequenceMatcher, get_close_matches
import re
import pandas as pd


def _norm_qa_key(text) -> str:
    """大小写、空格、NBSP 与标点不敏感的归一化匹配键（兼容往年题干末尾带 `?`/`:` 与今年去掉标点的差异）。"""
    s = str(text).replace("\xa0", " ").strip().lower()
    s = re.sub(r"[^\w\u4e00-\u9fff]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def build_ai_match_prompt(unmatched_history: list[str], current_qas: list[str]) -> str:
    """生成可直接粘贴给 AI 的历史题答匹配提示词（严格保留原字符串大小写与拼写）。"""
    hist_block = "\n".join(f"- {h}" for h in unmatched_history)
    curr_block = "\n".join(f"- {c}" for c in current_qas)
    return (
        "Please match each item in `unmatched_history_qa` to its corresponding item in `current_qa`.\n"
        "Strict rules:\n"
        "1. Output a 2-column table with exact headers: `history_qa` and `current_qa`.\n"
        "2. Copy every string STRICTLY verbatim (do NOT alter capitalization, spacing, or punctuation).\n"
        "3. If a historical item was retired or has no equivalent this year, leave `current_qa` blank.\n"
        "4. Do not invent new `current_qa` strings that are not in the list below.\n\n"
        f"=== unmatched_history_qa ({len(unmatched_history)} items) ===\n{hist_block}\n\n"
        f"=== current_qa ({len(current_qas)} items) ===\n{curr_block}\n"
    )


def prep_fullmap(current, history, mapping=None):
    """
    把历史题答键连接到本年题答，分三层自动匹配：
    1. 用户在 QA_MAP_FILE 提供的显式映射（current_qa 为空表示显式排除该往年题）；
    2. 精确字符串匹配；
    3. 大小写/空格/标点归一化唯一匹配（自动解决轻微措辞或大小写漂移）。
    仍未匹配的行自动附上 `flag`、`suggested_current_qa`、`similarity` 与 `suggestion`。

    调用位置：template_alchemer/src/4.add_pct/4.1_2prep_fullmap.py。
    """
    keys = history[["history_qa"]].drop_duplicates().copy()
    keys["current_qa"] = pd.NA
    keys["match_method"] = ""

    current_keys = current[["current_qa", "question", "answer", "question_type"]].drop_duplicates().copy()
    exact_set = set(current_keys["current_qa"].dropna().astype(str))

    norm_buckets: dict[str, list[str]] = {}
    for cqa in exact_set:
        norm_buckets.setdefault(_norm_qa_key(cqa), []).append(cqa)
    unique_norm_map = {k: vals[0] for k, vals in norm_buckets.items() if len(vals) == 1}

    override_dict = {}
    if mapping is not None:
        m = mapping.copy()
        if "history_qa" not in m.columns and "item" in m.columns:
            m = m.rename(columns={"item": "history_qa"})
        if "history_qa" not in m.columns or "current_qa" not in m.columns:
            raise ValueError("QA_MAP_FILE 必须包含两列：history_qa 与 current_qa")
        m = m[["history_qa", "current_qa"]].dropna(subset=["history_qa"]).copy()
        m["history_qa"] = m["history_qa"].astype(str)
        c_str = m["current_qa"].astype("string").str.strip()
        m["current_qa"] = m["current_qa"].mask(c_str.isna() | c_str.eq(""), pd.NA)
        override_dict = m.set_index("history_qa", verify_integrity=True)["current_qa"].to_dict()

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

    all_current = sorted(exact_set)
    flags, suggestions, best_cands, sims, sevs = [], [], [], [], []
    for _, row in out.iterrows():
        st = row["match_status"]
        hqa = str(row["history_qa"])
        if st == "unmatched":
            near = get_close_matches(hqa, all_current, n=2, cutoff=0.45)
            top = near[0] if near else ""
            sim = round(SequenceMatcher(None, _norm_qa_key(hqa), _norm_qa_key(top)).ratio(), 2) if top else 0.0
            best_cands.append(top)
            sims.append(sim)
            flags.append("ERROR: UNMATCHED_HISTORY_QA")
            if near:
                suggestions.append(
                    f"打开 data/4.1_2qa_map_template.xlsx 将该行 current_qa 改为 {top!r}（其他相近：{near[1:]}；若今年已停用则留空），另存后在 0_4history.py 配置 QA_MAP_FILE"
                )
            else:
                suggestions.append(
                    "未找到高相似项；对照 data/4.0current.xlsx 或直接粘贴 data/4.1_2ai_match_prompt.txt 给 AI 批量匹配（停用题留空表示排除）"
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
            flags.append("OK" if row["match_method"] != "normalized_auto" else "OK (normalized auto-match)")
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
        n_err = int(len(unmatched))
        if n_err:
            tpl = p.fullmap[["history_qa", "current_qa", "suggested_current_qa", "similarity", "match_status"]].copy()
            tpl.loc[tpl["match_status"].eq("unmatched"), "current_qa"] = ""
            p.record("4.1_2qa_map_template.xlsx", tpl)
            prompt_txt = build_ai_match_prompt(
                unmatched["history_qa"].astype(str).tolist(),
                sorted(p.current["current_qa"].dropna().astype(str).unique().tolist()),
            )
            prompt_path = p.PROJECT / "data" / "4.1_2ai_match_prompt.txt"
            prompt_path.write_text(prompt_txt, encoding="utf-8")
            print(
                f" [发现 {n_err} 条历史题答未匹配 -> 已生成 data/4.1_2qa_map_template.xlsx 与 data/4.1_2ai_match_prompt.txt]",
                end="",
                flush=True,
            )
