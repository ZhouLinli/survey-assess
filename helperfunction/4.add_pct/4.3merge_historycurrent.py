import pandas as pd


def merge_history_current(current, history=None):
    """
    将本年和可选往年按标准七列纵向拼接。相同题答及年份不能出现两次。没有历史时也可生成当年年份行。

    调用位置：template_alchemer/src/4.add_pct/4.3merge_historycurrent.py。
    """
    out = current.drop(columns="current_qa")
    if history is not None:
        overlap_years = sorted(set(out["group"].dropna().astype(str)) & set(history["group"].dropna().astype(str)))
        out = pd.concat([out, history.loc[:, out.columns]], ignore_index=True)
    else:
        overlap_years = []

    dup_mask = out.duplicated(["question", "answer", "group"], keep=False)
    if dup_mask.any():
        examples = (
            out.loc[dup_mask, ["group", "question", "answer"]]
            .drop_duplicates()
            .head(5)
            .apply(lambda r: f"[{r['group']}] {r['question']} {r['answer']}", axis=1)
            .tolist()
        )
        hint = (
            f"History file already contains current survey year(s) {overlap_years}. Verify YEAR has been updated to the current year in src/0.setup/0_0filepath.py, or exclude/remove current-year rows from the history file."
            if overlap_years
            else "Check label cleaning and historical QA mappings for duplicate question-answer pairs."
        )
        raise ValueError(f"Duplicate (question, answer, year) rows detected (samples: {examples}). {hint}")
    return out


def run_merge_history_current(p):
    """由项目 src/4.add_pct/4.3merge_historycurrent.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 merge_history_current 说明。
    """
    p.years = p.record("4.3merged.csv", merge_history_current(p.current, getattr(p, "history", None)))
