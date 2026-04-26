from textual.widgets import DataTable
from textual import events


class ClickableDataTable(DataTable):
    """DataTable that emits RowSelected on single click only when clicking a valid data row."""

    async def _on_click(self, event: events.Click) -> None:
        await super()._on_click(event)
        if self.cursor_type == "row" and len(self._data) > 0:
            meta = event.style.meta
            row_index = meta.get("row", -1)
            out_of_bounds = meta.get("out_of_bounds", False)
            if not out_of_bounds and 0 <= row_index < len(self.rows):
                self._post_selected_message()
