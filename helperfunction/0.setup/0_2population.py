# 共享设置（对应模板 src/0.setup/0_2population.py）。
USE_POP_DEFAULTS = True     # class、gender、res_comm、ethnicity 的共享默认标签

# 名册默认值替换（FIS 标签）。use_defaults 启用时用于 prepare_population。
DEFAULT_POP_VALUES = {'class': {'FR': 'Freshman', 'JR': 'Junior', 'NM': 'Non-Matriculant', 'SO': 'Sophomore', 'SR': 'Senior'}, 'ethnicity': {'Black or African American': 'Black', 'Native Hawaiian or Other Pacific Islander': 'Native', 'Race and Ethnicity Unknown': 'Race Unknown', 'Two or more Races': '2+ Races'}, 'gender': {'F': 'Female', 'M': 'Male', 'U': 'Gender Unknown'}, 'res_comm': {'C': 'Commuter', 'R': 'Resident'}}
