import re
from helperfunction import EXACT_NAMES


def raw_protected_columns(df, final_names, rename):
    """供 src/1.split_raw/1.2qualquan.py 在原始列名阶段调用。输入表及最终保护列名，
    返回 1.4 重命名前对应的原始列名，防止编号和数值题先被 1.3 改成 Yes/No。
    """
    mapping = {**EXACT_NAMES, **rename}
    return [col for col in df if mapping.get(col, col) in final_names]


def clean_single_colname(col, protected=()):
    """对单个已完成精确替换的列名执行标准化清理（1.4_0rename_col_prep 与 1.4rename_col 共用）。

    清理规则：
    1. 移除 HTML 标签、URL、括号内说明文字、破折号后大写解释段、such as / any of the following 后缀；
    2. 移除 `Definition:` 及其后的全部定义说明文字；
    3. 清理常见问卷引导语，规范空格，并彻底去除开头与结尾的冒号及任意标点符号（确保不以 `:` 或符号开头）。
    """
    if col.startswith("ppid") or col in protected:
        return col

    new_col = str(col)
    new_col = re.sub(r"<[^>]*>", "", new_col)
    new_col = re.sub(r"https?://\S+", "", new_col)
    new_col = re.sub(r"\s*Definition\s*:.*$", "", new_col, flags=re.IGNORECASE)
    new_col = re.sub(r"^\W+|\W+$", "", new_col)
    new_col = re.sub(r"\s*\(.*?\)\s*", "", new_col)
    new_col = re.sub(r"\s-\s*[A-Z].*", "", new_col)
    new_col = re.sub(r"\s+(such as|any of the following).*$", "", new_col, flags=re.IGNORECASE)
    new_col = re.sub(
        r"Please check all that apply:|What kind of |Are you a |What are your |Do you plan on playing | after enrolling at an institution",
        "",
        new_col,
    ).strip()
    new_col = new_col.replace("on-campus", "on campus")
    new_col = new_col.replace("off-campus", "off campus")
    new_col = re.sub(r"\s+", " ", new_col).strip()
    # 最终兜底：确保绝不以冒号或任何标点/符号开头，也不以多余标点结尾
    new_col = re.sub(r"^[^0-9A-Za-z\u4e00-\u9fff$]+", "", new_col)
    new_col = re.sub(r"[:\.,\)\?\s]+$", "", new_col)
    return new_col


def clean_colname_pattern(df, rename=None, protected=()):
    """
    输入定量表、项目精确列名映射和保护列。先精确改名，再清除 HTML、Definition 说明、括号及多余标点。
    输出列名冲突会报错，并提示打开 data/1.4_0rename_col_prep.xlsx 查看 flag 与 suggestion。

    调用位置：template_alchemer/src/1.split_raw/1.4rename_col.py。
    """
    df = df.rename(columns={**EXACT_NAMES, **(rename or {})})
    new_columns = {col: clean_single_colname(col, protected) for col in df.columns}
    result = df.rename(columns=new_columns)
    if not result.columns.is_unique:
        dups = result.columns[result.columns.duplicated()].tolist()
        raise ValueError(
            f"1.4 重名题干：{dups}；请打开 data/1.4_0rename_col_prep.xlsx 筛选 flag 列查看冲突原列名与 suggestion，"
            "并在 src/0.setup/0_1.3recode_options.py 配置 COLUMN_RENAME（或将开放题移入 0_1.2name_qual.py 的 QUAL_COLUMNS）。"
        )
    return result


def run_clean_colname_pattern(p):
    """由项目 src/1.split_raw/1.4rename_col.py 调用。p 为本次项目状态。"""
    p.df = p.record("1.4rename_col.csv", clean_colname_pattern(p.df, p.COLUMN_RENAME, p.protect))
