"""Phase 2 regression tests:
1. Stage 1.3 multi-sheet audit workbook (1.3_0recode_prep.xlsx) detects:
   - ERROR: PARTIAL_BINARY_RECODE (e.g., Yes + leftover custom option 'Mediocre')
   - WARN: UNCOLLAPSED_SCALE (ordinal attitude scale like 'Very helpful' / 'Somewhat helpful' / 'Not helpful')
   - Does NOT falsely flag standalone count/categorical questions ('How many faculty...') or checkboxes.
2. Auto-export of data/1.3_0ai_recode_prompt.txt with drop-in recode_patch.xlsx instructions.
3. 4-layer precedence & cell locking:
   - Project RECODE_BY_QUESTION > Project RECODE_MAP_FILE > Institutional local_overrides/recode_map.xlsx > Regex rules
   - High-priority override is NEVER clobbered by lower-priority regex rules
   - Persistent institutional pickup via SURVEY_ASSESS_LOCAL_DIR/recode_map.xlsx works automatically across projects!
4. Stage 4 reverse recode detection:
   - History '... would you enroll here Yes' vs current '... Definitely' & '... Probably' triggers
     ERROR: RECODE_MISMATCH_WITH_HISTORY + exports data/4.1_2ai_recode_prompt.txt (including raw options from 1.2quan.csv).
   - Feeding AI-generated recode_patch.xlsx (using Stage 4 cleaned stem as `question`) back into Stage 1.3 resolves alignment!
"""
from pathlib import Path
from types import SimpleNamespace
import pandas as pd


def test_stage13_recode_audit_detects_partial_binary_and_uncollapsed_scale(tmp_path: Path):
    import helperfunction as hf

    df = pd.DataFrame({
        "ppid": ["P00001", "P00002", "P00003", "P00004"],
        # Partial binary: Excellent/Good -> Yes, Poor -> No, but "Mediocre" is NOT in defaults!
        "Overall Services:Please rate your overall impressions": ["Excellent", "Good", "Mediocre", "Poor"],
        # Uncollapsed ordinal scale not in defaults
        "Tutoring helpfulness": ["Very helpful", "Somewhat helpful", "Not helpful", "Very helpful"],
        # Standalone count question -> must NOT be flagged!
        "How many faculty or staff members do you know well enough to ask for a recommendation": ["0", "1-2", "3-5", "6+"],
        # Pure checkbox -> must NOT be flagged!
        "Art:Campus clubs": ["Art", None, "Art", None],
        # Clean binary column -> OK (binary)
        "Campus feels welcoming": ["Strongly Agree", "Agree", "Disagree", "Strongly Disagree"],
    })

    proj = tmp_path / "p2_audit_proj"
    (proj / "data").mkdir(parents=True)

    class _DummyP(SimpleNamespace):
        def record(self, fn, frame):
            frame.to_csv(self.PROJECT / "data" / fn, index=False)
            return frame

        def read(self, fn, preserve_answers=False):
            p = self.PROJECT / "data" / fn
            return pd.read_excel(p, dtype=object, keep_default_na=not preserve_answers)

    p_obj = _DummyP(
        PROJECT=proj,
        df=df,
        protect=["ppid"],
        RECODE_EXCLUDE=[],
        RECODE={},
        USE_DEFAULT_RECODE=True,
        RECODE_PROFILE=None,
        RECODE_BY_QUESTION={},
        RECODE_MAP_FILE=None,
    )
    hf.run_recode_value(p_obj)

    prep_xlsx = proj / "data" / "1.3_0recode_prep.xlsx"
    ai_prompt = proj / "data" / "1.3_0ai_recode_prompt.txt"
    assert prep_xlsx.is_file()
    assert ai_prompt.is_file()

    audit = pd.read_excel(prep_xlsx, sheet_name="Column_Recode_Audit")
    sources = pd.read_excel(prep_xlsx, sheet_name="Active_Rule_Sources")
    details = pd.read_excel(prep_xlsx, sheet_name="Active_Rules_Detail")
    assert not sources.empty and not details.empty

    flag_by_col = audit.set_index("column")["flag"].to_dict()
    assert flag_by_col["Overall Services:Please rate your overall impressions"] == "ERROR: PARTIAL_BINARY_RECODE"
    assert flag_by_col["Tutoring helpfulness"] == "WARN: UNCOLLAPSED_SCALE"
    assert flag_by_col["How many faculty or staff members do you know well enough to ask for a recommendation"] == "OK (non-scale)"
    assert flag_by_col["Art:Campus clubs"] == "OK (checkbox)"
    assert flag_by_col["Campus feels welcoming"] == "OK (binary)"

    # Verify ERROR is sorted above WARN which is sorted above OK
    assert audit.iloc[0]["flag"] == "ERROR: PARTIAL_BINARY_RECODE"
    prompt_txt = ai_prompt.read_text(encoding="utf-8")
    assert "recode_patch.xlsx" in prompt_txt
    assert "Mediocre" in prompt_txt
    assert "Tutoring helpfulness" in prompt_txt
    assert "How many faculty" not in prompt_txt


