from textual.widget import Widget
from textual.widgets import Button, ContentSwitcher
from textual.app import ComposeResult
from ..database import get_other_infos
from ..models import OtherInfo
from .detail_view import DetailView
from .clickable_table import ClickableDataTable


class OtherPanel(Widget):
    """Other information list with inplace detail view."""

    DEFAULT_CSS = """
    OtherPanel {
        height: 1fr;
        border: solid $primary;
        padding: 0 1;
    }
    OtherPanel ContentSwitcher {
        height: 1fr;
    }
    OtherPanel ClickableDataTable {
        height: 1fr;
        border: none;
    }
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.others: list[OtherInfo] = []
        self.row_key_to_id: dict = {}

    def compose(self) -> ComposeResult:
        self.others = get_other_infos()
        table = ClickableDataTable(id="other_table", cursor_type="row")
        table.add_columns("Title", "Summary")
        for item in self.others:
            row_key = table.add_row(item.title, item.summary)
            self.row_key_to_id[row_key] = item.id

        detail = DetailView(id="other_detail")

        with ContentSwitcher(initial="other_table", id="other_switcher"):
            yield table
            yield detail

    def on_data_table_row_selected(self, event: ClickableDataTable.RowSelected) -> None:
        row_key = event.row_key
        item_id = self.row_key_to_id.get(row_key)
        if item_id is None:
            return
        item = next((o for o in self.others if o.id == item_id), None)
        if item is None:
            return
        detail = self.query_one("#other_detail", DetailView)
        detail.update_content(title=item.title, detail_markdown=item.detail_markdown, summary=item.summary)
        switcher = self.query_one("#other_switcher", ContentSwitcher)
        switcher.current = "other_detail"
        # 鼠标点击进入详情后原焦点表格被隐藏，把焦点交给返回按钮，
        # 否则 Esc 无人接收（Esc 未绑定在 Button 上会冒泡到 DetailView.on_key）
        detail.query_one("#back_button", Button).focus()

    def on_detail_view_back_pressed(self, event: DetailView.BackPressed) -> None:
        switcher = self.query_one("#other_switcher", ContentSwitcher)
        switcher.current = "other_table"
        # 切回表格后把焦点还给表格
        self.query_one("#other_table", ClickableDataTable).focus()
