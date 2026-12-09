"""Tests for ClickableDataTable single-click selection and detail navigation via mouse.

pytest-asyncio is not installed, so each test wraps an async pilot scenario
with asyncio.run().
"""

import asyncio

from textual.app import App, ComposeResult
from textual.widgets import ContentSwitcher

from cv_app.widgets.clickable_table import ClickableDataTable
from cv_app.widgets.experience_panel import ExperiencePanel


class _TableApp(App):
    """Minimal app hosting a ClickableDataTable, counting RowSelected messages."""

    def __init__(self):
        super().__init__()
        self.selected_count = 0

    def compose(self) -> ComposeResult:
        table = ClickableDataTable(id="table", cursor_type="row")
        table.add_columns("Alpha", "Beta")
        table.add_row("aaaa", "bbbb")
        table.add_row("cccc", "dddd")
        yield table

    def on_data_table_row_selected(self, event: ClickableDataTable.RowSelected) -> None:
        self.selected_count += 1


def test_click_non_cursor_row_emits_selected_once():
    """D1-a: clicking a row that is not under the cursor emits RowSelected exactly once."""

    async def main():
        app = _TableApp()
        async with app.run_test() as pilot:
            # Header occupies y=0 inside the table; data row 1 is at y=2.
            await pilot.click("#table", offset=(2, 2))
            await pilot.pause()
            assert app.selected_count == 1

    asyncio.run(main())


def test_click_cursor_row_emits_selected_once():
    """D1-b: clicking the row already under the cursor emits RowSelected exactly once."""

    async def main():
        app = _TableApp()
        async with app.run_test() as pilot:
            # Initial cursor is on row 0, which sits at y=1 (below the header).
            await pilot.click("#table", offset=(2, 1))
            await pilot.pause()
            assert app.selected_count == 1

    asyncio.run(main())


class _ExpPanelApp(App):
    def compose(self) -> ComposeResult:
        yield ExperiencePanel()


def test_esc_returns_to_table_after_mouse_opens_detail(temp_db):
    """D2: after opening detail via mouse click, Esc switches back to the table."""

    async def main():
        app = _ExpPanelApp()
        async with app.run_test() as pilot:
            await pilot.click("#exp_table", offset=(5, 1))
            await pilot.pause()
            switcher = app.query_one("#exp_switcher", ContentSwitcher)
            assert switcher.current == "exp_detail"
            await pilot.press("escape")
            await pilot.pause()
            assert switcher.current == "exp_table"

    asyncio.run(main())


def test_focus_moves_to_back_button_after_mouse_opens_detail(temp_db):
    """D2: opening detail via mouse moves focus to the back button (so Esc works)."""

    async def main():
        app = _ExpPanelApp()
        async with app.run_test() as pilot:
            await pilot.click("#exp_table", offset=(5, 1))
            await pilot.pause()
            assert app.focused is not None
            assert app.focused.id == "back_button"

    asyncio.run(main())
