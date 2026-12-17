def update_history(history, fullmap):
    """
    输入标准化历史表和 4.1 映射。未匹配行、同年份多对一冲突行或非法百分比均停止流程并给出精确诊断定位。
    返回仅保留已确认匹配的历史行。

    调用位置：template_alchemer/src/4.add_pct/4.2update_history.py。
    """
    missing = fullmap.loc[fullmap.match_status.eq("unmatched"), "history_qa"]
    if not missing.empty:
        raise ValueError(
            f"{len(missing)} historical question-answer key(s) unmatched. Review data/4.1_2map_fullqa.xlsx, "
            "edit data/4.1_2qa_map_template.xlsx (or use data/4.1_2ai_match_prompt.txt) and drop data/qa_map.xlsx into data/ (auto-detected when QA_MAP_FILE='auto', or set QA_MAP_FILE in src/0.setup/0_4history.py)."
        )

    hist = history.copy()
    hist["history_qa"] = hist["history_qa"].astype(str).str.strip()
    out = hist.merge(fullmap, on="history_qa", validate="many_to_one")
    out = out.loc[out.match_status.eq("matched")].copy()

    dup_mask = out.duplicated(["question", "answer", "group"], keep=False)
    if dup_mask.any():
        examples = []
        for (grp, q, a), sub in out.loc[dup_mask].groupby(["group", "question", "answer"], sort=True):
            hqas = sorted(sub["history_qa"].astype(str).unique().tolist())
            examples.append(f"[{grp}] '{q} {a}' <= {hqas}")
        total_conflicts = len(examples)
        preview = "; ".join(examples[:5])
        raise ValueError(
            f"Same-year many-to-one mapping collision ({total_conflicts} conflict(s); samples: {preview}). "
            "Open data/4.1_2map_fullqa.xlsx (flagged ERROR: DUPLICATE_TARGET_SAME_YEAR): "
            "keep only one 1-to-1 match in qa_map.xlsx and leave extra/retired rows blank, "
            "or aggregate mutually exclusive options with identical denominators in the source history file first."
        )

    invalid_mask = out.question_type.ne("num_sum") & ~out.percent.between(0, 1)
    if invalid_mask.any():
        bad_rows = (
            out.loc[invalid_mask, ["group", "history_qa", "percent"]]
            .head(5)
            .apply(lambda r: f"[{r['group']}] {r['history_qa']}={r['percent']}", axis=1)
            .tolist()
        )
        raise ValueError(
            f"Historical percentages must be proportions in [0, 1] ({int(invalid_mask.sum())} out-of-range row(s), samples: {bad_rows}). "
            "Store rates as 0-1 decimals (e.g., 0.56) or percentage strings (e.g., '56%'), not bare numbers like 56."
        )
    return out


def run_update_history(p):
    """由项目 src/4.add_pct/4.2update_history.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 update_history 说明。
    """
    if p.HISTORY_FILE:
        p.history = p.record("4.2history_qaupdated.csv", update_history(p.history, p.fullmap))
