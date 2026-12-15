import altair as alt



def stacked_chart(rows):
    """
    输入单道互斥量表题的行。以分组作为条，以 answer 为色带；横轴保留真实比例，过滤掉部分答案时不会把剩余比例强制放大为 100%。返回 Altair 图。

    调用位置：template_alchemer/src/8.pdf_viz/8.3unstack_singleAns.py。
    """
    return alt.Chart(rows).mark_bar().encode(
        x=alt.X("percent:Q", stack="zero", axis=alt.Axis(format="%"), title=None, scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("group_detail:N", sort=alt.SortField("group_detail_num"), title=None),
        order=alt.Order("ans_num:Q"), color=alt.Color("answer:N", title=None),
        tooltip=["answer", "group_detail", "percent_txt", "total_n"],
    ).properties(width=400)


def run_stacked_chart(p):
    """由项目 src/8.pdf_viz/8.3unstack_singleAns.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 stacked_chart 说明。
    """
    p.draw("stacked", stacked_chart)
