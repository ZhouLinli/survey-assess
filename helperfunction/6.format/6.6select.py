OUTPUT_COLUMNS = ['subsec_txt',
 'question_type',
 'question',
 'ORIGIONAL_question',
 'ans_num',
 'answer',
 'original_answer',
 'subanswer',
 'subanswer_num',
 'group_sec',
 'group_detail_num',
 'group_detail',
 'count',
 'total_n',
 'percent',
 'percent_txt']

def select_output(table):
    """
    为 Tableau 和绘图保留排序、原始题答、子答案、分子分母、比例及显示文字。原始题答列帮助识别显示标签碰撞。返回独立列子集。

    调用位置：template_alchemer/src/6.format/6.6select.py。
    """
    return table.loc[:, OUTPUT_COLUMNS].copy()


def run_select_output(p):
    """由项目 src/6.format/6.6select.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 select_output 说明。
    """
    p.table = p.record("6.6select.xlsx", select_output(p.table))
