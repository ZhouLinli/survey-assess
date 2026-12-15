# %% 问卷分析模板 · Python主版本 · 控制背景比较主线 · 检查随步骤进行
# 写法：准备数据 → 设置参数/先验 → 直接调用模型 → 直接提取结果。
# 没有def、lambda、配置类或命令行框架；可以在VS Code/Jupyter按编号逐段执行。
# 目的：保留全部单题，形成已确认的维度，分析未回答背景，更新不稳定单题并比较专业。
# 前提：完整应邀名册一人一行；本示例所有题均适用，背景完整，学生独立，无调查权重。
# 有“不适用”者时，要先限定该题适用人群，不能继续用全名册人数作回答率分母。
# 配套CSV是360名模拟学生，不是实际学校数据。真实使用先改路径、列名、计分规则。
# 终端安装：python -m pip install -r survey_notes_requirements.txt
# 终端先进入模板和CSV所在目录，再运行：python survey_notes_template.py
# Bambi底层用PyMC；显式保留和R近似相同的公式。已验证Python 3.12。
# 初次先跑基础部分；run_bayesian=True才运行第7、8、11节的抽样。
# 三种贝叶斯模型展示不同用途/历史情景，不是要把一个满意率连续“修正”多次。

# %% 0. 起点：环境、数据与不可跳过的输入检查
#============================================================================
# 0. 起点：环境、数据与不可跳过的输入检查
#============================================================================
from pathlib import Path
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.stats import beta as beta_distribution
from scipy.stats import chi2, norm
from scipy.special import expit
from patsy import dmatrices, build_design_matrices
import warnings
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.proportion import proportion_confint
from statsmodels.stats.multitest import multipletests

run_bayesian = False                  # True运行第7、8、11节，耗时较长
predict_missing = False               # True运行第5节，可选逐人预测
run_prior_checks = True               # 建议保留True：每个贝叶斯模型拟合前先看先验预测
run_sensitivity = False               # 首次跑通可False；正式分析改True，在各模型末尾检查先验敏感性
if run_bayesian:
    import bambi as bmb
    import arviz as az
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

df = pd.read_csv("survey_notes_example_students.csv", dtype={"student_id": str})
# 真实文件例：df = pd.read_csv("students_2026.csv", dtype={"student_id": str})
# 必需列：student_id、questionnaire_returned(0/1)、program、first_gen(0/1)、class_year。
# first_gen=是否第一代大学生（0否/1是）；class_year=年级（示例1至4）；program=专业。
# 示例题目q1-q6与q_small为1-6分；97/98/99仅在你的字典如此定义时当缺失。
items = ["q1", "q2", "q3", "q4", "q5", "q6", "q_small"]
# 下列assert不报错才通过：ID唯一、背景完整、答案落在字典范围，不能把重复行当独立学生。
# 例如q1=99若代表缺失，应先按字典替换；若出现q1=7则检查导入/编码，不能截成6。
# AssertionError时先修数据后重跑本节；不要删除assert来继续。
assert df["student_id"].notna().all() and df["student_id"].is_unique
assert df["student_id"].str.strip().ne("").all()
assert df["questionnaire_returned"].isin([0, 1]).all()
assert df[["program", "first_gen", "class_year"]].notna().all().all()
assert df["program"].astype(str).str.strip().ne("").all()
assert df["first_gen"].isin([0, 1]).all() and df["class_year"].isin([1, 2, 3, 4]).all()
df[items] = df[items].replace([97, 98, 99], np.nan)
assert (df[items].isna() | df[items].isin([1, 2, 3, 4, 5, 6])).all().all()
assert df.loc[df["questionnaire_returned"] == 0, items].isna().all().all()
df_original = df.copy()
df["q3"] = 7 - df["q3"]               # 示例反向题；缺失仍缺失
df["program"] = df["program"].astype(str)
program_levels = sorted(df["program"].unique())  # 自动识别任意数量的组；核对拼写
# 普通回归参考专业是program_levels第一个；需要时手动重排这个列表。
df["program"] = pd.Categorical(df["program"], categories=program_levels)
df["first_gen"] = pd.Categorical(df["first_gen"], categories=[0, 1])  # 参考0
df["class_year"] = pd.Categorical(df["class_year"], categories=[1, 2, 3, 4])  # 参考1

out_dir = Path("survey_notes_results_python_adjusted")  # 重跑覆盖同名输出；保留旧结果就改目录名
# 关闭某节不会删除旧输出；正式分析每轮用新目录，避免把旧模型结果误读为本轮。
out_dir.mkdir(exist_ok=True)

# %% 1. 今年所有Likert题的完整分布，以及满意率/回答率/Wilson区间
#============================================================================
# 1. 今年所有Likert题的完整分布，以及满意率/回答率/Wilson区间
#============================================================================
# Likert=李克特有序评分；本例统一方向后4、5、6算满意，1、2、3算不满意。
likert_counts = pd.DataFrame(index=pd.Index(range(1, 7), name="score"))
original_counts = pd.DataFrame(index=pd.Index(range(1, 7), name="score"))
likert_proportions = pd.DataFrame(index=pd.Index(range(1, 7), name="score"))
for item in items:
    counts = df[item].value_counts().reindex(range(1, 7), fill_value=0)
    likert_counts[item] = counts
    original_counts[item] = df_original[item].value_counts().reindex(range(1, 7), fill_value=0)
    likert_proportions[item] = counts / counts.sum() if counts.sum() > 0 else np.nan
print(likert_counts)
print(likert_proportions)               # 每题分母=有效回答人数，不含缺失
original_counts.to_csv(out_dir / "01_original_categories.csv")
likert_counts.to_csv(out_dir / "01_favorable_categories.csv")
likert_proportions.to_csv(out_dir / "01_category_proportions.csv")

answered_by_item = df[items].notna().sum()
satisfied_by_item = (df[items] >= 4).sum()
item_summary = pd.DataFrame({
    "item": items,
    "answered_n": answered_by_item.to_numpy(),
    "satisfied_n": satisfied_by_item.to_numpy(),
    "response_rate": answered_by_item.to_numpy() / len(df),
    "raw_rate": (satisfied_by_item / answered_by_item.replace(0, np.nan)).to_numpy(),
    "lower": np.nan, "upper": np.nan,
})
has_answers = item_summary["answered_n"] > 0
lower, upper = proportion_confint(
    count=item_summary.loc[has_answers, "satisfied_n"],
    nobs=item_summary.loc[has_answers, "answered_n"], alpha=0.05, method="wilson"
)
item_summary.loc[has_answers, "lower"] = lower
item_summary.loc[has_answers, "upper"] = upper
item_summary["width_pp"] = 100 * (item_summary["upper"] - item_summary["lower"])
item_summary["unstable"] = (item_summary["width_pp"] > 20).astype("boolean")
item_summary.loc[~has_answers, "unstable"] = pd.NA
print(item_summary)
item_summary.to_csv(out_dir / "01_item_summary.csv", index=False)
# pp=percentage points，百分点。20pp是自定精度提醒，不是公认有效/无效界线。
# Wilson衡量独立二项模型下的抽样不确定性，不会消除未回答偏差。

# %% 2. 已确认理论一致的题目合成维度；只在需要big picture时使用
#============================================================================
# 2. 已确认理论一致的题目合成维度；只在需要big picture时使用
#============================================================================
# 前提：q1-q3确实反映community；q4-q6确实反映support，且方向一致。
# 实际使用前逐项确认：题目内容属于同一理论构念、反向题方向一致、缺失规则有依据。
# 相关系数高或信度高不是自动“通过”；例如服务速度与归属感相关，也不能因此合成一维。
# 这里仅为模拟示范。真实问卷先确认内容与测量结构，相关高不自动证明可以合并。
# 示例规则：3题至少2题有效，均分>=4为“维度满意”；优先使用成熟量表规则。
community_items = ["q1", "q2", "q3"]
df["community_answered_n"] = df[community_items].notna().sum(axis=1)
df["community_mean"] = df[community_items].mean(axis=1)
df.loc[df["community_answered_n"] < 2, "community_mean"] = np.nan
df["community_satisfied"] = (df["community_mean"] >= 4).astype(float).where(df["community_mean"].notna())

support_items = ["q4", "q5", "q6"]
df["support_answered_n"] = df[support_items].notna().sum(axis=1)
df["support_mean"] = df[support_items].mean(axis=1)
df.loc[df["support_answered_n"] < 2, "support_mean"] = np.nan
df["support_satisfied"] = (df["support_mean"] >= 4).astype(float).where(df["support_mean"].notna())
# 5、4、缺失 → (5+4)/2=4.5 → 满意1；只有一个5 → 有效题不足 → 缺失，不是0。
# .where(...)保留缺失，避免Python把“缺失>=4”的False误当成真实不满意。
# 因子分数>0不等于满意；本段用明确阈值的均分，不直接二分因子分数。
dimension_summary = pd.DataFrame({
    "dimension": ["community", "support"],
    "answered_n": [df["community_satisfied"].count(), df["support_satisfied"].count()],
    "satisfied_n": [df["community_satisfied"].sum(), df["support_satisfied"].sum()],
})
dimension_summary["raw_rate"] = dimension_summary["satisfied_n"] / dimension_summary["answered_n"].replace(0, np.nan)
print(dimension_summary)
dimension_summary.to_csv(out_dir / "02_dimension_summary.csv", index=False)

# %% 3. 分析nonrespondent（未回答者）的背景构成
#============================================================================
# 3. 分析nonrespondent（未回答者）的背景构成
#============================================================================
# 问卷层：0未交回、1交回；交回不等于每题/维度都有有效回答。
backgrounds = ["first_gen", "class_year", "program"]
for background in backgrounds:
    background_counts = pd.crosstab(df[background], df["questionnaire_returned"], dropna=False)
    background_counts = background_counts.reindex(columns=[0, 1], fill_value=0)
    background_result = pd.DataFrame({
        "level": background_counts.index,
        "nonrespondent_n": background_counts[0].to_numpy(),
        "respondent_n": background_counts[1].to_numpy(),
        "share_in_nonrespondents": (background_counts[0] / background_counts[0].sum()).to_numpy(),
        "share_in_respondents": (background_counts[1] / background_counts[1].sum()).to_numpy(),
        "response_rate_in_category": (background_counts[1] / background_counts.sum(axis=1)).to_numpy(),
    })
    print(background, background_result, sep="\n")
    background_result.to_csv(out_dir / f"03_{background}_composition.csv", index=False)
# 分母0时比例未定义。例：一年级未回答30/全部未回答100=30%构成；
# 一年级回答20/一年级全部50=40%回答率，两者不是同一个指标。
community_missing = df["community_satisfied"].isna()
print(pd.crosstab(df["first_gen"], community_missing))
print(pd.crosstab(df["first_gen"], community_missing, normalize="columns"))
# 维度未回答包含交回问卷但有效题不足的人，不能全叫“未参加问卷”。


