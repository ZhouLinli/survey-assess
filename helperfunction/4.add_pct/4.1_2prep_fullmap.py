def prep_fullmap(current, history, mapping=None):
    """
    把历史题答键连接到本年题答。可选映射表两列 history_qa、current_qa。缺省相同文字自动匹配；显式空目标表示项目决定排除；未知目标或歧义报错。返回供 4.2 使用的可审计映射。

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
    return out


def run_prep_fullmap(p):
    """由项目 src/4.add_pct/4.1_2prep_fullmap.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 prep_fullmap 说明。
    """
    if p.HISTORY_FILE:
        mapping = p.read(p.QA_MAP_FILE) if p.QA_MAP_FILE else None
        p.fullmap = p.record("4.1_2map_fullqa.xlsx", prep_fullmap(p.current, p.history, mapping))
