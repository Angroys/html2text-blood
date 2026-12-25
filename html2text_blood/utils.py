"""The helper functions of html2text, done in Blood."""

from __future__ import annotations

import html.entities

from . import config
from ._native import Table, dump_dict, dump_int, dump_sheet, dump_text, items, limit, read_dict, read_sheet, util

unifiable_n = Table((html.entities.name2codepoint[k], v) for k, v in config.UNIFIABLE.items() if k != "nbsp")

# What the HTML standard makes of references to control characters: the characters of windows-1252.
control_character_replacements = Table(
    (c, ord(bytes([c]).decode("cp1252"))) for c in range(0x80, 0xA0) if c not in (0x81, 0x8D, 0x8F, 0x90, 0x9D)
)


def hn(tag: str) -> int:
    """The level of a heading tag, or 0."""
    return util(12, 0, tag.encode("utf-8", "surrogatepass"))


def dumb_property_dict(style: str) -> dict[str, str]:
    """The CSS properties of a style attribute."""
    return read_dict(items(util(2, 0, style.encode("utf-8", "surrogatepass"))))


def dumb_css_parser(data: str) -> dict[str, dict[str, str]]:
    """The CSS properties of each selector of a style sheet."""
    return read_sheet(items(util(3, 0, data.encode("utf-8", "surrogatepass"))))


def element_style(
    attrs: dict[str, str | None], style_def: dict[str, dict[str, str]], parent_style: dict[str, str]
) -> dict[str, str]:
    """The style of an element: its parent's, then that of its classes, then its own."""
    return read_dict(items(util(4, 0, dump_dict(attrs) + dump_dict(parent_style) + dump_sheet(style_def))))


def google_list_style(style: dict[str, str]) -> str:
    """"ul" or "ol"."""
    return "ul" if util(5, 0, dump_dict(style)) == 1 else "ol"


def google_has_height(style: dict[str, str]) -> bool:
    return bool(util(14, 0, dump_dict(style)))


def google_text_emphasis(style: dict[str, str]) -> list[str]:
    """The values of the properties that can mean emphasis."""
    return list(items(util(15, 0, dump_dict(style))))


def google_fixed_width_font(style: dict[str, str]) -> bool:
    return bool(util(6, 0, dump_dict(style)))


def list_numbering_start(attrs: dict[str, str | None]) -> int:
    """The number before the first one of a list."""
    return int(util(13, limit(), dump_dict(attrs)))


def skipwrap(para: str, wrap_links: bool, wrap_list_items: bool, wrap_tables: bool) -> bool:
    """Whether a paragraph has to stay as it is."""
    if not para:
        raise IndexError("string index out of range")
    flags = bool(wrap_links) | bool(wrap_list_items) << 1 | bool(wrap_tables) << 2
    return bool(util(7, flags, para.encode("utf-8", "surrogatepass")))


def escape_md(text: str) -> str:
    """Escapes what would break the text or the address of a link."""
    return util(0, 0, text.encode("utf-8", "surrogatepass"))


def escape_md_section(text: str, snob: bool = False) -> str:
    """Escapes what Markdown would read as markup; with ``snob`` every such character."""
    return util(1, bool(snob), text.encode("utf-8", "surrogatepass"))


def reformat_table(lines: list[str], right_margin: int) -> list[str]:
    """Pads the cells of a table."""
    lines = list(lines)
    # A cell can hold any character, a line break too: stand-ins mark where the lines end.
    out = util(9, right_margin, b"".join(map(dump_text, lines)))
    return list(items(out))


def pad_tables_in_text(text: str, right_margin: int = 1) -> str:
    """Pads the tables between two lines that hold the marker of ``config``."""
    return util(8, right_margin, dump_text(config.TABLE_MARKER_FOR_PAD) + dump_text(text))


def __getattr__(name):
    if name in ("Dict", "List", "Optional"):
        import typing

        return getattr(typing, name)
    raise AttributeError("module %r has no attribute %r" % (__name__, name))
