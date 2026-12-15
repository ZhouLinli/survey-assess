def find_all_common_subsequences(questions):
    """5.2subsec.py 内部调用。输入同一章节的题干字符串列表，返回同位置最长的共同词序列列表（无匹配时为空）。来源 FIS 5.2subsec.py。"""
    if len(questions) <= 1:
        return []
    
    # Split all questions into words (lowercase for comparison)
    word_lists = [q.lower().split() for q in questions]
    
    # Find all possible common subsequences
    common_subsequences = []
    
    # Check all possible starting positions and lengths
    for start_pos in range(min(len(words) for words in word_lists)):
        for length in range(1, min(len(words) - start_pos for words in word_lists) + 1):
            # Extract subsequence from first question
            subsequence = word_lists[0][start_pos:start_pos + length]
            
            # Check if this subsequence appears in all questions at the same position
            if all(words[start_pos:start_pos + length] == subsequence for words in word_lists):
                # Use original case from first question
                original_words = questions[0].split()[start_pos:start_pos + length]
                common_subsequences.append(" ".join(original_words))
    
    # Return the longest common subsequences
    if not common_subsequences:
        return []
    
    max_length = max(len(seq.split()) for seq in common_subsequences)
    return [seq for seq in common_subsequences if len(seq.split()) == max_length]

def group_questions_by_common_words(questions):
    """5.2subsec.py 内部调用。输入同一章节的题干字符串列表，返回题干到子章节的映射；无法分组记为 other。来源 FIS 5.2subsec.py。"""
    if len(questions) <= 1:
        return {q: "other" for q in questions}
    
    groups = {}
    ungrouped = list(questions)
    
    # Special handling for time-based phrases
    time_phrases = {
        "in the past 30 days": [],
        "in the past 12 months": []
    }
    
    # First, group by specific time phrases
    for q in ungrouped[:]:
        q_lower = q.lower()
        if "in the past 30 days" in q_lower:
            time_phrases["in the past 30 days"].append(q)
            ungrouped.remove(q)
        elif "in the past 12 months" in q_lower:
            time_phrases["in the past 12 months"].append(q)
            ungrouped.remove(q)
    
    # Assign time-based groups
    for phrase, questions_list in time_phrases.items():
        if questions_list:
            for q in questions_list:
                groups[q] = phrase
    
    # Group remaining questions by longest common word sequences
    while ungrouped:
        current = ungrouped[0]
        similar = [current]
        
        # Find questions with common word sequences
        for q in ungrouped[1:]:
            # Check for common subsequences between current and q
            common_seqs = find_all_common_subsequences([current, q])
            if common_seqs and len(common_seqs[0].split()) >= 2:
                similar.append(q)
        
        # Remove grouped questions
        for q in similar:
            if q in ungrouped:
                ungrouped.remove(q)
        
        # Assign subsection based on longest common word sequence
        if len(similar) > 1:
            common_seqs = find_all_common_subsequences(similar)
            subsection_value = common_seqs[0] if common_seqs else "other"
        else:
            subsection_value = "other"
            
        for q in similar:
            groups[q] = subsection_value
    
    return groups

def assign_subsections(table):
    """
    输入带 section 和 question_type 的表。每节超过四个普通题时按共同词序列细分；多选统一标 multiselect。输出 (明细, 题目索引)，连接时每个题目/题型/章节只匹配一次，避免年份行倍增。

    调用位置：template_alchemer/src/5.order/5.2subsec.py。
    """
    keys = ["question", "section", "question_type"]
    index = table[keys].drop_duplicates().copy()
    index["subsection"] = index.section
    multi = index.question_type.eq("multiselect question")
    index.loc[multi, "subsection"] = "multiselect"
    for section, rows in index.loc[~multi].groupby("section"):
        if len(rows) > 4:
            mapping = group_questions_by_common_words(rows.question.tolist())
            index.loc[rows.index, "subsection"] = rows.question.map(mapping)
    index["subsec_num"] = index.groupby(["section", "subsection"], sort=True).ngroup() + 1
    return table.merge(index, on=keys, validate="many_to_one"), index


def run_assign_subsections(p):
    """由项目 src/5.order/5.2subsec.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 assign_subsections 说明。
    """
    p.table, index = assign_subsections(p.table)
    p.record("5.2list_of_questions_with_subsec.xlsx", index)
    p.record("5.2subsec.xlsx", p.table)
