"""第 1 步：以官方 Enrollment/Retention 表为左表，安全横向/纵向合并多份问卷特征表。"""
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd


def resolve_path(project: Path, path_str: str, default_subdir: str = "data") -> Path:
    p = Path(path_str).expanduser()
    if p.is_absolute():
        return p
    # 优先检查相对项目根目录（如 ../2026_student_survey/...），其次检查 data/ 下
    rel_proj = (project / p).resolve()
    if rel_proj.is_file():
        return rel_proj
    return (project / default_subdir / p).resolve()


def _read_table(path: Path, sheet=0, id_col: str | None = None) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"找不到数据文件：{path}")
    dtype_arg = {id_col: str} if id_col else None
    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(path, dtype=dtype_arg)
    elif suffix in {".xlsx", ".xls", ".xlsm"}:
        df = pd.read_excel(path, sheet_name=sheet, dtype=dtype_arg)
    else:
        raise ValueError(f"仅支持 .xlsx / .xls / .csv：{path}")
    if id_col and id_col in df.columns:
        df[id_col] = df[id_col].astype("string").str.strip()
    return df


def normalize_binary_target(series: pd.Series) -> pd.Series:
    """将 0/1、Yes/No、True/False 统一为浮点 0.0 / 1.0（缺失保留为 NaN）。"""
    mapping = {
        "1": 1.0, "1.0": 1.0, "yes": 1.0, "y": 1.0, "true": 1.0, "retained": 1.0,
        "0": 0.0, "0.0": 0.0, "no": 0.0, "n": 0.0, "false": 0.0, "not retained": 0.0, "dropped": 0.0,
    }
    def _conv(v):
        if pd.isna(v):
            return np.nan
        s = str(v).strip().lower()
        if s in mapping:
            return mapping[s]
        raise ValueError(f"结局变量包含无法识别的值：{v!r}（请转为 0/1 或 Yes/No）")
    return series.map(_conv).astype(float)


def _select_survey_feature_cols(df: pd.DataFrame, id_col: str, year_col: str | None, keep_cols) -> list[str]:
    exclude = {id_col, "email", "survey_year", "survey_answered_n"}
    if year_col:
        exclude.add(year_col)
    if keep_cols:
        missing = [c for c in keep_cols if c not in df.columns]
        if missing:
            raise ValueError(f"问卷表中缺少配置指定的列：{missing}")
        return list(keep_cols)
    auto_prefixes = ("dim_", "auto_dim_", "multi_cnt_", "item_", "survey_completion_rate")
    cols = [c for c in df.columns if c not in exclude and c.startswith(auto_prefixes)]
    # 若该表未按上述前缀命名，则兜底保留除排除列外的全部数值列
    if not cols:
        cols = [c for c in df.columns if c not in exclude and pd.api.types.is_numeric_dtype(df[c])]
    return cols


