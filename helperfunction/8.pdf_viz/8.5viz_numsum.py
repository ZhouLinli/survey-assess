import altair as alt



def numeric_chart(rows):
    """
    针对数值题绘制均值与中位数；横轴为原测量单位，例如每周小时数。输入第 7 步已屏蔽的有效行。返回有分组图例的 Altair 图。

    调用位置：template_alchemer/src/8.pdf_viz/8.5viz_numsum.py。
    """
    scale = alt.Undefined
    if rows.attrs.get("year_colors"):
        rows = rows.copy()
        rows["group_detail"] = rows.group_detail.astype(str)
        years = sorted(rows.group_detail.unique())
        scale = alt.Scale(domain=years, range=[rows.attrs["year_colors"][year] for year in years])
    return alt.Chart(rows).mark_bar().encode(
        x=alt.X("percent:Q", title="Value"),
        y=alt.Y("answer:N", title=None), yOffset="group_detail:N",
        color=alt.Color("group_detail:N", title=None, scale=scale),
        tooltip=["answer", "group_detail", "percent:Q", "total_n"]
    ).properties(width=400)


def run_numeric_chart(p):
    """由项目 src/8.pdf_viz/8.5viz_numsum.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 numeric_chart 说明。
    """
    p.draw("numeric", numeric_chart)
