from medical_question_worker.parser import parse_ocr_payload


def test_parse_ocr_payload_extracts_question_options_answer_and_analysis():
    payload = {
        "document_id": "sample",
        "page_no": 12,
        "regions": {
            "question": [
                line("第一节 绪论", 1),
                line("【A1 型题】", 2),
                line("1. 关于临床生物化学的作用中，错误的是", 3),
                line("A. 阐述有关疾病的生物化学基础", 4),
                line("B. 诊断疾病", 5),
                line("C. 治疗疾病", 6),
                line("D. 预防疾病", 7),
                line("E. 研究药物代谢", 8),
            ],
            "answer": [
                line("1.【答案】C", 1),
                line("【解析】临床生物化学主要用于疾病机制和诊断。", 2),
                line("【考点】临床生物化学的作用", 3),
            ],
        },
    }

    result = parse_ocr_payload(payload)

    assert result["document_id"] == "sample"
    assert result["page_no"] == 12
    assert result["question_count"] == 1
    question = result["questions"][0]
    assert question["section"] == "第一节 绪论"
    assert question["question_type"] == "A1 型题"
    assert question["question_no"] == 1
    assert question["stem"] == "关于临床生物化学的作用中，错误的是"
    assert question["review_status"] == "pending"
    assert question["options"] == [
        {"option_key": "A", "option_text": "阐述有关疾病的生物化学基础", "option_order": 1},
        {"option_key": "B", "option_text": "诊断疾病", "option_order": 2},
        {"option_key": "C", "option_text": "治疗疾病", "option_order": 3},
        {"option_key": "D", "option_text": "预防疾病", "option_order": 4},
        {"option_key": "E", "option_text": "研究药物代谢", "option_order": 5},
    ]
    assert question["answer"]["answer"] == "C"
    assert question["answer"]["analysis"] == "临床生物化学主要用于疾病机制和诊断。"
    assert question["answer"]["knowledge_point"] == "临床生物化学的作用"
    assert question["answer"]["match_strategy"] == "same_page_question_no"


def test_parse_ocr_payload_marks_missing_option_for_review():
    payload = {
        "document_id": "sample",
        "page_no": 13,
        "regions": {
            "question": [
                line("【A1 型题】", 1),
                line("2. 以下哪项属于检验前质量控制", 2),
                line("A. 标本采集", 3),
                line("B. 仪器校准", 4),
            ],
            "answer": [line("2. A", 1)],
        },
    }

    result = parse_ocr_payload(payload)

    question = result["questions"][0]
    assert question["review_status"] == "needs_review"
    assert "missing_options" in question["review_reasons"]


def test_parse_ocr_payload_ignores_question_column_spillover_in_answer_region():
    payload = {
        "document_id": "sample",
        "page_no": 18,
        "regions": {
            "question": [
                line("第一节 卫生法基本理", 1),
                line("【A1型题】", 2),
                line("1. 我国卫生法有以下几种表现形式，除了", 3),
                line("A. 宪法", 4),
                line("B. 卫生法", 5),
                line("C. 技术性法规", 6),
                line("D. 国际工", 7),
                line("E. 政府红头文件", 8),
                line("2. 组成法律规范结构的是", 9),
                line("A. 假定、处理、制裁", 10),
                line("B. 假定、", 11),
                line("C. 确定、处理、制裁", 12),
                line("D. 假定、", 13),
                line("E. 假定、处理、司法", 14),
            ],
            "answer": [
                line_with_box("1.【答案】E", 3, 143, 220),
                line_with_box("律、法规、规章", 4, 0, 105),
                line_with_box("【解析】卫生法渊源主要形式：", 5, 157, 363),
                line_with_box("标准；⑨国际卫生条约。", 6, 142, 282),
                line_with_box("处分、制裁", 7, 0, 73),
                line_with_box("I", 8, 128, 137, confidence=0.67),
                line_with_box("2.【答案】A", 9, 142, 221),
                line_with_box("处理、裁决", 10, 0, 75),
                line_with_box("1", 11, 126, 139, confidence=0.48),
            ],
        },
    }

    result = parse_ocr_payload(payload)

    first, second = result["questions"]
    assert first["answer"]["answer"] == "E"
    assert first["answer"]["analysis"] == "卫生法渊源主要形式： 标准；⑨国际卫生条约。"
    assert "处分、制裁" not in first["answer"]["analysis"]
    assert second["answer"]["answer"] == "A"
    assert second["answer"]["analysis"] == ""


def test_parse_ocr_payload_swaps_regions_when_answer_is_on_left():
    payload = {
        "document_id": "sample",
        "page_no": 21,
        "regions": {
            "question": [
                line_with_box("7.【答案】B", 1, 50, 126),
                line_with_box("【解析】解析内容", 2, 60, 220),
            ],
            "answer": [
                line_with_box("7. 医疗机构有下列情形之一的", 1, 0, 260),
                line_with_box("A. 发生重大医疗事故", 2, 0, 180),
                line_with_box("B. 连续发生医疗事故", 3, 0, 180),
                line_with_box("C. 连续发生原因不明事件", 4, 0, 220),
                line_with_box("D. 管理混乱", 5, 0, 120),
                line_with_box("E. 其他情形", 6, 0, 120),
            ],
        },
    }

    result = parse_ocr_payload(payload)

    question = result["questions"][0]
    assert question["question_no"] == 7
    assert question["stem"] == "医疗机构有下列情形之一的"
    assert question["answer"]["answer"] == "B"
    assert question["answer"]["analysis"] == "解析内容"
    assert question["review_status"] == "pending"


def test_parse_ocr_payload_appends_wrapped_text_to_current_option_and_skips_footer():
    payload = {
        "document_id": "sample",
        "page_no": 21,
        "regions": {
            "question": [
                line("7. 医疗机构有下列情形之一的", 1),
                line("A. 发生重大医疗事故", 2),
                line("B. 连续发生医疗事故，不采取有效防范措施", 3),
                line("C. 连续发生原因不明的同类患者死亡事件，同时存在管理不", 4),
                line("善因素", 5),
                line("D. 管理混乱", 6),
                line("E. 其他情形", 7),
                line("一 6 一", 8),
                line("一", 9),
                line("6", 10),
            ],
            "answer": [line("7.【答案】B", 1)],
        },
    }

    result = parse_ocr_payload(payload)

    question = result["questions"][0]
    assert question["stem"] == "医疗机构有下列情形之一的"
    assert question["options"][2]["option_text"] == "连续发生原因不明的同类患者死亡事件，同时存在管理不 善因素"
    assert question["answer"]["answer"] == "B"
    assert question["review_status"] == "pending"


def line(text: str, order: int) -> dict:
    return {
        "text": text,
        "x1": 0,
        "y1": order * 10,
        "x2": 100,
        "y2": order * 10 + 8,
        "confidence": 0.99,
        "line_order": order,
    }


def line_with_box(text: str, order: int, x1: float, x2: float, confidence: float = 0.99) -> dict:
    item = line(text, order)
    item["x1"] = x1
    item["x2"] = x2
    item["confidence"] = confidence
    return item
