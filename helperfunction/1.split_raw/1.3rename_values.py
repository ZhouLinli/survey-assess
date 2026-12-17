from helperfunction import FIS_RULES, EARLIER_ADDITIONS, load_local_recode_overrides


def rename_values(earlier_profile=None):
    """
    返回新的有序“正则 → 答案”字典；None 表示置空。通用规则优先；若本地存在
    local_overrides/recode_rules.py（默认被 .gitignore 忽略），自动合并本机构私有规则与
    profile，无需修改公开共享代码。由 1.3recode_value.py 调用。

    共享规则库（FIS_RULES / EARLIER_ADDITIONS）存于 helperfunction/0.setup/0_1.3recode_options.py。
    调用位置：template_alchemer/src/1.split_raw/1.3recode_value.py。
    """
    local_rules, local_profiles = load_local_recode_overrides()
    rules = FIS_RULES.copy()
    if local_rules:
        rules.update(local_rules)
    if earlier_profile:
        all_profiles = {**EARLIER_ADDITIONS, **local_profiles}
        if earlier_profile not in all_profiles:
            available = sorted(all_profiles.keys())
            raise KeyError(
                f"RECODE_PROFILE={earlier_profile!r} not found (available: {available}). "
                "Place institution-specific profiles in local_overrides/recode_rules.py."
            )
        rules.update(all_profiles[earlier_profile])
    return rules