def merge_enrollment_and_surveys(cfg) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """执行主表读取、问卷纵向叠加/横向合并与严格一对一校验。"""
    enroll_path = resolve_path(cfg.PROJECT, cfg.ENROLLMENT_FILE, "data")
    enroll = _read_table(enroll_path, sheet=getattr(cfg, "ENROLLMENT_SHEET", 0), id_col=cfg.ID_COL)

    if cfg.ID_COL not in enroll.columns:
        raise ValueError(f"官方主表缺少学生编号列 {cfg.ID_COL!r}")
    if cfg.TARGET_COL not in enroll.columns:
        raise ValueError(f"官方主表缺少结局变量列 {cfg.TARGET_COL!r}")

    enroll[cfg.TARGET_COL] = normalize_binary_target(enroll[cfg.TARGET_COL])

    cohort_col = getattr(cfg, "COHORT_YEAR_COL", None)
    merge_keys = [cfg.ID_COL]
    if cohort_col:
        if cohort_col not in enroll.columns:
            raise ValueError(f"官方主表缺少学年列 {cohort_col!r}（单学年请将 COHORT_YEAR_COL 设为 None）")
        enroll[cohort_col] = pd.to_numeric(enroll[cohort_col], errors="raise").astype(int)
        merge_keys.append(cohort_col)

    if enroll.duplicated(subset=merge_keys).any():
        dup_n = int(enroll.duplicated(subset=merge_keys).sum())
        raise ValueError(f"官方主表按 {merge_keys} 存在 {dup_n} 条重复记录，请先去重再合并。")

    # 按 prefix 分组：同 prefix 纵向叠加（多学年），不同 prefix 横向合并（多份问卷）
    by_prefix: dict[str, list[dict]] = defaultdict(list)
    for src in getattr(cfg, "SURVEY_SOURCES", []):
        by_prefix[src["prefix"]].append(src)

    merged = enroll.copy()
    audit_rows = [{
        "source": "ENROLLMENT_BASE",
        "prefix": "-",
        "files_loaded": enroll_path.name,
        "source_rows": len(enroll),
        "matched_rows": len(enroll),
        "match_rate_pct": 100.0,
        "features_added": 0,
        "note": f"主表主键={merge_keys}，有效结局样本={int(enroll[cfg.TARGET_COL].notna().sum())}",
    }]
    survey_meta = {
        "merge_keys": merge_keys,
        "response_flags": [],
        "completion_cols": [],
        "survey_feature_cols": [],
        "prefixes": list(by_prefix.keys()),
    }

    for prefix, src_list in by_prefix.items():
        stacked_parts = []
        file_names = []
        for src in src_list:
            spath = resolve_path(cfg.PROJECT, src["path"], "data")
            file_names.append(spath.name)
            s_id = src.get("id_col", cfg.ID_COL)
            s_year = src.get("year_col", "survey_year")
            sdf = _read_table(spath, sheet=src.get("sheet", "Student_Features"), id_col=s_id)
            if s_id not in sdf.columns:
                raise ValueError(f"问卷文件 {spath.name} 缺少学生主键列 {s_id!r}")

            feat_cols = _select_survey_feature_cols(sdf, s_id, s_year, src.get("keep_cols"))
            keep = [s_id]
            rename_map = {s_id: cfg.ID_COL}
            if cohort_col:
                if not s_year or s_year not in sdf.columns:
                    raise ValueError(f"多学年模式下，问卷 {spath.name} 必须包含年份列 {s_year!r}")
                sdf[s_year] = pd.to_numeric(sdf[s_year], errors="raise").astype(int)
                keep.append(s_year)
                rename_map[s_year] = cohort_col

            part = sdf[keep + feat_cols].rename(columns=rename_map).copy()
            # 统一加 prefix 防止不同问卷特征重名
            prefixed_rename = {c: f"{prefix}_{c}" for c in feat_cols}
            part = part.rename(columns=prefixed_rename)
            stacked_parts.append(part)

        combined_survey = pd.concat(stacked_parts, ignore_index=True)
        if combined_survey.duplicated(subset=merge_keys).any():
            dup_n = int(combined_survey.duplicated(subset=merge_keys).sum())
            raise ValueError(
                f"问卷组 prefix={prefix!r} 按 {merge_keys} 合并后存在 {dup_n} 条重复主键，请检查是否重复导入了同一学年。"
            )

        resp_flag = f"{prefix}_responded"
        combined_survey[resp_flag] = 1
        added_cols = [c for c in combined_survey.columns if c not in merge_keys and c != resp_flag]

        merged = merged.merge(combined_survey, on=merge_keys, how="left", validate="one_to_one")
        merged[resp_flag] = merged[resp_flag].fillna(0).astype(int)

        matched_n = int(merged[resp_flag].sum())
        match_rate = round(matched_n / len(merged) * 100.0, 2) if len(merged) else 0.0
        survey_meta["response_flags"].append(resp_flag)
        for c in added_cols:
            if c.endswith("survey_completion_rate"):
                survey_meta["completion_cols"].append(c)
            else:
                survey_meta["survey_feature_cols"].append(c)

        audit_rows.append({
            "source": f"SURVEY:{prefix}",
            "prefix": prefix,
            "files_loaded": " + ".join(file_names),
            "source_rows": len(combined_survey),
            "matched_rows": matched_n,
            "match_rate_pct": match_rate,
            "features_added": len(added_cols),
            "note": f"左连接保留全员；未匹配（未填问卷）={len(merged) - matched_n} 人",
        })

    # 综合是否至少填写过任一份问卷
    if survey_meta["response_flags"]:
        merged["any_survey_responded"] = merged[survey_meta["response_flags"]].max(axis=1).astype(int)
    else:
        merged["any_survey_responded"] = 0

    audit_df = pd.DataFrame(audit_rows)
    return merged, audit_df, survey_meta
