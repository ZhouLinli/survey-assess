import re
from helperfunction import order_ans

_UNIT_SUFFIX = r"(?:\s+(?:courses?|hours?|hrs?|days?|weeks?|months?|years?|yrs?|times?|credits?|faculty|staff|people|students?|friends?|mentors?|advisors?|meetings?|events?|activities|clubs?|organizations?))?"
_CURRENCY_NUM = r"(\$?)(\d[\d,]*(?:\.\d+)?)([kKmM]?)"

_NONE_RE = re.compile(r"(?i)^(?:none|zero|no\s+(?:courses?|hours?|days?|weeks?|months?|years?|times?|faculty|staff|mentors?|advisors?)\b.*)$")
_LT_RE = re.compile(rf"(?i)^(?:less\s+than|fewer\s+than|under|below|<)\s*{_CURRENCY_NUM}{_UNIT_SUFFIX}$")
_RANGE_RE = re.compile(rf"(?i)^{_CURRENCY_NUM}\s*(?:[-–—]|to)\s*{_CURRENCY_NUM}{_UNIT_SUFFIX}$")
_GT_RE = re.compile(
    rf"(?i)^(?:(?:more\s+than|over|above|at\s+least|>)\s*{_CURRENCY_NUM}|{_CURRENCY_NUM}\s*(?:\+|or\s+more|and\s+above|and\s+over)){_UNIT_SUFFIX}$"
)
_EXACT_RE = re.compile(rf"(?i)^{_CURRENCY_NUM}{_UNIT_SUFFIX}$")
_YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")


def _parse_scaled_num(curr: str, num_str: str, suffix: str) -> float:
    val = float(num_str.replace(",", ""))
    s = (suffix or "").lower()
    if s == "k":
        val *= 1_000.0
    elif s == "m":
        val *= 1_000_000.0
    return val


def _numeric_bucket_sort_key(label):
    """动态识别计数/区间/金额/时长选项的自然升序键（如 None < 0 < 1 < 2 < 3 < 4 or more；<$50K < $50K-$100K < >$150K）。"""
    s = str(label).strip()
    if not s or _YEAR_RE.match(s):
        return None
    if _NONE_RE.match(s):
        return (-1, -1.0, 0, 0.0)
    m = _LT_RE.match(s)
    if m:
        val = _parse_scaled_num(*m.groups())
        return (0, val, 0, val)
    m = _RANGE_RE.match(s)
    if m:
        lo = _parse_scaled_num(*m.groups()[:3])
        hi = _parse_scaled_num(*m.groups()[3:6])
        return (0, lo, 2, hi)
    m = _GT_RE.match(s)
    if m:
        g = m.groups()
        val = _parse_scaled_num(*g[:3]) if g[1] is not None else _parse_scaled_num(*g[3:6])
        return (0, val, 3, float("inf"))
    m = _EXACT_RE.match(s)
    if m:
        val = _parse_scaled_num(*m.groups())
        return (0, val, 1, val)
    return None


def rank_answers(table, project_order=()):
    """
    分题应用项目及共享答案顺序（大小写不敏感匹配，如 Strongly Agree 与 Strongly agree 均可命中），
    对计数/区间/时长/金额分段题动态按自然升序排布（如 None → 1 → 2 → 3 → 4 or more，无需逐项硬编码），
    其余按总体比例降序；并列按输入顺序。返回 ans_num 从 1 开始的明细。历史独有值排在最后。
    """
    out = table.copy()
    out["ans_num"] = 0
    priority = order_ans(project_order)
    priority_rank = {}
    for idx, val in enumerate(priority):
        key = str(val).strip().casefold()
        if key not in priority_rank:
            priority_rank[key] = idx

    natural_sorted_questions = []
    for (_, q_name), rows in out.groupby(["section", "question"], sort=False):
        present = list(rows.answer.unique())
        overall = rows.loc[rows.group.eq("overall")].sort_values("percent", ascending=False, kind="stable")

        bucket_keys = {v: _numeric_bucket_sort_key(v) for v in present}
        parsed_vals = [v for v in present if bucket_keys[v] is not None]
        has_real_number = any(bucket_keys[v][0] == 0 for v in parsed_vals)
        if has_real_number and len(parsed_vals) >= 2 and (len(parsed_vals) / len(present)) >= 0.70:
            natural_ordered = sorted(parsed_vals, key=lambda v: bucket_keys[v])
            leftovers = [v for v in [*overall.answer, *present] if v not in natural_ordered]
            ranked = dict.fromkeys([*natural_ordered, *leftovers])
            natural_sorted_questions.append((str(q_name), list(ranked.keys())))
        else:
            matched = sorted(
                [v for v in present if str(v).strip().casefold() in priority_rank],
                key=lambda v: priority_rank[str(v).strip().casefold()],
            )
            ranked = dict.fromkeys([*matched, *overall.answer, *present])
        out.loc[rows.index, "ans_num"] = rows.answer.map({v: i for i, v in enumerate(ranked, 1)})
    out.attrs["natural_sorted_questions"] = natural_sorted_questions
    return out


def run_rank_answers(p):
    """由项目 src/5.order/5.3ans_num.py 调用。p 为本次项目状态。"""
    ranked = rank_answers(p.table, p.ANSWER_ORDER)
    nat_qs = ranked.attrs.get("natural_sorted_questions", [])
    if hasattr(p, "add_note") and nat_qs:
        preview = "; ".join(f"{q[:35]} ({' -> '.join(vals[:5])})" for q, vals in nat_qs[:3])
        p.add_note(
            "5.3",
            "Auto Natural Sort for Count/Range Items",
            f"Sorted {len(nat_qs)} item(s) in ascending numeric order: {preview}",
            edit_where="src/0.setup/0_5.1nameOrder_sec.py (ANSWER_ORDER)",
        )
    p.table = p.record("5.3ans_num.xlsx", ranked)
