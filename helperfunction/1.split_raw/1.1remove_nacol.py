from helperfunction import MIN_COL_VALUES
from helperfunction import MIN_ROW_VALUES
def remove_nacol(raw, min_row_values=MIN_ROW_VALUES, min_col_values=MIN_COL_VALUES, protect=()):
    """
    输入原始表及最少非空单元格数。FIS 的行条件等价于至少 4 格，列条件等价于至少 2 行。返回筛选后的表；protect 中的列保留供后续核查。

    调用位置：template_alchemer/src/1.split_raw/1.1remove_nacol.py。
    """
    if min(min_row_values, min_col_values) < 1:
        raise ValueError("MIN_ROW_VALUES and MIN_COL_VALUES must be positive integers (>= 1).")
    df = raw.dropna(axis=0, thresh=min_row_values)
    return df.loc[:, df.notna().sum().ge(min_col_values) | df.columns.isin(protect)].copy()


def run_remove_nacol(p):
    """由项目 src/1.split_raw/1.1remove_nacol.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 remove_nacol 说明。
    """
    raw = p.read(p.RAW_FILE, sheet=p.SHEET, preserve_answers=True)
    p.df = p.record("1.1raw_rm_nacol.csv", remove_nacol(raw, p.MIN_ROW_VALUES, p.MIN_COL_VALUES, [p.ID, *p.KEEP, *p.RENAME]))