# %% 4. 维度逻辑回归：先查设计，再拟合、诊断、解释与预测验证
#============================================================================
# 4. 维度逻辑回归：先查设计，再拟合、诊断、解释与预测验证
#============================================================================
# 目的：估计背景与维度满意之间的关联。每个类别系数相对参考类别，不代表因果影响。
# first_gen参考0；class_year参考1；program参考program_levels首项。
# GLM=generalized linear model，广义线性模型；这里用二项分布处理0/1满意。
# logit(p)=log(p/(1-p))把满意概率变成对数胜算；逆变换expit把线性预测变回0至1的概率。
# 使用成熟理论选背景，不能按本轮p值逐步挑“显著背景”。
glm_fits = {}
glm_data = {}
glm_usable = {}
validation_ok = {}
for name in ["community", "support"]:
    response_name = f"{name}_satisfied"
    data_check = df.loc[df[response_name].notna()].copy()
    for column in ["first_gen", "class_year", "program"]:
        data_check[column] = data_check[column].cat.remove_unused_categories()
    formula = f"{response_name} ~ first_gen + class_year + program"
    #------------------------------------------------------------------------
    # 4A. 拟合前：是否有两种答案？设计矩阵是否满秩？哪些背景格过稀？
    #------------------------------------------------------------------------
    assert data_check[response_name].nunique() == 2, "只有一种答案，普通逻辑回归不能可靠估计差异"
    y_design, X_design = dmatrices(formula, data_check, return_type="dataframe", NA_action="raise")
    assert np.linalg.matrix_rank(X_design) == X_design.shape[1], "背景完全重合/空类别：先修正设计矩阵"
    sparse_table = pd.crosstab([data_check["program"], data_check["first_gen"], data_check["class_year"]],
                               data_check[response_name]).reindex(columns=[0, 1], fill_value=0)
    print(name, sparse_table, sep="\n")
    sparse_table.to_csv(out_dir / f"04_{name}_background_counts.csv")
    # 满秩=每一列都有独立信息；如两个变量完全相同，无法区分各自系数，必须按含义处理冗余。
    # 某格0满意/5不满意是稀疏提醒，不自动证明完全分离；应结合拟合警告、标准误一起判断。
    # 完全分离例：某背景完全预测0/1，普通估计会趋向无限；不要靠多跑迭代“解决”。

    #------------------------------------------------------------------------
    # 4B. 拟合后立刻检查；通过前不解释系数
    #------------------------------------------------------------------------
    with warnings.catch_warnings(record=True) as fit_warnings:
        warnings.simplefilter("always")
        fit_check = smf.glm(formula, data=data_check, family=sm.families.Binomial()).fit(maxiter=100, tol=1e-12)
    warning_messages = [str(w.message) for w in fit_warnings]
    finite = np.isfinite(fit_check.params).all() and np.isfinite(fit_check.bse).all()
    separation_alert = any("separation" in message.lower() or "converg" in message.lower() for message in warning_messages)
    numerical_alert = bool(np.abs(fit_check.params).max() > 10 or fit_check.bse.max() > 10)
    # 10是人工复核提醒值，不是理论分离检验；beta=10对应胜算比exp(10)约22026，值得核查。
    usable = bool(fit_check.converged and finite and not separation_alert and not numerical_alert)
    glm_check = pd.DataFrame([{"converged": fit_check.converged, "finite": finite,
        "max_abs_beta": np.abs(fit_check.params).max(), "max_se": fit_check.bse.max(),
        "separation_warning": separation_alert, "numerical_alert": numerical_alert, "usable": usable,
        "warnings": " | ".join(warning_messages)}])
    print(name, glm_check, sep="\n")
    glm_check.to_csv(out_dir / f"04_{name}_glm_check.csv", index=False)
    glm_fits[name], glm_data[name], glm_usable[name] = fit_check, data_check, usable
    validation_ok[name] = False
    if not usable:
        print("STOP解释这个维度：查看04诊断，处理分离/稀疏/冗余；可用有先验的逻辑回归，勿忽略警告。")
        continue
    # 读usable：True只表示这组数值检查通过；不证明关系正确或未回答偏差消失。
    # False：先看哪一列失败。converged=False查尺度/设定；有限性失败或巨大标准误查分离。

    #------------------------------------------------------------------------
    # 4C. 系数和尺度解释（只有usable=True才运行）
    #------------------------------------------------------------------------
    print(fit_check.summary())
    beta = fit_check.params
    se = fit_check.bse
    coefficients = pd.DataFrame({"term": beta.index, "beta": beta.to_numpy(),
        "beta_lower": (beta - 1.96 * se).to_numpy(), "beta_upper": (beta + 1.96 * se).to_numpy(),
        "odds_ratio": np.exp(beta).to_numpy(), "or_lower": np.exp(beta - 1.96 * se).to_numpy(),
        "or_upper": np.exp(beta + 1.96 * se).to_numpy()})
    coefficients.to_csv(out_dir / f"04_{name}_coefficients.csv", index=False)
    # beta为log-odds（对数胜算）；odds=p/(1-p)；OR=exp(beta)为胜算比，不是概率比。
    # 示例beta=log(.5)，原p=.8→胜算4→新胜算2→新p=2/3≈.667，约下降13.3个百分点。
    # 1.96来自正态分布约95%范围；这里是近似Wald置信区间，不是后验可信区间。

    #------------------------------------------------------------------------
    # 4D. 如需逐人预测，先检查留出样本：不能用训练表现自证预测有效
    #------------------------------------------------------------------------
    rng = np.random.default_rng(2026)
    training_positions = rng.choice(len(data_check), size=int(.8 * len(data_check)), replace=False)
    train = data_check.iloc[training_positions].copy()
    test = data_check.drop(train.index).copy()
    # 用80%拟合，20%检验预测；这是教学选择，小数据单次切分会不稳定。
    _, train_X = dmatrices(formula, train, return_type="dataframe", NA_action="raise")
    if train[response_name].nunique() < 2 or np.linalg.matrix_rank(train_X) < train_X.shape[1]:
        print("留出训练样本缺类别/不满秩：暂不能认证逐人预测，需增加数据或重设验证方案。")
        continue
    with warnings.catch_warnings(record=True) as validation_warnings:
        warnings.simplefilter("always")
        validation_fit = smf.glm(formula, data=train, family=sm.families.Binomial()).fit(maxiter=100, tol=1e-12)
    validation_fit_ok = bool(validation_fit.converged and np.isfinite(validation_fit.bse).all()
        and validation_fit.bse.max() <= 10 and np.abs(validation_fit.params).max() <= 10
        and not any("separation" in str(w.message).lower() for w in validation_warnings))
    predicted = validation_fit.predict(test).to_numpy()
    observed = test[response_name].to_numpy()
    brier = np.mean((predicted - observed) ** 2)
    baseline_brier = np.mean((train[response_name].mean() - observed) ** 2)
    validation_ok[name] = bool(validation_fit_ok and brier < baseline_brier)
    validation_result = pd.DataFrame([{"test_n": len(test), "fit_ok": validation_fit_ok,
        "brier": brier, "baseline_brier": baseline_brier, "beats_baseline": brier < baseline_brier,
        "prediction_screen_passed": validation_ok[name]}])
    calibration = pd.DataFrame({"observed": observed, "predicted": predicted,
        "bin": pd.cut(predicted, bins=np.linspace(0, 1, 6), include_lowest=True)})
    calibration = calibration.groupby("bin", observed=True).agg(
        observed=("observed", "mean"), predicted=("predicted", "mean"), n=("observed", "size"))
    print(validation_result, calibration, sep="\n")
    validation_result.to_csv(out_dir / f"04_{name}_validation.csv", index=False)
    calibration.to_csv(out_dir / f"04_{name}_calibration.csv")
    # Brier=平均(预测概率-实际0/1)^2，越低越好；baseline是假定所有人等于训练集平均满意率。
    # 例如brier=.18、baseline=.22→有改善；.25对.22→未通过初筛，暂不做逐人决策。
    # 校准看predicted与observed：预测.70、实际.68接近；预测.80、实际.40需查系统偏差。
    # 小格n=3的偏离可能是噪声；没有统一“误差<多少”合格线，需要样本量与用途判断。
    # prediction_screen_passed=True也只是初筛：人工看校准表，正式可重复交叉验证。
    # 背景在回答者中预测好，仍不能证明同背景的未回答者可直接套用。

fit_community, d_community = glm_fits["community"], glm_data["community"]
fit_support, d_support = glm_fits["support"], glm_data["support"]
# 分离后的可替换模型（确认变量/编码无误后使用；import bambi as bmb）：
# model_community = bmb.Model("community_satisfied ~ first_gen + class_year + program", d_community,
#     family="bernoulli", center_predictors=False,
#     priors={"Intercept": bmb.Prior("Normal", mu=0, sigma=1.5),
#             "first_gen": bmb.Prior("Normal", mu=0, sigma=1),
#             "class_year": bmb.Prior("Normal", mu=0, sigma=1), "program": bmb.Prior("Normal", mu=0, sigma=1)})
# fit_community_bayes = model_community.fit(chains=4, draws=2000, tune=2000, cores=1, random_seed=2026)
# 这不是glm结果对象，不能直接塞进第5节get_prediction；需按第11节Bambi预测/诊断写法。
# %% 5. 可选：通过预测检查后，再预测维度未回答者
#============================================================================
# 5. 可选：通过预测检查后，再预测维度未回答者
#============================================================================
if predict_missing:
    assert glm_usable["community"] and validation_ok["community"], "先处理第4节拟合/留出预测检查，不能直接逐人预测"
    nonrespondents = df.loc[df["community_satisfied"].isna()].copy()
    # 假设：同背景下未回答者可参考回答者的满意关系；已有答案不能验证此假设。
    # 先检查完整背景组合是否在训练回答者中出现；不对没有支持的组合静默预测。
    training_key = pd.MultiIndex.from_frame(d_community[["first_gen", "class_year", "program"]])
    target_key = pd.MultiIndex.from_frame(nonrespondents[["first_gen", "class_year", "program"]])
    nonrespondents["supported"] = target_key.isin(training_key)
    nonrespondents["predicted_probability"] = np.nan
    nonrespondents["probability_lower"] = np.nan
    nonrespondents["probability_upper"] = np.nan
    if nonrespondents["supported"].any():
        prediction = fit_community.get_prediction(nonrespondents.loc[nonrespondents["supported"]])
        prediction_table = prediction.summary_frame(alpha=0.05)
        nonrespondents.loc[nonrespondents["supported"], "predicted_probability"] = prediction_table["mean"].to_numpy()
        nonrespondents.loc[nonrespondents["supported"], "probability_lower"] = prediction_table["mean_ci_lower"].to_numpy()
        nonrespondents.loc[nonrespondents["supported"], "probability_upper"] = prediction_table["mean_ci_upper"].to_numpy()
    missing_predictions = nonrespondents[["student_id", "questionnaire_returned", "supported",
        "predicted_probability", "probability_lower", "probability_upper"]]
    print(missing_predictions.head())
    missing_predictions.to_csv(out_dir / "05_missing_predictions_INTERNAL.csv", index=False)
# 这是模型概率及其近似区间，不是真实答案，不能直接填回问卷。
# 第4D节已做一次留出初筛；通过不保证能推广到未回答者。
# 未回答敏感性例：将预测log-odds整体减0.5再转回概率，对比平均预测；0.5必须有情境依据。
# alternative_probability = expit(np.log(p / (1-p)) - 0.5)  # p须在0与1之间
# 若这一合理偏移就改变行动，说明未回答假设影响大，不将预测填回原始答案。

# %% 6A. 单题精度不足：先算Wilson，完全对应笔记的8/10
#============================================================================
# 6A. 单题精度不足：先算Wilson，完全对应笔记的8/10
#============================================================================
satisfied_n = 8                         # 示例本轮满意人数
answered_n = 10                         # 示例本轮有效回答人数
# 真实单题可将上面两行换成：
# satisfied_n = int((df["q_small"] >= 4).sum())
# answered_n = int(df["q_small"].notna().sum())
# 计算前检查：8人满意不能超过10人回答，人数不能是小数。
assert answered_n > 0 and 0 <= satisfied_n <= answered_n
assert int(answered_n) == answered_n and int(satisfied_n) == satisfied_n
wilson_interval = proportion_confint(
    count=satisfied_n, nobs=answered_n, alpha=0.05, method="wilson"
)
raw_rate = satisfied_n / answered_n
interval_width_pp = 100 * (wilson_interval[1] - wilson_interval[0])
unstable = interval_width_pp > 20
print(wilson_interval, interval_width_pp, unstable)
# 8/10=80%；Wilson约49.0%-94.3%；宽45.3pp>20pp。
# 历史能否借用还看测量条件和满意水平是否可比，不只是往年回答人数稳定与否。

