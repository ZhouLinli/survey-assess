# 共享答案顺序（跨项目一致）由 helperfunction 提供；如需项目覆盖，注释掉对应导入并改为字面量列表。
from helperfunction import ANSWER_ORDER, GROUP_ORDER, SUBANSWER_ORDER
SECTIONS = {}                # 如 {"1.Services": ["service", "advising"]}，最长匹配优先
