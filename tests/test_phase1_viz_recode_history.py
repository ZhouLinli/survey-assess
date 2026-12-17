"""Phase 1 regression tests:
1. Default Top-2-Box recode rules in FIS_RULES (Agree/Satisfied/Definitely/Probably/Acceptable/Expectations).
2. Context-safe answer shortening (never strips 'Extremely satisfied' into bare 'Extremely').
3. Case-insensitive Likert intensity ordering in ANSWER_ORDER / rank_answers / chart_kind.
4. Non-true-zero rounding: Largest Remainder + 1% floor (sum=100%) for complete single-select; '<1%' otherwise; true 0 blocked from Stage 8.
5. Stage 8 uniform chart styling: uppercase N=, no X-axis/gridlines, reversed answer palette, high-contrast labels.
6. Historical years: show ALL years by default (no 3-year cutoff) + HISTORY_RECENT_YEARS & HISTORY_EXCLUDE_YEARS filtering.
"""
import json
from pathlib import Path
from types import SimpleNamespace
import pandas as pd


def test_default_fis_rules_top2box_and_acceptable():
    import helperfunction as hf

    df = pd.DataFrame({
        "ppid": ["P00001", "P00002", "P00003", "P00004"],
        "Belonging": ["Strongly Agree", "Agree", "Disagree", "Strongly Disagree"],
        "Advising": ["Extremely Satisfied", "Very Satisfied", "Satisfied", "Dissatisfied"],
        "EnrollAgain": ["Definitely", "Probably", "Probably not", "Definitely not"],
        "OverallImpression": ["Excellent", "Good", "Acceptable", "Poor"],
        "Expectations": ["Much better than I expected", "Better than I expected", "Worse than I expected", "Much worse than I expected"],
    })
    out = hf.recode_value(df, protected=["ppid"])
    assert list(out["Belonging"]) == ["Agree", "Agree", "Disagree", "Disagree"]
    assert list(out["Advising"]) == ["Satisfied", "Satisfied", "Satisfied", "Dissatisfied"]
    assert list(out["EnrollAgain"]) == ["Yes", "Yes", "No", "No"]
    assert list(out["OverallImpression"]) == ["Yes", "Yes", "No", "No"]
    assert list(out["Expectations"]) == ["Above expectations", "Above expectations", "Below expectations", "Below expectations"]


def test_context_safe_short_answers_preserves_extremely_satisfied():
    import helperfunction as hf

    tbl = pd.DataFrame({
        "question": ["Q_sat", "Q_sat", "Q_imp", "Q_imp", "Q_single"],
        "answer": ["Extremely satisfied", "Satisfied", "Extremely important", "Very important", "Very satisfied"],
    })
    out = hf.short_answers(tbl, enabled=True)
    assert list(out.loc[out["question"].eq("Q_sat"), "answer"]) == ["Extremely satisfied", "Satisfied"]
    assert list(out.loc[out["question"].eq("Q_imp"), "answer"]) == ["Extremely", "Very"]
    assert list(out.loc[out["question"].eq("Q_single"), "answer"]) == ["Very satisfied"]


def test_case_insensitive_answer_order_and_stacked_chart_kind():
    import helperfunction as hf

    tbl = pd.DataFrame({
        "section": ["1.Exp"] * 4,
        "question": ["Q_agree", "Q_agree", "Q_sat", "Q_sat"],
        "answer": ["Agree", "Strongly Agree", "Satisfied", "Extremely Satisfied"],
        "group": ["overall"] * 4,
        "percent": [0.55, 0.30, 0.50, 0.25],
    })
    ranked = hf.rank_answers(tbl)
    q_agree = ranked.loc[ranked["question"].eq("Q_agree")].set_index("answer")["ans_num"]
    assert q_agree["Strongly Agree"] < q_agree["Agree"]
    q_sat = ranked.loc[ranked["question"].eq("Q_sat")].set_index("answer")["ans_num"]
    assert q_sat["Extremely Satisfied"] < q_sat["Satisfied"]

    short_order = hf.order_subanswers(2026, hf.SUBANSWER_ORDER)
    one_level = pd.DataFrame({
        "question_type": ["Regular question"],
        "subanswer": [None],
        "answer": ["Agree"],
    })
    two_levels = pd.DataFrame({
        "question_type": ["Regular question", "Regular question"],
        "subanswer": [None, None],
        "answer": ["Strongly agree", "Agree"],
    })
    assert hf.chart_kind(one_level, short_order) == "regular"
    assert hf.chart_kind(two_levels, short_order) == "stacked"