# %% 6B. 历史稳定：历史均值＋先验强度（与你的R例子逐行对应）
#============================================================================
# 6B. 历史稳定：历史均值＋先验强度（与你的R例子逐行对应）
#============================================================================
# 以下数值仅为示例，需有依据；本段与6C二选一，不连续更新同一份数据。
prior_mean = 0.80
prior_strength = 20

assert 0 < prior_mean < 1 and prior_strength > 0, "Beta先验需正的a/b"
a = prior_mean * prior_strength
b = (1 - prior_mean) * prior_strength

post_a = a + satisfied_n
post_b = b + answered_n - satisfied_n

updated_rate = post_a / (post_a + post_b)
credible_interval = beta_distribution.ppf([0.025, 0.975], post_a, post_b)

print(updated_rate)
print(credible_interval)
pd.DataFrame([{"raw_rate": raw_rate, "a": a, "b": b, "post_a": post_a, "post_b": post_b,
    "updated_rate": updated_rate, "lower": credible_interval[0], "upper": credible_interval[1]}]
).to_csv(out_dir / "06B_beta_mean_strength.csv", index=False)
# a=16,b=4；后验Beta(24,6)，均值24/30=.8；95%可信区间约64.2%-92.0%。
# ppf是分位数函数，对应R的qbeta；Python从0编号，[0]下限，[1]上限。
# 贝叶斯可信区间以先验和模型为条件，不是Wilson置信区间。


#----------------------------------------------------------------------------
# 6B检查：改变合理先验，看看行动结论是否依赖某个选择
#----------------------------------------------------------------------------
# 6B的替换版本：保持本轮8/10，改变合理历史均值和先验强度。
beta_sensitivity = pd.MultiIndex.from_product(
    [[0.70, 0.80, 0.90], [5, 20, 50]], names=["prior_mean", "prior_strength"]
).to_frame(index=False)
beta_sensitivity["post_a"] = beta_sensitivity["prior_mean"] * beta_sensitivity["prior_strength"] + satisfied_n
beta_sensitivity["post_b"] = (1 - beta_sensitivity["prior_mean"]) * beta_sensitivity["prior_strength"] + answered_n - satisfied_n
beta_sensitivity["updated_rate"] = beta_sensitivity["post_a"] / (beta_sensitivity["post_a"] + beta_sensitivity["post_b"])
beta_sensitivity["lower"] = beta_distribution.ppf(0.025, beta_sensitivity["post_a"], beta_sensitivity["post_b"])
beta_sensitivity["upper"] = beta_distribution.ppf(0.975, beta_sensitivity["post_a"], beta_sensitivity["post_b"])
print(beta_sensitivity)
beta_sensitivity.to_csv(out_dir / "06B_prior_sensitivity.csv", index=False)

# 看updated_rate及lower/upper，不看Rhat：Beta分位数直接计算，没有抽样链。
# 例如目标满意率80%，合理先验下有时超过、有时低于→不能稳健声称已达标。
# “是否稳定”没有通用阈值：先约定实际决策标准，同时报告结果范围，不挑最喜欢的先验。

# %% 6C. 历史稳定：多年的折扣计数（另一种先验构造方式）
#============================================================================
# 6C. 历史稳定：多年的折扣计数（另一种先验构造方式）
#============================================================================
hist = pd.DataFrame({
    "year": [2023, 2024, 2025],
    "satisfied_n": [64, 96, 80],
    "answered_n": [80, 120, 100],
})
# 示例表；真实历史需题目、计分、对象和调查方式可比，且不含今年。
assert hist["year"].is_unique and (hist["year"] < 2026).all(), "历史不能重复或混入今年"
assert (hist["answered_n"] > 0).all() and (hist["satisfied_n"] >= 0).all()
assert (hist["satisfied_n"] <= hist["answered_n"]).all()
assert (hist[["satisfied_n", "answered_n"]] % 1 == 0).all().all(), "使用真实整数人数"
w = 0.7 ** (hist["year"].max() - hist["year"])  # 最新历史年1，再前一年0.7、0.49
borrow = min(1, 20 / (w * hist["answered_n"]).sum())
# 20是历史贡献上限的选择，可改0、5、20、50检查敏感性；不是固定标准。
a = 1 + borrow * (w * hist["satisfied_n"]).sum()
b = 1 + borrow * (w * (hist["answered_n"] - hist["satisfied_n"])).sum()

post_a = a + satisfied_n
post_b = b + answered_n - satisfied_n
updated_rate = post_a / (post_a + post_b)
credible_interval = beta_distribution.ppf([0.025, 0.975], post_a, post_b)

print(updated_rate)
print(credible_interval)
pd.DataFrame([{"raw_rate": raw_rate, "a": a, "b": b, "post_a": post_a, "post_b": post_b,
    "updated_rate": updated_rate, "lower": credible_interval[0], "upper": credible_interval[1]}]
).to_csv(out_dir / "06C_beta_discounted_history.csv", index=False)
# 本例a=17,b=5，后验Beta(25,7)，25/32=78.125%；和6B不同，因为额外含Beta(1,1)。
# 历史贡献20＋基础浓度2=先验总浓度22。


#----------------------------------------------------------------------------
# 6C检查：不借历史与借用5/20/50个有效回答的信息对照
#----------------------------------------------------------------------------
# 6C的替换版本：多年折扣不变，改变历史贡献上限。0不借历史，仅留Beta(1,1)。
history_sensitivity_rows = []
for cap in [0, 5, 20, 50]:
    w_check = 0.7 ** (hist["year"].max() - hist["year"])
    borrow_check = min(1, cap / (w_check * hist["answered_n"]).sum())
    post_a_check = 1 + borrow_check * (w_check * hist["satisfied_n"]).sum() + satisfied_n
    post_b_check = 1 + borrow_check * (w_check * (hist["answered_n"] - hist["satisfied_n"])).sum() + answered_n - satisfied_n
    history_sensitivity_rows.append({"cap": cap, "updated_rate": post_a_check / (post_a_check + post_b_check),
        "lower": beta_distribution.ppf(0.025, post_a_check, post_b_check),
        "upper": beta_distribution.ppf(0.975, post_a_check, post_b_check)})
history_sensitivity = pd.DataFrame(history_sensitivity_rows)
print(history_sensitivity)
history_sensitivity.to_csv(out_dir / "06C_history_sensitivity.csv", index=False)
# 期望：有依据的几种先验下核心行动结论大致稳定，没有通用“差几pp就合格”。
# 若结论跨过政策目标/改变优先级：同时报告这些结果，说明历史依赖性，不挑最顺眼者。


