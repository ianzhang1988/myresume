import os
import markdown as md_lib
from flask import Flask, render_template_string
from .database import get_contacts, get_intros, get_experiences, get_other_infos
from .models import RenderedExperience, RenderedOtherInfo
from .text_utils import strip_duplicate_heading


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

_TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")


def _load_template(name: str) -> str:
    with open(os.path.join(_TEMPLATE_DIR, name), encoding="utf-8") as f:
        return f.read()


@app.route("/")
def view():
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
    intros = get_intros()
    experiences = get_experiences()
    others = get_other_infos()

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
    )


def run_viewer(host="127.0.0.1", port=8080, debug=False):
    app.run(host=host, port=port, debug=debug)
