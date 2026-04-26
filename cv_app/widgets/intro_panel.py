from textual.widget import Widget
from textual.widgets import Markdown
from textual.containers import Horizontal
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
    IntroPanel Markdown {
        width: 1fr;
        height: 1fr;
        border: solid $primary-darken-2;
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
            yield Markdown(basic_content, id="intro_basic")
            yield Markdown(skills_content, id="intro_skills")
