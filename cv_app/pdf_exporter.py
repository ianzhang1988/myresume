import os
import re
import markdown as md_lib
from fpdf import FPDF
from .database import get_contacts, get_intros, get_experiences, get_other_infos

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")


def _clean_html_for_fpdf(html: str) -> str:
    """Clean markdown-generated HTML to be fpdf2-compatible."""
    # Replace code blocks with styled paragraphs
    html = re.sub(
        r'<pre><code>(.*?)</code></pre>',
        r'<p><font face="Courier" size="9">\1</font></p>',
        html,
        flags=re.DOTALL,
    )
    # Replace inline code
    html = re.sub(
        r'<code>(.*?)</code>',
        r'<font face="Courier" size="9">\1</font>',
        html,
    )
    # Remove blockquotes wrappers (fpdf2 doesn't support them well)
    html = html.replace("<blockquote>", '<p><font color="#555555">')
    html = html.replace("</blockquote>", "</font></p>")
    return html


def _render_markdown(md_text: str) -> str:
    return _clean_html_for_fpdf(md_lib.markdown(md_text))


class _ResumePDF(FPDF):
    def header(self):
        self.set_font("NotoSansSC", "B", 16)
        self.cell(0, 10, "Resume", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)


def export_pdf(output_path: str, full_detail: bool = False) -> None:
    contacts = get_contacts()
    intros = get_intros()
    experiences = get_experiences()
    others = get_other_infos()

    pdf = _ResumePDF()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Register fonts
    pdf.add_font("NotoSansSC", "", os.path.join(FONT_DIR, "NotoSansSC-Regular.otf"))
    pdf.add_font("NotoSansSC", "B", os.path.join(FONT_DIR, "NotoSansSC-Bold.otf"))
    pdf.add_font("NotoSansSC", "I", os.path.join(FONT_DIR, "NotoSansSC-Regular.otf"))
    pdf.add_font("NotoSansSC", "BI", os.path.join(FONT_DIR, "NotoSansSC-Bold.otf"))

    pdf.add_page()
    pdf.set_font("NotoSansSC", "", 10)

    # Contact
    contact_parts = [f"{c.type}: {c.value}" for c in contacts]
    contact_text = "  |  ".join(contact_parts)
    pdf.set_font("NotoSansSC", "", 10)
    pdf.cell(0, 6, contact_text, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Intro
    basic_html = ""
    skills_html = ""
    for intro in intros:
        rendered = _render_markdown(intro.content)
        if intro.section_type == "basic":
            basic_html = rendered
        elif intro.section_type == "skills":
            skills_html = rendered

    pdf.set_font("NotoSansSC", "B", 12)
    pdf.cell(0, 8, "Introduction", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("NotoSansSC", "", 10)

    if basic_html:
        pdf.set_font("NotoSansSC", "B", 11)
        pdf.cell(0, 6, "Basic", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("NotoSansSC", "", 10)
        pdf.write_html(basic_html)
        pdf.ln(2)

    if skills_html:
        pdf.set_font("NotoSansSC", "B", 11)
        pdf.cell(0, 6, "Skills", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("NotoSansSC", "", 10)
        pdf.write_html(skills_html)
        pdf.ln(2)

    pdf.ln(4)

    # Experience
    pdf.set_font("NotoSansSC", "B", 12)
    pdf.cell(0, 8, "Work Experience", new_x="LMARGIN", new_y="NEXT")
    for exp in experiences:
        pdf.set_font("NotoSansSC", "B", 10)
        pdf.cell(0, 6, f"{exp.period} — {exp.company}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("NotoSansSC", "", 10)
        pdf.cell(0, 5, exp.summary, new_x="LMARGIN", new_y="NEXT")
        if full_detail:
            detail = _render_markdown(exp.detail_markdown)
            pdf.write_html(detail)
            pdf.ln(2)
        pdf.ln(2)

    pdf.ln(2)

    # Other info
    pdf.set_font("NotoSansSC", "B", 12)
    pdf.cell(0, 8, "Other Information", new_x="LMARGIN", new_y="NEXT")
    for item in others:
        pdf.set_font("NotoSansSC", "B", 10)
        pdf.cell(0, 6, item.title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("NotoSansSC", "", 10)
        pdf.cell(0, 5, item.summary, new_x="LMARGIN", new_y="NEXT")
        if full_detail:
            detail = _render_markdown(item.detail_markdown)
            pdf.write_html(detail)
            pdf.ln(2)
        pdf.ln(2)

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    pdf.output(output_path)