def test_display_text_non_true_zero_and_stage8_true_zero_filter():
    import helperfunction as hf

    tbl = pd.DataFrame({
        "section": ["1.Demo"] * 5,
        "subsec_num": [1] * 5,
        "subsection": ["Res"] * 5,
        "ORIGIONAL_question": ["Residency", "Residency", "Residency", "Clubs", "StudyHours"],
        "question": ["Residency", "Residency", "Residency", "Clubs", "StudyHours"],
        "answer": ["Resident", "Commuter", "Online", "Chess", "Mean"],
        "subanswer": [None] * 5,
        "question_type": ["regular question", "regular question", "regular question", "multiselect question", "num_sum"],
        "group_sec": ["Overall"] * 5,
        "group_detail": ["Overall"] * 5,
        "total_n": [250, 250, 250, 250, 250],
        "percent": [0.834, 0.162, 0.004, 0.004, 14.5],
    })
    out = hf.display_text(tbl)
    res_txts = out.loc[out["question"].eq("Residency")].set_index("answer")["percent_txt"].to_dict()
    assert res_txts == {"Resident": "83%", "Commuter": "16%", "Online": "1%"}
    assert out.loc[out["question"].eq("Clubs"), "percent_txt"].iloc[0] == "<1%"
    assert out.loc[out["question"].eq("StudyHours"), "percent_txt"].iloc[0] == "14.5"

    # Also verify edge case where 2 tiny non-zero options sum with 99.2% -> strictly sums to 100%
    assert hf.round_distribution_to_100([0.992, 0.004, 0.004]) == [98, 1, 1]
    assert sum(hf.round_distribution_to_100([0.3333, 0.3333, 0.3334])) == 100

    viz_tbl = pd.DataFrame({
        "subsec_txt": ["1.1.A"] * 3,
        "question": ["Q1", "Q1", "Qnum"],
        "question_type": ["Regular question", "Regular question", "Num sum"],
        "answer": ["Yes", "ZeroOpt", "Mean"],
        "original_answer": ["Yes", "ZeroOpt", "Mean"],
        "subanswer": [None, None, None],
        "ans_num": [1, 2, 1],
        "group_sec": ["Overall", "Overall", "Overall"],
        "group_detail": ["Overall", "Overall", "Overall"],
        "group_detail_num": [1, 1, 1],
        "percent": [0.60, 0.0, 0.0],
        "sig": ["", "", ""],
        "range_pp": [0.0, 0.0, 0.0],
        "count": [60, 0, None],
    })
    selected = hf.select_chart_data(viz_tbl, "Overall")
    assert "ZeroOpt" not in set(selected["answer"])
    assert set(selected["question"]) == {"Q1", "Qnum"}


