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
        max-height: 7;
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
        content-align: left middle;
        color: $text-muted;
    }
    ContactPanel Static#website_text {
        height: auto;
        width: 1fr;
        content-align: left middle;
        color: $text-muted;
    }
    """

    def compose(self) -> ComposeResult:
        contacts = get_contacts()
        name = ""
        main_parts = []
        website = ""
        for c in contacts:
            if c.type == "Name":
                name = c.value
            elif c.category == "link":
                website = f"{c.type}: {c.value}"
            elif c.type == "Phone":
                continue  # 刻意隐藏电话号码（防爬虫抓取），见 DECISIONS.md D10；PDF 端正常显示
            else:
                main_parts.append(f"{c.type}: {c.value}")
        yield Static(name, id="name_text")
        yield Static("  |  ".join(main_parts), id="contact_text")
        if website:
            yield Static(website, id="website_text")
