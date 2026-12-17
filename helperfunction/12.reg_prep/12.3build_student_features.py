"""第 12.3 步：生成学生级、可解释、可直接横向 Merge 的回归准备宽表（output/12_student_regression_ready.xlsx）。

核心特点：
1. 100% 学生粒度（每个唯一 ID 严格一行，文本格式保留前导零），直接可按 ppid / email
   与 Enrollment、GPA、Retention、Financial Aid 等校内业务表做 left merge。
2. 强可解释性：优先使用你在 step_options.py 中命名的 REG_COMPOSITES（同量表取原始均分，跨量表取标准化均分，
   严格遵循最低作答比例门槛，绝不把缺失静默当 0）；若尚未手动指定，则自动生成带信度诊断的建议维度草案。
3. 附带建模前必须检查的诊断页签：Variable_Dictionary（含 VIF 共线性检查）、Dimension_Reliability（Cronbach's alpha）、
   Correlation_Matrix、High_Corr_Pairs、PCA_Loadings。
"""
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import numpy as np
import pandas as pd
from helperfunction import cronbach_alpha


def _compute_vif(df_num):
    """计算最终回归自变量的方差膨胀因子 VIF（VIF >= 5 提示共线性风险）。"""
    cols = [c for c in df_num.columns if df_num[c].nunique(dropna=True) > 1]
    if len(cols) < 2:
        return {c: 1.0 for c in cols}
    X = df_num[cols].astype(float).copy()
    X = X.fillna(X.mean(axis=0))
    arr = X.to_numpy(dtype=float)
    stds = arr.std(axis=0, ddof=0)
    valid_mask = stds > 1e-10
    valid_cols = [c for c, ok in zip(cols, valid_mask) if ok]
    if len(valid_cols) < 2:
        return {c: 1.0 for c in cols}
    Z = (arr[:, valid_mask] - arr[:, valid_mask].mean(axis=0)) / stds[valid_mask]
    corr = np.corrcoef(Z, rowvar=False)
    corr = np.nan_to_num(corr, nan=0.0)
    np.fill_diagonal(corr, 1.0)
    # 若完全共线，使用伪逆并封顶 999
    inv = np.linalg.pinv(corr + np.eye(len(valid_cols)) * 1e-8)
    vifs = np.diag(inv)
    out = {}
    for c, v in zip(valid_cols, vifs):
        out[c] = round(float(min(max(v, 1.0), 999.0)), 2)
    return out


def _clean_col_slug(name):
    slug = re.sub(r"[^0-9A-Za-z_]+", "_", str(name)).strip("_")
    slug = re.sub(r"_+", "_", slug)
    return slug or "feature"


def _score_composite(df, items, method="auto", min_items_ratio=0.50, reverse_items=()):
    """按严格缺失门槛计算单个可解释维度的学生级得分。"""
    present = [c for c in items if c in df.columns]
    if not present:
        raise ValueError(f"None of the items in composite were found in the encoded table: {items}")
    sub = df[present].astype(float).copy()
    for rcol in reverse_items:
        if rcol in sub.columns and sub[rcol].notna().any():
            lo, hi = float(sub[rcol].min()), float(sub[rcol].max())
            sub[rcol] = (lo + hi) - sub[rcol]

    # 判断是否所有题项处于同一量表区间
    ranges = [(round(float(sub[c].min()), 3), round(float(sub[c].max()), 3)) for c in present if sub[c].notna().any()]
    same_scale = len(set(ranges)) <= 1
    chosen = ("raw_mean" if same_scale else "z_mean") if method == "auto" else method

    if chosen == "z_mean":
        scored_items = (sub - sub.mean(axis=0)) / sub.std(axis=0, ddof=1).replace(0, np.nan)
        unit_desc = "Standardized mean (z-score, mean~0, SD~1; higher = more positive)"
    else:
        scored_items = sub
        lo_s, hi_s = ranges[0] if ranges else (np.nan, np.nan)
        unit_desc = f"Raw scale mean (range {lo_s:g}-{hi_s:g}; higher = more positive)"

    k = len(present)
    min_required = max(2 if k >= 3 else 1, int(math.ceil(k * min_items_ratio)))
    answered_cnt = scored_items.notna().sum(axis=1)
    score = scored_items.mean(axis=1).where(answered_cnt >= min_required)
    alpha, avg_r = cronbach_alpha(sub)
    return score, chosen, unit_desc, alpha, avg_r, present, min_required


