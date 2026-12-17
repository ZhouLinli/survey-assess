import altair as alt
import textwrap
import pandas as pd

_FALLBACK_PALETTE = ["#B2BEB5", "#69b3e7", "#13294b", "#fcb53b", "#da291c", "#bcbd22", "#5c88da", "#641F45"]


def create_regular_bar_column(q_data, width):
    """8.2 regular_chart 调用。输入已换行的答案及分组显示列和像素宽度，返回无 X 轴/无网格线、带直接百分比标签的 Altair 条形图。"""
    sorted_answers = q_data.sort_values("ans_num")["answer"].unique().tolist()

    base = alt.Chart(q_data).encode(
        x=alt.X("percent:Q", axis=None, scale=alt.Scale(domain=(0, 1.2))),
        y=alt.Y(
            "answer:N",
            sort=sorted_answers,
            title=None,
            axis=alt.Axis(
                labelFontSize=12,
                labelFont="Times New Roman",
                labelLimit=0,
                orient="left",
                labelExpr="split(datum.label, '\\n')",
            ),
        ),
        color=alt.Color(
            "group_with_n:N",
            legend=alt.Legend(title="", orient="bottom", labelLimit=0, padding=10),
            sort=alt.EncodingSortField(field="group_sort_order"),
        ),
    )
    if q_data.attrs.get("year_colors"):
        legend = q_data[["group_with_n", "group_sort_order"]].drop_duplicates().sort_values("group_sort_order")
        year_palette = q_data.attrs["year_colors"]

        def _year_key(val):
            try:
                f = float(val)
                return str(int(f)) if f.is_integer() else str(val)
            except (TypeError, ValueError):
                return str(val)

        colors = [
            year_palette.get(_year_key(year), _FALLBACK_PALETTE[i % len(_FALLBACK_PALETTE)])
            for i, year in enumerate(legend.group_sort_order)
        ]
        base = base.encode(
            color=alt.Color(
                "group_with_n:N",
                title=None,
                scale=alt.Scale(domain=legend.group_with_n.tolist(), range=colors),
                legend=alt.Legend(orient="bottom", labelLimit=0, padding=10),
            )
        )
    if "group_detail" in q_data.columns and q_data["group_detail"].nunique() > 1:
        base = base.encode(yOffset=alt.YOffset("group_detail:N", sort=alt.EncodingSortField(field="group_sort_order")))
    bars = base.mark_bar(cornerRadius=3)
    text = (
        base.mark_text(align="left", baseline="middle", dx=3, fontSize=12, font="Times New Roman", fontWeight="bold")
        .encode(x=alt.X("percent:Q", axis=None), text=alt.Text("percent_display:N"), color=alt.value("black"))
        .transform_filter(alt.datum.percent > 0)
    )
    chart = (bars + text).properties(width=width)
    rows_per_item = max(22 * q_data.group_detail.nunique(), 14 * (1 + q_data.answer.str.count("\n").max()) + 8)
    return chart.properties(height=int(rows_per_item * len(sorted_answers)))


def regular_chart(rows):
    """
    输入单题有效百分比行。返回 Altair 图；按分组并列，每组有效分母以大写 (N=...) 显示在图例或条形标签上。
    超过五个答案按 FIS 双栏展示。

    调用位置：template_alchemer/src/8.pdf_viz/8.2unstakc_group.py。
    """
    data = rows.copy()
    data["group_sort_order"] = data.group_detail_num
    # Previous exports sometimes contain a verified rate with no item-level N.
    # Never print an invented N, nor change a missing observation into a zero bar.
    same_n = data.groupby("group_detail").total_n.nunique(dropna=False).le(1).all()
    data["group_with_n"] = [
        f"{g} (N={int(n)})" if same_n and pd.notna(n) else str(g)
        for g, n in zip(data.group_detail, data.total_n)
    ]
    data["percent_display"] = [
        f"{v} (N={int(n)})" if not same_n and pd.notna(n) else v
        for v, n in zip(data.percent_txt, data.total_n)
    ]
    if data.group_sec.eq("Year").all():
        data["group_sort_order"] = pd.to_numeric(data.group_detail, errors="coerce").fillna(data.group_detail_num)
    labels = data.answer.unique()
    panels = [labels] if len(labels) <= 5 else [labels[: (len(labels) + 1) // 2], labels[(len(labels) + 1) // 2 :]]
    charts = []
    for panel in panels:
        part = data.loc[data.answer.isin(panel)].copy()
        part["answer"] = part.answer.map(lambda value: textwrap.fill(value, 40 if len(panels) == 1 else 20))
        charts.append(create_regular_bar_column(part, 400 if len(panels) == 1 else 200))
    return charts[0] if len(charts) == 1 else alt.hconcat(*charts, spacing=20)


def run_regular_chart(p):
    """由项目 src/8.pdf_viz/8.2unstakc_group.py 调用。p 为本次项目状态。"""
    p.draw("regular", regular_chart)
