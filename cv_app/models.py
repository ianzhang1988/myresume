from dataclasses import dataclass
from typing import Optional


@dataclass
class Contact:
    type: str
    value: str
    sort_order: int
    category: str = "main"  # 'main' or 'link'
    id: Optional[int] = None  # 数据库 AUTOINCREMENT，写入 DAO 时可省略


@dataclass
class Intro:
    section_type: str  # 'basic' or 'skills'
    content: str
    sort_order: int
    id: Optional[int] = None  # 数据库 AUTOINCREMENT，写入 DAO 时可省略


@dataclass
class Experience:
    period: str
    company: str
    summary: str
    detail_markdown: str
    sort_order: int
    position: str = ""  # 职位，旧数据可为空
    id: Optional[int] = None  # 数据库 AUTOINCREMENT，写入 DAO 时可省略


@dataclass
class OtherInfo:
    title: str
    summary: str
    detail_markdown: str
    sort_order: int
    id: Optional[int] = None  # 数据库 AUTOINCREMENT，写入 DAO 时可省略


@dataclass
class RenderedExperience:
    """ViewModel for Experience with pre-rendered HTML."""
    id: int
    period: str
    company: str
    position: str
    summary_html: str
    detail_html: str
    sort_order: int


@dataclass
class RenderedOtherInfo:
    """ViewModel for OtherInfo with pre-rendered HTML."""
    id: int
    title: str
    summary_html: str
    detail_html: str
    sort_order: int
