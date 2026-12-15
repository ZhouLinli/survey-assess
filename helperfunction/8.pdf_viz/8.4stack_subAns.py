import pandas as pd
import textwrap
import altair as alt



def subanswer_chart(rows):
    """
    输入单题的子项和量表答案。每个子项、每个组一条独立条形，共用原始百分比坐标。返回分面图，避免把不同子项的比例相加。

    调用位置：template_alchemer/src/8.pdf_viz/8.4stack_subAns.py。
    """
    # Each line is an item × subgroup; use the original proportions, never normalize the visible rows.
    data = rows.copy()
    data["subanswer"] = data.subanswer.fillna(data.answer)
    order = rows.attrs.get("answer_order", sorted(data.answer.unique()))
    data["_order"] = data.answer.map({value: i for i, value in enumerate(order)})
    data = data.sort_values(["subanswer_num", "group_detail_num", "_order"], kind="stable")
    group_columns = ["subanswer", "group_detail"]
    data["end"] = data.groupby(group_columns, sort=False).percent.cumsum()
    data["start"] = data.end - data.percent
    data["mid"] = (data.start + data.end) / 2
    many_groups = data.group_detail.nunique() > 1
    def label(row):
        """8.4 图中每个条形的行标签。输入一个子项及组别的明细行，返回换行题干和本条分母。"""
        item = textwrap.fill(str(row.subanswer), width=48)
        parts = []
        if many_groups:
            parts.append(str(row.group_detail))
        if pd.notna(row.total_n):
            parts.append(f"n={int(row.total_n)}")
        suffix = ", ".join(parts)
        return f"{item}\n({suffix})" if suffix else item

    data["row_label"] = data.apply(label, axis=1)
    levels = data.row_label.unique().tolist()
    step = max(44, 14 * max(len(v.splitlines()) for v in levels) + 10)
    base = alt.Chart(data).encode(y=alt.Y("row_label:N", title=None, sort=levels,
        axis=alt.Axis(labelExpr="split(datum.label, '\\n')", labelLimit=0, labelPadding=8)))
    bars = base.mark_bar(size=20).encode(
        x=alt.X("start:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%"), title=None),
        x2="end:Q", color=alt.Color("answer:N", title=None, scale=alt.Scale(domain=order), legend=alt.Legend(orient="bottom")),
        tooltip=["subanswer", "answer", "group_detail", "percent_txt", "total_n"])
    text = base.transform_filter(alt.datum.percent >= .055).mark_text(
        fontSize=11, fontWeight="bold").encode(
        x=alt.X("mid:Q", scale=alt.Scale(domain=[0, 1])), text="percent_txt:N",
        color=alt.condition(alt.datum._order == 0, alt.value("white"), alt.value("#151515")))
    return (bars + text).properties(width=420, height=alt.Step(step))


def run_subanswer_chart(p):
    """由项目 src/8.pdf_viz/8.4stack_subAns.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 subanswer_chart 说明。
    """
    p.draw("subanswer", subanswer_chart)
