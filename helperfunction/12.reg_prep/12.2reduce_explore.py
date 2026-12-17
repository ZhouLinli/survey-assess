"""第 12.2 步：相关性矩阵、高共线性筛查、KMO/Bartlett 检验与 Varimax 正交旋转 PCA 降维探索。

纯 NumPy + SciPy + Pandas 实现，零额外重型依赖。
目标不是输出黑箱主成分，而是帮助你快速发现“哪些题项测的是同一个可解释维度”、
“哪些题项高度冗余”，并给出可直接复制到 step_options.py 的 REG_COMPOSITES 建议草稿。
"""
import numpy as np
import pandas as pd
from scipy.stats import chi2


def cronbach_alpha(frame):
    """计算一组题项的内部一致性信度 Cronbach's alpha（基于成对完整或列表完整，要求 >=2 题、>=3 人）。"""
    if frame.shape[1] < 2:
        return np.nan, np.nan
    clean = frame.dropna()
    if len(clean) < 3:
        return np.nan, np.nan
    k = clean.shape[1]
    item_vars = clean.var(axis=0, ddof=1)
    total_var = clean.sum(axis=1).var(ddof=1)
    if total_var <= 1e-12:
        return np.nan, np.nan
    alpha = (k / (k - 1.0)) * (1.0 - item_vars.sum() / total_var)
    corr = clean.corr().to_numpy()
    tri = corr[np.triu_indices(k, k=1)]
    avg_r = float(np.nanmean(tri)) if len(tri) else np.nan
    return float(alpha), avg_r


def compute_kmo_bartlett(X_std):
    """计算 Kaiser-Meyer-Olkin (KMO) 抽样适当性检验与 Bartlett 球形检验。"""
    n, p = X_std.shape
    if p < 2 or n <= p:
        return np.nan, np.nan, np.nan
    corr = np.corrcoef(X_std, rowvar=False)
    corr = np.nan_to_num(corr, nan=0.0)
    np.fill_diagonal(corr, 1.0)

    # 轻微岭正则避免完全共线性导致求逆爆炸
    corr_reg = corr + np.eye(p) * 1e-6
    inv_corr = np.linalg.pinv(corr_reg)
    diag = np.sqrt(np.maximum(np.diag(inv_corr), 1e-12))
    partial = -inv_corr / np.outer(diag, diag)
    np.fill_diagonal(partial, 0.0)

    r_sq = corr.copy()
    np.fill_diagonal(r_sq, 0.0)
    r_sq = r_sq ** 2
    p_sq = partial ** 2

    denom = r_sq.sum() + p_sq.sum()
    kmo = float(r_sq.sum() / denom) if denom > 0 else np.nan

    # Bartlett's test of sphericity
    sign, logdet = np.linalg.slogdet(corr_reg)
    if sign <= 0:
        return kmo, np.nan, np.nan
    stat = float(-((n - 1) - (2 * p + 5) / 6.0) * logdet)
    df_b = p * (p - 1) / 2.0
    p_val = float(chi2.sf(max(0.0, stat), df_b))
    return kmo, stat, p_val


def varimax_rotation(loadings, gamma=1.0, max_iter=100, tol=1e-6):
    """Kaiser Varimax 正交旋转，使每个题项尽量只在一个维度上有高载荷，极大提升可解释性。"""
    p, k = loadings.shape
    if k < 2:
        return loadings.copy(), np.eye(k)
    R = np.eye(k)
    d_old = 0.0
    for _ in range(max_iter):
        Lambda = loadings @ R
        u, s, vt = np.linalg.svd(
            loadings.T @ (Lambda ** 3 - (gamma / p) * Lambda @ np.diag(np.sum(Lambda ** 2, axis=0)))
        )
        R = u @ vt
        d = float(np.sum(s))
        if d_old != 0 and abs(d - d_old) / d_old < tol:
            break
        d_old = d
    rotated = loadings @ R
    # 约定每个成分的最大绝对载荷为正，方便阅读方向
    for j in range(k):
        idx = int(np.argmax(np.abs(rotated[:, j])))
        if rotated[idx, j] < 0:
            rotated[:, j] *= -1.0
            R[:, j] *= -1.0
    return rotated, R