# %% 7. 有持续历史趋势：年份斜率模型：独立情景，不与其他历史方法连续更新
#============================================================================
# 7. 有持续历史趋势：年份斜率模型：独立情景，不与其他历史方法连续更新
#============================================================================
# 这些是教学历史人数，需要替换为可比题目/对象/计分规则的真实历史。
# 先看年度比例：持续增长可考虑趋势模型，来回波动可考虑年份偏离；不是仅看回答人数大小。
# 只有4年，复杂结构很难识别；人数合法不代表历史可借用，内容/调查方式变化要人工核查。
if run_bayesian:
    annual = pd.DataFrame({"year": [2023, 2024, 2025, 2026],
        "satisfied_n": [60, 65, 70, 8], "answered_n": [100, 100, 100, 10]})
    assert annual["year"].is_unique and annual["year"].max() == 2026
    assert (annual["answered_n"] > 0).all() and (annual["satisfied_n"] >= 0).all()
    assert (annual["satisfied_n"] <= annual["answered_n"]).all()
    assert (annual[["satisfied_n", "answered_n"]] % 1 == 0).all().all()
    annual["year_c"] = annual["year"] - 2026  # 今年=0，截距对应今年，不是给今年加权
    annual["year_id"] = pd.Categorical(annual["year"].astype(str))
    print(annual.assign(raw_rate=annual["satisfied_n"] / annual["answered_n"]))
    scale = .3
    model_check = bmb.Model("p(satisfied_n, answered_n) ~ year_c", annual,
        family="binomial", center_predictors=False,
        priors={"Intercept": bmb.Prior("Normal", mu=0, sigma=1.5), "year_c": bmb.Prior("Normal", mu=0, sigma=scale)})
    # p(满意人数,回答人数)是Bambi二项语法；分母必须是真实人数。
    # 斜率/年份偏离都在log-odds尺度；标准差.3或.5不是30/50个百分点。

    #----------------------------------------------------------------------------
    # 7A. 拟合前：先验预测——先验允许怎样的年度满意比例？
    #----------------------------------------------------------------------------
    if run_prior_checks:
        model_check.build()  # 先编译模型结构；还没有用答案抽取后验
        prior_simulated = model_check.prior_predictive(draws=1000, random_seed=2026)
        response_variable = list(prior_simulated["prior_predictive"].data_vars)[0]
        prior_counts = prior_simulated["prior_predictive"][response_variable].stack(
            sample=("chain", "draw")).transpose("sample", "__obs__").to_numpy()
        prior_rates = prior_counts / annual["answered_n"].to_numpy()[None, :]
        prior_check = pd.DataFrame({"year": annual["year"], "mean": prior_rates.mean(axis=0),
            "lower": np.quantile(prior_rates, .025, axis=0), "upper": np.quantile(prior_rates, .975, axis=0)})
        print(prior_check)
        prior_check.to_csv(out_dir / "07_prior_predictive.csv", index=False)
    # 读lower/upper：例如现实中不可能年度满意率在1%-99%乱跳，但先验大量这样生成，则太宽。
    # 反之几乎只允许79%-81%，却无强历史依据，则太窄。没有万能通过数字，按领域常识判断。
    # 今年n=10时模拟比例0/1可能只是小样本波动；不能把模拟比例极端都归咎于潜在概率极端。
    # 不合理：改year_c斜率先验（第7节）或年份差异sd（第8节），再看先验预测，勿按想要结果调参。

    #----------------------------------------------------------------------------
    # 7B. 拟合 → 立即检查抽样；通过之后再提取满意率
    #----------------------------------------------------------------------------
    fit_check = model_check.fit(chains=4, draws=1000, tune=1000, cores=1,
        random_seed=2026, target_accept=.99, progressbar=False)
    # 每链1000次预热用于调整采样器、1000次保留用于估计；四链用来比较探索的一致性。
    # 看这张表的r_hat、ess_bulk、ess_tail；再看采样器的divergence_n和tree_depth_hits。
    parameter_names = [v for v in fit_check["posterior"].data_vars if v != "p"]
    diagnostics = az.summary(fit_check, var_names=parameter_names, kind="diagnostics", round_to="none")
    divergence_n = int(fit_check["sample_stats"]["diverging"].sum().item())
    tree_depth_hits = int(fit_check["sample_stats"]["reached_max_treedepth"].sum().item())
    sampling_ok = bool(np.isfinite(diagnostics[["r_hat", "ess_bulk", "ess_tail"]]).all().all()
        and (diagnostics["r_hat"] < 1.01).all()
        and (diagnostics["ess_bulk"] >= 400).all() and (diagnostics["ess_tail"] >= 400).all()
        and divergence_n == 0 and tree_depth_hits == 0)
    print(diagnostics)
    sampling_check = pd.DataFrame([{"max_rhat": diagnostics["r_hat"].max(),
        "min_bulk_ess": diagnostics["ess_bulk"].min(), "min_tail_ess": diagnostics["ess_tail"].min(),
        "divergence_n": divergence_n, "tree_depth_hits": tree_depth_hits, "sampling_ok": sampling_ok}])
    print(sampling_check)
    diagnostics.to_csv(out_dir / "07_diagnostics.csv")
    sampling_check.to_csv(out_dir / "07_sampling.csv", index=False)
    # Rhat比较多条链是否探索到一致分布；1.003<1.01通过此项，1.04不通过。
    # ESS=effective sample size，有效抽样量：相关抽样折合多少独立抽样；不是学生人数。
    # 四条链的bulk（主体）和tail（尾部）ESS都>=400是起点；例如tail=180需改善抽样。
    # 发散=采样器未能可靠探索部分区域；必须为0。树深命中说明探索效率受限，本模板也要求0。
    # mcse_mean是后验均值的计算误差，不是满意率的不确定区间；精细决策需要更多抽样。
    # sampling_ok=True只代表这些数值检查通过；下面还要看轨迹与模型预测。
    with PdfPages(out_dir / "07_trace.pdf") as trace_pdf:
        for variable in parameter_names:
            values = fit_check["posterior"][variable].to_numpy()
            values = values.reshape(values.shape[0], values.shape[1], -1)
            for component in range(values.shape[2]):
                fig, ax = plt.subplots(figsize=(8, 3))
                for chain in range(values.shape[0]):
                    ax.plot(values[chain, :, component], linewidth=.5, alpha=.65, label=f"chain {chain + 1}")
                ax.set(title=f"{variable}[{component}]", xlabel="retained draw", ylabel="parameter")
                ax.legend(); fig.tight_layout(); trace_pdf.savefig(fig); plt.close(fig)
    # 打开trace.pdf：各链应交织在相近范围，没有长期趋势/一条链单独卡住；这项需要目视判断。
    # 若Rhat高/ESS低：先查模型尺度/冗余/先验，合理增加预热和抽样；不是把阈值放宽。
    # 若有发散：先查模型结构、尺度及参数化；仅增加draws不会解决偏差。
    # 可替换下面拟合调用后重跑全部检查（不保证必然修好）：
    # fit_check = model_check.fit(chains=4, draws=3000, tune=3000, cores=1, random_seed=2027,
    #     nuts={"target_accept": .995, "max_treedepth": 12})
    assert sampling_ok, "先修复上述抽样诊断，不继续解读该模型；替换拟合后从检查处重跑"
    model_trend, fit_trend = model_check, fit_check

    #----------------------------------------------------------------------------
    # 7C. 后验预测检查：拟合出的模型能重现实际年度模式吗？
    #----------------------------------------------------------------------------
    simulated = model_check.predict(fit_check, kind="response", inplace=False, random_seed=2026)
    response_variable = list(simulated["posterior_predictive"].data_vars)[0]
    replicated_counts = simulated["posterior_predictive"][response_variable].stack(
        sample=("chain", "draw")).transpose("sample", "__obs__").to_numpy()
    replicated_rates = replicated_counts / annual["answered_n"].to_numpy()[None, :]
    ppc = pd.DataFrame({"year": annual["year"], "observed_rate": annual["satisfied_n"] / annual["answered_n"],
        "replicated_mean": replicated_rates.mean(axis=0),
        "lower": np.quantile(replicated_rates, .025, axis=0), "upper": np.quantile(replicated_rates, .975, axis=0)})
    ppc["outside_95"] = (ppc["observed_rate"] < ppc["lower"]) | (ppc["observed_rate"] > ppc["upper"])
    print(ppc)
    ppc.to_csv(out_dir / "07_posterior_predictive.csv", index=False)
    # PPC=posterior predictive check，后验预测检查：先模拟“新的答案”，再与实际模式比较。
    # 看observed_rate是否持续偏离replicated_mean、outside_95是否集中在某几年。
    # 例：今年观察.80，模型预测区间.35-.60→明显提醒；观察.80在.45-.95里→未见该项明显失配。
    # 偶然一个outside_95=True不自动判模型失败；全部False也不证明正确。还需看结构性趋势。
    # 趋势模型漏掉骤变：查调查变更/非线性；随机年份模型漏掉持续趋势：考虑第7节。
    # 年份足够时的替换公式：p(satisfied_n, answered_n) ~ year_c + (1 | year_id)
    # 这时同时设置year_c斜率先验和1|year_id差异先验，并同时提供year_c/year_id做预测。

    #----------------------------------------------------------------------------
    # 7D. 提取今年满意率：先看检查，再看估计
    #----------------------------------------------------------------------------
    new_year = pd.DataFrame({"year_c": [0], "year_id": ["2026"], "satisfied_n": [0], "answered_n": [1]})
    # 0和1仅是预测表接口占位，绝不作为新数据重新拟合；response_params返回概率。
    prediction = model_check.predict(fit_check, data=new_year, kind="response_params",
        include_group_specific=True, inplace=False)
    p_this_year = prediction["posterior"]["p"].to_numpy().ravel()
    updated_rate = p_this_year.mean()
    credible_interval = np.quantile(p_this_year, [.025, .975])
    print(updated_rate, credible_interval)
    pd.DataFrame([{"updated_rate": updated_rate, "lower": credible_interval[0], "upper": credible_interval[1]}]
    ).to_csv(out_dir / "07_trend.csv", index=False)
    # 此处为后验概率/可信区间，乘100才是百分数；不是实际满意人数，也不是Wilson区间。

    #----------------------------------------------------------------------------
    # 7E. 报告前的先验敏感性：保持数据/模型不变，只改对应先验尺度
    #----------------------------------------------------------------------------
    if run_sensitivity:
        sensitivity_rows = []
        for scale in [.15, .3, .6]:
            alternative_model = bmb.Model("p(satisfied_n, answered_n) ~ year_c", annual,
                family="binomial", center_predictors=False,
                priors={"Intercept": bmb.Prior("Normal", mu=0, sigma=1.5), "year_c": bmb.Prior("Normal", mu=0, sigma=scale)})
            # 替代先验也先检查：看合理尺度是否生成合理的概率，不用真实答案选择“有利”的先验。
            if run_prior_checks:
                alternative_model.build()
                alternative_prior = alternative_model.prior_predictive(draws=1000, random_seed=2026)
                prior_p = alternative_prior["prior"]["p"].to_numpy()
                print("alternative prior scale", scale, "p的2.5/50/97.5%分位", np.quantile(prior_p, [.025, .5, .975]))
            alternative_fit = alternative_model.fit(chains=4, draws=2000, tune=2000, cores=1,
                random_seed=2026, target_accept=.99, progressbar=False)
            parameters = [v for v in alternative_fit["posterior"].data_vars if v != "p"]
            diag = az.summary(alternative_fit, var_names=parameters, kind="diagnostics", round_to="none")
            alt_ok = bool(np.isfinite(diag[["r_hat", "ess_bulk", "ess_tail"]]).all().all()
                and (diag["r_hat"] < 1.01).all() and (diag["ess_bulk"] >= 400).all() and (diag["ess_tail"] >= 400).all()
                and int(alternative_fit["sample_stats"]["diverging"].sum().item()) == 0
                and int(alternative_fit["sample_stats"]["reached_max_treedepth"].sum().item()) == 0)
            diag.to_csv(out_dir / f"07_sensitivity_{scale}_diagnostics.csv")
            prediction = alternative_model.predict(alternative_fit, data=new_year, kind="response_params",
                include_group_specific=True, inplace=False)
            p_draws = prediction["posterior"]["p"].to_numpy().ravel()
            sensitivity_rows.append({"scale": scale, "updated_rate": p_draws.mean(),
                "lower": np.quantile(p_draws, .025), "upper": np.quantile(p_draws, .975), "sampling_ok": alt_ok})
        sensitivity_result = pd.DataFrame(sensitivity_rows)
        print(sensitivity_result)
        sensitivity_result.to_csv(out_dir / "07_prior_sensitivity.csv", index=False)
        # 先看每行sampling_ok=True，再比updated_rate/lower/upper；失败行先修抽样，不能据此比较。
        # 示例：合理先验均给.78-.80→均值较稳定；.60至.85→实质依赖先验，应报告范围并补充数据。
        # 稳定程度必须相对你预设的行动阈值判断，不是统一“差<2pp就通过”。
    else:
        print("7：未运行先验敏感性。首次演示可跳过，正式报告前打开run_sensitivity。")

