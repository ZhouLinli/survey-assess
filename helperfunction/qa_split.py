"""通用 answer:question（选项:题干）智能拆分模块。

解决传统 `split(":", 1)` 在选项本身包含冒号（如时间段 `Friday evenings: 5:00–9:00 p.m.:At what times...`）
时错误截断的问题：
1. 自动忽略时间数字中的冒号（如 `5:00`、`12:30`）；
2. 在全部候选列中对比末尾共同模式（common suffix pattern）：共享度最高的共同结尾即判定为 `question`，
   去掉共同结尾后的前半部分即判定为 `option`（answer）；
3. 自动清理 `option` 与 `question` 首尾多余的空白、不间断空格（NBSP）及边界标点符号（保留 `p.m.` 等缩写句点）。
"""
from collections import Counter
import re

_LEADING_SYM_RE = re.compile(r"^[\s:;,\.\-–—|/\\?¿!¡•·]+")
_TRAILING_Q_SYM_RE = re.compile(r"[\s:;,\.\-–—|/\\?¿!¡]+$")
_TRAILING_OPT_SYM_RE = re.compile(r"[\s:;,\-–—|/\\?¿!¡]+$")
_ABBREV_DOT_RE = re.compile(
    r"(?:\b(?:[A-Za-z]\.){2,}|\b(?:etc|vs|approx|min|max|hrs|yr|yrs|no)\.)\s*$",
    re.IGNORECASE,
)
_STARTS_WITH_TIME_RE = re.compile(r"^\d{1,2}:\d{2}\b")


def strip_qa_symbols(text: str, preserve_abbrev_dot: bool = False) -> str:
    """规范空白（含 NBSP）并剥离首尾多余标点符号；option 侧保留 `p.m.` / `a.m.` 等缩写句点。"""
    s = re.sub(r"\s+", " ", str(text).replace("\xa0", " ")).strip()
    s = _LEADING_SYM_RE.sub("", s)
    if preserve_abbrev_dot:
        s = _TRAILING_OPT_SYM_RE.sub("", s)
        while s.endswith(".") and not _ABBREV_DOT_RE.search(s):
            s = _TRAILING_OPT_SYM_RE.sub("", s[:-1])
    else:
        s = _TRAILING_Q_SYM_RE.sub("", s)
    return s.strip()


def _colon_candidates(text: str) -> list[tuple[str, str, str, bool]]:
    """枚举字符串中所有合法的（非时间数字内）冒号切分点，返回 [(option, question, q_key, no_space_after)]。"""
    norm = re.sub(r"\s+", " ", str(text).replace("\xa0", " ")).strip()
    cands = []
    for m in re.finditer(r":+", norm):
        start, end = m.span()
        # 跳过时间/比例等数字内部冒号（如 5:00、12:30）
        if start > 0 and end < len(norm) and norm[start - 1].isdigit() and norm[end].isdigit():
            continue
        left = strip_qa_symbols(norm[:start], preserve_abbrev_dot=True)
        right = strip_qa_symbols(norm[end:], preserve_abbrev_dot=False)
        if not left or not right:
            continue
        no_space_after = end < len(norm) and not norm[end].isspace()
        cands.append((left, right, right.casefold(), no_space_after))
    return cands


def split_option_question_map(names) -> dict[str, tuple[str, str]]:
    """对一组列名/题干名批量执行基于末尾共同模式的 `option:question` 拆分。

    返回 `{原始字符串: (option, question)}`（仅包含成功拆分的项；不含合法冒号的项不在字典中）。
    """
    unique_names = list(dict.fromkeys(str(n) for n in names if n is not None and ":" in str(n)))
    if not unique_names:
        return {}

    per_name_cands: dict[str, list[tuple[str, str, str, bool]]] = {}
    suffix_counts: Counter = Counter()

    for name in unique_names:
        cands = _colon_candidates(name)
        if not cands:
            continue
        per_name_cands[name] = cands
        # 同一列对同一个 q_key 只计 1 次
        for q_key in {c[2] for c in cands if len(c[2]) >= 2}:
            suffix_counts[q_key] += 1

    result: dict[str, tuple[str, str]] = {}
    for name, cands in per_name_cands.items():
        # 1) 优先匹配跨列共享的末尾共同题干（count >= 2）
        shared = [c for c in cands if suffix_counts[c[2]] >= 2]
        if shared:
            # 排序优先级：共享列数最多 > 非时间片段开头 > 紧贴冒号无空格（Alchemer 风格）> 共同题干最长
            best = max(
                shared,
                key=lambda c: (
                    suffix_counts[c[2]],
                    not bool(_STARTS_WITH_TIME_RE.match(c[1])),
                    c[3],
                    len(c[2]),
                ),
            )
            result[name] = (best[0], best[1])
            continue

        # 2) 单列无共享后缀：若仅 1 个合法冒号直接切分；若有多个合法冒号，优先取最右侧紧贴冒号（如 p.m.:At what...）
        if len(cands) == 1:
            result[name] = (cands[0][0], cands[0][1])
        else:
            no_space = [c for c in cands if c[3] and not _STARTS_WITH_TIME_RE.match(c[1])]
            if no_space:
                chosen = no_space[-1]
            else:
                non_time = [c for c in cands if not _STARTS_WITH_TIME_RE.match(c[1])]
                chosen = non_time[-1] if non_time else cands[-1]
            result[name] = (chosen[0], chosen[1])

    return result


def split_option_question(name: str, all_names=None) -> tuple[str, str] | None:
    """拆分单个 `option:question` 字符串；传入同组/全表 `all_names` 时优先按共同结尾模式拆分。"""
    pool = [name] if all_names is None else [name, *all_names]
    return split_option_question_map(pool).get(str(name))
