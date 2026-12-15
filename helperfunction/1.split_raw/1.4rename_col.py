import re
from helperfunction import EXACT_NAMES


def raw_protected_columns(df, final_names, rename):
    """供 src/1.split_raw/1.2qualquan.py 在原始列名阶段调用。输入表及最终保护列名，
    返回 1.4 重命名前对应的原始列名，防止编号和数值题先被 1.3 改成 Yes/No。
    列名转换规则来源为 FIS 0_1.4rename_col_pattern.py。
    """
    mapping = {**EXACT_NAMES, **rename}
    return [col for col in df if mapping.get(col, col) in final_names]


def clean_colname_pattern(df, rename=None, protected=()):
    """
    输入定量表、项目精确列名映射和保护列。先精确改名，再清除 HTML、括号说明及多余标点。输出列名冲突会报错；用 COLUMN_RENAME 区分同名题。

    调用位置：template_alchemer/src/1.split_raw/1.4rename_col.py。
    """
    df = df.rename(columns={**EXACT_NAMES, **(rename or {})})
    # Create an empty dictionary to store the old and new column names
    new_columns = {}

    # Iterate through each column in the DataFrame
    for col in df.columns:
        # Keep 'ppid' column name as is
        if col.startswith('ppid') or col in protected:
            new_columns[col] = col
            continue


        # Start with the original column name
        new_col = col

        # Remove HTML tags and URLs using regular expressions
        new_col = re.sub(r'<[^>]*>', '', new_col)
        new_col = re.sub(r'https?://\S+', '', new_col)
        new_col = re.sub(r'^\W+|\W+$', '', new_col)#any start/trail symbols


        # Remove any text that is inside PARENTHESIS
        # new_col = re.sub(r"\(.*?\)", "", new_col)
        # Remove any text that is inside PARENTHESIS, including
        # any surrounding spaces (before or after the parentheses)
        new_col = re.sub(r"\s*\(.*?\)\s*", "", new_col)

        # Remove text after a DASH when it's followed by a capital letter
        # (This is for removing typical explanatory text)
        new_col = re.sub(r'\s-\s*[A-Z].*', '', new_col)

        # Remove text after "such as" or "any of the following" (case insensitive)
        # Using regex for efficiency - matches either phrase and removes everything after
        new_col = re.sub(r'\s+(such as|any of the following).*$', '', new_col, flags=re.IGNORECASE)


        # ======Remove common phrases and standardize terms============
        # new_col = new_col.replace("Please check all that apply:|What kind of |Are you a |What are your |Do you plan on playing | after enrolling at an institution|", "").strip()
        new_col = re.sub(r"Please check all that apply:|What kind of |Are you a |What are your |Do you plan on playing | after enrolling at an institution", "", new_col).strip()

        new_col = new_col.replace("on-campus", "on campus")
        new_col = new_col.replace("off-campus", "off campus")
        #===============================================================

        # Final cleanup: remove TRAILING punctuation and normalize spaces
        new_col = new_col.strip(": .,")
        new_col = re.sub(r'\s+', ' ', new_col).strip()

        # Remove trailing punctuation and symbols, then add question mark
        # Remove common trailing punctuation: : , . ) ? and any whitespace
        # one or more occurrences of a colon, period, comma, closing parenthesis, or any whitespace character that appear at the very end of the string. 
        # new_col = re.sub(r'[:\.,\)\s]+$', '', new_col)
        new_col = re.sub(r'[:\.,\)\?\s]+$', '', new_col)
        # # Add question mark if not already present
        # if not new_col.endswith('?'):
        #     new_col += '?'

        # return new_col
        # Add the original and cleaned column names to the dictionary
        new_columns[col] = new_col

    # Apply the new column names to the DataFrame and return the result
    result = df.rename(columns=new_columns)
    if not result.columns.is_unique:
        raise ValueError(f"1.4 重名题干：{result.columns[result.columns.duplicated()].tolist()}；请配置 COLUMN_RENAME")
    return result


def run_clean_colname_pattern(p):
    """由项目 src/1.split_raw/1.4rename_col.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 clean_colname_pattern 说明。
    """
    p.df = p.record("1.4rename_col.csv", clean_colname_pattern(p.df, p.COLUMN_RENAME, p.protect))