# %% 8. 历史上下波动：年份随机截距模型：独立情景，不与其他历史方法连续更新
#============================================================================
# 8. 历史上下波动：年份随机截距模型：独立情景，不与其他历史方法连续更新
#============================================================================
# 这些是教学历史人数，需要替换为可比题目/对象/计分规则的真实历史。
# 先看年度比例：持续增长可考虑趋势模型，来回波动可考虑年份偏离；不是仅看回答人数大小。
# 只有4年，复杂结构很难识别；人数合法不代表历史可借用，内容/调查方式变化要人工核查。
if run_bayesian:
    annual = pd.DataFrame({"year": [2023, 2024, 2025, 2026],
        "satisfied_n": [80, 65, 90, 8], "answered_n": [100, 100, 100, 10]})
    assert annual["year"].is_unique and annual["year"].max() == 2026
    assert (annual["answered_n"] > 0).all() and (annual["satisfied_n"] >= 0).all()
    assert (annual["satisfied_n"] <= annual["answered_n"]).all()
    assert (annual[["satisfied_n", "answered_n"]] % 1 == 0).all().all()
    annual["year_c"] = annual["year"] - 2026  # 今年=0，截距对应今年，不是给今年加权
    annual["year_id"] = pd.Categorical(annual["year"].astype(str))
    print(annual.assign(raw_rate=annual["satisfied_n"] / annual["answered_n"]))
    scale = .5
    model_check = bmb.Model("p(satisfied_n, answered_n) ~ 1 + (1 | year_id)", annual,
        family="binomial", center_predictors=False,
        priors={"Intercept": bmb.Prior("Normal", mu=0, sigma=1.5), "1|year_id": bmb.Prior("Normal", mu=0, sigma=bmb.Prior("HalfNormal", sigma=scale))})
    # p(满意人数,回答人数)是Bambi二项语法；分母必须是真实人数。
    # 斜率/年份偏离都在log-odds尺度；标准差.3或.5不是30/50个百分点。

    #----------------------------------------------------------------------------
    # 8A. 拟合前：先验预测——先验允许怎样的年度满意比例？
    #----------------------------------------------------------------------------
    if run_prior_checks:
        model_check.build()  # 先编译模型结构；还没有用答案抽取后验
        prior_simulated = model_check.prior_predictive(draws=1000, random_seed=2026)
        response_variable = list(prior_simulated["prior_predictive"].data_vars)[0]
        prior_counts = prior_simulated["prior_predictive"][response_variable].stack(
            sample=("chain", "draw")).transpose("sample", "__obs__").to_numpy()
        prior_rates = prior_counts / annual["answered_n"].to_numpy()[None, :]
        prior_check = pd.DataFrame({"year": annual["year"], "mean": prior_rates.mean(axis=0),
            "lower": np.quantile(prior_rates, .025, axis=0), "upper": np.quantile(prior_rates, .975, axis=0)})
        print(prior_check)
        prior_check.to_csv(out_dir / "08_prior_predictive.csv", index=False)
    # 读lower/upper：例如现实中不可能年度满意率在1%-99%乱跳，但先验大量这样生成，则太宽。
    # 反之几乎只允许79%-81%，却无强历史依据，则太窄。没有万能通过数字，按领域常识判断。
    # 今年n=10时模拟比例0/1可能只是小样本波动；不能把模拟比例极端都归咎于潜在概率极端。
    # 不合理：改year_c斜率先验（第7节）或年份差异sd（第8节），再看先验预测，勿按想要结果调参。

    #----------------------------------------------------------------------------
    # 8B. 拟合 → 立即检查抽样；通过之后再提取满意率
    #----------------------------------------------------------------------------
    fit_check = model_check.fit(chains=4, draws=1000, tune=1000, cores=1,
        random_seed=2026, target_accept=.99, progressbar=False)
    # 每链1000次预热用于调整采样器、1000次保留用于估计；四链用来比较探索的一致性。
    # 看这张表的r_hat、ess_bulk、ess_tail；再看采样器的divergence_n和tree_depth_hits。
    parameter_names = [v for v in fit_check["posterior"].data_vars if v != "p"]
    diagnostics = az.summary(fit_check, var_names=parameter_names, kind="diagnostics", round_to="none")
    divergence_n = int(fit_check["sample_stats"]["diverging"].sum().item())
    tree_depth_hits = int(fit_check["sample_stats"]["reached_max_treedepth"].sum().item())
    sampling_ok = bool(np.isfinite(diagnostics[["r_hat", "ess_bulk", "ess_tail"]]).all().all()
        and (diagnostics["r_hat"] < 1.01).all()
        and (diagnostics["ess_bulk"] >= 400).all() and (diagnostics["ess_tail"] >= 400).all()
        and divergence_n == 0 and tree_depth_hits == 0)
    print(diagnostics)
    sampling_check = pd.DataFrame([{"max_rhat": diagnostics["r_hat"].max(),
        "min_bulk_ess": diagnostics["ess_bulk"].min(), "min_tail_ess": diagnostics["ess_tail"].min(),
        "divergence_n": divergence_n, "tree_depth_hits": tree_depth_hits, "sampling_ok": sampling_ok}])
    print(sampling_check)
    diagnostics.to_csv(out_dir / "08_diagnostics.csv")
    sampling_check.to_csv(out_dir / "08_sampling.csv", index=False)
    # Rhat比较多条链是否探索到一致分布；1.003<1.01通过此项，1.04不通过。
    # ESS=effective sample size，有效抽样量：相关抽样折合多少独立抽样；不是学生人数。
    # 四条链的bulk（主体）和tail（尾部）ESS都>=400是起点；例如tail=180需改善抽样。
    # 发散=采样器未能可靠探索部分区域；必须为0。树深命中说明探索效率受限，本模板也要求0。
    # mcse_mean是后验均值的计算误差，不是满意率的不确定区间；精细决策需要更多抽样。
    # sampling_ok=True只代表这些数值检查通过；下面还要看轨迹与模型预测。
    with PdfPages(out_dir / "08_trace.pdf") as trace_pdf:
        for variable in parameter_names:
            values = fit_check["posterior"][variable].to_numpy()
            values = values.reshape(values.shape[0], values.shape[1], -1)
            for component in range(values.shape[2]):
                fig, ax = plt.subplots(figsize=(8, 3))
                for chain in range(values.shape[0]):
                    ax.plot(values[chain, :, component], linewidth=.5, alpha=.65, label=f"chain {chain + 1}")
                ax.set(title=f"{variable}[{component}]", xlabel="retained draw", ylabel="parameter")
                ax.legend(); fig.tight_layout(); trace_pdf.savefig(fig); plt.close(fig)
    # 打开trace.pdf：各链应交织在相近范围，没有长期趋势/一条链单独卡住；这项需要目视判断。
    # 若Rhat高/ESS低：先查模型尺度/冗余/先验，合理增加预热和抽样；不是把阈值放宽。
    # 若有发散：先查模型结构、尺度及参数化；仅增加draws不会解决偏差。
    # 可替换下面拟合调用后重跑全部检查（不保证必然修好）：
    # fit_check = model_check.fit(chains=4, draws=3000, tune=3000, cores=1, random_seed=2027,
    #     nuts={"target_accept": .995, "max_treedepth": 12})
    assert sampling_ok, "先修复上述抽样诊断，不继续解读该模型；替换拟合后从检查处重跑"
    model_year, fit_year = model_check, fit_check

    #----------------------------------------------------------------------------
    # 8C. 后验预测检查：拟合出的模型能重现实际年度模式吗？
    #----------------------------------------------------------------------------
    simulated = model_check.predict(fit_check, kind="response", inplace=False, random_seed=2026)
    response_variable = list(simulated["posterior_predictive"].data_vars)[0]
    replicated_counts = simulated["posterior_predictive"][response_variable].stack(
        sample=("chain", "draw")).transpose("sample", "__obs__").to_numpy()
    replicated_rates = replicated_counts / annual["answered_n"].to_numpy()[None, :]
    ppc = pd.DataFrame({"year": annual["year"], "observed_rate": annual["satisfied_n"] / annual["answered_n"],
        "replicated_mean": replicated_rates.mean(axis=0),
        "lower": np.quantile(replicated_rates, .025, axis=0), "upper": np.quantile(replicated_rates, .975, axis=0)})
    ppc["outside_95"] = (ppc["observed_rate"] < ppc["lower"]) | (ppc["observed_rate"] > ppc["upper"])
    print(ppc)
    ppc.to_csv(out_dir / "08_posterior_predictive.csv", index=False)
    # PPC=posterior predictive check，后验预测检查：先模拟“新的答案”，再与实际模式比较。
    # 看observed_rate是否持续偏离replicated_mean、outside_95是否集中在某几年。
    # 例：今年观察.80，模型预测区间.35-.60→明显提醒；观察.80在.45-.95里→未见该项明显失配。
    # 偶然一个outside_95=True不自动判模型失败；全部False也不证明正确。还需看结构性趋势。
    # 趋势模型漏掉骤变：查调查变更/非线性；随机年份模型漏掉持续趋势：考虑第7节。
    # 年份足够时的替换公式：p(satisfied_n, answered_n) ~ year_c + (1 | year_id)
    # 这时同时设置year_c斜率先验和1|year_id差异先验，并同时提供year_c/year_id做预测。

    #----------------------------------------------------------------------------
    # 8D. 提取今年满意率：先看检查，再看估计
    #----------------------------------------------------------------------------
    new_year = pd.DataFrame({"year_c": [0], "year_id": ["2026"], "satisfied_n": [0], "answered_n": [1]})
    # 0和1仅是预测表接口占位，绝不作为新数据重新拟合；response_params返回概率。
    prediction = model_check.predict(fit_check, data=new_year, kind="response_params",
        include_group_specific=True, inplace=False)
    p_this_year = prediction["posterior"]["p"].to_numpy().ravel()
    updated_rate = p_this_year.mean()
    credible_interval = np.quantile(p_this_year, [.025, .975])
    print(updated_rate, credible_interval)
    pd.DataFrame([{"updated_rate": updated_rate, "lower": credible_interval[0], "upper": credible_interval[1]}]
    ).to_csv(out_dir / "08_year.csv", index=False)
    # 此处为后验概率/可信区间，乘100才是百分数；不是实际满意人数，也不是Wilson区间。

    #----------------------------------------------------------------------------
    # 8E. 报告前的先验敏感性：保持数据/模型不变，只改对应先验尺度
    #----------------------------------------------------------------------------
    if run_sensitivity:
        sensitivity_rows = []
        for scale in [.25, .5, 1.0]:
            alternative_model = bmb.Model("p(satisfied_n, answered_n) ~ 1 + (1 | year_id)", annual,
                family="binomial", center_predictors=False,
                priors={"Intercept": bmb.Prior("Normal", mu=0, sigma=1.5), "1|year_id": bmb.Prior("Normal", mu=0, sigma=bmb.Prior("HalfNormal", sigma=scale))})
            # 替代先验也先检查：看合理尺度是否生成合理的概率，不用真实答案选择“有利”的先验。
            if run_prior_checks:
                alternative_model.build()
                alternative_prior = alternative_model.prior_predictive(draws=1000, random_seed=2026)
                prior_p = alternative_prior["prior"]["p"].to_numpy()
                print("alternative prior scale", scale, "p的2.5/50/97.5%分位", np.quantile(prior_p, [.025, .5, .975]))
            alternative_fit = alternative_model.fit(chains=4, draws=2000, tune=2000, cores=1,
                random_seed=2026, target_accept=.99, progressbar=False)
            parameters = [v for v in alternative_fit["posterior"].data_vars if v != "p"]
            diag = az.summary(alternative_fit, var_names=parameters, kind="diagnostics", round_to="none")
            alt_ok = bool(np.isfinite(diag[["r_hat", "ess_bulk", "ess_tail"]]).all().all()
                and (diag["r_hat"] < 1.01).all() and (diag["ess_bulk"] >= 400).all() and (diag["ess_tail"] >= 400).all()
                and int(alternative_fit["sample_stats"]["diverging"].sum().item()) == 0
                and int(alternative_fit["sample_stats"]["reached_max_treedepth"].sum().item()) == 0)
            diag.to_csv(out_dir / f"08_sensitivity_{scale}_diagnostics.csv")
            prediction = alternative_model.predict(alternative_fit, data=new_year, kind="response_params",
                include_group_specific=True, inplace=False)
            p_draws = prediction["posterior"]["p"].to_numpy().ravel()
            sensitivity_rows.append({"scale": scale, "updated_rate": p_draws.mean(),
                "lower": np.quantile(p_draws, .025), "upper": np.quantile(p_draws, .975), "sampling_ok": alt_ok})
        sensitivity_result = pd.DataFrame(sensitivity_rows)
        print(sensitivity_result)
        sensitivity_result.to_csv(out_dir / "08_prior_sensitivity.csv", index=False)
        # 先看每行sampling_ok=True，再比updated_rate/lower/upper；失败行先修抽样，不能据此比较。
        # 示例：合理先验均给.78-.80→均值较稳定；.60至.85→实质依赖先验，应报告范围并补充数据。
        # 稳定程度必须相对你预设的行动阈值判断，不是统一“差<2pp就通过”。
    else:
        print("8：未运行先验敏感性。首次演示可跳过，正式报告前打开run_sensitivity。")
# %% 9. 优先主线：在相同背景构成下比较专业满意率
#============================================================================
# 9. 优先主线：原始描述 → 背景可比性 → 调整模型 → 总体 → 两两比较
#============================================================================
# 控制背景不是总是更好。先明确问题，再决定主分析：
# A.“本校各专业实际回答者体验如何？”→看原始满意率，真实构成就是问题的一部分。
# B.“采用同样背景构成时，专业之间还差多少？”→用本节调整+标准化作为主线。
# 例：一年级和高年级满意率分别90%、60%。A有80%一年级，B有20%一年级：
# A原始=.8*.9+.2*.6=.84；B=.2*.9+.8*.6=.66；原始差18个百分点。
# 两组均按50%一年级、50%高年级计算：.5*.9+.5*.6=.75，差0个百分点。
# 这解释了原始构成差异，但若问题是“当前实际体验”，84%和66%仍然有意义。
# 不是“变量越多越好”：专业之后才产生的课程体验可能是中介，控制它会删掉研究关心的路径；
# 某些共同结果变量（碰撞变量）被控制还会制造关联。不要仅按显著性选变量。
# 本例假设first_gen、class_year在研究问题下是适合调整的背景，真实分析需论证时间/关系。
# 过度调整的讨论：https://pmc.ncbi.nlm.nih.gov/articles/PMC2744485/
# 稀疏、测量差、背景缺乏重叠、模型形式错误都可让调整结果更差。这里仍只解释关联，不是因果。

