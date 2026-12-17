"""Regression tests for:
1. Adaptive HTML stripping & Auto-NA exclusion from denominators (<strong>Not Applicable</strong>, N/A, Prefer not to say, Don't know)
   while strictly preserving substantive values ('None', 'No', 'Never', '0', 5-point 'Neutral') and NA_KEEP_VALUES exemptions.
2. Stage 12 HTML stripping + Auto-NA consistency.
3. Stage 8.7 / 9.0 automated report draft notebook (output/9.0_report_draft.ipynb + untouched src/9pdf/9.1_2dynamic.ipynb sync),
   preserving user-edited notebooks, and generating Step 9/10 AI drop-in prompts with exact image paths and verified stats.
"""
import json
from pathlib import Path
from types import SimpleNamespace
import pandas as pd


def test_html_strip_and_adaptive_auto_na_fixes_denominator():
    import helperfunction as hf

    df = pd.DataFrame({
        "ppid": [f"P0000{i}" for i in range(1, 9)],
        "Campus Services": [
            "Strongly Agree",
            "Agree",
            "Disagree",
            "<strong>Not Applicable</strong>",
            "N/A, do not use",
            "Does not apply to me",
            "Prefer not to say",
            "Don't know",
        ],
        # Neutral MUST remain in denominator by default; None/Never MUST remain in denominator!
        "Belonging_Raw": [
            "Strongly Agree",
            "Neutral",
            "Disagree",
            "<b>Not Applicable</b>",
            "Strongly Agree",
            "Neutral",
            "Disagree",
            "N/A - did not use",
        ],
        "Faculty_Contacts": ["None", "1", "2", "None", "3", "None", "1", "2"],
    })

    recoded, audit, sources, _ = hf.recode_value_with_audit(
        df,
        protected=["ppid"],
        excluded=["Belonging_Raw"],  # Even on RECODE_EXCLUDE, HTML Not Applicable must be excluded from denominator!
    )

    # Campus Services: 3 substantive (Agree, Agree, Disagree), 5 auto-NA -> denominator must be 3 (NOT 8!)
    cs_valid = recoded["Campus Services"].dropna().tolist()
    assert cs_valid == ["Agree", "Agree", "Disagree"]
    pct = hf.single_pct(recoded, ["Campus Services"], "ppid")
    agree_row = pct.loc[pct["answer"].eq("Agree")].iloc[0]
    assert int(agree_row["total_n"]) == 3
    assert int(agree_row["count"]) == 2
    assert abs(float(agree_row["percent"]) - 2 / 3) < 1e-9

    # Belonging_Raw (RECODE_EXCLUDE): Neutral kept, 2 Not Applicable stripped -> 6 valid
    bel_valid = recoded["Belonging_Raw"].dropna().tolist()
    assert len(bel_valid) == 6
    assert "Neutral" in bel_valid
    assert "Strongly Agree" in bel_valid

    # Faculty_Contacts: 'None' is strictly preserved in denominator!
    assert int(recoded["Faculty_Contacts"].notna().sum()) == 8
    assert (recoded["Faculty_Contacts"] == "None").sum() == 3

    # Audit records dropped_to_na_n and (auto-NA) tag transparently
    audit_map = audit.set_index("column")
    assert int(audit_map.loc["Campus Services", "dropped_to_na_n"]) == 5
    assert "(auto-NA)" in str(audit_map.loc["Campus Services", "value_mapping"])
    assert int(audit_map.loc["Belonging_Raw", "dropped_to_na_n"]) == 2
    assert any("Auto-NA" in s for s in sources["layer"])

    # NA_KEEP_VALUES exempts explicitly listed options
    recoded_keep = hf.recode_value(
        pd.DataFrame({"ppid": ["P1", "P2"], "Q": ["Agree", "Unsure"]}),
        protected=["ppid"],
        na_keep_values=["Unsure"],
    )
    assert list(recoded_keep["Q"]) == ["Agree", "Unsure"]


