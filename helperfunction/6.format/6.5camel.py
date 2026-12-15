def format_labels(table):
    """
    输入带显示列的表。将文本中的下划线替换为空格并把首字母大写，保留缺失值。返回显示表；例如原 num_sum 类型显示为 Num sum。

    调用位置：template_alchemer/src/6.format/6.5camel.py。
    """
    out = table.copy()
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].map(lambda x: (x[:1].upper() + x[1:]).replace("_", " ") if isinstance(x, str) else x)
    return out


def run_format_labels(p):
    """由项目 src/6.format/6.5camel.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 format_labels 说明。
    """
    p.table = p.record("6.5camel.xlsx", format_labels(p.table))