#----------------------------------------------------------------------------
# 9A. 建模前检查：定义任务、有效回答人群与背景重叠
#----------------------------------------------------------------------------
alpha = .05  # 分析前确定的显著性水平；不是实践重要性阈值
assert 0 < alpha < 1
selected_groups = None  # None用所有有q1答案的专业；分析前也可写["A", "B", "C"]
d = df.loc[df["q1"].notna()].copy()
d["item_satisfied"] = (d["q1"] >= 4).astype(int)
# 换维度时替换前两行：
# d = df.loc[df["community_satisfied"].notna()].copy()
# d["item_satisfied"] = d["community_satisfied"].astype(int)
available_groups = d["program"].cat.remove_unused_categories().cat.categories.to_list()
groups = available_groups if selected_groups is None else selected_groups
assert len(groups) >= 2 and len(set(groups)) == len(groups)
assert set(groups).issubset(available_groups), "组名不存在或无有效回答"
# 本版选定组同时限定拟合与报告总体；不要根据p值临时删组。改变组范围需从9A重新运行。
d = d.loc[d["program"].isin(groups)].copy()
d["program"] = pd.Categorical(d["program"], categories=groups)
for column in ["first_gen", "class_year"]:
    d[column] = d[column].cat.remove_unused_categories()
group_pairs = list(combinations(groups, 2))
number_of_groups, number_of_pairs = len(groups), len(group_pairs)
assert d["item_satisfied"].nunique() == 2, "只有一种答案，不能用普通调整回归检验组间差异"
group_table = pd.crosstab(d["program"], d["item_satisfied"], dropna=False).reindex(columns=[1, 0], fill_value=0)
group_counts = pd.DataFrame({"program": groups, "answered_n": group_table.sum(axis=1).to_numpy(),
    "satisfied_n": group_table[1].to_numpy(), "raw_rate": (group_table[1] / group_table.sum(axis=1)).to_numpy()})
print(group_counts)
group_counts.to_csv(out_dir / "09_raw_group_rates_DESCRIPTION.csv", index=False)
# 原始满意率保留作描述，不再用原始Fisher的显著性筛选调整后的结果。

background_support = pd.crosstab([d["first_gen"], d["class_year"]], d["program"], dropna=False).reindex(columns=groups)
background_support["all_groups_present"] = (background_support[groups] > 0).all(axis=1)
print(background_support)
background_support.to_csv(out_dir / "09_background_support.csv")
# 读all_groups_present：False说明这个背景组合在某组无人，不宜无提醒地预测该组此类人。
# 例如D专业没有高年级first_gen=1学生，却要求模型估计该组合，属于依赖模型外推。
# 默认标准化目标：只取“每个专业至少有一人”的共同背景组合中的全部回答者。
# 每格>0只排除完全无支持，1/2人仍很薄弱；看原表人数，必要时收集数据或缩小研究问题。
common_keys = background_support.index[background_support["all_groups_present"]]
student_keys = pd.MultiIndex.from_frame(d[["first_gen", "class_year"]])
reference = d.loc[student_keys.isin(common_keys)].copy()
assert len(reference) > 0, "没有共同背景组合：停止标准化比较，先重新界定人群/收集数据"
reference_coverage = len(reference) / len(d)
print("共同支持目标人数/全部回答人数:", len(reference), "/", len(d), "=", reference_coverage)
pd.DataFrame([{"reference_n": len(reference), "all_respondents_n": len(d), "coverage": reference_coverage}]
).to_csv(out_dir / "09_reference_population.csv", index=False)
# coverage=.60表示结论标准化到这60%背景构成，不能称为全校/全部回答者的标准化满意率。
# 不按显著性选择目标人群；默认规则事前确定。若必须研究全体，可改reference=d.copy()，
# 但应单独报告无支持组合并论证外推，不把无支持视为自动解决。

#----------------------------------------------------------------------------
# 9B. 调整后总体检验：完整模型与只含背景的模型使用完全相同的学生
#----------------------------------------------------------------------------
full_formula = "item_satisfied ~ first_gen + class_year + program"
reduced_formula = "item_satisfied ~ first_gen + class_year"
_, X_full = dmatrices(full_formula, d, return_type="dataframe", NA_action="raise")
_, X_reduced = dmatrices(reduced_formula, d, return_type="dataframe", NA_action="raise")
assert np.linalg.matrix_rank(X_full) == X_full.shape[1], "专业与背景无法区分/设计冗余，先修正"
assert np.linalg.matrix_rank(X_reduced) == X_reduced.shape[1]
with warnings.catch_warnings(record=True) as group_warnings:
    warnings.simplefilter("always")
    full_fit = smf.glm(full_formula, d, family=sm.families.Binomial()).fit(maxiter=100, tol=1e-12)
    reduced_fit = smf.glm(reduced_formula, d, family=sm.families.Binomial()).fit(maxiter=100, tol=1e-12)
# 这两个都是控制背景的模型；简化模型只是移除专业。绝不是拿未调整Fisher与调整模型比较。
assert full_fit.nobs == reduced_fit.nobs == len(d)
group_warning_text = " | ".join(str(w.message) for w in group_warnings)
glm_rows = []
for name, fit_check in {"full": full_fit, "reduced": reduced_fit}.items():
    numerical_ok = bool(fit_check.converged and np.isfinite(fit_check.params).all()
        and np.isfinite(fit_check.bse).all() and np.isfinite(fit_check.llf) and fit_check.bse.max() <= 10 and np.abs(fit_check.params).max() <= 10)
    glm_rows.append({"model": name, "converged": fit_check.converged,
        "max_abs_beta": np.abs(fit_check.params).max(), "max_se": fit_check.bse.max(), "numerical_ok": numerical_ok})
group_glm_check = pd.DataFrame(glm_rows)
group_glm_ok = bool(group_glm_check["numerical_ok"].all()
    and "separation" not in group_warning_text.lower() and "converg" not in group_warning_text.lower())
print(group_glm_check, group_warning_text)
group_glm_check.to_csv(out_dir / "09_adjusted_glm_checks.csv", index=False)
# 此处沿用第4节解释：巨大系数/标准误、分离警告不能靠“p<.05”掩盖；10仍是人工检查提醒值。
# 失败时不生成看似有效的总体p值；第11节有先验的模型可作为另一路估计，但不是自动获得p值。
# 即使数值通过，极小样本下下面卡方近似仍可能不准；检查各格数量与实质意义。

#----------------------------------------------------------------------------
# 9C. 拟合后检查模型解释力：先看是否持续高估/低估某类人
#----------------------------------------------------------------------------
if group_glm_ok:
    d["fitted_adjusted"] = full_fit.predict(d)
    fit_pattern = d.groupby(["program", "class_year"], observed=True).agg(
        observed_rate=("item_satisfied", "mean"), fitted_rate=("fitted_adjusted", "mean"), n=("item_satisfied", "size"))
    fit_pattern["observed_minus_fitted_pp"] = 100 * (fit_pattern["observed_rate"] - fit_pattern["fitted_rate"])
    print(fit_pattern)
    fit_pattern.to_csv(out_dir / "09_adjusted_fit_pattern.csv")
# 例：大样本格观察80%、预测50%且多个格同方向→加性模型可能遗漏交互/变量。
# n=2观察100%却预测70%不自动失败。没有万能残差阈值；这是样本内检查，不是样本外预测验证。
# 若背景效应确实随专业变化，可考虑：item_satisfied ~ first_gen + class_year * program
# 改成交互后要同时重定义总体/配对对比，不能原样使用下面“专业固定log-odds差”的检验。
# 因此此处只给替换公式提示，不让新手直接改公式却沿用不再正确的检验解释。

#----------------------------------------------------------------------------
# 9D. 第一步结果：调整后的总体似然比检验
#----------------------------------------------------------------------------
# LRT=likelihood-ratio test，似然比检验：加入专业后，解释观测答案的能力是否增加到超出随机波动？
# 原假设：控制first_gen和class_year后，所有专业系数均为0（相对参考专业）。
# 统计量=2*(完整模型log-likelihood - 简化模型log-likelihood)，近似服从卡方分布。
# df自由度=增加的独立系数个数；5组加4个专业系数，所以df=4。
# 教学例：完整ll=-120、简化ll=-126 → LR=2*6=12；df=4时p≈.0174。
# p不是原假设为真的概率；总体显著不能直接找出哪个专业，只能启动下步全部配对。
global_p = np.nan
lr_statistic = np.nan
lr_df = int(full_fit.df_model - reduced_fit.df_model)
assert lr_df == number_of_groups - 1
if group_glm_ok:
    assert full_fit.llf >= reduced_fit.llf - 1e-8, "完整模型似然反而更低：先检查优化/数据一致性"
    lr_statistic = max(0., 2 * (full_fit.llf - reduced_fit.llf))  # max仅保护浮点舍入
    global_p = chi2.sf(lr_statistic, lr_df)  # sf为右尾概率
proceed_pairwise = bool(group_glm_ok and global_p < alpha)
pairwise_status = "run_adjusted_global_passed" if proceed_pairwise else "skipped_adjusted_global_not_passed"
if not group_glm_ok:
    pairwise_status = "skipped_invalid_glm"
pairs_to_report = group_pairs if proceed_pairwise else []
global_comparison = pd.DataFrame([{"number_of_groups": number_of_groups, "number_of_pairs_planned": number_of_pairs,
    "LR": lr_statistic, "df": lr_df, "p_value": global_p, "alpha": alpha, "glm_ok": group_glm_ok,
    "proceed_pairwise": proceed_pairwise, "pairwise_status": pairwise_status}])
print(global_comparison)
global_comparison.to_csv(out_dir / "09_adjusted_global.csv", index=False)
# p>=alpha：证据不足，不能写“控制背景后各专业相同”；模型失败导致NA也不是不显著。
# 总体显著却无配对通过Holm可能发生，不能改用未校正p值定位差异。
# 多题/多分组任务需事前分配错误率：例如M个任务可各用alpha=.05/M，两个步骤用同一额度。

#----------------------------------------------------------------------------
# 9E. 共同背景标准化：每个专业都预测同一批reference学生，再平均
#----------------------------------------------------------------------------
standardized_rows = []
group_designs, rate_gradients, adjusted_rates = {}, {}, {}
if group_glm_ok:
    for g in groups:
        newdata = reference.copy()
        newdata["program"] = pd.Categorical([g] * len(newdata), categories=groups)
        X_g = np.asarray(build_design_matrices([full_fit.model.data.design_info], newdata)[0])
        p_g = expit(X_g @ full_fit.params.to_numpy())  # logit逆变换：把线性预测转成概率
        group_designs[g] = X_g
        adjusted_rates[g] = p_g.mean()               # 分母相同：reference人数
        rate_gradients[g] = (p_g[:, None] * (1 - p_g[:, None]) * X_g).mean(axis=0)
        standardized_rows.append({"program": g, "reference_n": len(reference),
            "adjusted_rate": adjusted_rates[g], "raw_rate": float(group_counts.set_index("program").loc[g, "raw_rate"])})
standardized_rates = pd.DataFrame(standardized_rows, columns=["program", "reference_n", "adjusted_rate", "raw_rate"])
standardized_rates.to_csv(out_dir / "09_adjusted_rates.csv", index=False)
print(standardized_rates)
# 参考构成在此视为固定；区间没有另算“抽样得到这套背景构成”的不确定性。
# 第11节的贝叶斯标准化也使用同一reference。若各组各自平均，则仍保留背景组成差异。

