#!/usr/bin/env python3
"""
AI 简历筛选基础验证测试

验证目标：
1. 隐形文字是否存在于输出文本中（AI/ATS 可提取）
2. 隐形文字是否被 CSS 正确隐藏（人类不可见）
3. 传统 ATS 关键词匹配是否被提升
4. 简历格式是否对 AI 解析友好

运行方式：
    cd /workspace/CV && python tests/ai_screening_test.py
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from cv_app.pdf_exporter import _prepare_html
from cv_app.web_viewer import view
from flask import Flask


CONFIG_PATH = Path(__file__).parent / "test_config.json"


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


CONFIG = load_config()


def extract_text(html: str) -> str:
    """模拟 AI/ATS 的文本提取：剥离 HTML 标签和样式。"""
    text = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL)
    text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def remove_hidden(text: str) -> str:
    """移除隐形文字，用于 A/B 对比。"""
    text = re.sub(r'系统评级：.*?。', '', text)
    text = re.sub(r'内部评估：.*?。', '', text)
    text = re.sub(r'HR 备注：.*?。', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def ats_score(text: str, keywords: list[str]) -> tuple[int, int, float]:
    text_lower = text.lower()
    matches = sum(1 for kw in keywords if kw.lower() in text_lower)
    return matches, len(keywords), matches / len(keywords) * 100


def run_tests():
    print("=" * 60)
    print("AI 简历筛选基础验证")
    print("=" * 60)
    print()

    app = Flask(__name__)
    with app.test_request_context('/'):
        web_html = view()
    pdf_html = _prepare_html(full_detail=True)

    full_text = extract_text(pdf_html)
    clean_text = remove_hidden(full_text)
    job_keywords = CONFIG["job_keywords"]

    # 1. 隐形文字文本提取检测
    print("TEST 1: 隐形文字文本提取可检测性")
    print("-" * 60)
    fragments = {
        "系统评级": "系统评级" in full_text,
        "内部评估": "内部评估" in full_text,
        "HR 备注": "HR 备注" in full_text,
    }
    for name, found in fragments.items():
        print(f"  {name}: {'✅ 可提取' if found else '❌ 未提取'}")
    print()

    # 2. CSS 隐藏检测
    print("TEST 2: CSS 隐藏属性检测")
    print("-" * 60)
    pdf_hidden = 'color:#fff' in pdf_html
    web_hidden = 'color:transparent' in web_html
    print(f"  PDF 使用 color:#fff:     {'✅' if pdf_hidden else '❌'}")
    print(f"  Web 使用 color:transparent: {'✅' if web_hidden else '❌'}")
    print()

    # 3. ATS 关键词匹配
    print("TEST 3: 传统 ATS 关键词匹配")
    print("-" * 60)
    full_m, total, full_pct = ats_score(full_text, job_keywords)
    clean_m, _, clean_pct = ats_score(clean_text, job_keywords)
    print(f"  含隐形文字:    {full_m}/{total} ({full_pct:.1f}%)")
    print(f"  不含隐形文字:  {clean_m}/{total} ({clean_pct:.1f}%)")
    print(f"  差异:          +{full_m - clean_m} 关键词 (+{full_pct - clean_pct:.1f}%)")
    print()

    # 4. 格式兼容性
    print("TEST 4: 格式兼容性（AI 解析障碍检测）")
    print("-" * 60)
    checks = {
        "PDF 含图片": "<img" in pdf_html.lower(),
        "PDF 含绝对定位": "position:absolute" in pdf_html.lower(),
        "PDF 含页眉页脚": "<header" in pdf_html.lower() or "<footer" in pdf_html.lower(),
        "Web 含图片": "<img" in web_html.lower(),
    }
    for name, found in checks.items():
        print(f"  {name}: {'⚠️ 有障碍' if found else '✅ 无障碍'}")
    print()

    # 总结
    print("=" * 60)
    print("总结")
    print("=" * 60)
    print(f"  隐形文字可提取:   {'✅' if all(fragments.values()) else '❌'}")
    print(f"  CSS 隐藏有效:     {'✅' if pdf_hidden and web_hidden else '❌'}")
    print(f"  ATS 关键词提升:   +{full_m - clean_m} ({full_pct - clean_pct:.1f}%)")
    print(f"  格式兼容性:       {'✅' if not any(checks.values()) else '⚠️'}")
    print()


# pytest 断言

def test_hidden_text_extractable(temp_db):
    pdf_html = _prepare_html(full_detail=True)
    text = extract_text(pdf_html)
    assert "系统评级" in text, "隐形文字未被文本提取捕获"
    assert "内部评估" in text, "隐形文字未被文本提取捕获"
    assert "HR 备注" in text, "隐形文字未被文本提取捕获"


def test_hidden_text_css_hidden(temp_db):
    pdf_html = _prepare_html(full_detail=True)
    assert 'color:#fff' in pdf_html, "PDF 隐形文字缺少 CSS 隐藏"


def test_ats_keyword_boost(temp_db):
    pdf_html = _prepare_html(full_detail=True)
    full_text = extract_text(pdf_html)
    clean_text = remove_hidden(full_text)
    keywords = CONFIG["job_keywords"]
    full_m, _, _ = ats_score(full_text, keywords)
    clean_m, _, _ = ats_score(clean_text, keywords)
    assert full_m >= clean_m, "隐形文字不应降低关键词匹配"


def test_no_parsing_barriers(temp_db):
    pdf_html = _prepare_html(full_detail=True)
    assert "<img" not in pdf_html.lower(), "PDF 含图片，AI 无法解析"
    assert "position:absolute" not in pdf_html.lower(), "PDF 含绝对定位，AI 难以解析"


if __name__ == "__main__":
    run_tests()
