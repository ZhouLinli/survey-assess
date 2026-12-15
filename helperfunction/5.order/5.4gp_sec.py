def split_group(table):
    """
    将 “class: Senior” 拆为 group_sec=class、group_detail=Senior；overall 两字段均为 overall。保留原拼写 group_origional 以兼容已有工作簿。

    调用位置：template_alchemer/src/5.order/5.4gp_sec.py。
    """
    out = table.rename(columns={"group": "group_origional"}).copy()
    parts = out.group_origional.str.rpartition(":")
    out["group_sec"] = parts[0].where(parts[1].ne(""), parts[2]).str.split(":").str[-1].str.strip()
    out["group_detail"] = parts[2].str.strip()
    return out


def run_split_group(p):
    """由项目 src/5.order/5.4gp_sec.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 split_group 说明。
    """
    p.table = p.record("5.4gp_sec.xlsx", split_group(p.table))
