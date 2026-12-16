from difflib import get_close_matches


def prep_fullmap(current, history, mapping=None):
    """
    把历史题答键连接到本年题答。可选映射表两列 history_qa、current_qa。
    缺省相同文字自动匹配；显式空目标表示项目决定排除；未匹配行自动附加 flag 与模糊匹配 suggestion。
    返回供 4.2 使用的可审计映射表（data/4.1_2map_fullqa.xlsx）。

    调用位置：template_alchemer/src/4.add_pct/4.1_2prep_fullmap.py。
    """
    keys = history[["history_qa"]].drop_duplicates().copy()
    keys["current_qa"] = keys.history_qa
    if mapping is not None:
        mapping = mapping.rename(columns={"item": "history_qa"} if "history_qa" not in mapping else {})
        overrides = mapping.set_index("history_qa", verify_integrity=True).current_qa
        match = keys.history_qa.isin(overrides.index)
        keys.loc[match, "current_qa"] = keys.loc[match, "history_qa"].map(overrides)
    current_keys = current[["current_qa", "question", "answer", "question_type"]].drop_duplicates()
    out = keys.merge(current_keys, how="left", on="current_qa", validate="many_to_one")
    out["match_status"] = "matched"
    out.loc[out.question.isna(), "match_status"] = "unmatched"
    out.loc[out.current_qa.isna(), "match_status"] = "excluded"

    # 附加直观的 flag 与 suggestion（带模糊推荐），把未匹配行排到最前方便一眼修复
    all_current = [str(x) for x in current_keys["current_qa"].dropna().unique().tolist()]
    flags = []
    suggestions = []
    sevs = []
    for _, row in out.iterrows():
        st = row["match_status"]
        hqa = str(row["history_qa"])
        if st == "unmatched":
            near = get_close_matches(hqa, all_current, n=2, cutoff=0.45)
            flags.append("ERROR: UNMATCHED_HISTORY_QA")
            if near:
                suggestions.append(
                    f"在 QA_MAP_FILE 中将 history_qa={hqa!r} 映射到相近项 {near}（若该题今年已停用则将 current_qa 留空以显式排除）"
                )
            else:
                suggestions.append(
                    f"未找到高相似项；请对照 data/4.0current.xlsx 在 QA_MAP_FILE 填写 current_qa，或留空以显式排除"
                )
            sevs.append(0)
        elif st == "excluded":
            flags.append("OK (excluded)")
            suggestions.append("")
            sevs.append(1)
        else:
            flags.append("OK")
            suggestions.append("")
            sevs.append(2)

    out["flag"] = flags
    out["suggestion"] = suggestions
    out["_sev"] = sevs
    return out.sort_values(["_sev", "history_qa"], kind="stable").drop(columns="_sev").reset_index(drop=True)


def run_prep_fullmap(p):
    """由项目 src/4.add_pct/4.1_2prep_fullmap.py 调用。p 为本次项目状态。"""
    if p.HISTORY_FILE:
        mapping = p.read(p.QA_MAP_FILE) if p.QA_MAP_FILE else None
        p.fullmap = p.record("4.1_2map_fullqa.xlsx", prep_fullmap(p.current, p.history, mapping))
        n_err = int(p.fullmap["flag"].str.startswith("ERROR:").sum())
        if n_err:
            print(f" [发现 {n_err} 条历史题答未匹配 -> 详见 data/4.1_2map_fullqa.xlsx]", end="", flush=True)
