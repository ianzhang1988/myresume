from textual.widget import Widget
from textual.widgets import Markdown
from textual.containers import Horizontal, VerticalScroll
from textual.app import ComposeResult
from ..database import get_intros


class IntroPanel(Widget):
    """Introduction panel split horizontally into basic and skills."""

    DEFAULT_CSS = """
    IntroPanel {
        layout: vertical;
        height: 1fr;
    }
    IntroPanel Horizontal {
        height: 1fr;
    }
    IntroPanel VerticalScroll {
        width: 1fr;
        height: 1fr;
        border: solid $primary-darken-2;
    }
    IntroPanel Markdown {
        width: 1fr;
        height: auto;
        padding: 0 1;
    }
    """

    def compose(self) -> ComposeResult:
        intros = get_intros()
        basic_content = ""
        skills_content = ""
        for intro in intros:
            if intro.section_type == "basic":
                basic_content = intro.content
            elif intro.section_type == "skills":
                skills_content = intro.content

        with Horizontal():
            with VerticalScroll():
                yield Markdown(basic_content, id="intro_basic")
            with VerticalScroll():
                yield Markdown(skills_content, id="intro_skills")
