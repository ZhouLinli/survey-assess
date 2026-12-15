def assign_sections(table, sections):
    """
    sections 将带编号的章节名映射到题干关键词列表。最长匹配优先；未命中为 other、顺序 999。返回 section 与 sec_num，检查 other 中是否有应归类的题。

    调用位置：template_alchemer/src/5.order/5.1sec.py。
    """
    out = table.copy()
    terms = sorted(((term.casefold(), sec) for sec, words in sections.items() for term in words), key=lambda pair: -len(pair[0]))
    out["section"] = out.question.map(lambda q: next((sec for term, sec in terms if term in q.casefold()), "other"))
    nums = out.section.str.extract(r"^(\d+)(?:_(\d+))?").fillna({0: "999", 1: "0"})
    out["sec_num"] = (nums[0] + "." + nums[1]).astype(float)
    return out.sort_values("sec_num", kind="stable")


def run_assign_sections(p):
    """由项目 src/5.order/5.1sec.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 assign_sections 说明。
    """
    p.table = p.record("5.1sec.xlsx", assign_sections(p.table, p.SECTIONS))
