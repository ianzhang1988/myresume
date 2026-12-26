import io
import os
import markdown as md_lib
from flask import Flask, render_template_string, abort, request, send_file
from .database import get_contacts, get_intros, get_experiences, get_other_infos, register_teardown
from .models import RenderedExperience, RenderedOtherInfo
from .pdf_exporter import render_pdf_bytes
from .text_utils import strip_duplicate_heading
from . import variants as variants_service


def _split_name(contacts):
    name = ""
    others = []
    for c in contacts:
        if c.type == "Name":
            name = c.value
        else:
            others.append(c)
    return name, others


app = Flask(__name__)
register_teardown(app)  # 请求级连接：get_db 的 g.db 在请求结束统一关闭

_TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")


def _load_template(name: str) -> str:
    with open(os.path.join(_TEMPLATE_DIR, name), encoding="utf-8") as f:
        return f.read()


def _render(variant_id=None, banner=None):
    """组装简历数据并渲染页面；variant_id=None 渲染 master。"""
    contacts = get_contacts()
    name, contact_others = _split_name(contacts)
    main_contacts = []
    website = None
    for c in contact_others:
        if c.type == "Phone":
            # 与 TUI 端对齐：网页不展示电话号码（防爬虫/隐私）
            continue
        if getattr(c, "category", "main") == "link":
            website = c
        else:
            main_contacts.append(c)
    intros = get_intros(variant_id=variant_id)
    experiences = get_experiences(variant_id=variant_id)
    others = get_other_infos(variant_id=variant_id)

    basic_html = ""
    skills_html = ""
    for intro in intros:
        rendered = md_lib.markdown(intro.content)
        if intro.section_type == "basic":
            basic_html = rendered
        elif intro.section_type == "skills":
            skills_html = rendered

    rendered_experiences = [
        RenderedExperience(
            id=exp.id,
            period=exp.period,
            company=exp.company,
            position=exp.position,
            summary_html=md_lib.markdown(exp.summary),
            detail_html=md_lib.markdown(strip_duplicate_heading(exp.detail_markdown, exp.company)),
            sort_order=exp.sort_order,
        )
        for exp in experiences
    ]

    rendered_others = [
        RenderedOtherInfo(
            id=item.id,
            title=item.title,
            summary_html=md_lib.markdown(item.summary),
            detail_html=md_lib.markdown(strip_duplicate_heading(item.detail_markdown, item.title)),
            sort_order=item.sort_order,
        )
        for item in others
    ]

    return render_template_string(
        _load_template("viewer.html"),
        name=name,
        main_contacts=main_contacts,
        website=website,
        basic_html=basic_html,
        skills_html=skills_html,
        experiences=rendered_experiences,
        others=rendered_others,
        banner=banner,
        variant_id=variant_id,
    )


@app.route("/")
def view():
    """主简历（master），永远不含变体内容。"""
    return _render()


@app.route("/variant/<int:variant_id>")
def view_variant(variant_id):
    """变体直达端点（无导航入口），顶部横幅防看错版本。"""
    try:
        variant = variants_service.get_variant(variant_id)
    except ValueError:
        abort(404)
    parts = [p for p in (variant.get("company"), variant.get("role")) if p]
    banner = f"变体：{variant['name']}"
    if parts:
        banner += f"（{' / '.join(parts)}）"
    return _render(variant_id=variant_id, banner=banner)


def _pdf_response(variant_id=None):
    """导出 PDF 附件：默认简略版（仅摘要），?detail=1 导出详细版。"""
    full_detail = request.args.get("detail") == "1"
    data = render_pdf_bytes(full_detail=full_detail, variant_id=variant_id)
    filename = "resume-detail.pdf" if full_detail else "resume.pdf"
    return send_file(
        io.BytesIO(data),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


@app.route("/pdf")
def download_pdf():
    """下载 master 简历 PDF。"""
    return _pdf_response()


@app.route("/variant/<int:variant_id>/pdf")
def download_variant_pdf(variant_id):
    """下载指定变体快照的 PDF。"""
    try:
        variants_service.get_variant(variant_id)
    except ValueError:
        abort(404)
    return _pdf_response(variant_id=variant_id)


def run_viewer(host="127.0.0.1", port=8080, debug=False):
    app.run(host=host, port=port, debug=debug)
