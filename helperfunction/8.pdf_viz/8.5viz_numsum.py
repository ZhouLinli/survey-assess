import altair as alt
import pandas as pd

_CUSTOM_PALETTE = ["#B2BEB5", "#69b3e7", "#13294b", "#fcb53b", "#da291c", "#bcbd22", "#5c88da", "#641F45"]


def numeric_chart(rows):
    """
    针对数值题绘制均值与中位数；无 X 轴与网格线，严格按自定义 8 色板顺序着色，柱端直接标注数值，图例标注大写有效分母 (N=...)。

    调用位置：template_alchemer/src/8.pdf_viz/8.5viz_numsum.py。
    """
    data = rows.copy()
    data["group_detail"] = data["group_detail"].astype(str)
    if "group_sec" in data.columns and data["group_sec"].eq("Year").all():
        data["group_sort_order"] = pd.to_numeric(data["group_detail"], errors="coerce").fillna(data["group_detail_num"])
    else:
        data["group_sort_order"] = data["group_detail_num"]

    same_n = data.groupby("group_detail")["total_n"].nunique(dropna=False).le(1).all()
    data["group_with_n"] = [
        f"{g} (N={int(n)})" if same_n and pd.notna(n) else str(g)
        for g, n in zip(data["group_detail"], data["total_n"])
    ]
    data["val_display"] = [
        f"{v} (N={int(n)})" if not same_n and pd.notna(n) else str(v)
        for v, n in zip(data["percent_txt"], data["total_n"])
    ]

    legend = data[["group_detail", "group_with_n", "group_sort_order"]].drop_duplicates().sort_values("group_sort_order")
    domain = legend["group_with_n"].tolist()
    if rows.attrs.get("year_colors"):
        yp = rows.attrs["year_colors"]
        colors = [yp.get(g, _CUSTOM_PALETTE[i % len(_CUSTOM_PALETTE)]) for i, g in enumerate(legend["group_detail"])]
    else:
        colors = [_CUSTOM_PALETTE[i % len(_CUSTOM_PALETTE)] for i in range(len(domain))]
    scale = alt.Scale(domain=domain, range=colors)

    max_val = float(data["percent"].max()) if not data.empty and data["percent"].notna().any() else 1.0
    min_val = float(data["percent"].min()) if not data.empty and data["percent"].notna().any() else 0.0
    x_lo = min(0.0, min_val * 1.15)
    x_hi = max(1.0, max_val * 1.22) if max_val > 0 else 1.0

    base = alt.Chart(data).encode(
        x=alt.X("percent:Q", axis=None, scale=alt.Scale(domain=[x_lo, x_hi])),
        y=alt.Y(
            "answer:N",
            title=None,
            axis=alt.Axis(labelFont="Times New Roman", labelFontSize=12, labelLimit=0),
        ),
        color=alt.Color(
            "group_with_n:N",
            title=None,
            scale=scale,
            legend=alt.Legend(orient="bottom", labelLimit=0, padding=10),
        ),
        tooltip=["answer", "group_detail", "percent:Q", "total_n"],
    )
    if data["group_detail"].nunique() > 1:
        base = base.encode(yOffset=alt.YOffset("group_detail:N", sort=alt.EncodingSortField(field="group_sort_order")))

    bars = base.mark_bar(cornerRadius=3)
    text = base.mark_text(
        align="left", baseline="middle", dx=4, font="Times New Roman", fontSize=12, fontWeight="bold"
    ).encode(x=alt.X("percent:Q", axis=None), text="val_display:N", color=alt.value("black"))

    rows_per_item = max(24 * data["group_detail"].nunique(), 32)
    return (bars + text).properties(width=400, height=int(rows_per_item * max(1, data["answer"].nunique())))


def run_numeric_chart(p):
    """由项目 src/8.pdf_viz/8.5viz_numsum.py 调用。p 为本次项目状态。"""
    p.draw("numeric", numeric_chart)
