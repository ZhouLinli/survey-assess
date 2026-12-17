import inspect
import re
import numpy as np
import pandas as pd
from helperfunction import USE_FISHER_FALLBACK


def _norm_group_sec(value):
    """将分组名规范化为大小写及下划线/空格不敏感形式（并容忍 demo_ 前缀）。"""
    s = str(value).strip()
    if s.casefold().startswith("demo_"):
        s = s[5:]
    return re.sub(r"[\s_]+", " ", s).casefold()


def _fisher_rx2_pvalue(observed, n_resamples=20000, seed=2026):
    """2×2 表使用精确 Fisher 检验；R×2 (R>2) 表使用固定边际 Freeman-Halton 蒙特卡洛精确检验。"""
    from scipy.special import gammaln
    from scipy.stats import fisher_exact

    obs = np.asarray(observed, dtype=int)
    if obs.shape == (2, 2):
        return float(fisher_exact(obs, alternative="two-sided").pvalue), "fisher_exact"

    # 优先尝试 SciPy >= 1.15 原生 R×2 fisher_exact(..., method=MonteCarloMethod)
    try:
        from scipy.stats import MonteCarloMethod
        if "method" in inspect.signature(fisher_exact).parameters:
            mc_params = inspect.signature(MonteCarloMethod).parameters
            rng = np.random.default_rng(seed)
            mc = (
                MonteCarloMethod(n_resamples=n_resamples, rng=rng)
                if "rng" in mc_params
                else MonteCarloMethod(n_resamples=n_resamples)
            )
            return float(fisher_exact(obs, method=mc).pvalue), "fisher_mc"
    except Exception:
        pass

    # 精确固定边际多元超几何分布蒙特卡洛抽样（Freeman-Halton 精确检验）
    row_totals = obs.sum(axis=1)
    col_totals = obs.sum(axis=0)
    total_n = int(row_totals.sum())
    total_k = int(col_totals[0])
    if total_k <= 0 or total_k >= total_n:
        return 1.0, "fisher_mc"

    obs_lp = -float(np.sum(gammaln(obs[:, 0] + 1) + gammaln(row_totals - obs[:, 0] + 1)))
    rng = np.random.default_rng(seed)
    draws = rng.multivariate_hypergeometric(row_totals, total_k, size=n_resamples)
    draw_lps = -np.sum(gammaln(draws + 1) + gammaln(row_totals[None, :] - draws + 1), axis=1)
    p_value = float((np.sum(draw_lps <= obs_lp + 1e-12) + 1.0) / (n_resamples + 1.0))
    return p_value, "fisher_mc"


def test_groups(table, group_sections, use_fisher_fallback=USE_FISHER_FALLBACK):
    """
    按题、原答案及指定组别检验未屏蔽互斥亚组选择该答案的比例差异。输入真实整数分子及分母。
    - group_sections 匹配对大小写、下划线与空格不敏感（如 "class"/"Class"、"res_comm"/"Res Comm"/"Res comm" 均可命中）。
    - 自动排除已被 7.0 掩码的极小亚组（percent_txt == "masked"），避免单个极小亚组阻断其余亚组的检验。
    - 当全部观察频数与期望频数均 >= 5 时，执行 Pearson 卡方检验（test_method="chi2"）。
    - 当任一观察或期望频数 < 5 且 use_fisher_fallback=True 时，自动回退至 Fisher 精确检验
      （2×2 精确 / R×2 固定边际多元超几何蒙特卡洛精确检验），不再静默跳过。
    返回 p_value、sig（** 表示 p<0.01、*** 表示 p<0.001）与 test_method。多题检验未作多重比较校正。

    调用位置：template_alchemer/src/7.tableau/7.1_1sigtest.py。
    """
    out = table.copy()
    out["p_value"] = float("nan")
    out["sig"] = ""
    out["test_method"] = "not_tested"
    if isinstance(group_sections, str):
        if group_sections.strip().lower() == "auto":
            target_norms = {
                _norm_group_sec(v)
                for v in out.group_sec.dropna().unique().tolist()
                if _norm_group_sec(v) not in {"", "overall", "year"}
            }
        else:
            target_norms = {_norm_group_sec(group_sections)} if group_sections.strip() else set()
    else:
        target_norms = {_norm_group_sec(g) for g in (group_sections or ()) if g is not None and str(g).strip()}
    if not target_norms:
        return out
    from scipy.stats import chi2_contingency

    # 排除已掩码的小样本行（保持其 not_tested），对剩余未屏蔽亚组执行检验
    unmasked = out.percent_txt.astype("string").ne("masked").fillna(True)
    sec_match = out.group_sec.map(lambda v: pd.notna(v) and _norm_group_sec(v) in target_norms)
    not_num = ~out.question_type.astype("string").str.strip().str.casefold().isin({"num sum", "num_sum"}).fillna(False)
    eligible = out.loc[unmasked & sec_match & not_num]
    for _, rows in eligible.groupby(["ORIGIONAL_question", "original_answer", "group_sec"], sort=False):
        if len(rows) < 2 or rows.group_detail.duplicated().any() or rows[["percent", "count", "total_n"]].isna().any().any():
            continue
        all_details = eligible.loc[
            eligible.ORIGIONAL_question.eq(rows.ORIGIONAL_question.iloc[0])
            & eligible.group_sec.eq(rows.group_sec.iloc[0]),
            "group_detail",
        ].unique()
        if len(rows) != len(all_details):
            continue
        observed = np.column_stack([rows["count"], rows.total_n - rows["count"]]).astype(float)
        if (observed < 0).any() or not np.equal(observed, np.floor(observed)).all():
            continue
        if (observed.sum(axis=0) == 0).any() or (observed.sum(axis=1) == 0).any():
            continue

        method_used = None
        p_value = float("nan")
        if not (observed < 5).any():
            _, chi_p, _, expected = chi2_contingency(observed)
            if not (expected < 5).any():
                p_value = float(chi_p)
                method_used = "chi2"

        if method_used is None:
            if not use_fisher_fallback:
                continue
            p_value, method_used = _fisher_rx2_pvalue(observed)

        out.loc[rows.index, "p_value"] = p_value
        out.loc[rows.index, "sig"] = "***" if p_value < .001 else "**" if p_value < .01 else ""
        out.loc[rows.index, "test_method"] = method_used
    return out


def run_test_groups(p):
    """由项目 src/7.tableau/7.1_1sigtest.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 test_groups 说明。
    """
    use_fisher = getattr(p, "USE_FISHER_FALLBACK", USE_FISHER_FALLBACK)
    p.table = p.record("7.1_1sigtest.xlsx", test_groups(p.table, p.TEST_GROUPS, use_fisher))
