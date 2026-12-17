import json
from pathlib import Path
from helperfunction import email_keys


def merge_gp(df, roster, left_key, right_key, local_part=False):
    """Left-join survey responses and institutional roster on normalized keys."""
    if left_key not in df.columns:
        raise ValueError(
            f"SURVEY_KEY={left_key!r} not found in survey table. Check data/2.1_2_0merge_gp_prep.xlsx and update SURVEY_KEY in src/0.setup/0_2population.py."
        )
    if right_key not in roster.columns:
        raise ValueError(
            f"POP_KEY={right_key!r} not found in roster table. Check data/2.1_2_0merge_gp_prep.xlsx and update POP_KEY in src/0.setup/0_2population.py."
        )
    left = df.assign(_roster_key=email_keys(df[left_key], local_part))
    right = roster.assign(_roster_key=email_keys(roster[right_key], local_part)).drop(columns=right_key)
    overlap = set(df).intersection(right)
    if overlap:
        raise ValueError(
            f"Roster columns overlap with survey columns: {overlap}. Open data/2.1_2_0merge_gp_prep.xlsx to review `flag` and `suggestion`."
        )
    right_valid = right.dropna(subset=["_roster_key"])
    dup_mask = right_valid["_roster_key"].duplicated(keep=False)
    if dup_mask.any():
        samples = right_valid.loc[dup_mask, "_roster_key"].unique()[:5].tolist()
        raise ValueError(
            f"Duplicate roster keys found in {right_key!r} (samples: {samples}). Open data/2.1_2_0merge_gp_prep.xlsx and deduplicate the roster."
        )
    return left.merge(right_valid, on="_roster_key", how="left",
                      validate="many_to_one").drop(columns="_roster_key")


def run_merge_gp(p):
    """Pipeline runner for Step 2.1_2. Persists roster-originated demo_* metadata for Stage 7-8 siggroup filtering."""
    if p.POP_FILE:
        roster_demos = [
            str(c).removeprefix("demo_")
            for c in p.pop.columns
            if str(c).startswith("demo_")
        ]
        p.roster_demo_cols = roster_demos
        p.df = p.record("2.1_2merge_gp.csv", merge_gp(p.df, p.pop, p.SURVEY_KEY, p.POP_KEY, p.EMAIL_KEY))
        meta_path = Path(p.PROJECT) / "data" / "2.1_roster_demos.json"
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(json.dumps({"roster_demos": roster_demos}, indent=2), encoding="utf-8")
    else:
        p.roster_demo_cols = []
