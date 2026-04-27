from dataclasses import dataclass
from typing import Optional


@dataclass
class Contact:
    id: int
    type: str
    value: str
    sort_order: int
    category: str = "main"  # 'main' or 'link'


@dataclass
class Intro:
    id: int
    section_type: str  # 'basic' or 'skills'
    content: str
    sort_order: int


@dataclass
class Experience:
    id: int
    period: str
    company: str
    summary: str
    detail_markdown: str
    sort_order: int


@dataclass
class OtherInfo:
    id: int
    title: str
    summary: str
    detail_markdown: str
    sort_order: int
