# 共享设置（对应模板 src/0.setup/0_1.1kept_col.py）。分步脚本以此为默认；项目可在本项目 0.setup 覆盖。
MIN_ROW_VALUES = 4    # 行至少 4 个非空值；极短问卷可调为 1
MIN_COL_VALUES = 2    # 列至少 2 行填写；稀有开放题需要时改为 1

# 自动识别受访者主键（ppid）的值正则：若原始表中尚无 ID 列且未在 RENAME 中手动映射，
# 任一列非空值中 >=80% 匹配该正则时，将自动保留并重命名为 ID（默认 "ppid"）。
# 其他机构如使用不同学号/工号格式（如 9 位纯数字 r"^\d{9}$" 或 S0000 开头），可在项目 0_1.1kept_col.py 覆盖。
PPID_VALUE_PATTERN = r"(?i)^P0000\w*$"

# 自动剔除常见调查平台（Alchemer / Qualtrics）无分析价值的稀疏元数据列
AUTO_DROP_METADATA = True
DEFAULT_DROP_COLS = (
    "Time Started",
    "Date Submitted",
    "Time Submitted",
    "Status",
    "Language",
    "Session ID",
    "SessionID",
    "IP Address",
    "IPAddress",
    "Longitude",
    "Latitude",
    "LocationLongitude",
    "LocationLatitude",
    "Country",
    "City",
    "State",
    "State/Region",
    "Postal",
    "Postal Code",
    "User Agent",
    "Referer",
    "URL Variable",
    "Is Manager",
    "Job Title",
    "Source",
    "DistributionChannel",
    "UserLanguage",
    "Progress",
    "Duration (in seconds)",
    "Finished",
    "RecordedDate",
    "StartDate",
    "EndDate",
    "ExternalReference",
    "RecipientLastName",
    "RecipientFirstName",
    "RecipientEmail",
)

# 一旦确认已存在或自动识别出主键 ID（ppid），自动剔除其余多余的逐人唯一系统 ID 列（如 Response ID、Contact ID 等）
AUTO_DROP_REDUNDANT_IDS = True
