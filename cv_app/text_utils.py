"""Shared text helpers used by both PDF and web rendering."""


def strip_duplicate_heading(detail_markdown: str, title: str) -> str:
    """Remove the first markdown heading if it exactly matches the title."""
    lines = detail_markdown.split("\n")
    if not lines:
        return detail_markdown
    first = lines[0].strip()
    for prefix in ("# ", "## ", "### "):
        if first == prefix + title:
            return "\n".join(lines[1:]).strip()
    return detail_markdown
