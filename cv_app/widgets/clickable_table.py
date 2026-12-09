from textual.coordinate import Coordinate
from textual.widgets import DataTable
from textual import events


class ClickableDataTable(DataTable):
    """DataTable that emits RowSelected exactly once per single click on a valid data row."""

    async def _on_click(self, event: events.Click) -> None:
        # Textual dispatches _on_click along the MRO: this handler runs first,
        # then DataTable._on_click runs and posts RowSelected only when the
        # click lands on the row already under the cursor. Move the cursor to
        # the clicked row first so the parent posts exactly one RowSelected.
        if self.cursor_type == "row" and len(self.rows) > 0:
            meta = event.style.meta
            row_index = meta.get("row", -1)
            out_of_bounds = meta.get("out_of_bounds", False)
            if not out_of_bounds and 0 <= row_index < len(self.rows):
                self.cursor_coordinate = Coordinate(row_index, self.cursor_column)