def build_student_feature_table(
    encoded_df,
    meta,
    explore_res,
    composites=None,
    composite_method="auto",
    min_items_ratio=0.50,
    keep_standalone=(),
    include_pca_scores="auto",
    numeric_cols=(),
):
    """构建最终学生级回归特征宽表、变量字典（含 VIF）与维度信度表。"""
    features = pd.DataFrame(index=encoded_df.index)
    dict_rows = []
    rel_rows = []

    # 1) 横向合并主键与年份
    for col in meta["key_cols"]:
        features[col] = encoded_df[col].astype("string").str.strip()
        dict_rows.append({
            "feature_name": col,
            "category": "merge_key",
            "source_items": col,
            "scoring_rule": "Unique student merge key (stored as text to preserve leading zeros)",
            "valid_n": int(features[col].notna().sum()),
            "missing_pct": round(float(features[col].isna().mean()) * 100, 1),
            "mean": np.nan, "sd": np.nan, "min": np.nan, "max": np.nan,
            "vif": np.nan, "collinearity_flag": "",
            "regression_note": "Primary key for 1-to-1 left join onto Enrollment/GPA/Retention tables",
        })

    for col in meta["engagement_cols"]:
        if col in encoded_df.columns:
            features[col] = encoded_df[col]
            is_num = col != "survey_year"
            dict_rows.append({
                "feature_name": col,
                "category": "engagement",
                "source_items": "all survey items" if col != "survey_year" else "YEAR",
                "scoring_rule": "Survey year" if col == "survey_year" else "Student-level survey engagement metric",
                "valid_n": int(features[col].notna().sum()),
                "missing_pct": round(float(features[col].isna().mean()) * 100, 1),
                "mean": round(float(features[col].mean()), 3) if is_num and features[col].notna().any() else np.nan,
                "sd": round(float(features[col].std(ddof=1)), 3) if is_num and features[col].notna().sum() > 1 else np.nan,
                "min": round(float(features[col].min()), 3) if is_num and features[col].notna().any() else np.nan,
                "max": round(float(features[col].max()), 3) if is_num and features[col].notna().any() else np.nan,
                "vif": np.nan, "collinearity_flag": "",
                "regression_note": "Survey completion rate often acts as a strong engagement control in retention models" if col == "survey_completion_rate" else "Key for longitudinal multi-cohort stacking",
            })

    # 2) 可解释合成维度（优先使用用户显式指定的 REG_COMPOSITES；否则使用 12.2 自动推荐的聚类）
    user_confirmed = bool(composites)
    active_composites = composites if user_confirmed else explore_res.get("suggested_dict", {})
    auto_reverse = {} if user_confirmed else explore_res.get("suggested_reverse", {})

    used_in_composites = set()
    predictor_cols = []
    for dim_name, items in active_composites.items():
        rev = auto_reverse.get(dim_name, ())
        score, chosen, unit_desc, alpha, avg_r, present, min_req = _score_composite(
            encoded_df, items, method=composite_method, min_items_ratio=min_items_ratio, reverse_items=rev
        )
        col_out = _clean_col_slug(dim_name)
        features[col_out] = score.round(4)
        used_in_composites.update(present)
        predictor_cols.append(col_out)

        if pd.isna(alpha):
            rel_rating = "N/A"
        elif alpha >= 0.70:
            rel_rating = "Good (α ≥ 0.70)"
        elif alpha >= 0.60:
            rel_rating = "Acceptable (0.60–0.69)"
        else:
            rel_rating = "Review (α < 0.60)"

        rel_rows.append({
            "dimension": col_out,
            "source_mode": "confirmed (REG_COMPOSITES)" if user_confirmed else "auto_suggested (review and rename)",
            "n_items": len(present),
            "min_items_required": min_req,
            "valid_students_n": int(score.notna().sum()),
            "cronbach_alpha": round(alpha, 4) if pd.notna(alpha) else np.nan,
            "reliability_rating": rel_rating,
            "avg_inter_item_r": round(avg_r, 4) if pd.notna(avg_r) else np.nan,
            "scoring_method": chosen,
            "included_items": " | ".join(present),
        })

        dict_rows.append({
            "feature_name": col_out,
            "category": "composite_confirmed" if user_confirmed else "composite_auto",
            "source_items": " | ".join(present),
            "scoring_rule": f"{unit_desc} (requires >= {min_req}/{len(present)} items answered)",
            "valid_n": int(score.notna().sum()),
            "missing_pct": round(float(score.isna().mean()) * 100, 1),
            "mean": round(float(score.mean()), 3) if score.notna().any() else np.nan,
            "sd": round(float(score.std(ddof=1)), 3) if score.notna().sum() > 1 else np.nan,
            "min": round(float(score.min()), 3) if score.notna().any() else np.nan,
            "max": round(float(score.max()), 3) if score.notna().any() else np.nan,
            "vif": np.nan, "collinearity_flag": "",
            "regression_note": (
                f"Log-odds shift per +1 unit ({chosen}); Cronbach alpha={alpha:.2f}"
                if pd.notna(alpha) else f"Composite dimension ({chosen})"
            ),
        })

    # 3) 多选题计数特征（如参与社团数 / 使用校园资源数）
    for col in meta["multi_count_cols"]:
        if col in encoded_df.columns and col not in features.columns:
            features[col] = encoded_df[col]
            predictor_cols.append(col)
            s = features[col]
            dict_rows.append({
                "feature_name": col,
                "category": "multi_count",
                "source_items": col,
                "scoring_rule": "Count of selected multi-select options (integer)",
                "valid_n": int(s.notna().sum()),
                "missing_pct": round(float(s.isna().mean()) * 100, 1),
                "mean": round(float(s.mean()), 3) if s.notna().any() else np.nan,
                "sd": round(float(s.std(ddof=1)), 3) if s.notna().sum() > 1 else np.nan,
                "min": round(float(s.min()), 3) if s.notna().any() else np.nan,
                "max": round(float(s.max()), 3) if s.notna().any() else np.nan,
                "vif": np.nan, "collinearity_flag": "",
                "regression_note": "Effect per additional selected option (e.g., breadth of campus engagement)",
            })

    # 4) 独立保留的关键单题（用户显式指定 + 连续数值题 + 自动模式下的未归组单题）
    standalone_list = list(dict.fromkeys([*keep_standalone, *numeric_cols]))
    if not user_confirmed:
        load_df = explore_res.get("pca_loadings")
        if load_df is not None and not load_df.empty:
            auto_solo = load_df.loc[load_df["suggested_role"].eq("standalone_candidate"), "item"].tolist()
            for item in auto_solo:
                if item not in used_in_composites and item not in standalone_list:
                    standalone_list.append(item)
        # 若所有题项都未能聚成 >=2 题的维度（例如极短问卷），保留全部已编码单题
        if not active_composites:
            for item in meta["encoded_item_cols"]:
                if item not in standalone_list:
                    standalone_list.append(item)

    for orig_col in standalone_list:
        if orig_col not in encoded_df.columns:
            continue
        out_name = _clean_col_slug(f"item_{orig_col}")[:50]
        if out_name in features.columns:
            continue
        s = encoded_df[orig_col].astype(float)
        features[out_name] = s.round(4)
        predictor_cols.append(out_name)
        dict_rows.append({
            "feature_name": out_name,
            "category": "standalone_item",
            "source_items": orig_col,
            "scoring_rule": "Standalone item numeric/ordinal score (original units)",
            "valid_n": int(s.notna().sum()),
            "missing_pct": round(float(s.isna().mean()) * 100, 1),
            "mean": round(float(s.mean()), 3) if s.notna().any() else np.nan,
            "sd": round(float(s.std(ddof=1)), 3) if s.notna().sum() > 1 else np.nan,
            "min": round(float(s.min()), 3) if s.notna().any() else np.nan,
            "max": round(float(s.max()), 3) if s.notna().any() else np.nan,
            "vif": np.nan, "collinearity_flag": "",
            "regression_note": f"Standalone predictor (item: {orig_col})",
        })

    # 5) 可选：附带正交旋转 PCA 主成分得分（默认在尚未手动配置 REG_COMPOSITES 时输出，方便对照）
    emit_pca = (not user_confirmed) if include_pca_scores == "auto" else bool(include_pca_scores)
    pca_scores_df = explore_res.get("pca_scores")
    if emit_pca and pca_scores_df is not None and not pca_scores_df.empty:
        for pc_col in pca_scores_df.columns:
            features[pc_col] = pca_scores_df[pc_col].round(4)
            s = features[pc_col]
            dict_rows.append({
                "feature_name": pc_col,
                "category": "pca_rotated_score",
                "source_items": f"Varimax-rotated {pc_col} (see PCA_Loadings sheet)",
                "scoring_rule": "Orthogonally rotated component score (uncorrelated, mean~0, SD~1)",
                "valid_n": int(s.notna().sum()),
                "missing_pct": round(float(s.isna().mean()) * 100, 1),
                "mean": round(float(s.mean()), 3),
                "sd": round(float(s.std(ddof=1)), 3) if len(s) > 1 else np.nan,
                "min": round(float(s.min()), 3),
                "max": round(float(s.max()), 3),
                "vif": np.nan, "collinearity_flag": "",
                "regression_note": "Exploratory / multicollinearity fallback; prefer named composites above for reporting",
            })

    # 6) 若用户选择携带问卷侧 demo_* 变量
    for dc in meta.get("demo_cols", []):
        if dc in encoded_df.columns and dc not in features.columns:
            features[dc] = encoded_df[dc]
            dict_rows.append({
                "feature_name": dc,
                "category": "demo_from_survey",
                "source_items": dc,
                "scoring_rule": "Survey-side demographic/roster grouping variable",
                "valid_n": int(features[dc].notna().sum()),
                "missing_pct": round(float(features[dc].isna().mean()) * 100, 1),
                "mean": np.nan, "sd": np.nan, "min": np.nan, "max": np.nan,
                "vif": np.nan, "collinearity_flag": "",
                "regression_note": "Avoid duplicating if already present in official Enrollment table",
            })

    # 7) 计算核心回归自变量的 VIF 共线性诊断（不含正交 PCA 得分，避免人为把 dim 与 pc 放一起制造共线性）
    vif_cols = [c for c in [*predictor_cols, "survey_completion_rate"] if c in features.columns]
    vifs = _compute_vif(features[vif_cols]) if len(vif_cols) >= 2 else {}
    for row in dict_rows:
        fname = row["feature_name"]
        if fname in vifs:
            v = vifs[fname]
            row["vif"] = v
            row["collinearity_flag"] = "High (VIF ≥ 5)" if v >= 5.0 else "OK"

    dict_df = pd.DataFrame(dict_rows)
    rel_df = pd.DataFrame(
        rel_rows,
        columns=[
            "dimension", "source_mode", "n_items", "min_items_required", "valid_students_n",
            "cronbach_alpha", "reliability_rating", "avg_inter_item_r", "scoring_method", "included_items",
        ],
    )
    return features, dict_df, rel_df


