"""第 2 步：无回答偏差检查（Respondent vs Non-Respondent）与缺失率画像。"""
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, ttest_ind


def wilson_ci(k: float, n: float, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return np.nan, np.nan
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z * np.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    return max(0.0, float(center - half)), min(1.0, float(center + half))


def analyze_respondent_bias(df: pd.DataFrame, cfg) -> pd.DataFrame:
    """比较填写问卷者与未填写者在留存率与基线数值特征上的差异，判断是否存在显著无回答偏差。"""
    valid = df.loc[df[cfg.TARGET_COL].notna()].copy()
    resp = valid.loc[valid["any_survey_responded"] == 1]
    nonresp = valid.loc[valid["any_survey_responded"] == 0]

    rows = []
    # 1) 留存率差异（卡方检验）
    r_ret = float(resp[cfg.TARGET_COL].mean()) if len(resp) else np.nan
    nr_ret = float(nonresp[cfg.TARGET_COL].mean()) if len(nonresp) else np.nan
    pval = np.nan
    if len(resp) >= 5 and len(nonresp) >= 5:
        tbl = np.array([
            [resp[cfg.TARGET_COL].sum(), len(resp) - resp[cfg.TARGET_COL].sum()],
            [nonresp[cfg.TARGET_COL].sum(), len(nonresp) - nonresp[cfg.TARGET_COL].sum()],
        ])
        if tbl.sum(axis=0).min() > 0:
            _, pval, _, _ = chi2_contingency(tbl)
    diff_pp = (r_ret - nr_ret) * 100.0 if pd.notna(r_ret) and pd.notna(nr_ret) else np.nan
    rows.append({
        "metric": f"{cfg.TARGET_COL} (留存率)",
        "respondent_n": len(resp),
        "respondent_mean": round(r_ret, 4) if pd.notna(r_ret) else np.nan,
        "nonrespondent_n": len(nonresp),
        "nonrespondent_mean": round(nr_ret, 4) if pd.notna(nr_ret) else np.nan,
        "diff_resp_minus_nonresp": round(diff_pp, 2) if pd.notna(diff_pp) else np.nan,
        "unit": "percentage points",
        "p_value": round(float(pval), 5) if pd.notna(pval) else np.nan,
        "interpretation": (
            "显著无回答偏差：作答者留存率显著不同于未作答者，全员模型务必纳入 *_responded 指标！"
            if pd.notna(pval) and pval < 0.05 else "作答者与未作答者留存率未见显著差异"
        ),
    })

    # 2) 基线数值特征差异（Welch t 检验）
    for col in getattr(cfg, "BASELINE_NUMERIC_COLS", []):
        if col not in valid.columns:
            continue
        a = pd.to_numeric(resp[col], errors="coerce").dropna()
        b = pd.to_numeric(nonresp[col], errors="coerce").dropna()
        t_p = float(ttest_ind(a, b, equal_var=False).pvalue) if len(a) >= 5 and len(b) >= 5 else np.nan
        diff_val = float(a.mean() - b.mean()) if len(a) and len(b) else np.nan
        rows.append({
            "metric": col,
            "respondent_n": len(a),
            "respondent_mean": round(float(a.mean()), 4) if len(a) else np.nan,
            "nonrespondent_n": len(b),
            "nonrespondent_mean": round(float(b.mean()), 4) if len(b) else np.nan,
            "diff_resp_minus_nonresp": round(diff_val, 4) if pd.notna(diff_val) else np.nan,
            "unit": "raw unit",
            "p_value": round(t_p, 5) if pd.notna(t_p) else np.nan,
            "interpretation": "作答群体存在基线选择偏差，解释问卷效应时须控制该变量" if pd.notna(t_p) and t_p < 0.05 else "基线大致均衡",
        })
    return pd.DataFrame(rows)


def build_missingness_summary(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    rows = []
    for c in cols:
        if c not in df.columns:
            continue
        miss_n = int(df[c].isna().sum())
        rows.append({
            "column": c,
            "dtype": str(df[c].dtype),
            "valid_n": int(len(df) - miss_n),
            "missing_n": miss_n,
            "missing_pct": round(miss_n / len(df) * 100.0, 2) if len(df) else 0.0,
        })
    return pd.DataFrame(rows).sort_values("missing_pct", ascending=False)
