import os
import re
from fpdf import FPDF
from .database import get_contacts, get_intros, get_experiences, get_other_infos

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")


def _strip_inline_md(text: str) -> str:
    """Remove markdown inline formatting markers for plain text output."""
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"`(.*?)`", r"\1", text)
    text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)
    return text


class ResumePDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=15)
        self.add_font("NotoSansSC", "", os.path.join(FONT_DIR, "NotoSansSC-Regular.otf"))
        self.add_font("NotoSansSC", "B", os.path.join(FONT_DIR, "NotoSansSC-Bold.otf"))
        self.add_font("NotoSansSC", "I", os.path.join(FONT_DIR, "NotoSansSC-Regular.otf"))
        self.add_font("NotoSansSC", "BI", os.path.join(FONT_DIR, "NotoSansSC-Bold.otf"))

    def draw_markdown(self, md_text: str, base_size: int = 10) -> None:
        """Render markdown text using multi_cell with structural formatting only."""
        lines = md_text.split("\n")
        for line in lines:
            stripped = line.strip()
            if not stripped:
                self.ln(2)
                continue

            if stripped.startswith("# "):
                text = _strip_inline_md(stripped[2:])
                self.set_font("NotoSansSC", "B", base_size + 4)
                self.multi_cell(0, 8, text)
                self.ln(1)
            elif stripped.startswith("## "):
                text = _strip_inline_md(stripped[3:])
                self.set_font("NotoSansSC", "B", base_size + 2)
                self.multi_cell(0, 7, text)
                self.ln(1)
            elif stripped.startswith("### "):
                text = _strip_inline_md(stripped[4:])
                self.set_font("NotoSansSC", "B", base_size + 1)
                self.multi_cell(0, 6, text)
                self.ln(1)
            elif stripped.startswith("- ") or stripped.startswith("* "):
                text = _strip_inline_md(stripped[2:])
                self.set_font("NotoSansSC", "", base_size)
                self.set_x(self.l_margin + 5)
                self.multi_cell(0, 5, "• " + text)
            else:
                text = _strip_inline_md(stripped)
                self.set_font("NotoSansSC", "", base_size)
                self.multi_cell(0, 5, text)
                self.ln(1)


def export_pdf(output_path: str, full_detail: bool = False) -> None:
    contacts = get_contacts()
    intros = get_intros()
    experiences = get_experiences()
    others = get_other_infos()

    pdf = ResumePDF()
    pdf.add_page()

    # Extract name and other contacts
    name = ""
    main_parts = []
    website = ""
    for c in contacts:
        if c.type == "Name":
            name = c.value
        elif c.type == "访问本简历":
            website = f"{c.type}: {c.value}"
        else:
            main_parts.append(f"{c.type}: {c.value}")

    # Name header
    pdf.set_font("NotoSansSC", "B", 18)
    pdf.cell(0, 10, name, align="C", new_x="LMARGIN", new_y="NEXT")

    # Contacts (left aligned)
    pdf.set_font("NotoSansSC", "", 10)
    pdf.cell(0, 6, "  |  ".join(main_parts), align="L", new_x="LMARGIN", new_y="NEXT")
    if website:
        pdf.cell(0, 6, website, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Intro
    basic_md = ""
    skills_md = ""
    for intro in intros:
        if intro.section_type == "basic":
            basic_md = intro.content
        elif intro.section_type == "skills":
            skills_md = intro.content

    pdf.set_font("NotoSansSC", "B", 12)
    pdf.cell(0, 8, "Introduction", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    if basic_md:
        pdf.draw_markdown(basic_md)
        pdf.ln(2)
    if skills_md:
        pdf.draw_markdown(skills_md)
        pdf.ln(2)

    pdf.ln(3)

    # Experience
    pdf.set_font("NotoSansSC", "B", 12)
    pdf.cell(0, 8, "Work Experience", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    for exp in experiences:
        pdf.set_font("NotoSansSC", "B", 10)
        pdf.cell(0, 6, f"{exp.period} — {exp.company}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("NotoSansSC", "", 10)
        pdf.multi_cell(0, 5, exp.summary)
        pdf.ln(1)
        if full_detail:
            pdf.draw_markdown(exp.detail_markdown)
            pdf.ln(2)
        pdf.ln(1)

    pdf.ln(2)

    # Other info
    pdf.set_font("NotoSansSC", "B", 12)
    pdf.cell(0, 8, "Other Information", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    for item in others:
        pdf.set_font("NotoSansSC", "B", 10)
        pdf.cell(0, 6, item.title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("NotoSansSC", "", 10)
        pdf.multi_cell(0, 5, item.summary)
        pdf.ln(1)
        if full_detail:
            pdf.draw_markdown(item.detail_markdown)
            pdf.ln(2)
        pdf.ln(1)

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    pdf.output(output_path)
