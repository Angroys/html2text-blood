"""The html2text command."""

import argparse
import sys

from . import HTML2Text, config
from ._version import __version_tuple__ as __version__

# The options that set an attribute of HTML2Text: flags, attribute, default (the name of one in config, or the
# value itself), and help. An option without a value turns its default around; "True" and "False" say to what.
_SWITCHES = [
    ("--default-image-alt", "default_image_alt", "DEFAULT_IMAGE_ALT", None,
     "The default alt string for images with missing ones"),
    ("--pad-tables", "pad_tables", "PAD_TABLES", True, "pad the cells to equal column width in tables"),
    ("--no-wrap-links", "wrap_links", "WRAP_LINKS", False, "don't wrap links during conversion"),
    ("--wrap-list-items", "wrap_list_items", "WRAP_LIST_ITEMS", True, "wrap list items during conversion"),
    ("--wrap-tables", "wrap_tables", "WRAP_TABLES", True, "wrap tables"),
    ("--ignore-emphasis", "ignore_emphasis", "IGNORE_EMPHASIS", True, "don't include any formatting for emphasis"),
    ("--reference-links", "inline_links", "INLINE_LINKS", False,
     "use reference style links instead of inline links"),
    ("--ignore-links", "ignore_links", "IGNORE_ANCHORS", True, "don't include any formatting for links"),
    ("--ignore-mailto-links", "ignore_mailto_links", "IGNORE_MAILTO_LINKS", True, "don't include mailto: links"),
    ("--protect-links", "protect_links", "PROTECT_LINKS", True,
     "protect links from line breaks surrounding them with angle brackets"),
    ("--ignore-images", "ignore_images", "IGNORE_IMAGES", True, "don't include any formatting for images"),
    ("--images-as-html", "images_as_html", "IMAGES_AS_HTML", True,
     "Always write image tags as raw html; preserves `height`, `width` and `alt` if possible."),
    ("--images-to-alt", "images_to_alt", "IMAGES_TO_ALT", True, "Discard image data, only keep alt text"),
    ("--images-with-size", "images_with_size", "IMAGES_WITH_SIZE", True,
     "Write image tags with height and width attrs as raw html to retain dimensions"),
    ("-g --google-doc", "google_doc", False, True, "convert an html-exported Google Document"),
    ("-d --dash-unordered-list", "ul_style_dash", False, True,
     "use a dash rather than a star for unordered list items"),
    ("-e --asterisk-emphasis", "em_style_asterisk", False, True,
     "use an asterisk rather than an underscore for emphasized text"),
    ("-b --body-width", "body_width", "BODY_WIDTH", int, "number of characters per output line, 0 for no wrap"),
    ("-i --google-list-indent", "list_indent", "GOOGLE_LIST_INDENT", int,
     "number of pixels Google indents nested lists"),
    ("-s --hide-strikethrough", "hide_strikethrough", False, True,
     "hide strike-through text. only relevant when -g is specified as well"),
    ("--escape-all", "escape_snob", False, True,
     "Escape all special characters.  Output is less readable, but avoids corner case formatting issues."),
    ("--bypass-tables", "bypass_tables", "BYPASS_TABLES", True, "Format tables in HTML rather than Markdown syntax."),
    ("--ignore-tables", "ignore_tables", "IGNORE_TABLES", True,
     "Ignore table-related tags (table, th, td, tr) while keeping rows."),
    ("--single-line-break", "single_line_break", "SINGLE_LINE_BREAK", True,
     "Use a single line break after a block element rather than two line breaks. NOTE: Requires --body-width=0"),
    ("--unicode-snob", "unicode_snob", "UNICODE_SNOB", True, "Use unicode throughout document"),
    ("--no-automatic-links", "use_automatic_links", "USE_AUTOMATIC_LINKS", False,
     "Do not use automatic links wherever applicable"),
    ("--no-skip-internal-links", "skip_internal_links", "SKIP_INTERNAL_LINKS", False, "Do not skip internal links"),
    ("--links-after-para", "links_each_paragraph", "LINKS_EACH_PARAGRAPH", True,
     "Put links after each paragraph instead of document"),
    ("--mark-code", "mark_code", "MARK_CODE", True, "Mark program code blocks with [code]...[/code]"),
    ("--backquote-code-style", "backquote_code_style", "BACKQUOTE_CODE_STYLE", True,
     "Multi line code block using tri-backquote style"),
    ("--decode-errors", "decode_errors", "DECODE_ERRORS", None,
     "What to do in case of decode errors.'ignore', 'strict' and 'replace' are acceptable values"),
    ("--open-quote", "open_quote", "OPEN_QUOTE", None, "The character used to open quotes"),
    ("--close-quote", "close_quote", "CLOSE_QUOTE", None, "The character used to close quotes"),
]
_LAST = ("--include-sup-sub", "include_sup_sub", "INCLUDE_SUP_SUB", True, "Include the sup and sub tags")
# These are no attributes of the converter.
_SPECIAL = {"ul_style_dash", "em_style_asterisk", "list_indent", "decode_errors"}


def _add(parser, flags, dest, default, kind, text):
    how = {"type": int} if kind is int else {}
    if isinstance(kind, bool):
        how["action"] = "store_true" if kind else "store_false"
    default = getattr(config, default) if isinstance(default, str) else default
    parser.add_argument(*flags.split(), dest=dest, default=default, help=text, **how)


def main() -> None:
    parser = argparse.ArgumentParser()
    for switch in _SWITCHES:
        _add(parser, *switch)
    parser.add_argument("--version", action="version", version=".".join(map(str, __version__)))
    parser.add_argument("filename", nargs="?")
    parser.add_argument("encoding", nargs="?", default="utf-8")
    _add(parser, *_LAST)
    args = parser.parse_args()

    if args.filename and args.filename != "-":
        with open(args.filename, "rb") as fp:
            data = fp.read()
    else:
        data = sys.stdin.buffer.read()
    try:
        text = data.decode(args.encoding, args.decode_errors)
    except UnicodeDecodeError:
        print("\033[93mWarning:\033[0m Use the \033[92m--decode-errors=ignore\033[0m flag.")
        raise

    h = HTML2Text(baseurl="")
    if args.ul_style_dash:
        h.ul_item_mark = "-"
    if args.em_style_asterisk:
        h.emphasis_mark, h.strong_mark = "*", "__"
    h.google_list_indent = args.list_indent
    for _, dest, *_ in _SWITCHES + [_LAST]:
        if dest not in _SPECIAL:
            setattr(h, dest, getattr(args, dest))
    sys.stdout.write(h.handle(text))
