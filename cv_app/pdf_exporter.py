import io
import os
import tempfile
import markdown as md_lib
import pymupdf as fitz
from jinja2 import Template
from .database import get_contacts, get_intros, get_experiences, get_other_infos
from .models import RenderedExperience, RenderedOtherInfo
from .text_utils import strip_duplicate_heading as _strip_duplicate_heading


PDF_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>Resume</title>
  <style>
    body {
      font-family: "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei",
                   "Microsoft YaHei", "PingFang SC", sans-serif;
      font-size: 10.5pt;
      line-height: 1.55;
      color: #333;
      margin: 0;
      padding: 0;
    }
    .resume-name {
      font-size: 22pt;
      text-align: center;
      margin: 0 0 8pt;
      color: #222;
      font-weight: 600;
    }
    h1 {
      font-size: 13pt;
      margin: 10pt 0 5pt;
      color: #222;
      font-weight: 600;
    }
    h2 {
      font-size: 12pt;
      border-bottom: 1pt solid #ddd;
      padding-bottom: 3pt;
      margin: 10pt 0 5pt;
      color: #333;
      font-weight: 600;
    }
    h3 {
      font-size: 11pt;
      margin: 8pt 0 4pt;
      color: #444;
      font-weight: 600;
    }
    h4 {
      font-size: 10.5pt;
      margin: 6pt 0 3pt;
      color: #555;
      font-weight: 600;
    }
    .contact-bar {
      font-size: 9.5pt;
      color: #555;
      margin-bottom: 2pt;
    }
    .website-bar {
      font-size: 9.5pt;
      color: #555;
      margin-bottom: 2pt;
    }
    .item {
      margin-bottom: 10pt;
      padding-bottom: 8pt;
      border-bottom: 0.5pt solid #eee;
    }
    .item:last-child {
      border-bottom: none;
      margin-bottom: 0;
      padding-bottom: 0;
    }
    .item-header {
      font-weight: 600;
      font-size: 10.5pt;
      color: #222;
    }
    .item-summary {
      font-size: 10pt;
      color: #666;
      margin-top: 2pt;
    }
    .item-summary p {
      margin: 2pt 0 4pt 0;
    }
    .item-summary ul, .item-summary ol {
      margin: 2pt 0;
      padding-left: 16pt;
    }
    .item-summary li {
      margin-bottom: 1pt;
    }
    /* 注意：不要给跨页容器加 padding——MuPDF Story 对带 padding 的跨页盒子
       会提前判定 more=False，直接截断后续全部内容（2026-12 实测踩坑） */
    .item-detail {
      font-size: 10pt;
      color: #444;
      margin-top: 6pt;
      background: #f7f8fa;
      border-radius: 3pt;
    }
    ul, ol {
      margin: 4pt 0;
      padding-left: 18pt;
    }
    li {
      margin-bottom: 2pt;
    }
    p {
      margin: 4pt 0;
    }
    code {
      background: #f0f0f0;
      padding: 1pt 3pt;
      border-radius: 2pt;
      font-family: Consolas, "Liberation Mono", monospace;
      font-size: 9.5pt;
    }
    pre {
      background: #f4f4f4;
      padding: 6pt;
      border-radius: 3pt;
      overflow-x: auto;
      font-size: 9pt;
    }
    blockquote {
      margin: 6pt 0;
      padding-left: 10pt;
      border-left: 3pt solid #ddd;
      color: #666;
    }
    a {
      color: #333;
      text-decoration: none;
    }
  </style>
</head>
<body>
  <div class="resume-name">{{ name }}</div>
  {% if main_contacts %}
  <div class="contact-bar">
    {% for c in main_contacts %}
      <strong>{{ c.type }}</strong>: {{ c.value }}{% if not loop.last %} | {% endif %}
    {% endfor %}
  </div>
  {% endif %}
  {% if website %}
  <div class="website-bar"><strong>{{ website.type }}</strong>: {{ website.value }}</div>
  {% endif %}

  {% if basic_html %}
  <h2>Summary</h2>
  {{ basic_html | safe }}
  {% endif %}
  {% if skills_html %}
  <h2>Skills</h2>
  {{ skills_html | safe }}
  {% endif %}

  {% if experiences %}
  <h2>Work Experience</h2>
  {% for exp in experiences %}
  <div class="item">
    <div class="item-header">{{ exp.period }} — {{ exp.company }}{% if exp.position %} · {{ exp.position }}{% endif %}</div>
    <div class="item-summary">{{ exp.summary_html | safe }}</div>
    {% if full_detail %}
    <div class="item-detail">{{ exp.detail_html | safe }}</div>
    {% endif %}
  </div>
  {% endfor %}
  {% endif %}

  {% if others %}
  <h2>Other Information</h2>
  {% for item in others %}
  <div class="item">
    <div class="item-header">{{ item.title }}</div>
    <div class="item-summary">{{ item.summary_html | safe }}</div>
    {% if full_detail %}
    <div class="item-detail">{{ item.detail_html | safe }}</div>
    {% endif %}
  </div>
  {% endfor %}
  {% endif %}