def test_stage8_charts_uppercase_N_no_xaxis_and_reversed_answer_palette():
    import altair as alt
    import helperfunction as hf

    # 1) regular_chart uses uppercase N= and no X-axis on both layers
    reg_df = pd.DataFrame({
        "question": ["Q1", "Q1"] if hasattr(alt, "YOffset") else ["Q1"],
        "answer": ["Agree", "Agree"] if hasattr(alt, "YOffset") else ["Agree"],
        "group_sec": ["Year", "Year"] if hasattr(alt, "YOffset") else ["Overall"],
        "group_detail": ["2024", "2025"] if hasattr(alt, "YOffset") else ["Overall"],
        "group_detail_num": [2, 1] if hasattr(alt, "YOffset") else [1],
        "ans_num": [1, 1] if hasattr(alt, "YOffset") else [1],
        "total_n": [120, 150] if hasattr(alt, "YOffset") else [120],
        "percent": [0.60, 0.68] if hasattr(alt, "YOffset") else [0.60],
        "percent_txt": ["60%", "68%"] if hasattr(alt, "YOffset") else ["60%"],
    })
    if hasattr(alt, "YOffset"):
        reg_df.attrs["year_colors"] = {"2024": hf.DEFAULT_PALETTE[0], "2025": hf.DEFAULT_PALETTE[1]}
    reg_spec = json.loads(hf.regular_chart(reg_df).to_json())
    reg_str = json.dumps(reg_spec)
    assert "(N=120)" in reg_str
    assert "(n=" not in reg_str
    assert reg_spec["layer"][0]["encoding"]["x"].get("axis") is None
    assert reg_spec["layer"][1]["encoding"]["x"].get("axis") is None

    # 2) stacked_chart uses reversed answer palette (hf.ANSWER_PALETTE), uppercase N=, no X-axis on both layers
    stk_df = pd.DataFrame({
        "question": ["Q_agree"] * 4,
        "answer": ["Strongly agree", "Agree", "Strongly agree", "Agree"],
        "group_sec": ["Year"] * 4,
        "group_detail": ["2024", "2024", "2025", "2025"],
        "group_detail_num": [2, 2, 1, 1],
        "ans_num": [1, 2, 1, 2],
        "total_n": [100, 100, 120, 120],
        "percent": [0.35, 0.40, 0.42, 0.38],
        "percent_txt": ["35%", "40%", "42%", "38%"],
    })
    stk_df.attrs["answer_order"] = ["Strongly agree", "Agree"]
    stk_df.attrs["answer_palette"] = hf.ANSWER_PALETTE
    stk_spec = json.loads(hf.stacked_chart(stk_df).to_json())
    stk_str = json.dumps(stk_spec)
    assert "(N=100)" in stk_str and "(N=120)" in stk_str
    assert "(n=" not in stk_str
    assert hf.ANSWER_PALETTE[0] in stk_str and hf.ANSWER_PALETTE[1] in stk_str
    assert stk_spec["layer"][0]["encoding"]["x"].get("axis") is None
    assert stk_spec["layer"][1]["encoding"]["x"].get("axis") is None

    # 3) subanswer_chart uses uppercase N=, reversed palette, no X-axis on both layers
    sub_df = pd.DataFrame({
        "question": ["Q_mat"] * 2,
        "subanswer": ["Advising", "Advising"],
        "subanswer_num": [1, 1],
        "answer": ["Extremely satisfied", "Satisfied"],
        "group_sec": ["Overall", "Overall"],
        "group_detail": ["Overall", "Overall"],
        "group_detail_num": [1, 1],
        "total_n": [200, 200],
        "percent": [0.40, 0.35],
        "percent_txt": ["40%", "35%"],
    })
    sub_df.attrs["answer_order"] = ["Extremely satisfied", "Satisfied"]
    sub_df.attrs["answer_palette"] = hf.ANSWER_PALETTE
    sub_spec = json.loads(hf.subanswer_chart(sub_df).to_json())
    sub_str = json.dumps(sub_spec)
    assert "(N=200)" in sub_str
    assert "(n=" not in sub_str
    assert hf.ANSWER_PALETTE[0] in sub_str
    assert sub_spec["layer"][0]["encoding"]["x"].get("axis") is None
    assert sub_spec["layer"][1]["encoding"]["x"].get("axis") is None

    # 4) numeric_chart uses uppercase N=, direct data labels, no X-axis on both layers
    num_df = pd.DataFrame({
        "question": ["Study hours"],
        "answer": ["Mean"],
        "group_sec": ["Overall"],
        "group_detail": ["Overall"],
        "group_detail_num": [1],
        "total_n": [95],
        "percent": [14.5],
        "percent_txt": ["14.5"],
    })
    num_spec = json.loads(hf.numeric_chart(num_df).to_json())
    num_str = json.dumps(num_spec)
    assert "(N=95)" in num_str
    assert num_spec["layer"][0]["encoding"]["x"].get("axis") is None
    assert num_spec["layer"][1]["encoding"]["x"].get("axis") is None


