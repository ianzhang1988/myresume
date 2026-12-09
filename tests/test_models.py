"""Tests for cv_app.models dataclasses（仅保留有判别力的默认值契约用例）。"""

from cv_app.models import Contact


def test_contact_defaults():
    """id 默认 None（数据库 AUTOINCREMENT 生成），category 默认 'main'。"""
    c = Contact(type="Name", value="Alice", sort_order=0)
    assert c.id is None
    assert c.category == "main"
