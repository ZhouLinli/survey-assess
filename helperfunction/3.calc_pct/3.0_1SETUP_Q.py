import pandas as pd
from helperfunction import AUTO_OPTIONS, split_option_question_map


def classify_questions(df, id_col, skip, multi, numeric, auto_options=AUTO_OPTIONS):
    """
    输入唯一编号、排除列、显式多选题字典和数值题。返回 (处理后的表, 单选列, 多选题字典, 分组列)。

    调用位置：template_alchemer/src/3.calc_pct/3.0_1SETUP_Q.py。
    """
    out = df.copy()
    groups = [c for c in df if c.startswith("demo_") and c != id_col and c not in skip]
    questions = [c for c in df if c not in {*skip, *groups, id_col}]
    multi = {q: list(cols) for q, cols in multi.items()}
    options = [c for cols in multi.values() for c in cols]
    if any(not cols for cols in multi.values()) or len(options) != len(set(options)) or set(options) & set(numeric):
        raise ValueError(
            "MULTI option lists must be non-empty, disjoint, and separate from NUMERIC. Open data/3.0_0setup_prep.xlsx to review `flag` and `suggestion`."
        )
    missing = (set(options) | set(numeric)) - set(questions)
    if missing:
        raise ValueError(
            f"Stage 3 columns not found: {missing}. Open data/3.0_0setup_prep.xlsx for fuzzy-match suggestions and update src/0.setup/0_3.0setup_questions.py."
        )
    single = [c for c in questions if c not in {*numeric, *options}]
    if auto_options:
        split_map = split_option_question_map(single)
        candidates = {}
        for col in single:
            if col in split_map:
                _, q_stem = split_map[col]
                candidates.setdefault(q_stem, []).append(col)
        for name, cols in candidates.items():
            if len(cols) < 2 or not out[cols].nunique().le(1).all():
                continue
            if name in out or name in multi:
                raise ValueError(f"Auto-detected question stem collides with existing column: {name!r}. Configure MULTI explicitly.")
            single = [c for c in single if c not in cols]
            if out[cols].notna().sum(axis=1).le(1).all():
                out[name] = out[cols].bfill(axis=1).iloc[:, 0]
                out = out.drop(columns=cols)
                single.append(name)
            else:
                multi[name] = cols
    return out, single, multi, groups


def run_classify_questions(p):
    """由项目 src/3.calc_pct/3.0_1SETUP_Q.py 调用。p 为本次项目状态。"""
    skip = [*p.SKIP_QUESTIONS, *p.PROTECTED, p.SURVEY_KEY]
    p.df, p.single, p.multi, p.groups = classify_questions(p.df, p.ID, skip, p.MULTI, p.NUMERIC, p.AUTO_OPTIONS)

    options = {col: question for question, columns in p.multi.items() for col in columns}
    roles = {**dict.fromkeys(p.single, "single"), **dict.fromkeys(options, "multi"),
             **dict.fromkeys(p.NUMERIC, "numeric"), **dict.fromkeys(p.groups, "group"), p.ID: "id"}
    audit = [(col, roles.get(col, "excluded"), options.get(col, "")) for col in p.df]
    p.record("3.0_1question_roles.csv", pd.DataFrame(audit, columns=["column", "role", "multi_question"]))
    if hasattr(p, "add_note"):
        auto_multi = [q for q in p.multi if q not in (getattr(p, "MULTI", None) or {})]
        grp_names = [g.removeprefix("demo_") for g in p.groups]
        parts = [f"Single={len(p.single)}, Multi={len(p.multi)}, Numeric={len(p.NUMERIC)}, Groups={len(p.groups)} ({', '.join(grp_names) or 'none'})"]
        if auto_multi:
            parts.append(f"AUTO_OPTIONS grouped {len(auto_multi)} multi-select set(s) ({', '.join(auto_multi[:3])})")
        p.add_note(
            "3.0",
            "Question & Grouping Role Classification",
            "; ".join(parts),
            review_file="data/3.0_1question_roles.csv & data/3.0_0setup_prep.xlsx",
            edit_where="src/0.setup/0_3.0setup_questions.py (MULTI / NUMERIC / AUTO_OPTIONS) or 0_2population.py (SKIP_QUESTIONS)",
        )