def test_stage12_strips_html_and_auto_na_consistently():
    import helperfunction as hf

    df = pd.DataFrame({
        "ppid": ["001", "002", "003", "004", "005"],
        "Advising satisfaction": [
            "Very Satisfied",
            "Satisfied",
            "<strong>Not Applicable</strong>",
            "<em>N/A - did not use</em>",
            "Dissatisfied",
        ],
    })
    encoded, audit, meta = hf.encode_student_responses(df, id_col="ppid", year=2026)
    col = meta["encoded_item_cols"][0]
    # 3 valid numeric ratings, 2 NA (the two HTML N/A responses)
    assert int(encoded[col].notna().sum()) == 3
    assert pd.isna(encoded[col].iloc[2]) and pd.isna(encoded[col].iloc[3])


def test_stage87_auto_report_draft_and_ai_prompts_preserve_edited_notebook(tmp_path: Path):
    import helperfunction as hf

    proj = tmp_path / "rep_proj"
    out_year = proj / "output" / "year"
    out_year.mkdir(parents=True)
    (proj / "data").mkdir(parents=True)
    (proj / "src" / "9pdf").mkdir(parents=True)

    img_path = out_year / "regular_1_Advising_satisfaction.png"
    img_path.write_bytes(b"fake_png")

    # Place untouched template placeholder in src/9pdf/9.1_2dynamic.ipynb
    tpl_nb = proj / "src" / "9pdf" / "9.1_2dynamic.ipynb"
    tpl_nb.write_text(
        json.dumps({"nbformat": 4, "nbformat_minor": 5, "cells": [{"cell_type": "markdown", "source": ["[Summarize the target population (N), valid responses (n), ...]"]}]}),
        encoding="utf-8",
    )

    tbl = pd.DataFrame({
        "subsec_txt": ["1.Academics.1.Advising"] * 4,
        "question": ["Advising satisfaction"] * 4,
        "answer": ["Satisfied"] * 4,
        "subanswer": [None] * 4,
        "group_sec": ["Overall", "Year", "Year", "Class Level"],
        "group_detail": ["Overall", "2025", "2026", "Senior"],
        "percent": [0.64, 0.58, 0.64, 0.72],
        "percent_txt": ["64%", "58%", "64%", "72%"],
        "total_n": [200, 180, 200, 50],
        "sig": ["", "", "", "**"],
    })

    p_obj = SimpleNamespace(
        PROJECT=proj,
        output=proj / "output",
        images={"year": [img_path]},
        table=tbl,
        SURVEY_NAME="2026 Student Survey",
        YEAR=2026,
        MASK_N=5,
    )

    # Run 1: untouched src/9pdf/9.1_2dynamic.ipynb IS auto-populated!
    hf.run_prep_report_draft(p_obj)
    draft_path = proj / "output" / "9.0_report_draft.ipynb"
    rep_prompt = proj / "data" / "9.0_ai_report_prompt.txt"
    ppt_prompt = proj / "data" / "10.0_ai_ppt_prompt.txt"
    assert draft_path.is_file() and rep_prompt.is_file() and ppt_prompt.is_file()

    draft_nb = json.loads(draft_path.read_text(encoding="utf-8"))
    assert draft_nb["nbformat"] == 4
    draft_text = json.dumps(draft_nb)
    assert "../../output/year/regular_1_Advising_satisfaction.png" in draft_text
    assert "64%" in draft_text
    assert "2025=58%" in draft_text

    # Untouched template was auto-synced
    synced_text = tpl_nb.read_text(encoding="utf-8")
    assert "../../output/year/regular_1_Advising_satisfaction.png" in synced_text

    # Prompts instruct downloadable .ipynb with exact paths
    rep_txt = rep_prompt.read_text(encoding="utf-8")
    ppt_txt = ppt_prompt.read_text(encoding="utf-8")
    assert "9.1_2dynamic.ipynb" in rep_txt and "../../output/year/regular_1_Advising_satisfaction.png" in rep_txt
    assert "10.1dynamic.ipynb" in ppt_txt and "year/regular_1_Advising_satisfaction.png" in ppt_txt

    # Run 2: once user edits src/9pdf/9.1_2dynamic.ipynb, re-running MUST NOT overwrite it!
    custom_marker = "CUSTOM_USER_EDITED_REPORT_KEEP_ME"
    tpl_nb.write_text(json.dumps({"nbformat": 4, "nbformat_minor": 5, "cells": [{"cell_type": "markdown", "source": [custom_marker]}]}), encoding="utf-8")
    hf.run_prep_report_draft(p_obj)
    assert custom_marker in tpl_nb.read_text(encoding="utf-8")
