import pandas as pd
import textwrap
import altair as alt

_ANSWER_PALETTE = ["#641F45", "#5c88da", "#bcbd22", "#da291c", "#fcb53b", "#13294b", "#69b3e7", "#B2BEB5"]


def _is_dark_color(hex_color: str) -> bool:
    h = str(hex_color).lstrip("#")
    if len(h) != 6:
        return False
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 0.55


def subanswer_chart(rows):
    """
    输入单题的子项和量表答案。每个子项、每个组一条独立条形，共用原始百分比坐标：
    - 无 X 轴与网格线（已有直接加粗百分比标签）；
    - 行标签标注大写有效分母 (N=...)；
    - 使用自定义调色板从后往前反序配色（#641F45 起）并按填充色亮度自动匹配白/深色文字。

    调用位置：template_alchemer/src/8.pdf_viz/8.4stack_subAns.py。
    """
    data = rows.copy()
    data["subanswer"] = data.subanswer.fillna(data.answer)
    order = rows.attrs.get("answer_order") or sorted(data.answer.unique())
    palette = rows.attrs.get("answer_palette") or _ANSWER_PALETTE
    colors = [palette[i % len(palette)] for i in range(len(order))]
    color_map = dict(zip(order, colors))

    data["_order"] = data.answer.map({value: i for i, value in enumerate(order)}).fillna(len(order))
    if "group_sec" in data.columns and data["group_sec"].eq("Year").all():
        data["_grp_order"] = pd.to_numeric(data["group_detail"], errors="coerce").fillna(data["group_detail_num"])
    else:
        data["_grp_order"] = data["group_detail_num"]

    data = data.sort_values(["subanswer_num", "_grp_order", "_order"], kind="stable")
    group_columns = ["subanswer", "group_detail"]
    data["end"] = data.groupby(group_columns, sort=False).percent.cumsum()
    data["start"] = data.end - data.percent
    data["mid"] = (data.start + data.end) / 2.0
    data["_is_dark"] = data["answer"].map(lambda a: _is_dark_color(color_map.get(a, "#B2BEB5")))

    many_groups = data.group_detail.nunique() > 1

    def label(row):
        """8.4 图中每个条形的行标签。输入一个子项及组别的明细行，返回换行题干和本条大写分母 N。"""
        item = textwrap.fill(str(row.subanswer), width=48)
        parts = []
        if many_groups:
            parts.append(str(row.group_detail))
        if pd.notna(row.total_n):
            parts.append(f"N={int(row.total_n)}")
        suffix = ", ".join(parts)
        return f"{item}\n({suffix})" if suffix else item

    data["row_label"] = data.apply(label, axis=1)
    levels = data.row_label.unique().tolist()
    step = max(44, 14 * max(len(v.splitlines()) for v in levels) + 10)
    base = alt.Chart(data).encode(
        y=alt.Y(
            "row_label:N",
            title=None,
            sort=levels,
            axis=alt.Axis(
                labelExpr="split(datum.label, '\\n')",
                labelFont="Times New Roman",
                labelFontSize=12,
                labelLimit=0,
                labelPadding=8,
            ),
        )
    )
    bars = base.mark_bar(size=20, cornerRadius=2).encode(
        x=alt.X("start:Q", axis=None, scale=alt.Scale(domain=[0, 1.05])),
        x2="end:Q",
        color=alt.Color(
            "answer:N",
            title=None,
            scale=alt.Scale(domain=order, range=colors),
            legend=alt.Legend(orient="bottom", labelLimit=0, padding=10),
        ),
        tooltip=["subanswer", "answer", "group_detail", "percent_txt", "total_n"],
    )
    text = (
        base.transform_filter(alt.datum.percent >= 0.055)
        .mark_text(font="Times New Roman", fontSize=11, fontWeight="bold")
        .encode(
            x=alt.X("mid:Q", axis=None, scale=alt.Scale(domain=[0, 1.05])),
            text="percent_txt:N",
            color=alt.condition(alt.datum._is_dark, alt.value("white"), alt.value("#151515")),
        )
    )
    return (bars + text).properties(width=420, height=alt.Step(step))


def run_subanswer_chart(p):
    """由项目 src/8.pdf_viz/8.4stack_subAns.py 调用。p 为本次项目状态。"""
    p.draw("subanswer", subanswer_chart)
