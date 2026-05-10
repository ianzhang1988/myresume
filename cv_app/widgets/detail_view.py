from textual.widgets import Button, Markdown, Static
from textual.containers import VerticalScroll, Horizontal
from textual.app import ComposeResult
from textual.widget import Widget
from textual.message import Message


class DetailView(Widget):
    """Generic detail view with a back button and markdown content."""

    DEFAULT_CSS = """
    DetailView {
        layout: horizontal;
        height: 1fr;
    }
    DetailView Button {
        width: auto;
        height: auto;
        margin: 0 1 0 0;
        min-width: 3;
    }
    DetailView Static#detail_title {
        height: auto;
        width: 1fr;
        text-style: bold;
        margin-bottom: 1;
    }
    DetailView VerticalScroll {
        width: 1fr;
        height: 1fr;
        border: none;
    }
    DetailView Markdown {
        height: auto;
        border: none;
        padding: 0;
    }
    DetailView Markdown#summary_markdown {
        margin-bottom: 1;
    }
    """

    def __init__(self, title: str = "", summary: str = "", detail_markdown: str = "", **kwargs):
        super().__init__(**kwargs)
        self.title = title
        self.summary = summary
        self.detail_markdown = detail_markdown

    def compose(self) -> ComposeResult:
        yield Button("←", id="back_button", variant="primary")
        with VerticalScroll():
            yield Static(self.title, id="detail_title")
            yield Markdown(self.summary, id="summary_markdown")
            yield Markdown(self.detail_markdown, id="detail_markdown")

    def update_content(self, title: str = "", detail_markdown: str = "", summary: str = ""):
        self.title = title
        self.summary = summary
        self.detail_markdown = detail_markdown
        title_widget = self.query_one("#detail_title", Static)
        summary_widget = self.query_one("#summary_markdown", Markdown)
        detail_widget = self.query_one("#detail_markdown", Markdown)
        title_widget.update(title)
        summary_widget.update(summary)
        detail_widget.update(detail_markdown)
        if summary:
            summary_widget.display = True
        else:
            summary_widget.display = False
        if title:
            title_widget.display = True
        else:
            title_widget.display = False

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back_button":
            self.post_message(self.BackPressed())

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.post_message(self.BackPressed())

    class BackPressed(Message):
        """Message sent when back button is pressed."""
        pass
