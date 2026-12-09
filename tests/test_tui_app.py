"""Tests for TUI app-level behaviors: detail back button, contact filtering, empty DB startup.

pytest-asyncio is not installed, so each test wraps an async pilot scenario
with asyncio.run().
"""

import asyncio
import sqlite3

from textual.app import App, ComposeResult
from textual.widgets import ContentSwitcher, Static

from cv_app.app import CVApp
from cv_app.widgets.contact_panel import ContactPanel
from cv_app.widgets.experience_panel import ExperiencePanel
from cv_app.widgets.clickable_table import ClickableDataTable


class _ExpPanelApp(App):
    """Minimal app hosting an ExperiencePanel."""

    def compose(self) -> ComposeResult:
        yield ExperiencePanel()


def test_click_row_shows_detail_and_back_button_returns(temp_db):
    """D2: clicking a row opens the detail view; clicking the Back button returns to the table.

    拦住：Back 按钮点击路径（Button.Pressed -> BackPressed -> 切回表格）无覆盖——
    现有用例只测了 Esc 返回。
    """

    async def main():
        app = _ExpPanelApp()
        async with app.run_test() as pilot:
            await pilot.click("#exp_table", offset=(5, 1))
            await pilot.pause()
            switcher = app.query_one("#exp_switcher", ContentSwitcher)
            assert switcher.current == "exp_detail"
            await pilot.click("#back_button")
            await pilot.pause()
            assert switcher.current == "exp_table"

    asyncio.run(main())


class _ContactPanelApp(App):
    """Minimal app hosting a ContactPanel."""

    def compose(self) -> ComposeResult:
        yield ContactPanel()


def test_contact_panel_hides_phone_and_shows_others(temp_db):
    """D10: the contact panel hides Phone entries but shows name, email and links.

    拦住：ContactPanel 的 main/link/Phone 分流逻辑零覆盖；D10「TUI 刻意隐藏
    手机号（防爬虫）」决策无回归网——若有人误删 Phone 分支的 continue，
    本用例会红。
    """
    # temp_db 已 seed Name/Email/GitHub；追加一条 Phone（main 类）联系人
    conn = sqlite3.connect(temp_db)
    conn.execute(
        "INSERT INTO contact (type, value, sort_order, category) VALUES (?, ?, ?, ?)",
        ("Phone", "13800000000", 3, "main"),
    )
    conn.commit()
    conn.close()

    async def main():
        app = _ContactPanelApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            name_text = app.query_one("#name_text", Static).content
            contact_text = app.query_one("#contact_text", Static).content
            website_text = app.query_one("#website_text", Static).content

            # D10：手机号在 TUI 端刻意隐藏
            assert "13800000000" not in name_text
            assert "13800000000" not in contact_text
            assert "13800000000" not in website_text
            # 其余联系人正常显示
            assert "Test User" in name_text
            assert "test@example.com" in contact_text
            assert "https://github.com/testuser" in website_text

    asyncio.run(main())


def test_empty_db_app_mounts_without_crash(temp_db):
    """Empty database: the full CVApp mounts without crashing and tables have 0 rows.

    拦住：空库启动崩溃——panels 在 compose 时直查 DB，若对空结果集没有
    防御（如索引越界、None 解包），首次启动（尚未 init/seed）即崩。
    """
    # 清空 4 张表，模拟空库
    conn = sqlite3.connect(temp_db)
    for table in ("contact", "intro", "experience", "other_info"):
        conn.execute(f"DELETE FROM {table}")
    conn.commit()
    conn.close()

    async def main():
        app = CVApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            exp_table = app.query_one("#exp_table", ClickableDataTable)
            other_table = app.query_one("#other_table", ClickableDataTable)
            assert exp_table.row_count == 0
            assert other_table.row_count == 0
            # 空表上的键盘交互不应抛异常
            await pilot.press("escape")
            await pilot.press("enter")
            await pilot.pause()

    asyncio.run(main())