def test_recode_map_precedence_cell_locking_and_persistent_local_pickup(tmp_path: Path, monkeypatch):
    import helperfunction as hf

    # Create persistent institutional local_overrides/recode_map.xlsx
    lo_dir = tmp_path / "my_local_overrides"
    lo_dir.mkdir()
    inst_map = pd.DataFrame({
        "question": ["", "", ""],
        "raw_value": ["Mediocre", "Very helpful", "Not helpful"],
        "new_value": ["No", "Yes", "No"],
        "notes": ["Global institutional rule", "Global positive", "Global negative"],
    })
    inst_map.to_excel(lo_dir / "recode_map.xlsx", index=False)
    monkeypatch.setenv("SURVEY_ASSESS_LOCAL_DIR", str(lo_dir))

    # Confirm describe_active_local_overrides detects recode_map.xlsx
    active = hf.describe_active_local_overrides()
    assert any("recode_map.xlsx" in s for s in active)

    # Also test project-level RECODE_MAP_FILE overriding institutional rule AND being locked against regex clobbering
    # (e.g., mapping "Good" -> "Fair" in project RECODE_MAP_FILE must stay "Fair", NOT get re-turned into "No" by FIS_RULES!)
    proj_map = pd.DataFrame({
        "question": ["Special rating", "Tutoring helpfulness", "Tutoring helpfulness"],
        "raw_value": ["Good", "Somewhat helpful", "Not applicable"],
        "new_value": ["Fair", "Yes", ""],
        "notes": ["Keep Fair verbatim", "Project positive", "Drop N/A"],
    })

    df = pd.DataFrame({
        "ppid": ["P00001", "P00002", "P00003"],
        "Overall Services": ["Excellent", "Mediocre", "Poor"],
        "Tutoring helpfulness": ["Very helpful", "Somewhat helpful", "Not applicable"],
        "Special rating": ["Good", "Poor", "Good"],
    })

    inst_df, inst_path = hf.load_local_recode_map()
    assert inst_df is not None and inst_path.name == "recode_map.xlsx"

    recoded, audit, sources, _ = hf.recode_value_with_audit(
        df,
        protected=["ppid"],
        recode_map_df=proj_map,
        recode_map_label="recode_patch.xlsx",
        local_recode_map_df=inst_df,
        local_recode_map_label=inst_path,
    )

    # Institutional map auto-picked up Mediocre -> No and Very helpful -> Yes
    assert list(recoded["Overall Services"]) == ["Yes", "No", "No"]
    assert list(recoded["Tutoring helpfulness"].iloc[:2]) == ["Yes", "Yes"]
    assert pd.isna(recoded["Tutoring helpfulness"].iloc[2])
    # Project map override Good -> Fair was locked and NOT clobbered by FIS_RULES regex Fair -> No!
    assert list(recoded["Special rating"]) == ["Fair", "No", "Fair"]
    assert (audit["flag"].str.startswith("ERROR:")).sum() == 0
    assert any("local_overrides/recode_map" in s for s in sources["layer"])