#----------------------------------------------------------------------------
# 9F. 第二步：总体通过后，全部两两调整对比 + Holm校正 + 标准化百分点差
#----------------------------------------------------------------------------
pairwise_rows = []
for group_1, group_2 in pairs_to_report:
    contrast = (group_designs[group_1] - group_designs[group_2])[0]
    # 加性logit模型没有program×背景交互，因此两专业的log-odds差对每个背景相同。
    log_odds_difference = float(contrast @ full_fit.params.to_numpy())
    contrast_se = np.sqrt(float(contrast @ full_fit.cov_params().to_numpy() @ contrast))
    assert contrast_se > 0 and np.isfinite(contrast_se)
    z_value = log_odds_difference / contrast_se
    pair_p = 2 * norm.sf(abs(z_value))  # 双侧Wald检验；不是Fisher，也不是后验概率
    difference = adjusted_rates[group_1] - adjusted_rates[group_2]
    gradient_difference = rate_gradients[group_1] - rate_gradients[group_2]
    difference_se = np.sqrt(max(0., float(gradient_difference @ full_fit.cov_params().to_numpy() @ gradient_difference)))
    # delta方法：以梯度将系数协方差近似传播到概率差；不是把两个组的标准误直接相加。
    pairwise_rows.append({"group_1": group_1, "group_2": group_2,
        "adjusted_difference_pp": 100 * difference,
        "lower_pp": 100 * (difference - 1.96 * difference_se), "upper_pp": 100 * (difference + 1.96 * difference_se),
        "log_odds_difference": log_odds_difference, "p_value": pair_p})
pairwise_adjusted = pd.DataFrame(pairwise_rows, columns=["group_1", "group_2", "adjusted_difference_pp",
    "lower_pp", "upper_pp", "log_odds_difference", "p_value"])
pairwise_adjusted["p_holm"] = pd.Series(dtype=float)
pairwise_adjusted["significant_after_holm"] = pd.Series(dtype=bool)
if proceed_pairwise:
    _, corrected_p, _, _ = multipletests(pairwise_adjusted["p_value"], alpha=alpha, method="holm")
    pairwise_adjusted["p_holm"] = corrected_p
    pairwise_adjusted["significant_after_holm"] = corrected_p < alpha
print(pairwise_adjusted)
pairwise_adjusted.to_csv(out_dir / "09_adjusted_pairs.csv", index=False)
assert len(pairwise_adjusted) == (number_of_pairs if proceed_pairwise else 0)
# 看significant_after_holm判断该对证据；看adjusted_difference_pp判断方向和大小。
# A-B=+12pp→在相同目标背景构成下A模型满意率高12个百分点；不是相对提升12%，也不是因果效应。
# lower_pp/upper_pp是未作同时校正的近似95%置信区间，不能用它替代Holm决定显著性。
# Wald检验检验固定log-odds差；delta区间描述标准化概率差，两者近似方法不同。
# 小样本/极端概率下delta区间可能超出[-100,100]pp；不要裁剪后假装精确，应谨慎并参考第11节。
# 总体没通过时写出有列名的空表覆盖旧结果；原因见09_adjusted_global.csv。

# %% 10. 可选原始比较：仅供研究实际背景构成下的差异，默认注释
#============================================================================
# 10. 未控制背景的方法不是错误，但不作为本版共同背景问题的主要推断
#============================================================================
# 原始满意率描述已在9A保留。需要回答实际群体差异时，可单独取消以下注释。
# 不要把其p值当作第9节/11节控制背景比较的筛选依据。
# from scipy.stats import fisher_exact, MonteCarloMethod
# raw_global = fisher_exact(group_table.to_numpy(), method=MonteCarloMethod(
#     n_resamples=100000, rng=np.random.default_rng(2026)))
# print(raw_global.pvalue)  # 多组固定边际Fisher的蒙特卡洛p值；并不控制背景
# raw_pair_p = []
# if raw_global.pvalue < alpha:
#     for group_1, group_2 in group_pairs:
#         result = fisher_exact(group_table.loc[[group_1, group_2]].to_numpy(), alternative="two-sided")
#         raw_pair_p.append(result.pvalue)
#     print(multipletests(raw_pair_p, method="holm", alpha=alpha)[1])
# 无背景层级模型也默认注释；需要不同研究问题时单独启用并配套完成第11节的检查。
# import bambi as bmb
# model_simple = bmb.Model("item_satisfied ~ 1 + (1 | program)", d, family="bernoulli",
#     center_predictors=False, priors={"Intercept": bmb.Prior("Normal", mu=0, sigma=1.5),
#     "1|program": bmb.Prior("Normal", mu=0, sigma=bmb.Prior("HalfNormal", sigma=.5))})
# fit_simple = model_simple.fit(chains=4, draws=1000, tune=1000, cores=1, random_seed=2026, target_accept=.99)

