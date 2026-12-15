def update_history(history, fullmap):
    """
    输入标准化历史表和 4.1 映射。未匹配行停止流程；在 data/4.1_2map_fullqa.xlsx 查看 unmatched 并填写 QA_MAP_FILE。返回仅保留已确认匹配的历史行。

    调用位置：template_alchemer/src/4.add_pct/4.2update_history.py。
    """
    missing = fullmap.loc[fullmap.match_status.eq("unmatched"), "history_qa"]
    if not missing.empty:
        raise ValueError(f"{len(missing)} 个历史题答未匹配，请检查 data/4.1_2map_fullqa.xlsx 并更新 QA_MAP_FILE")
    out = history.merge(fullmap, on="history_qa", validate="many_to_one")
    out = out.loc[out.match_status.eq("matched")].copy()
    if out.duplicated(["question", "answer", "group"]).any():
        raise ValueError("同年多个历史行映射到相同题答，须核对分子和分母再合并")
    invalid = out.question_type.ne("num_sum") & ~out.percent.between(0, 1)
    if invalid.any():
        raise ValueError("历史百分比应为 0 到 1 的比例")
    return out


def run_update_history(p):
    """由项目 src/4.add_pct/4.2update_history.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 update_history 说明。
    """
    if p.HISTORY_FILE:
        p.history = p.record("4.2history_qaupdated.csv", update_history(p.history, p.fullmap))
