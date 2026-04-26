from textual.widget import Widget
from textual.widgets import Static
from textual.app import ComposeResult
from ..database import get_contacts


class ContactPanel(Widget):
    """Display name and contact information at the top."""

    DEFAULT_CSS = """
    ContactPanel {
        layout: vertical;
        height: auto;
        max-height: 5;
        padding: 0 1;
    }
    ContactPanel Static#name_text {
        height: auto;
        width: 1fr;
        content-align: center middle;
        text-style: bold;
        color: $text;
    }
    ContactPanel Static#contact_text {
        height: auto;
        width: 1fr;
        content-align: center middle;
        color: $text-muted;
    }
    """

    def compose(self) -> ComposeResult:
        contacts = get_contacts()
        name = ""
        parts = []
        for c in contacts:
            if c.type == "Name":
                name = c.value
            else:
                parts.append(f"{c.type}: {c.value}")
        contact_text = "  |  ".join(parts)
        yield Static(name, id="name_text")
        yield Static(contact_text, id="contact_text")