def explore_dimension_reduction(
    encoded_df,
    item_cols,
    corr_method="spearman",
    high_corr_threshold=0.70,
    n_components=None,
    max_components=8,
    loading_cutoff=0.45,
):
    """计算相关性矩阵、高共线性题对、KMO/Bartlett、标准化 Varimax PCA 载荷与建议可解释维度。"""
    items = [c for c in item_cols if c in encoded_df.columns and encoded_df[c].nunique(dropna=True) > 1]
    if len(items) < 2:
        empty_corr = pd.DataFrame(index=items, columns=items)
        empty_pairs = pd.DataFrame(columns=["item_1", "item_2", "r", "abs_r", "n_pairs", "recommendation"])
        empty_var = pd.DataFrame(columns=["component", "eigenvalue", "var_explained_pct", "cum_var_pct", "kmo", "bartlett_p"])
        empty_load = pd.DataFrame(columns=["item", "primary_component", "primary_loading", "communality", "suggested_role"])
        empty_sugg = pd.DataFrame(columns=["suggested_dim", "n_items", "cronbach_alpha", "avg_inter_item_r", "items", "reverse_candidates"])
        return {
            "corr_matrix": empty_corr,
            "high_corr_pairs": empty_pairs,
            "pca_variance": empty_var,
            "pca_loadings": empty_load,
            "suggested_composites": empty_sugg,
            "pca_scores": pd.DataFrame(index=encoded_df.index),
            "kmo": np.nan,
            "bartlett_p": np.nan,
        }

    sub = encoded_df[items].astype(float)

    # 1) 相关性矩阵与高共线性题对
    corr_df = sub.corr(method=corr_method)
    pair_rows = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            r_val = corr_df.iloc[i, j]
            if pd.notna(r_val) and abs(r_val) >= high_corr_threshold:
                n_pairs = int(sub[[items[i], items[j]]].dropna().shape[0])
                rec = "Combine into one composite dimension or retain only the more representative item to prevent multicollinearity" if abs(r_val) >= 0.80 else "High correlation: good candidate for a shared composite dimension"
                pair_rows.append({
                    "item_1": items[i],
                    "item_2": items[j],
                    "r": round(float(r_val), 4),
                    "abs_r": round(float(abs(r_val)), 4),
                    "n_pairs": n_pairs,
                    "recommendation": rec,
                })
    high_pairs_df = pd.DataFrame(
        pair_rows, columns=["item_1", "item_2", "r", "abs_r", "n_pairs", "recommendation"]
    ).sort_values("abs_r", ascending=False) if pair_rows else pd.DataFrame(
        columns=["item_1", "item_2", "r", "abs_r", "n_pairs", "recommendation"]
    )

    # 2) 标准化 + 仅用于探索 PCA 的列均值填补（原始特征合成阶段严禁静默填补）
    means = sub.mean(axis=0)
    stds = sub.std(axis=0, ddof=0).replace(0, np.nan)
    Z = ((sub - means) / stds).fillna(0.0)
    X_std = Z.to_numpy(dtype=float)

    kmo, bartlett_stat, bartlett_p = compute_kmo_bartlett(X_std)

    # 3) SVD 求解相关性矩阵特征值与主成分载荷
    n_obs, n_vars = X_std.shape
    U, S, Vt = np.linalg.svd(X_std, full_matrices=False)
    eigenvalues = (S ** 2) / max(1, n_obs)
    total_eig = float(np.sum(eigenvalues))
    var_pct = eigenvalues / total_eig * 100.0 if total_eig > 0 else np.zeros_like(eigenvalues)
    cum_pct = np.cumsum(var_pct)

    # 确定提取成分数 k
    max_possible = min(n_vars, max(1, n_obs - 1), max_components)
    if n_components is not None:
        k = max(1, min(int(n_components), max_possible))
    else:
        kaiser_k = int(np.sum(eigenvalues >= 1.0))
        k = max(1, min(kaiser_k if kaiser_k >= 1 else 2, max_possible))

    # 初始主成分载荷：L = V_k * sqrt(lambda_k)
    raw_loadings = Vt[:k].T * np.sqrt(np.maximum(eigenvalues[:k], 0.0))[None, :]
    rot_loadings, rot_matrix = varimax_rotation(raw_loadings)

    # 计算旋转后的正交主成分得分（标准化均值为 0，方差约 1）
    # 原始 PC 得分 = X_std @ V_k / sqrt(lambda_k)，再乘正交旋转矩阵 rot_matrix
    eig_safe = np.where(eigenvalues[:k] > 1e-10, np.sqrt(eigenvalues[:k]), 1.0)
    raw_scores = (X_std @ Vt[:k].T) / eig_safe[None, :]
    rot_scores = raw_scores @ rot_matrix
    pc_names = [f"pc{i}" for i in range(1, k + 1)]
    pca_scores_df = pd.DataFrame(rot_scores, index=encoded_df.index, columns=[f"{c}_score" for c in pc_names])

    # 旋转后各成分方差解释率
    rot_ss = np.sum(rot_loadings ** 2, axis=0)
    rot_var_pct = rot_ss / n_vars * 100.0
    var_rows = []
    for i in range(min(n_vars, max(k, 10))):
        var_rows.append({
            "component": f"PC{i + 1}",
            "eigenvalue": round(float(eigenvalues[i]), 4),
            "var_explained_pct": round(float(var_pct[i]), 2),
            "cum_var_pct": round(float(cum_pct[i]), 2),
            "rotated_var_pct": round(float(rot_var_pct[i]), 2) if i < k else np.nan,
            "selected": i < k,
            "kmo_overall": round(kmo, 4) if i == 0 and pd.notna(kmo) else np.nan,
            "bartlett_p": round(bartlett_p, 6) if i == 0 and pd.notna(bartlett_p) else np.nan,
        })
    pca_var_df = pd.DataFrame(var_rows)

    # 整理旋转载荷表
    load_rows = []
    clusters = {f"auto_dim_{i}": [] for i in range(1, k + 1)}
    cluster_signs = {f"auto_dim_{i}": {} for i in range(1, k + 1)}
    for idx, item in enumerate(items):
        row_l = rot_loadings[idx]
        best_j = int(np.argmax(np.abs(row_l)))
        best_val = float(row_l[best_j])
        comm = float(np.sum(row_l ** 2))
        dim_key = f"auto_dim_{best_j + 1}"
        if abs(best_val) >= loading_cutoff:
            role = f"load_on_PC{best_j + 1} ({'+' if best_val >= 0 else '-'})"
            clusters[dim_key].append((item, best_val))
            cluster_signs[dim_key][item] = 1.0 if best_val >= 0 else -1.0
        else:
            role = "standalone_candidate"
        entry = {
            "item": item,
            "primary_component": f"PC{best_j + 1}",
            "primary_loading": round(best_val, 4),
            "communality": round(comm, 4),
            "suggested_role": role,
        }
        for j, pc in enumerate(pc_names):
            entry[f"rot_{pc.upper()}"] = round(float(row_l[j]), 4)
        load_rows.append(entry)
    pca_load_df = pd.DataFrame(load_rows).sort_values(["primary_component", "primary_loading"], ascending=[True, False])

    # 生成建议维度与 Cronbach's alpha（仅保留包含 >=2 题的维度；单题归为 standalone）
    sugg_rows = []
    suggested_dict = {}
    suggested_reverse = {}
    for dim_key, members in clusters.items():
        if len(members) < 2:
            continue
        members_sorted = sorted(members, key=lambda pair: -abs(pair[1]))
        dim_items = [m[0] for m in members_sorted]
        rev_items = [m[0] for m in members_sorted if m[1] < 0]

        # 方向对齐后再算 Cronbach's alpha（反向载荷题先取负）
        aligned = sub[dim_items].copy()
        for rcol in rev_items:
            lo, hi = float(aligned[rcol].min()), float(aligned[rcol].max())
            aligned[rcol] = (lo + hi) - aligned[rcol]
        alpha, avg_r = cronbach_alpha(aligned)
        suggested_dict[dim_key] = dim_items
        suggested_reverse[dim_key] = rev_items
        sugg_rows.append({
            "suggested_dim": dim_key,
            "n_items": len(dim_items),
            "cronbach_alpha": round(alpha, 4) if pd.notna(alpha) else np.nan,
            "avg_inter_item_r": round(avg_r, 4) if pd.notna(avg_r) else np.nan,
            "items": " | ".join(dim_items),
            "reverse_candidates": " | ".join(rev_items),
        })
    sugg_df = pd.DataFrame(
        sugg_rows,
        columns=["suggested_dim", "n_items", "cronbach_alpha", "avg_inter_item_r", "items", "reverse_candidates"],
    )

    return {
        "corr_matrix": corr_df.round(4),
        "high_corr_pairs": high_pairs_df,
        "pca_variance": pca_var_df,
        "pca_loadings": pca_load_df,
        "suggested_composites": sugg_df,
        "suggested_dict": suggested_dict,
        "suggested_reverse": suggested_reverse,
        "pca_scores": pca_scores_df,
        "kmo": kmo,
        "bartlett_p": bartlett_p,
    }


