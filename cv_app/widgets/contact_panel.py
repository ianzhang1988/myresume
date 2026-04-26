from textual.widget import Widget
from textual.widgets import Static
from textual.app import ComposeResult
from ..database import get_contacts


class ContactPanel(Widget):
    """Display contact information at the top."""

    DEFAULT_CSS = """
    ContactPanel {
        height: auto;
        max-height: 3;
        padding: 0 1;
    }
    ContactPanel Static {
        height: auto;
        width: 1fr;
        content-align: center middle;
    }
    """

    def compose(self) -> ComposeResult:
        contacts = get_contacts()
        parts = [f"{c.type}: {c.value}" for c in contacts]
        text = "  |  ".join(parts)
        yield Static(text, id="contact_text")
