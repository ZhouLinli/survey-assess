"""Example template for institution-specific recode rules (copy to `recode_rules.py`).

`local_overrides/recode_rules.py` is gitignored and automatically loaded by
`helperfunction/1.split_raw/1.3rename_values.py` whenever present.
"""

# 1) Additional global regex -> label rules merged on top of shared FIS_RULES
LOCAL_RULES = {
    # Example:
    # r"^(My University costs a little more|My University costs much more)$": "Yes",
    # r"^(My University costs a little less|My University costs much less)$": "No",
    # r"^My University costs about the same$": None,
}

# 2) Institution-specific historical profiles selectable via RECODE_PROFILE in src/0.setup/0_1.3recode_options.py
LOCAL_PROFILES = {
    # Example:
    # "my_annual_satisfaction_profile": {
    #     r"^(Very Satisfied|Satisfied)$": "Satisfied",
    #     r"^(Very Dissatisfied|Dissatisfied)$": "Dissatisfied",
    #     r"^(Neutral|Unsure|Not Applicable)$": None,
    # },
}