def run_reduce_explore(p):
    """由第 12 步管线调用：执行相关性矩阵 + Varimax PCA 探索，输出诊断表与建议维度草稿。"""
    encoded_df = p.reg_encoded
    meta = p.reg_meta
    # 仅对普通量表/数值问卷题项做降维，multi_count 作为独立行为计数特征保留
    item_cols = list(meta["encoded_item_cols"])
    res = explore_dimension_reduction(
        encoded_df,
        item_cols=item_cols,
        corr_method=getattr(p, "REG_CORR_METHOD", "spearman"),
        high_corr_threshold=getattr(p, "REG_HIGH_CORR", 0.70),
        n_components=getattr(p, "REG_N_COMPONENTS", None),
        max_components=getattr(p, "REG_MAX_COMPONENTS", 8),
        loading_cutoff=getattr(p, "REG_LOADING_CUTOFF", 0.45),
    )
    p.reg_explore = res
    p.record("12.2corr_matrix.csv", res["corr_matrix"].reset_index(names="item"))
    p.record("12.2high_corr_pairs.csv", res["high_corr_pairs"])
    p.record("12.2pca_variance.csv", res["pca_variance"])
    p.record("12.2pca_loadings.csv", res["pca_loadings"])
    p.record("12.2suggested_composites.csv", res["suggested_composites"])

    # 生成可直接复制到 step_options.py 的草稿说明
    lines = [
        f"# Regression Dimension-Reduction Draft (Project: {p.SURVEY_NAME}, N={len(encoded_df)})",
        f"# Source: {meta.get('source_label', '')}",
        f"# Sampling adequacy KMO = {res['kmo']:.3f} (>= 0.60 recommended)" if pd.notna(res["kmo"]) else "# KMO = N/A (insufficient items)",
        f"# Bartlett's test of sphericity p = {res['bartlett_p']:.4g}" if pd.notna(res["bartlett_p"]) else "# Bartlett p = N/A",
        "",
        "# Next step: review PCA_Loadings and Correlation_Matrix in output/12_student_regression_ready.xlsx,",
        "# assign meaningful names (e.g., dim_academic_support, dim_campus_belonging), paste into step_options.py, and re-run:",
        "#   survey reg-prep",
        "",
        "REG_COMPOSITES = {",
    ]
    for dim_key, dim_items in res.get("suggested_dict", {}).items():
        lines.append(f"    {dim_key!r}: {dim_items!r},")
    lines.append("}")
    rev_all = sorted({c for cols in res.get("suggested_reverse", {}).values() for c in cols})
    if rev_all:
        lines.append("# The items below loaded negatively on their primary component; confirm direction and add to REG_REVERSE_ITEMS if needed:")
        lines.append(f"REG_REVERSE_ITEMS = {rev_all!r}")
    standalone = res["pca_loadings"].loc[res["pca_loadings"]["suggested_role"].eq("standalone_candidate"), "item"].tolist()
    if standalone:
        lines.append("# Standalone candidates (did not load strongly on any composite):")
        lines.append(f"REG_KEEP_STANDALONE = {standalone!r}")
    lines.append("")
    p.output.mkdir(parents=True, exist_ok=True)
    (p.output / "12_reg_prep_guide.txt").write_text("\n".join(lines), encoding="utf-8")