def test_stage4_reverse_recode_detection_and_patch_roundtrip(tmp_path: Path):
    import helperfunction as hf

    proj = tmp_path / "hist_recode_proj"
    (proj / "data").mkdir(parents=True)

    # Raw 1.2quan.csv contains full uncollapsed options (including negative options filtered before Stage 4)
    quan = pd.DataFrame({
        "ppid": ["P00001", "P00002", "P00003", "P00004"],
        "All in all, if you had to do it all over again, would you enroll here?": [
            "Definitely would",
            "Probably would",
            "Probably would not",
            "Definitely would not",
        ],
    })
    quan.to_csv(proj / "data" / "1.2quan.csv", index=False)

    # Stage 4 current table still has uncollapsed options (because custom wording wasn't in FIS_RULES)
    cur = pd.DataFrame({
        "current_qa": [
            "All in all, if you had to do it all over again, would you enroll here Definitely would",
            "All in all, if you had to do it all over again, would you enroll here Probably would",
        ],
        "question": [
            "All in all, if you had to do it all over again, would you enroll here",
            "All in all, if you had to do it all over again, would you enroll here",
        ],
        "answer": ["Definitely would", "Probably would"],
        "question_type": ["regular question", "regular question"],
    })
    hist = pd.DataFrame({
        "history_qa": [
            "All in all, if you had to do it all over again, would you enroll here Yes",
            "Completely retired legacy question Yes",
        ],
        "group": ["year:2025", "year:2025"],
        "percent": [0.81, 0.50],
        "total_n": [200, 200],
        "count": [162, 100],
    })

    class _DummyP(SimpleNamespace):
        def record(self, fn, df):
            df.to_excel(self.PROJECT / "data" / fn, index=False)
            return df

    p_obj = _DummyP(PROJECT=proj, HISTORY_FILE="h.csv", QA_MAP_FILE=None, current=cur, history=hist)
    hf.run_prep_fullmap(p_obj)

    fmap = p_obj.fullmap
    enroll_row = fmap.loc[fmap["history_qa"].str.contains("enroll here")].iloc[0]
    retired_row = fmap.loc[fmap["history_qa"].str.contains("retired")].iloc[0]

    assert enroll_row["flag"] == "ERROR: RECODE_MISMATCH_WITH_HISTORY"
    assert retired_row["flag"] == "ERROR: UNMATCHED_HISTORY_QA"

    # Both prompts generated cleanly: recode prompt for enroll_here, match prompt for retired item
    rc_prompt_path = proj / "data" / "4.1_2ai_recode_prompt.txt"
    match_prompt_path = proj / "data" / "4.1_2ai_match_prompt.txt"
    assert rc_prompt_path.is_file() and match_prompt_path.is_file()

    rc_txt = rc_prompt_path.read_text(encoding="utf-8")
    assert "recode_patch.xlsx" in rc_txt
    assert "Definitely would" in rc_txt and "Probably would not" in rc_txt  # picked up from 1.2quan.csv!

    # Roundtrip: AI outputs recode_patch.xlsx using Stage 4 cleaned stem (without trailing '?') -> Stage 1.3 matches it seamlessly!
    ai_patch = pd.DataFrame({
        "question": ["All in all, if you had to do it all over again, would you enroll here"] * 4,
        "raw_value": ["Definitely would", "Probably would", "Probably would not", "Definitely would not"],
        "new_value": ["Yes", "Yes", "No", "No"],
        "notes": ["Align with 2025 Yes"] * 4,
    })
    recoded = hf.recode_value(quan, protected=["ppid"], recode_map_df=ai_patch)
    col_name = "All in all, if you had to do it all over again, would you enroll here?"
    assert list(recoded[col_name]) == ["Yes", "Yes", "No", "No"]