</body>
</html>
"""


def _prepare_html(full_detail: bool = False, variant_id=None) -> str:
    """Fetch resume data, render markdown to HTML, and return the complete HTML string.

    variant_id=None 导出 master；传入 variant id 则导出该变体快照。
    """
    contacts = get_contacts()
    intros = get_intros(variant_id=variant_id)
    experiences = get_experiences(variant_id=variant_id)
    others = get_other_infos(variant_id=variant_id)

    # Split contacts
    name = ""
    main_contacts = []
    website = None
    for c in contacts:
        if c.type == "Name":
            name = c.value
        elif getattr(c, "category", "main") == "link":
            website = c
        else:
            main_contacts.append(c)

    # Render intros
    basic_html = ""
    skills_html = ""
    for intro in intros:
        rendered = md_lib.markdown(intro.content)
        if intro.section_type == "basic":
            basic_html = rendered
        elif intro.section_type == "skills":
            skills_html = rendered

    # Render experience details (deduplicate title heading)
    rendered_experiences = [
        RenderedExperience(
            id=exp.id,
            period=exp.period,
            company=exp.company,
            position=exp.position,
            summary_html=md_lib.markdown(exp.summary),
            detail_html=md_lib.markdown(_strip_duplicate_heading(exp.detail_markdown, exp.company)),
            sort_order=exp.sort_order,
        )
        for exp in experiences
    ]

    # Render other info details (deduplicate title heading)
    rendered_others = [
        RenderedOtherInfo(
            id=item.id,
            title=item.title,
            summary_html=md_lib.markdown(item.summary),
            detail_html=md_lib.markdown(_strip_duplicate_heading(item.detail_markdown, item.title)),
            sort_order=item.sort_order,
        )
        for item in others
    ]

    template = Template(PDF_TEMPLATE, autoescape=True)
    return template.render(
        name=name,
        main_contacts=main_contacts,
        website=website,
        basic_html=basic_html,
        skills_html=skills_html,
        experiences=rendered_experiences,
        others=rendered_others,
        full_detail=full_detail,
    )


def _build_story(full_detail: bool = False, variant_id=None):
    """构建 PyMuPDF Story 与页面回调，供文件导出和内存流导出复用。"""
    html = _prepare_html(full_detail=full_detail, variant_id=variant_id)
    story = fitz.Story(html=html)

    mediabox = fitz.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)

    def rectfn(rect_num, filled):
        return mediabox, where, fitz.Matrix(1, 1)

    return story, rectfn


def render_pdf_bytes(full_detail: bool = False, variant_id=None) -> bytes:
    """在内存中渲染 PDF 并返回字节串（供 Web 下载，无需落盘临时文件）。"""
    story, rectfn = _build_story(full_detail=full_detail, variant_id=variant_id)
    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    try:
        story.write(writer, rectfn)
    finally:
        writer.close()
    return buf.getvalue()


def export_pdf(output_path: str, full_detail: bool = False, variant_id=None) -> None:
    """Export resume to PDF using PyMuPDF Story API."""
    story, rectfn = _build_story(full_detail=full_detail, variant_id=variant_id)

    # 原子写：先写同目录临时文件，全部成功后再 os.replace 替换目标，
    # 避免中途异常留下残缺 PDF（或覆盖掉上一份好文件）
    out_dir = os.path.dirname(os.path.abspath(output_path))
    fd, tmp_path = tempfile.mkstemp(suffix=".pdf", dir=out_dir)
    os.close(fd)
    try:
        writer = fitz.DocumentWriter(tmp_path)
        try:
            story.write(writer, rectfn)
        finally:
            writer.close()
        os.replace(tmp_path, output_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
