import altair as alt
import pandas as pd

_ANSWER_PALETTE = ["#641F45", "#5c88da", "#bcbd22", "#da291c", "#fcb53b", "#13294b", "#69b3e7", "#B2BEB5"]


def _is_dark_color(hex_color: str) -> bool:
    h = str(hex_color).lstrip("#")
    if len(h) != 6:
        return False
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 0.55


def stacked_chart(rows):
    """
    输入单道互斥多级量表题（如 Strongly agree + Agree 或 Extremely satisfied + Satisfied）。
    视觉格式与 8.2/8.4 全面统一：
    - 无 X 轴与网格线（已有直接加粗百分比标签）；
    - Y 轴显示分组名及大写有效分母 (N=...)；
    - 使用自定义调色板从后往前反序配色（#641F45 起），避免与年份图例颜色混淆，并按条形填充亮度自动适配白/深色文字；
    - 保留真实比例（不把已过滤负向项的剩余比例强行拉伸至 100%）。

    调用位置：template_alchemer/src/8.pdf_viz/8.3unstack_singleAns.py。
    """
    data = rows.copy()
    order = rows.attrs.get("answer_order") or data.sort_values("ans_num")["answer"].unique().tolist()
    palette = rows.attrs.get("answer_palette") or _ANSWER_PALETTE
    colors = [palette[i % len(palette)] for i in range(len(order))]
    color_map = dict(zip(order, colors))

    data["_ans_order"] = data["answer"].map({v: i for i, v in enumerate(order)}).fillna(len(order))
    if "group_sec" in data.columns and data["group_sec"].eq("Year").all():
        data["_grp_order"] = pd.to_numeric(data["group_detail"], errors="coerce").fillna(data["group_detail_num"])
    else:
        data["_grp_order"] = data["group_detail_num"]

    data = data.sort_values(["_grp_order", "_ans_order"], kind="stable")
    data["end"] = data.groupby("group_detail", sort=False)["percent"].cumsum()
    data["start"] = data["end"] - data["percent"]
    data["mid"] = (data["start"] + data["end"]) / 2.0
    data["_is_dark"] = data["answer"].map(lambda a: _is_dark_color(color_map.get(a, "#B2BEB5")))

    data["row_label"] = [
        f"{g} (N={int(n)})" if pd.notna(n) else str(g)
        for g, n in zip(data["group_detail"], data["total_n"])
    ]
    levels = data["row_label"].unique().tolist()

    base = alt.Chart(data).encode(
        y=alt.Y(
            "row_label:N",
            title=None,
            sort=levels,
            axis=alt.Axis(labelFont="Times New Roman", labelFontSize=12, labelLimit=0, labelPadding=8),
        )
    )
    bars = base.mark_bar(size=22, cornerRadius=2).encode(
        x=alt.X("start:Q", axis=None, scale=alt.Scale(domain=[0, 1.05])),
        x2="end:Q",
        color=alt.Color(
            "answer:N",
            title=None,
            scale=alt.Scale(domain=order, range=colors),
            legend=alt.Legend(orient="bottom", labelLimit=0, padding=10),
        ),
        tooltip=["answer", "group_detail", "percent_txt", "total_n"],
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
    return (bars + text).properties(width=420, height=alt.Step(36))


def run_stacked_chart(p):
    """由项目 src/8.pdf_viz/8.3unstack_singleAns.py 调用。p 为本次项目状态。"""
    p.draw("stacked", stacked_chart)