# %% 11. 可选贝叶斯层级比较：控制背景、共享组间信息、统一背景标准化
#============================================================================
# 11. 可选贝叶斯层级比较：控制背景、共享组间信息、统一背景标准化
#============================================================================
# 适合需要在组间共享信息、量化小组不确定性的情况；只有很少专业时tau仍可能难估计。
# tau是专业偏离共同水平的标准差；较小tau会把各专业估计向共同水平拉近，并非修改真实答案。
# 本节保持与第9节相同的d、groups、reference；在全部选定专业上共同拟合一次，不逐对拟合。
# 它提供后验概率而非p值；详细配对报告遵循9D调整后的总体门槛，这仅是报告约定。
# 如果9D模型无效，不能把其失败视为不显著；仍可拟合本模型，但不自动输出“显著配对”。
# 此时可先看整体实践差距的后验概况，事先另定贝叶斯决策方案，不临时放宽门槛。
if run_bayesian:
    assert (d[["first_gen", "class_year"]].nunique() >= 2).all(), "背景无变异：同时移除公式中该项和对应先验，再拟合"
    alpha_prior = bmb.Prior("Normal", mu=0, sigma=1.5)
    beta_prior = bmb.Prior("Normal", mu=0, sigma=1)
    tau_prior = bmb.Prior("HalfNormal", sigma=.5)
    # HalfNormal只允许正的标准差，.5是先验尺度选择，不是“所有专业固定差50%”。
    model_check = bmb.Model("item_satisfied ~ first_gen + class_year + (1 | program)", d,
        family="bernoulli", center_predictors=False,
        priors={"Intercept": alpha_prior, "first_gen": beta_prior, "class_year": beta_prior,
                "1|program": bmb.Prior("Normal", mu=0, sigma=tau_prior)})
    # 可替换的外部历史截距先验：须同一参考背景/定义，且不包含今年数据。
    # history_alpha = history_fit["posterior"]["Intercept"].to_numpy().ravel()
    # history_alpha_mean = history_alpha.mean()
    # current_alpha_sd = np.sqrt(history_alpha.std(ddof=1)**2 + .5**2)
    # alpha_prior = bmb.Prior("Normal", mu=history_alpha_mean, sigma=current_alpha_sd)
    # 替换后重新创建model_check。额外.5用于允许年度变化，须论证并做敏感性分析。

    #----------------------------------------------------------------------------
    # 11A. 拟合前先验预测：背景系数和专业差异先验允许怎样的群体分布？
    #----------------------------------------------------------------------------
    if run_prior_checks:
        model_check.build()
        prior_simulated = model_check.prior_predictive(draws=1000, random_seed=2026)
        prior_answers = prior_simulated["prior_predictive"]["item_satisfied"].stack(
            sample=("chain", "draw")).transpose("sample", "__obs__").to_numpy()
        prior_rows = []
        for g in groups:
            prior_rate = prior_answers[:, (d["program"] == g).to_numpy()].mean(axis=1)
            prior_rows.append({"program": g, "mean": prior_rate.mean(),
                "lower": np.quantile(prior_rate, .025), "upper": np.quantile(prior_rate, .975)})
        prior_check = pd.DataFrame(prior_rows)
        print(prior_check)
        prior_check.to_csv(out_dir / "11_prior_predictive.csv", index=False)
        prior_p = prior_simulated["prior"]["p"].to_numpy()
        print("潜在概率低于.01或高于.99的比例：", np.mean((prior_p < .01) | (prior_p > .99)))
    # 这里用实际组的背景构成检查能生成何种答案，还不是共同背景下的差异估计。
    # 关注lower/upper与极端概率占比是否符合领域经验；没有通用“小于5%就通过”。
    # 例如没有历史支持却几乎强迫所有人满意率>99%，应放宽/重设截距；不合理分化查tau和beta。
    # 小专业模拟满意比例100%可能仅因人数少，要和潜在概率极端区分。

    #----------------------------------------------------------------------------
    # 11B. 拟合并立即检查抽样；暂不解释满意率差
    #----------------------------------------------------------------------------
    fit_check = model_check.fit(chains=4, draws=1000, tune=1000, cores=1,
        random_seed=2026, target_accept=.99, progressbar=False)
    # 看这张表的r_hat、ess_bulk、ess_tail；再看采样器的divergence_n和tree_depth_hits。
    parameter_names = [v for v in fit_check["posterior"].data_vars if v != "p"]
    diagnostics = az.summary(fit_check, var_names=parameter_names, kind="diagnostics", round_to="none")
    divergence_n = int(fit_check["sample_stats"]["diverging"].sum().item())
    tree_depth_hits = int(fit_check["sample_stats"]["reached_max_treedepth"].sum().item())
    sampling_ok = bool(np.isfinite(diagnostics[["r_hat", "ess_bulk", "ess_tail"]]).all().all()
        and (diagnostics["r_hat"] < 1.01).all()
        and (diagnostics["ess_bulk"] >= 400).all() and (diagnostics["ess_tail"] >= 400).all()
        and divergence_n == 0 and tree_depth_hits == 0)
    print(diagnostics)
    sampling_check = pd.DataFrame([{"max_rhat": diagnostics["r_hat"].max(),
        "min_bulk_ess": diagnostics["ess_bulk"].min(), "min_tail_ess": diagnostics["ess_tail"].min(),
        "divergence_n": divergence_n, "tree_depth_hits": tree_depth_hits, "sampling_ok": sampling_ok}])
    print(sampling_check)
    diagnostics.to_csv(out_dir / "11_diagnostics.csv")
    sampling_check.to_csv(out_dir / "11_sampling.csv", index=False)
    # Rhat比较多条链是否探索到一致分布；1.003<1.01通过此项，1.04不通过。
    # ESS=effective sample size，有效抽样量：相关抽样折合多少独立抽样；不是学生人数。
    # 四条链的bulk（主体）和tail（尾部）ESS都>=400是起点；例如tail=180需改善抽样。
    # 发散=采样器未能可靠探索部分区域；必须为0。树深命中说明探索效率受限，本模板也要求0。
    # mcse_mean是后验均值的计算误差，不是满意率的不确定区间；精细决策需要更多抽样。
    # sampling_ok=True只代表这些数值检查通过；下面还要看轨迹与模型预测。
    with PdfPages(out_dir / "11_trace.pdf") as trace_pdf:
        for variable in parameter_names:
            values = fit_check["posterior"][variable].to_numpy()
            values = values.reshape(values.shape[0], values.shape[1], -1)
            for component in range(values.shape[2]):
                fig, ax = plt.subplots(figsize=(8, 3))
                for chain in range(values.shape[0]):
                    ax.plot(values[chain, :, component], linewidth=.5, alpha=.65, label=f"chain {chain + 1}")
                ax.set(title=f"{variable}[{component}]", xlabel="retained draw", ylabel="parameter")
                ax.legend(); fig.tight_layout(); trace_pdf.savefig(fig); plt.close(fig)
    # 打开trace.pdf：各链应交织在相近范围，没有长期趋势/一条链单独卡住；这项需要目视判断。
    # 若Rhat高/ESS低：先查模型尺度/冗余/先验，合理增加预热和抽样；不是把阈值放宽。
    # 若有发散：先查模型结构、尺度及参数化；仅增加draws不会解决偏差。
    # 可替换下面拟合调用后重跑全部检查（不保证必然修好）：
    # fit_check = model_check.fit(chains=4, draws=3000, tune=3000, cores=1, random_seed=2027,
    #     nuts={"target_accept": .995, "max_treedepth": 12})
    assert sampling_ok, "先修复上述抽样诊断，不继续解读该模型；替换拟合后从检查处重跑"
    model_adjusted, fit_adjusted = model_check, fit_check

    #----------------------------------------------------------------------------
    # 11C. 后验预测：能否重现专业、年级及组合的观察模式？
    #----------------------------------------------------------------------------
    simulated = model_check.predict(fit_check, kind="response", inplace=False, random_seed=2026)
    replicated_answers = simulated["posterior_predictive"]["item_satisfied"].stack(
        sample=("chain", "draw")).transpose("sample", "__obs__").to_numpy()
    for background in [["program"], ["class_year"], ["program", "class_year"]]:
        ppc_rows = []
        # groupby.indices是行位置，可用于索引抽样数组；不是原始CSV的行标签。
        for level, positions in d.groupby(background, observed=True).indices.items():
            replicated_rate = replicated_answers[:, positions].mean(axis=1)
            ppc_rows.append({"level": str(level), "n": len(positions),
                "observed_rate": d.iloc[positions]["item_satisfied"].mean(),
                "replicated_mean": replicated_rate.mean(), "lower": np.quantile(replicated_rate, .025),
                "upper": np.quantile(replicated_rate, .975)})
        ppc = pd.DataFrame(ppc_rows)
        ppc["outside_95"] = (ppc["observed_rate"] < ppc["lower"]) | (ppc["observed_rate"] > ppc["upper"])
        print(ppc)
        ppc.to_csv(out_dir / f"11_ppc_{'_'.join(background)}.csv", index=False)
    # 例：某专业每个年级都观察.8而模型预测.4-.6→系统失配；查遗漏变量/交互/题目可比性。
    # 某格只有2人，观察比例会跳0/.5/1；不因单个outside_95直接宣布失败。
    # 期望没有明显、持续、具有实践意义的失配；没有“全部False就模型正确”的通过规则。
    # 如果需要允许年级效应随专业改变，可考虑随机斜率，但需更多组/样本和新的先验检查：
    # formula = "item_satisfied ~ first_gen + class_year + (1 + class_year | program)"
    # 这不是直接换公式就完成：要给新增斜率设置先验、检查数据支持并重新做全部诊断。

    #----------------------------------------------------------------------------
    # 11D. 用共同reference构成计算每个专业的后验满意率
    #----------------------------------------------------------------------------
    standardized_draws = {}
    rate_rows = []
    for g in groups:
        newdata = reference.copy()
        newdata["program"] = pd.Categorical([g] * len(newdata), categories=groups)
        prediction = model_adjusted.predict(fit_adjusted, data=newdata,
            kind="response_params", include_group_specific=True, inplace=False)
        P_fit = prediction["posterior"]["p"].stack(sample=("chain", "draw")).transpose("sample", "__obs__").to_numpy()
        # 每行是一次联合后验抽样，每列是同一reference中的一人；保留该专业随机效应。
        rate_draws = P_fit.mean(axis=1)  # 每次抽样都用同一分母reference人数
        standardized_draws[g] = rate_draws
        rate_rows.append({"program": g, "reference_n": len(reference), "adjusted_rate": rate_draws.mean(),
            "lower": np.quantile(rate_draws, .025), "upper": np.quantile(rate_draws, .975)})
    rate_draws_table = pd.DataFrame(standardized_draws)
    adjusted_rates_bayes = pd.DataFrame(rate_rows)
    print(adjusted_rates_bayes)
    adjusted_rates_bayes.to_csv(out_dir / "11_adjusted_rates.csv", index=False)
    # 同一次后验抽样中，各组差异是相关的。必须对齐同次抽样再相减，不可随机打乱配对。
    spread_draws = rate_draws_table.max(axis=1) - rate_draws_table.min(axis=1)
    spread_result = pd.DataFrame([{"mean_spread_pp": 100 * spread_draws.mean(),
        "lower_pp": 100 * np.quantile(spread_draws, .025), "upper_pp": 100 * np.quantile(spread_draws, .975),
        "Pr_any_gap_above_5pp": (spread_draws > .05).mean()}])
    print(spread_result)
    spread_result.to_csv(out_dir / "11_overall_practical_gap.csv", index=False)
    # Pr_any_gap_above_5pp=.92：在模型/先验条件下，最大组差超过5个百分点的后验概率92%。
    # 5pp是预设实践阈值，不能叫p=.08；连续模型下Pr(差距>0)几乎总是1，不是显著性检验。

    #----------------------------------------------------------------------------
    # 11E. 总体调整检验通过后，输出全部后验配对；与Holm检验分开解读
    #----------------------------------------------------------------------------
    bayesian_pair_rows = []
    for group_1, group_2 in pairs_to_report:
        difference_draws = rate_draws_table[group_1] - rate_draws_table[group_2]
        bayesian_pair_rows.append({"group_1": group_1, "group_2": group_2,
            "difference_pp": 100 * difference_draws.mean(), "lower_pp": 100 * np.quantile(difference_draws, .025),
            "upper_pp": 100 * np.quantile(difference_draws, .975), "Pr_group1_higher": (difference_draws > 0).mean(),
            "Pr_group1_lower_by_5pp": (difference_draws < -.05).mean()})
    bayesian_pairs = pd.DataFrame(bayesian_pair_rows, columns=["group_1", "group_2", "difference_pp", "lower_pp",
        "upper_pp", "Pr_group1_higher", "Pr_group1_lower_by_5pp"])
    print(bayesian_pairs)
    bayesian_pairs.to_csv(out_dir / "11_adjusted_pairs.csv", index=False)
    # 这些是各对边际95%可信区间，不保证所有配对同时95%覆盖，不按Holm校正后验概率。
    # 使用同份数据作总体筛选后，区间没有另行校正筛选偏差，不能称为选择后有效区间。
    # 贝叶斯并不需要先通过频率学检验：这里只是沿用“先总体再展开”的报告约定。
    # 不同模型假设可造成9F与11E结论不同，应对照诊断/先验/信息共享，不能挑有利结果。

    #----------------------------------------------------------------------------
    # 11F. 报告前敏感性：改变专业差异先验，重算同一目标人群与同一差值
    #----------------------------------------------------------------------------
    if run_sensitivity:
        sensitivity_rows = []
        for tau_scale in [.25, .5, 1.0]:
            alternative_model = bmb.Model("item_satisfied ~ first_gen + class_year + (1 | program)", d,
                family="bernoulli", center_predictors=False,
                priors={"Intercept": alpha_prior, "first_gen": beta_prior, "class_year": beta_prior,
                        "1|program": bmb.Prior("Normal", mu=0, sigma=bmb.Prior("HalfNormal", sigma=tau_scale))})
            if run_prior_checks:
                alternative_model.build()
                prior_simulated = alternative_model.prior_predictive(draws=1000, random_seed=2026)
                print("tau先验尺度", tau_scale, "潜在概率分位数", np.quantile(prior_simulated["prior"]["p"].to_numpy(), [.025, .5, .975]))
            alternative_fit = alternative_model.fit(chains=4, draws=2000, tune=2000, cores=1,
                random_seed=2026, target_accept=.99, progressbar=False)
            parameters = [v for v in alternative_fit["posterior"].data_vars if v != "p"]
            diag = az.summary(alternative_fit, var_names=parameters, kind="diagnostics", round_to="none")
            alt_ok = bool(np.isfinite(diag[["r_hat", "ess_bulk", "ess_tail"]]).all().all()
                and (diag["r_hat"] < 1.01).all() and (diag["ess_bulk"] >= 400).all() and (diag["ess_tail"] >= 400).all()
                and int(alternative_fit["sample_stats"]["diverging"].sum().item()) == 0
                and int(alternative_fit["sample_stats"]["reached_max_treedepth"].sum().item()) == 0)
            diag.to_csv(out_dir / f"11_sensitivity_{tau_scale}_diagnostics.csv")
            alternative_rates = {}
            for g in groups:
                newdata = reference.copy()
                newdata["program"] = pd.Categorical([g] * len(newdata), categories=groups)
                prediction = alternative_model.predict(alternative_fit, data=newdata,
                    kind="response_params", include_group_specific=True, inplace=False)
                P = prediction["posterior"]["p"].stack(sample=("chain", "draw")).transpose("sample", "__obs__").to_numpy()
                alternative_rates[g] = P.mean(axis=1)
                sensitivity_rows.append({"tau_scale": tau_scale, "quantity": f"{g}_rate", "unit": "probability",
                    "mean": alternative_rates[g].mean(), "lower": np.quantile(alternative_rates[g], .025),
                    "upper": np.quantile(alternative_rates[g], .975), "sampling_ok": alt_ok})
            for group_1, group_2 in pairs_to_report:
                difference = alternative_rates[group_1] - alternative_rates[group_2]
                sensitivity_rows.append({"tau_scale": tau_scale, "quantity": f"{group_1}_minus_{group_2}", "unit": "pp",
                    "mean": 100 * difference.mean(), "lower": 100 * np.quantile(difference, .025),
                    "upper": 100 * np.quantile(difference, .975), "sampling_ok": alt_ok})
            alternative_spread = pd.DataFrame(alternative_rates).max(axis=1) - pd.DataFrame(alternative_rates).min(axis=1)
            sensitivity_rows.append({"tau_scale": tau_scale, "quantity": "overall_spread", "unit": "pp",
                "mean": 100 * alternative_spread.mean(), "lower": 100 * np.quantile(alternative_spread, .025),
                "upper": 100 * np.quantile(alternative_spread, .975), "sampling_ok": alt_ok})
        sensitivity_result = pd.DataFrame(sensitivity_rows)
        print(sensitivity_result)
        sensitivity_result.to_csv(out_dir / "11_prior_sensitivity.csv", index=False)
        # 先看sampling_ok，再按quantity看不同tau_scale下的mean/lower/upper；unit标明概率或百分点。
        # 例如A-B从+8pp变成-2pp，或区间/实践阈值判断明显变化→方向/行动依赖先验，不能宣称稳定差异。
        # 所有合理先验下方向、实际差距判断大致一致且区间宽度可接受，才支持较稳健解读。
        # 若总体未通过，仍比较各组率和overall_spread；不借敏感性分析偷偷挑某对显著结果。
    else:
        print("11：未运行先验敏感性。正式解释前改run_sensitivity=True；目前不能声称先验稳健。")
    # 特殊替换：若担心背景系数beta或历史截距alpha，应一次只改一个先验，再重跑同样流程。
    # beta_prior = bmb.Prior("Normal", mu=0, sigma=.5)  # 与1、2等有依据的尺度对照；不是越宽越客观
    # alpha_prior = bmb.Prior("Normal", mu=0, sigma=2)  # 历史alpha需同时检查额外年度变化尺度
    # 不同先验不是数据筛选标准；所有合理版本都应报告，不选择最显著的一套。
    # 诊断规则：https://mc-stan.org/learn-stan/diagnostics-warnings.html
    # 预测接口：https://bambinos.github.io/bambi/api/Model.html

# %% 12. 完成报告：回到每一步的检查结果，不再把检查留到最后补做
#============================================================================
# 12. 完成报告：回到每一步的检查结果，不再把检查留到最后补做
#============================================================================
# 本节没有新的模型测试，前面每个模型已按“输入→先验→拟合→诊断→预测→敏感性”排列。
# 报告应写清：结果/阈值、有效回答人数、调整背景、共同目标人群及coverage、缺失限制。
# 频率学流程：先读09_adjusted_global，再读09_adjusted_pairs的Holm结果和标准化差值。
# 贝叶斯流程：先确认11_sampling、trace与PPC没有未处理问题，再读率/差值与11_prior_sensitivity。
# 如果某项未做或未通过，明确写出来；代码跑完不等于模型正确、历史可比或因果关系成立。
# 没有自定义函数/类；循环仅用于重复同一检查，便于逐段查看与替换。
