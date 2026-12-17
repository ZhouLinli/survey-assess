from helperfunction import MIN_COL_VALUES, MIN_ROW_VALUES


def remove_nacol(raw, min_row_values=MIN_ROW_VALUES, min_col_values=MIN_COL_VALUES, protect=()):
    """Filter sparse rows/columns while retaining protected ID/key columns.

    Raises a clear ValueError if non-empty input loses all rows or columns due to overly strict thresholds.
    """
    if min(min_row_values, min_col_values) < 1:
        raise ValueError("MIN_ROW_VALUES and MIN_COL_VALUES must be positive integers (>= 1).")
    df = raw.dropna(axis=0, thresh=min_row_values)
    if len(raw) > 0 and df.empty:
        raise ValueError(
            f"Step 1.1 remove_nacol dropped all {len(raw)} row(s) because every row had fewer than "
            f"MIN_ROW_VALUES={min_row_values} non-null values (raw has {raw.shape[1]} column(s)). "
            "Lower MIN_ROW_VALUES in src/0.setup/0_1.1kept_col.py (e.g., MIN_ROW_VALUES = 1 for short surveys) and re-run."
        )
    out = df.loc[:, df.notna().sum().ge(min_col_values) | df.columns.isin(protect)].copy()
    if raw.shape[1] > 0 and out.shape[1] == 0:
        raise ValueError(
            f"Step 1.1 remove_nacol dropped all {raw.shape[1]} column(s) under MIN_COL_VALUES={min_col_values}. "
            "Lower MIN_COL_VALUES in src/0.setup/0_1.1kept_col.py and re-run."
        )
    return out


def run_remove_nacol(p):
    """Pipeline runner for Step 1.1 remove_nacol."""
    raw = p.read(p.RAW_FILE, sheet=p.SHEET, preserve_answers=True)
    p.df = p.record("1.1raw_rm_nacol.csv", remove_nacol(raw, p.MIN_ROW_VALUES, p.MIN_COL_VALUES, [p.ID, *p.KEEP, *p.RENAME]))