def test_history_years_all_shown_by_default_and_filterable(tmp_path: Path):
    import helperfunction as hf

    hist_raw = pd.DataFrame({
        "question": ["Advising"] * 4,
        "answer": ["Satisfied"] * 4,
        "group": [2022, 2023, 2024, 2025],
        "percent": [0.50, 0.54, 0.58, 0.62],
    })
    all_yrs = hf.prep_history(hist_raw, layout="auto", current_year=2026)
    assert sorted(all_yrs["group"].tolist()) == ["year:2022", "year:2023", "year:2024", "year:2025"]

    recent3 = hf.prep_history(hist_raw, layout="auto", current_year=2026, recent_years=3)
    assert sorted(recent3["group"].tolist()) == ["year:2024", "year:2025"]

    excl = hf.prep_history(hist_raw, layout="auto", current_year=2026, exclude_years=[2022, "2023"])
    assert sorted(excl["group"].tolist()) == ["year:2024", "year:2025"]

    tbl = pd.DataFrame({
        "subsec_txt": ["1.1.S"] * 5,
        "question": ["Advising"] * 5,
        "question_type": ["Regular question"] * 5,
        "answer": ["Satisfied"] * 5,
        "original_answer": ["Satisfied"] * 5,
        "subanswer": [None] * 5,
        "ans_num": [1] * 5,
        "group_sec": ["Year"] * 5,
        "group_detail": ["2022", "2023", "2024", "2025", "2026"],
        "group_detail_num": [5, 4, 3, 2, 1],
        "percent": [0.50, 0.54, 0.58, 0.62, 0.66],
        "percent_txt": ["50%", "54%", "58%", "62%", "66%"],
        "total_n": [100] * 5,
        "count": [50, 54, 58, 62, 66],
        "sig": [""] * 5,
        "range_pp": [16.0] * 5,
    })

    class _DummyP(SimpleNamespace):
        def record(self, fn, df):
            return df

    p_obj = _DummyP(
        table=tbl,
        YEAR=2026,
        CHART_GROUPS={"year": ("Year", None)},
        AUTO_CHART_DEMO_GROUPS=False,
        CLEAR_OLD_CHART_IMAGES=False,
        SIG_CHARTS_ONLY=[],
        ANSWER_ORDER=hf.ANSWER_ORDER,
        short_order=hf.order_subanswers(2026, hf.SUBANSWER_ORDER),
        output=tmp_path / "output",
    )
    hf.run_select_chart_data(p_obj, None, None, None)
    hf.run_chart_kind(p_obj)
    years_in_chart = sorted(p_obj.chart_sets["year"]["group_detail"].tolist())
    assert years_in_chart == ["2022", "2023", "2024", "2025", "2026"]
    _, _, rows_df = p_obj.chart_jobs["year"][0]
    assert sorted(rows_df.attrs["year_colors"].keys()) == ["2022", "2023", "2024", "2025", "2026"]
def test_frequency_answer_order_and_explicit_custom_palette_on_non_year_charts():
    import altair as alt
    import helperfunction as hf

    # 1) Daily -> Once a week -> Monthly -> Rarely -> Never must be strictly ordered (no earlier 'monthly' clobbering!)
    tbl = pd.DataFrame({
        "section": ["1.Freq"] * 5,
        "question": ["Shuttle usage"] * 5,
        "answer": ["Monthly", "Never", "Once a week", "Rarely", "Daily"],
        "group": ["overall"] * 5,
        "percent": [0.20, 0.15, 0.30, 0.10, 0.25],
    })
    ranked = hf.rank_answers(tbl).sort_values("ans_num")
    assert list(ranked["answer"]) == ["Daily", "Once a week", "Monthly", "Rarely", "Never"]

    # 2) Non-Year regular_chart & numeric_chart MUST bind explicit custom palette in exact order (no Tableau10 defaults)
    reg_df = pd.DataFrame({
        "question": ["Shuttle usage"] * 2,
        "answer": ["Daily", "Daily"] if hasattr(alt, "YOffset") else ["Daily", "Monthly"],
        "group_sec": ["Class Level"] * 2 if hasattr(alt, "YOffset") else ["Overall"] * 2,
        "group_detail": ["Freshman", "Senior"] if hasattr(alt, "YOffset") else ["Overall", "Overall"],
        "group_detail_num": [1, 2] if hasattr(alt, "YOffset") else [1, 1],
        "ans_num": [1, 1] if hasattr(alt, "YOffset") else [1, 2],
        "total_n": [80, 90] if hasattr(alt, "YOffset") else [100, 100],
        "percent": [0.40, 0.25] if hasattr(alt, "YOffset") else [0.40, 0.25],
        "percent_txt": ["40%", "25%"],
    })
    spec = hf.regular_chart(reg_df).to_dict()
    bar_color = spec["layer"][0]["encoding"].get("color") or spec.get("encoding", {}).get("color")
    assert bar_color["scale"]["range"][0] == hf.DEFAULT_PALETTE[0]
    if hasattr(alt, "YOffset"):
        assert bar_color["scale"]["range"] == hf.DEFAULT_PALETTE[:2]

    num_df = pd.DataFrame({
        "question": ["Study hours"],
        "answer": ["Mean"],
        "group_sec": ["Overall"],
        "group_detail": ["Overall"],
        "group_detail_num": [1],
        "total_n": [95],
        "percent": [14.5],
        "percent_txt": ["14.5"],
    })
    nspec = hf.numeric_chart(num_df).to_dict()
    ncolor = nspec["layer"][0]["encoding"].get("color") or nspec.get("encoding", {}).get("color")
    assert ncolor["scale"]["range"] == [hf.DEFAULT_PALETTE[0]]
