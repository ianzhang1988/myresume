from textual.widget import Widget
from textual.widgets import Markdown, Static
from textual.containers import Vertical
from textual.widgets import ContentSwitcher
from textual.app import ComposeResult
from ..database import get_experiences
from ..models import Experience
from .detail_view import DetailView
from .clickable_table import ClickableDataTable


class ExperiencePanel(Widget):
    """Work experience list with inplace detail view."""

    DEFAULT_CSS = """
    ExperiencePanel {
        height: 1fr;
        border: solid $primary;
        padding: 0 1;
    }
    ExperiencePanel Static#exp_hint {
        height: auto;
        color: $text-muted;
        text-style: italic;
        padding: 0 1 1 1;
    }
    ExperiencePanel ClickableDataTable {
        height: 1fr;
        border: none;
    }
    ExperiencePanel ContentSwitcher {
        height: 1fr;
    }
    ExperiencePanel Markdown {
        height: 1fr;
        border: none;
        padding: 0;
    }
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.experiences: list[Experience] = []
        self.row_key_to_id: dict = {}

    def compose(self) -> ComposeResult:
        self.experiences = get_experiences()
        yield Static("单击行查看详情", id="exp_hint")
        table = ClickableDataTable(id="exp_table", cursor_type="row")
        table.add_columns("Time", "Company", "Summary")
        for exp in self.experiences:
            row_key = table.add_row(exp.period, exp.company, exp.summary)
            self.row_key_to_id[row_key] = exp.id

        detail = DetailView(id="exp_detail")

        with ContentSwitcher(initial="exp_table", id="exp_switcher"):
            yield table
            yield detail

    def on_data_table_row_selected(self, event: ClickableDataTable.RowSelected) -> None:
        row_key = event.row_key
        exp_id = self.row_key_to_id.get(row_key)
        if exp_id is None:
            return
        exp = next((e for e in self.experiences if e.id == exp_id), None)
        if exp is None:
            return
        detail = self.query_one("#exp_detail", DetailView)
        detail.update_content(exp.detail_markdown)
        switcher = self.query_one("#exp_switcher", ContentSwitcher)
        switcher.current = "exp_detail"

    def on_detail_view_back_pressed(self, event: DetailView.BackPressed) -> None:
        switcher = self.query_one("#exp_switcher", ContentSwitcher)
        switcher.current = "exp_table"