def _export_regression_workbook(path, id_col, sheets):
    """原子写出格式清晰的多页签回归准备 Excel；强制把学生 ID 列设为文本格式防前导零丢失。"""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as f:
        temp = Path(f.name)
    try:
        with pd.ExcelWriter(temp, engine="openpyxl") as writer:
            header_fill = PatternFill(start_color="13294B", end_color="13294B", fill_type="solid")
            header_font = Font(color="FFFFFF", bold=True)
            for sheet_name, frame in sheets.items():
                frame.to_excel(writer, sheet_name=sheet_name, index=False)
                ws = writer.sheets[sheet_name]
                ws.freeze_panes = "A2"
                for col_idx, col_name in enumerate(frame.columns, start=1):
                    cell = ws.cell(row=1, column=col_idx)
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    # 强制主键列为纯文本格式
                    if sheet_name == "Student_Features" and col_name == id_col:
                        for row_idx in range(2, len(frame) + 2):
                            ws.cell(row=row_idx, column=col_idx).number_format = "@"
                    # 自适应合理列宽
                    sample_len = max(
                        [len(str(col_name))] + [len(str(v)) for v in frame[col_name].head(30).tolist()]
                    )
                    ws.column_dimensions[get_column_letter(col_idx)].width = min(max(sample_len + 3, 12), 42)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def run_build_student_features(p):
    """由第 12 步管线调用：写出 output/12_student_regression_ready.xlsx 与 output/12_student_features.csv。"""
    features, dict_df, rel_df = build_student_feature_table(
        encoded_df=p.reg_encoded,
        meta=p.reg_meta,
        explore_res=p.reg_explore,
        composites=getattr(p, "REG_COMPOSITES", {}),
        composite_method=getattr(p, "REG_COMPOSITE_METHOD", "auto"),
        min_items_ratio=getattr(p, "REG_MIN_ITEMS_RATIO", 0.50),
        keep_standalone=getattr(p, "REG_KEEP_STANDALONE", ()),
        include_pca_scores=getattr(p, "REG_INCLUDE_PCA_SCORES", "auto"),
        numeric_cols=getattr(p, "NUMERIC", ()),
    )

    # 严格保证每位学生仅占一行，防止横向 merge 时行倍增
    if not features[p.ID].is_unique:
        raise ValueError(f"Step 12.3 detected duplicate student IDs in {p.ID!r}; aborted to prevent row multiplication during merge.")

    sheets = {
        "Student_Features": features,
        "Variable_Dictionary": dict_df,
        "Dimension_Reliability": rel_df,
        "Correlation_Matrix": p.reg_explore["corr_matrix"].reset_index(names="item"),
        "High_Corr_Pairs": p.reg_explore["high_corr_pairs"],
        "PCA_Loadings": p.reg_explore["pca_loadings"],
        "PCA_Variance": p.reg_explore["pca_variance"],
        "Encoding_Audit": p.reg_audit,
    }
    xlsx_out = p.output / "12_student_regression_ready.xlsx"
    _export_regression_workbook(xlsx_out, p.ID, sheets)

    # 同步导出轻量 CSV（UTF-8-SIG，直接给 Python / R / Stata 读取合并）
    csv_out = p.output / "12_student_features.csv"
    features.to_csv(csv_out, index=False, encoding="utf-8-sig")

    p.reg_features = features
