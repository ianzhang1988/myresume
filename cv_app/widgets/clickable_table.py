from textual.widgets import DataTable
from textual import events


class ClickableDataTable(DataTable):
    """DataTable that emits RowSelected on every single click."""

    async def _on_click(self, event: events.Click) -> None:
        await super()._on_click(event)
        if self.cursor_type == "row" and len(self._data) > 0:
            self._post_selected_message()
