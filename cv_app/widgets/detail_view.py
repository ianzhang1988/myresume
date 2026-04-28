from textual.widgets import Button, Markdown
from textual.containers import VerticalScroll
from textual.app import ComposeResult
from textual.widget import Widget
from textual.message import Message


class DetailView(Widget):
    """Generic detail view with a back button and markdown content."""

    DEFAULT_CSS = """
    DetailView {
        layout: vertical;
        height: 1fr;
    }
    DetailView Button {
        width: auto;
        margin: 0 0 1 0;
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
    """

    def __init__(self, markdown_content: str = "", **kwargs):
        super().__init__(**kwargs)
        self.markdown_content = markdown_content

    def compose(self) -> ComposeResult:
        yield Button("← Back", id="back_button", variant="primary")
        with VerticalScroll():
            yield Markdown(self.markdown_content, id="detail_markdown")

    def update_content(self, markdown_content: str):
        self.markdown_content = markdown_content
        markdown = self.query_one("#detail_markdown", Markdown)
        markdown.update(markdown_content)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back_button":
            self.post_message(self.BackPressed())

    class BackPressed(Message):
        """Message sent when back button is pressed."""
        pass
