def update_history(history, fullmap):
    """
    输入标准化历史表和 4.1 映射。未匹配行、同年份多对一冲突行或非法百分比均停止流程并给出精确诊断定位。
    返回仅保留已确认匹配的历史行。

    调用位置：template_alchemer/src/4.add_pct/4.2update_history.py。
    """
    missing = fullmap.loc[fullmap.match_status.eq("unmatched"), "history_qa"]
    if not missing.empty:
        raise ValueError(
            f"{len(missing)} 个历史题答未匹配，请查看 data/4.1_2map_fullqa.xlsx，"
            "手工编辑 data/4.1_2qa_map_template.xlsx 或把 data/4.1_2ai_match_prompt.txt 传给 AI 生成 qa_map.xlsx 后更新 QA_MAP_FILE"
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
        preview = "；".join(examples[:5])
        raise ValueError(
            f"同年多个历史行映射到相同题答（共 {total_conflicts} 组冲突；示例：{preview}），须核对分子和分母再合并。"
            "请打开 data/4.1_2map_fullqa.xlsx（已置顶标为 ERROR: DUPLICATE_TARGET_SAME_YEAR）："
            "若属多余/旧量表项，在 qa_map.xlsx 仅保留 1 条 1 对 1 匹配、其余行 current_qa 留空排除；"
            "若属往年拆分的互斥选项，请先在历史源表中按相同分母合并后再运行。"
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
            f"历史百分比应为 0 到 1 的比例（发现 {int(invalid_mask.sum())} 行越界，示例：{bad_rows}）。"
            "请确认历史表使用 0–1 小数（如 0.56）或带百分号字符串（如 '56%'），而非裸数字 56。"
        )
    return out


def run_update_history(p):
    """由项目 src/4.add_pct/4.2update_history.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 update_history 说明。
    """
    if p.HISTORY_FILE:
        p.history = p.record("4.2history_qaupdated.csv", update_history(p.history, p.fullmap))
