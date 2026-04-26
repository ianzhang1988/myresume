from textual.app import App, ComposeResult
from textual.containers import Vertical
from .widgets.contact_panel import ContactPanel
from .widgets.intro_panel import IntroPanel
from .widgets.experience_panel import ExperiencePanel
from .widgets.other_panel import OtherPanel


class CVApp(App):
    """Main Textual application for CV display."""

    CSS = """
    Screen {
        layout: vertical;
    }
    #section1 {
        height: 1fr;
        layout: vertical;
    }
    #section2 {
        height: 2fr;
    }
    #section3 {
        height: 1fr;
    }
    """

    def compose(self) -> ComposeResult:
        with Vertical(id="section1"):
            yield ContactPanel()
            yield IntroPanel()
        yield ExperiencePanel(id="section2")
        yield OtherPanel(id="section3")
