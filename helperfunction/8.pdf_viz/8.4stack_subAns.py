import pandas as pd
import textwrap
import altair as alt

from helperfunction import ANSWER_PALETTE as _ANSWER_PALETTE, sample_n_symbol, sort_chart_rows


def _is_dark_color(hex_color: str) -> bool:
    h = str(hex_color).lstrip("#")
    if len(h) != 6:
        return False
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 0.55


def subanswer_chart(rows):
    data = rows if rows.attrs.get("globally_sorted") else sort_chart_rows(rows, "subanswer")
    data = data.copy()
    attrs = dict(data.attrs)

    gsec = str(data["group_sec"].dropna().iloc[0]) if "group_sec" in data.columns and data["group_sec"].notna().any() else "Overall"
    n_sym = sample_n_symbol(gsec)

    data["subanswer"] = data.subanswer.fillna(data.answer).astype(str)
    order = list(attrs.get("answer_order") or attrs.get("sorted_answers") or sorted(data.answer.unique()))
    sorted_subs = list(attrs.get("sorted_subanswers") or data["subanswer"].unique().tolist())
    sorted_groups = list(attrs.get("sorted_groups") or data["group_detail"].astype(str).unique().tolist())
    palette = attrs.get("answer_palette") or _ANSWER_PALETTE
    colors = [palette[i % len(palette)] for i in range(len(order))]
    color_map = dict(zip(order, colors))

    data["_order"] = data.answer.astype(str).map({str(v): i for i, v in enumerate(order)}).fillna(len(order))
    data["_sub_order"] = data["subanswer"].map({str(s): i for i, s in enumerate(sorted_subs)}).fillna(len(sorted_subs))
    data["_grp_order"] = data["group_detail"].astype(str).map({str(g): i for i, g in enumerate(sorted_groups)}).fillna(len(sorted_groups))
    data = data.sort_values(["_sub_order", "_grp_order", "_order"], kind="stable")

    data["end"] = data.groupby(["subanswer", "group_detail"], sort=False).percent.cumsum()
    data["start"] = data.end - data.percent
    data["mid"] = (data.start + data.end) / 2.0
    data["_is_dark"] = data["answer"].map(lambda a: _is_dark_color(color_map.get(a, "#B2BEB5")))

    many_groups = data.group_detail.nunique() > 1

    def label(row):
        item = textwrap.fill(str(row.subanswer), width=48)
        parts = []
        if many_groups:
            parts.append(str(row.group_detail))
        if pd.notna(row.total_n):
            parts.append(f"{n_sym}={int(round(float(row.total_n)))}")
        suffix = ", ".join(parts)
        return f"{item}\n({suffix})" if suffix else item

    data["row_label"] = data.apply(label, axis=1)
    levels = data.row_label.unique().tolist()
    step = max(44, 14 * max(len(v.splitlines()) for v in levels) + 10)
    base = alt.Chart(data).encode(
        y=alt.Y("row_label:N", title=None, sort=levels, axis=alt.Axis(labelExpr="split(datum.label, '\\n')", labelFont="Times New Roman", labelFontSize=12, labelLimit=0, labelPadding=8))
    )
    bars = base.mark_bar(size=20, cornerRadius=2).encode(
        x=alt.X("start:Q", axis=None, scale=alt.Scale(domain=[0, 1.05])),
        x2="end:Q",
        color=alt.Color("answer:N", title=None, scale=alt.Scale(domain=order, range=colors), legend=alt.Legend(orient="bottom", labelLimit=0, padding=10)),
        tooltip=["subanswer", "answer", "group_detail", "percent_txt", "total_n"],
    )
    text = (
        base.transform_filter(alt.datum.percent >= 0.055)
        .mark_text(font="Times New Roman", fontSize=11, fontWeight="bold")
        .encode(x=alt.X("mid:Q", axis=None, scale=alt.Scale(domain=[0, 1.05])), text="percent_txt:N", color=alt.condition(alt.datum._is_dark, alt.value("white"), alt.value("#151515")))
    )
    return (bars + text).properties(width=420, height=alt.Step(step))


def run_subanswer_chart(p):
    p.draw("subanswer", subanswer_chart)
