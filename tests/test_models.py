"""Tests for cv_app.models dataclasses."""

import pytest
from cv_app.models import Contact, Intro, Experience, OtherInfo


class TestContact:
    def test_contact_dataclass_creation(self):
        c = Contact(id=1, type="Email", value="test@example.com", sort_order=0, category="main")
        assert c.id == 1
        assert c.type == "Email"
        assert c.value == "test@example.com"
        assert c.sort_order == 0
        assert c.category == "main"

    def test_contact_default_category(self):
        c = Contact(id=1, type="Name", value="Alice", sort_order=0)
        assert c.category == "main"

    def test_contact_link_category(self):
        c = Contact(id=2, type="GitHub", value="https://github.com/alice", sort_order=1, category="link")
        assert c.category == "link"

    def test_contact_id_optional(self):
        """id 可省略（数据库 AUTOINCREMENT），默认 None。"""
        c = Contact(type="Email", value="test@example.com", sort_order=0)
        assert c.id is None


class TestIntro:
    def test_intro_basic_creation(self):
        i = Intro(id=1, section_type="basic", content="**Name:** Alice\n**Location:** Beijing", sort_order=0)
        assert i.section_type == "basic"
        assert "Alice" in i.content

    def test_intro_skills_creation(self):
        i = Intro(id=2, section_type="skills", content="- Python\n- Go", sort_order=1)
        assert i.section_type == "skills"


class TestExperience:
    def test_experience_creation(self):
        e = Experience(
            id=1,
            period="2022.03 - 至今",
            company="Example Tech",
            summary="Backend engineer",
            detail_markdown="## Responsibilities\n- API design",
            sort_order=0,
        )
        assert e.company == "Example Tech"
        assert e.period == "2022.03 - 至今"
        assert "API design" in e.detail_markdown


class TestOtherInfo:
    def test_otherinfo_creation(self):
        o = OtherInfo(
            id=1,
            title="Open Source",
            summary="Contributor to Flask",
            detail_markdown="## Projects\n- Flask",
            sort_order=0,
        )
        assert o.title == "Open Source"
        assert o.summary == "Contributor to Flask"
