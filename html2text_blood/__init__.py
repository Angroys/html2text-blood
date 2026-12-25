"""html2text-blood: turn HTML into Markdown text, with html2text's API and its work done in Blood."""

from __future__ import annotations

import html.entities
import html.parser
import re
import sys
from ctypes import addressof, string_at
from operator import attrgetter

from . import _native, config, utils
from ._native import dump_dict, dump_int, dump_sheet, dump_text, items, read_dict, read_sheet
from ._typing import OutCallback
from ._version import __version_tuple__
from .elements import AnchorElement, ListElement
from .utils import (
    control_character_replacements,
    dumb_css_parser,
    element_style,
    escape_md,
    escape_md_section,
    google_fixed_width_font,
    google_has_height,
    google_list_style,
    google_text_emphasis,
    hn,
    list_numbering_start,
    pad_tables_in_text,
    skipwrap,
    unifiable_n,
)

__version__ = __version_tuple__

_Parser = html.parser.HTMLParser
_op = _native.op
_BIG = 1 << 62

# Operations of the library, see blood/api.blood.
_HANDLE, _FEED, _CLOSE, _FINISH, _OPTWRAP, _GOAHEAD, _RESET, _OPTIONS, _TABLES = range(32, 41)
_HOOKS, _GET, _SET, _ERROR, _REPLY, _CDATA, _PARSE = range(41, 48)

# The methods that the library calls back if a subclass, or somebody else, replaces them; by their number.
_METHODS = (
    "o", "outtextf", "p", "pbr", "soft_br", "handle_tag", "handle_data", "charref", "entityref", "handle_charref",
    "handle_entityref", "handle_starttag", "handle_endtag", "handle_startendtag", "previousIndex", "handle_emphasis",
    "google_nest_count", "handle_comment", "handle_decl", "handle_pi", "unknown_decl",
)
_OUT, _CALLBACK = 1 << 1, 1 << 21
# The steps of handle().
_STEPS = ("feed", "close", "finish", "optwrap")
# The insides of the parser. If one of them is replaced, html.parser itself runs on the state of this object.
_INSIDES = (
    "goahead", "parse_starttag", "parse_endtag", "parse_comment", "parse_html_declaration", "parse_bogus_comment",
    "parse_pi", "check_for_whole_start_tag", "updatepos", "set_cdata_mode", "clear_cdata_mode", "_set_support_cdata",
)
_ALL = _METHODS + _STEPS + _INSIDES
_NAMES = frozenset(_ALL)
_methods_of = attrgetter(*_ALL)

_FLAGS = (
    "unicode_snob", "escape_snob", "links_each_paragraph", "skip_internal_links", "inline_links", "protect_links",
    "ignore_links", "ignore_mailto_links", "ignore_images", "images_as_html", "images_to_alt", "images_with_size",
    "ignore_emphasis", "bypass_tables", "ignore_tables", "google_doc", "single_line_break", "use_automatic_links",
    "hide_strikethrough", "mark_code", "backquote_code_style", "wrap_list_items", "wrap_links", "wrap_tables",
    "pad_tables", "include_sup_sub", "convert_charrefs", "scripting",
)
_TEXTS = ("ul_item_mark", "emphasis_mark", "strong_mark", "default_image_alt", "open_quote", "close_quote")
_options_of = attrgetter(
    *_FLAGS, *_TEXTS, "baseurl", "body_width", "google_list_indent", "CDATA_CONTENT_ELEMENTS",
    "RCDATA_CONTENT_ELEMENTS",
)
_tables = (dict(config.UNIFIABLE, nbsp="&nbsp_place_holder;"), unifiable_n, control_character_replacements)
_as_shipped = tuple(map(dict, _tables))


def _clamp(n):
    return max(-_BIG, min(_BIG, n))


def _call(h, what, x, y, at, size):
    """The library calls a method of `h`. The answer is a number, or -1 if there is an exception."""
    try:
        if h._live:
            h._after()
        r = _CALLS[what](h, x, y, string_at(at, size))
        h._before()
        return r or 0
    except BaseException as err:
        h.__dict__["_raised"] = err
        return -1


_callback = _native.CALLBACK(_call)
_fns = _native.functions(_callback)
_fns_at = addressof(_fns)


def _text(b):
    return b.decode("utf-8", "surrogatepass")


def _reply(h, b):
    _op(h._handle, h, _REPLY, 0, 0, b, len(b))


def _call_o(h, x, y, b):
    if y:
        h.o(_text(b), force="end" if y == 2 else True)
    elif x:
        h.o(None) if x == 2 else h.o(_text(b), puredata=True)
    else:
        h.o(_text(b))


def _call_data(h, x, y, b):
    if x:
        h.handle_data(_text(b), True)
    else:
        h.handle_data(_text(b))


def _call_tag(h, x, y, b):
    it = items(b)
    h.handle_tag(next(it), read_dict(it), start=bool(x))


def _call_attrs(name):
    def call(h, x, y, b):
        it = items(b)
        tag = next(it)
        getattr(h, name)(tag, [(k, next(it)) for k in _some(it)])

    return call


def _some(it):
    for _ in range(int(next(it))):
        yield next(it)


def _call_text(name):
    return lambda h, x, y, b: getattr(h, name)(_text(b)) and 0


def _call_none(name):
    return lambda h, x, y, b: getattr(h, name)() and 0


def _call_reply(name):
    def call(h, x, y, b):
        r = getattr(h, name)(_text(b))
        _reply(h, r.encode("utf-8", "surrogatepass") if r else b"")

    return call


def _call_index(h, x, y, b):
    i = h.previousIndex(read_dict(items(b)))
    if i is None:
        return 0
    return (i if i >= 0 else range(h._get(49, items_only=True))[i]) + 1


def _call_emphasis(h, x, y, b):
    it = items(b)
    h.handle_emphasis(bool(x), read_dict(it), read_dict(it))


def _call_nest(h, x, y, b):
    _reply(h, b"%d" % _clamp(h.google_nest_count(read_dict(items(b)))))


def _call_user(h, x, y, b):
    it = items(b)
    tag, attrs = next(it), read_dict(it)
    old = attrs.copy()
    done = h.tag_callback(h, tag, attrs, bool(x)) is True
    if attrs != old:
        _reply(h, dump_dict(attrs))
        return 2 | done
    return int(done)


_CALLS = (
    _call_o, lambda h, x, y, b: h.out(_text(b)) and 0, _call_none("p"), _call_none("pbr"), _call_none("soft_br"),
    _call_tag, _call_data, _call_reply("charref"), _call_reply("entityref"), _call_text("handle_charref"),
    _call_text("handle_entityref"), _call_attrs("handle_starttag"), _call_text("handle_endtag"),
    _call_attrs("handle_startendtag"), _call_index, _call_emphasis, _call_nest, _call_text("handle_comment"),
    _call_text("handle_decl"), _call_text("handle_pi"), _call_text("unknown_decl"), _call_user,
)


# ---- the state of the converter, which lives in the library ----


def _load_a(it):
    return [AnchorElement(read_dict(it), int(next(it)), int(next(it))) for _ in range(int(next(it)))]


def _load_astack(it):
    out = []
    for _ in range(int(next(it))):
        n = next(it)
        out.append(None if n is None else {k: next(it) for k in _few(it, int(n))})
    return out


def _few(it, n):
    for _ in range(n):
        yield next(it)


def _load_stack(it):
    return [(next(it), read_dict(it), read_dict(it)) for _ in range(int(next(it)))]


def _row(dump):
    return lambda v: dump_int(len(v)) + b"".join(map(dump, v))


# number: (read a stream, write one, is it a dict)
_KINDS = {
    48: (lambda it: list(_some(it)), _row(dump_text), False),
    49: (_load_a, _row(lambda a: dump_dict(a.attrs) + dump_int(a.count) + dump_int(a.outcount)), False),
    50: (_load_astack, _row(lambda d: b"\xff\xff\xff\xff" if d is None else dump_dict(d)), False),
    51: (
        lambda it: [ListElement(next(it), int(next(it))) for _ in range(int(next(it)))],
        _row(lambda e: dump_text(e.name) + dump_text(str(e.num))), False,
    ),
    52: (read_sheet, dump_sheet, True),
    53: (_load_stack, _row(lambda t: dump_text(t[0]) + dump_dict(t[1]) + dump_dict(t[2])), False),
    54: (read_dict, dump_dict, True),
}
_STATE = {
    "quiet": 0, "p_p": 1, "outcount": 2, "acount": 3, "blockquote": 4, "style": 5, "emphasis": 6,
    "drop_white_space": 7, "td_count": 8, "lineno": 9, "offset": 10, "start": 11, "space": 12, "empty_link": 13,
    "pre": 14, "startpre": 15, "code": 16, "quote": 17, "lastWasNL": 18, "lastWasList": 19, "inheader": 20,
    "stressed": 21, "preceding_stressed": 22, "split_next_td": 23, "table_start": 24, "pre_indent": 32,
    "list_code_indent": 33, "br_toggle": 34, "preceding_data": 35, "current_tag": 36, "rawdata": 37, "lasttag": 38,
    "maybe_automatic_link": 40, "abbr_title": 41, "abbr_data": 42, "outtextlist": 48, "a": 49, "astack": 50,
    "list": 51, "style_def": 52, "tag_stack": 53, "abbr_list": 54, "_HTMLParser__starttag_text": 44,
}


def _state(number):
    return property(lambda self: self._get(number), lambda self, value: self._set(number, value))


class HTML2Text(html.parser.HTMLParser):
    """Turns HTML into Markdown. The options are attributes; `config` has their defaults."""

    _handle = 0

    def __init__(
        self, out: OutCallback | None = None, baseurl: str = "", bodywidth: int = config.BODY_WIDTH
    ) -> None:
        """
        out: gets each piece of text in place of self.outtextf.
        baseurl: the address of the document, for relative links.
        """
        self._open()
        c = config
        self.convert_charrefs = self.scripting = False
        self.unicode_snob = c.UNICODE_SNOB
        self.escape_snob = c.ESCAPE_SNOB
        self.links_each_paragraph = c.LINKS_EACH_PARAGRAPH
        self.body_width = bodywidth
        self.skip_internal_links = c.SKIP_INTERNAL_LINKS
        self.inline_links = c.INLINE_LINKS
        self.protect_links = c.PROTECT_LINKS
        self.google_list_indent = c.GOOGLE_LIST_INDENT
        self.ignore_links = c.IGNORE_ANCHORS
        self.ignore_mailto_links = c.IGNORE_MAILTO_LINKS
        self.ignore_images = c.IGNORE_IMAGES
        self.images_as_html = c.IMAGES_AS_HTML
        self.images_to_alt = c.IMAGES_TO_ALT
        self.images_with_size = c.IMAGES_WITH_SIZE
        self.ignore_emphasis = c.IGNORE_EMPHASIS
        self.bypass_tables = c.BYPASS_TABLES
        self.ignore_tables = c.IGNORE_TABLES
        self.google_doc = self.hide_strikethrough = False
        self.ul_item_mark, self.emphasis_mark, self.strong_mark = "*", "_", "**"
        self.single_line_break = c.SINGLE_LINE_BREAK
        self.use_automatic_links = c.USE_AUTOMATIC_LINKS
        self.mark_code = c.MARK_CODE
        self.backquote_code_style = c.BACKQUOTE_CODE_STYLE
        self.wrap_list_items = c.WRAP_LIST_ITEMS
        self.wrap_links = c.WRAP_LINKS
        self.wrap_tables = c.WRAP_TABLES
        self.pad_tables = c.PAD_TABLES
        self.default_image_alt = c.DEFAULT_IMAGE_ALT
        self.tag_callback = None
        self.open_quote = c.OPEN_QUOTE
        self.close_quote = c.CLOSE_QUOTE
        self.include_sup_sub = c.INCLUDE_SUP_SUB
        self.baseurl = baseurl
        self._out = out
        if c.UNIFIABLE.get("nbsp") != "&nbsp_place_holder;":
            c.UNIFIABLE["nbsp"] = "&nbsp_place_holder;"
        if type(self).reset is not HTML2Text.reset:
            self.reset()

    # -- the library --

    def _open(self):
        self._handle = _native.new(_fns_at, _native.SEED)
        if not self._handle:
            raise MemoryError("too many HTML2Text objects")
        # Containers of the state that Python has seen: number -> [object, its stream].
        self._live = {}
        self._pushed = self._hooked = self._table_items = self._changes = self._digits = None
        self._seen = (None, 0)

    def __del__(self):
        if self._handle:
            _native.free(self._handle)
            self._handle = 0

    def _run(self, op, x=0, y=0, data=b""):
        """Runs an operation on the state as Python sees it, with the options and methods of now."""
        self._before()
        try:
            r = _op(self._handle, self, op, x, y, data, len(data))
        except _native.Failed:
            r = None
        except ValueError:
            raise RuntimeError("html2text-blood stopped: this object cannot be used any more") from None
        if self._live:
            self._after()
        if r is None:
            self._fail()
        return r

    def _fail(self):
        code, *what = _op(self._handle, self, _ERROR, 0, 0, b"", 0)
        if code == 1:
            raise self.__dict__.pop("_raised")
        if code >= 64:
            # The document was done and its lines were being wrapped.
            code -= 64
            if self.body_width and not self.wrap_links:
                self.inline_links = False
        raise _native.failure(code, bytes(what), self.body_width)

    def _before(self):
        """Hands over what has changed on the Python side."""
        now = _options_of(self)
        if now != self._pushed or _native.changes[0] != self._changes or _native.limit() != self._digits:
            self._push(now)
        if unifiable_n is not _tables[1] or control_character_replacements is not _tables[2] or (
            self._table_items is not None or type(config.UNIFIABLE) is not _native.Table
        ):
            self._push_tables()
        hooks = self._hooks()
        if hooks != self._hooked:
            _op(self._handle, self, _HOOKS, hooks, 0, b"", 0)
            self._hooked = hooks
        if self._live:
            for number, seen in self._live.items():
                b = _KINDS[number][1](seen[0])
                if b != seen[1]:
                    _op(self._handle, self, _SET, number, 0, b, len(b))
                    seen[1] = b

    def _after(self):
        """Brings the containers that Python has seen up to date and forgets those it does not hold any more."""
        for number, seen in list(self._live.items()):
            if sys.getrefcount(seen[0]) <= _ALONE:
                del self._live[number]
                continue
            b = _op(self._handle, self, _GET, number, 0, b"", 0)
            if b != seen[1]:
                seen[1] = b
                load, _, is_dict = _KINDS[number]
                new = load(items(b))
                if is_dict:
                    seen[0].clear()
                    seen[0].update(new)
                else:
                    seen[0][:] = new

    def _hooks(self):
        """Which methods are not the ones below, a bit for each."""
        cls, mine = type(self), self.__dict__
        if cls is HTML2Text and _methods_of(cls) == _own and mine.keys().isdisjoint(_NAMES):
            mask = 0
        else:
            now = _methods_of(cls)
            if now == self._seen[0] and mine.keys().isdisjoint(_NAMES):
                mask = self._seen[1]
            else:
                mask = 0
                for i, (name, f, g) in enumerate(zip(_ALL, _own, now)):
                    if name in mine or g is not f:
                        mask |= 1 << (i if i < len(_METHODS) else i + 9)
                self._seen = (now if mine.keys().isdisjoint(_NAMES) else None, mask)
        out = self._out
        if out is not None and out != self.outtextf:
            mask |= _OUT
        if self.tag_callback is not None:
            mask |= _CALLBACK
        return mask

    def _push(self, options):
        """Sends the options and what comes from config."""
        self._changes, self._digits = _native.changes[0], _native.limit()
        if config.replaced_patterns:
            raise NotImplementedError("html2text-blood cannot use other patterns than those of its config")
        self._push_tables()
        marker, bold = config.TABLE_MARKER_FOR_PAD, config.BOLD_TEXT_STYLE_VALUES
        flags = 0
        for i, v in enumerate(options[: len(_FLAGS)]):
            if v:
                flags |= 1 << i
        *texts, base, width, indent, cdata, rcdata = options[len(_FLAGS) :]
        # Bit i: option i is no string. Bit i + 8: nor is it None, which counts as "" in most places.
        bad = sum((1 if t is None else 257) << i for i, t in enumerate(texts) if not isinstance(t, str))
        if base and not isinstance(base, str):
            raise TypeError("baseurl must be a string")
        b = b"".join(
            [dump_int(_clamp(int(width or 0) if not isinstance(width, str) else width + 0)), dump_int(_clamp(indent)),
             dump_int(self._digits), dump_int(bad)]
            + [dump_text(t if isinstance(t, str) else "") for t in texts]
            + [dump_text(base or ""), dump_text(marker)]
            + [_KINDS[48][1](list(v)) for v in (bold, cdata, rcdata)]
        )
        _op(self._handle, self, _OPTIONS, flags, 0, b, len(b))
        # A list can change without notice, so it is sent each time.
        self._pushed = options if type(bold) is type(cdata) is type(rcdata) is tuple else None

    def _push_tables(self):
        now = (config.UNIFIABLE, unifiable_n, control_character_replacements)
        if self._table_items is None and now == _as_shipped:
            return
        now = tuple(tuple(t.items()) for t in now)
        if now == self._table_items:
            return
        b = dump_dict(config.UNIFIABLE)
        b += dump_dict({str(k): v for k, v in unifiable_n.items()})
        b += dump_dict({str(k): str(v) for k, v in control_character_replacements.items()})
        _op(self._handle, self, _TABLES, 0, 0, b, len(b))
        self._table_items = now

    def _get(self, number, items_only=False):
        if number < 48:
            r = _op(self._handle, self, _GET, number, 0, b"", 0)
            if number < 32:
                return r if number < 11 else bool(r)
            return next(items(r))
        seen = self._live.get(number)
        if seen is None:
            b = _op(self._handle, self, _GET, number, 0, b"", 0)
            seen = self._live[number] = [_KINDS[number][0](items(b)), b]
        return len(seen[0]) if items_only else seen[0]

    def _set(self, number, value):
        if number < 32:
            _op(self._handle, self, _SET, number, _clamp(int(value)), b"", 0)
            return
        b = dump_text(value) if number < 48 else _KINDS[number][1](value)
        _op(self._handle, self, _SET, number, 0, b, len(b))
        if number >= 48:
            self._live[number] = [value, b]

    def __getstate__(self):
        state = {k: v for k, v in self.__dict__.items() if k not in _PRIVATE}
        state["_state"] = {name: getattr(self, name) for name in _STATE}
        # Text that waits for more to come before it is looked at again.
        state["_state"]["rawdata"] += self._get(39)
        state["_state"]["cdata"] = (self.cdata_elem, self._escapable, self._support_cdata)
        return state

    def __setstate__(self, state):
        state = dict(state)
        inner = state.pop("_state")
        self._open()
        self.__dict__.update(state)
        elem, escapable, support = inner.pop("cdata")
        self._before()
        if elem is not None:
            HTML2Text.set_cdata_mode(self, elem, escapable=escapable)
        HTML2Text._set_support_cdata(self, support)
        for name, value in inner.items():
            setattr(self, name, value)

    # -- conversion --

    @property
    def absolute_url_matcher(self):
        """The pattern of an address that a link can be shortened to. The library has it built in."""
        return re.compile(r"^[a-zA-Z+]+://")

    @absolute_url_matcher.setter
    def absolute_url_matcher(self, value):
        if value != self.absolute_url_matcher:
            raise NotImplementedError("html2text-blood cannot use another absolute_url_matcher")

    @property
    def out(self):
        return self.outtextf if self._out is None else self._out

    @out.setter
    def out(self, value):
        self._out = value

    def handle(self, data: str) -> str:
        """The Markdown for the HTML `data`."""
        if self._hooks() >> 30:
            self.start = True
            self.feed(data)
            self.feed("")
            markdown = self.optwrap(self.finish())
            return pad_tables_in_text(markdown) if self.pad_tables else markdown
        text = self._run(_HANDLE, 0, 0, _html(data))
        if self.body_width and not self.wrap_links:
            self.inline_links = False
        return text

    def feed(self, data: str) -> None:
        """Converts a piece of a document, as far as it is complete."""
        if self._hooks() >> 34:
            self._plain()
            _Parser.feed(self, data.replace("</' + 'script>", "</ignore>"))
            return
        self._run(_FEED, 0, 0, _html(data))

    def close(self) -> None:
        """Converts what is left of the document."""
        if self._hooks() >> 34:
            self._plain()
            _Parser.close(self)
            return
        self._run(_CLOSE)

    def finish(self) -> str:
        """Ends the document: its text, without line wrapping."""
        self.close()
        return self._run(_FINISH)

    def optwrap(self, text: str) -> str:
        """Wraps the paragraphs of `text` at body_width."""
        if not self.body_width:
            return text
        if not self.wrap_links:
            self.inline_links = False
        return self._run(_OPTWRAP, 0, 0, text.encode("utf-8", "surrogatepass"))

    def outtextf(self, s: str) -> None:
        """Adds a piece of text to the output."""
        self._run(1, 0, 0, s.encode("utf-8", "surrogatepass"))

    def o(self, data: str, puredata: bool = False, force: bool | str = False) -> None:
        """Writes `data` after the line breaks, spaces and links that are due before it.

        puredata: runs of whitespace become one space. force: write even an empty string; "end" ends the document.
        """
        if data is None:
            # An option that is None: nothing to write, unless html2text would look into it.
            data = data.lstrip() if self.google_doc and not self.quiet else ""
        self._run(0, bool(puredata), 2 if force == "end" else bool(force), data.encode("utf-8", "surrogatepass"))

    def p(self) -> None:
        """Starts a new paragraph with the next output."""
        self._run(2)

    def pbr(self) -> None:
        """Starts a new line with the next output."""
        self._run(3)

    def soft_br(self) -> None:
        """A line break within a paragraph."""
        self._run(4)

    def handle_tag(self, tag: str, attrs: dict[str, str | None], start: bool) -> None:
        changed = self._run(5, bool(start), 0, dump_text(tag) + dump_dict(attrs))
        if changed:
            attrs.update(read_dict(items(changed)))

    def handle_data(self, data: str, entity_char: bool = False) -> None:
        if data:
            self._run(6, bool(entity_char), 0, data.encode("utf-8", "surrogatepass"))

    def charref(self, name: str) -> str:
        """The text for the character reference &#name;"""
        return self._run(7, 0, 0, _number(name))

    def entityref(self, c: str) -> str:
        """The text for the entity &c;"""
        return self._run(8, 0, 0, c.encode("utf-8", "surrogatepass"))

    def handle_charref(self, c: str) -> None:
        if self._hooks() & 1 << 7:
            self.handle_data(self.charref(c), True)
            return
        self._run(9, 0, 0, _number(c))

    def handle_entityref(self, c: str) -> None:
        self._run(10, 0, 0, c.encode("utf-8", "surrogatepass"))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._run(11, 0, 0, dump_text(tag) + dump_dict(dict(attrs)))

    def handle_endtag(self, tag: str) -> None:
        self._run(12, 0, 0, tag.encode("utf-8", "surrogatepass"))

    def previousIndex(self, attrs: dict[str, str | None]) -> int | None:
        """Where in self.a a link with the same address and title is, or None."""
        n = self._run(14, 0, 0, dump_dict(attrs))
        return n - 1 if n else None

    def handle_emphasis(self, start: bool, tag_style: dict[str, str], parent_style: dict[str, str]) -> None:
        """The emphasis that a Google document has in its styles."""
        self._run(15, bool(start), 0, dump_dict(tag_style) + dump_dict(parent_style))

    def google_nest_count(self, style: dict[str, str]) -> int:
        """How deep a list of a Google document is nested."""
        return self._run(16, 0, 0, dump_dict(style))

    # -- the parser --

    def reset(self) -> None:
        """Forgets the text that has not been parsed yet."""
        self._run(_RESET)

    def goahead(self, end) -> None:
        if self._hooks() >> 35:
            _Parser.goahead(self, end)
            return
        self._run(_GOAHEAD, bool(end))

    def _plain(self):
        for name, value in (("_pending", []), ("_pending_len", 0), ("_parse_threshold", 1)):
            self.__dict__.setdefault(name, value)

    def parse_starttag(self, i):
        if self._hooks() >> 34:
            return _Parser.parse_starttag(self, i)
        return self._run(_PARSE, 0, i)

    def parse_endtag(self, i):
        if self._hooks() >> 34:
            return _Parser.parse_endtag(self, i)
        return self._run(_PARSE, 1, i)

    def parse_comment(self, i, report=True):
        if self._hooks() >> 34:
            return _Parser.parse_comment(self, i, report)
        return self._run(_PARSE, 2 if report else 8, i)

    def parse_pi(self, i):
        if self._hooks() >> 34:
            return _Parser.parse_pi(self, i)
        return self._run(_PARSE, 3, i)

    def parse_html_declaration(self, i):
        if self._hooks() >> 34:
            return _Parser.parse_html_declaration(self, i)
        return self._run(_PARSE, 4, i)

    def parse_bogus_comment(self, i, report=1):
        if self._hooks() >> 34:
            return _Parser.parse_bogus_comment(self, i, report)
        return self._run(_PARSE, 5 if report else 9, i)

    def check_for_whole_start_tag(self, i):
        if self._hooks() >> 34:
            return _Parser.check_for_whole_start_tag(self, i)
        return self._run(_PARSE, 6, i)

    def updatepos(self, i, j):
        if i >= j:
            return j
        _reply(self, b"%d" % j)
        self._run(_PARSE, 7, i)
        return j

    def set_cdata_mode(self, elem, *, escapable=False):
        self._run(_CDATA, 2 if escapable else 1, 0, elem.encode("utf-8", "surrogatepass"))

    def clear_cdata_mode(self):
        self._run(_CDATA, 0)

    def _set_support_cdata(self, flag=True):
        self._run(_CDATA, 4 if flag else 3)

    def get_starttag_text(self):
        """The source of the last start tag."""
        return self._get(44)

    @property
    def cdata_elem(self):
        return self._get(43)

    @property
    def _escapable(self):
        return self._get(25)

    @property
    def _support_cdata(self):
        return self._get(26)

    @property
    def interesting(self):
        """The pattern for the end of the text at hand. It is made for you to read and cannot be set."""
        elem = self.cdata_elem
        if elem is None:
            return re.compile("[&<]")
        if elem == "plaintext":
            return re.compile(r"\z")
        amp = "&|" if self._escapable and not self.convert_charrefs else ""
        return re.compile(r"%s</%s(?=[\t\n\r\f />])" % (amp, elem), re.IGNORECASE | re.ASCII)


for _name, _number in _STATE.items():
    setattr(HTML2Text, _name, _state(_number))
_own = _methods_of(HTML2Text)
_PRIVATE = frozenset(("_handle", "_live", "_pushed", "_hooked", "_table_items", "_raised", "_seen", "_changes", "_digits"))


def _count():
    seen = [[], b""]
    return sys.getrefcount(seen[0])


# What sys.getrefcount says about an object that only _live holds.
_ALONE = _count()


def _number(name):
    """A character reference in plain decimal digits, or 0 if there is no such character."""
    n = int(name[1:], 16) if name[0] in ("x", "X") else int(name)
    return b"%d" % (n if 0 < n < 0x110000 else 0)


def _html(data):
    if not isinstance(data, str):
        data = data.replace("</' + 'script>", "</ignore>")
    return data.encode("utf-8", "surrogatepass")


def html2text(html: str, baseurl: str = "", bodywidth: int | None = None) -> str:
    """The Markdown for the HTML `html`."""
    if bodywidth is None:
        bodywidth = config.BODY_WIDTH
    return HTML2Text(baseurl=baseurl, bodywidth=bodywidth).handle(html)


_ELSEWHERE = {"string": "string", "urlparse": "urllib.parse", "wrap": "textwrap"}
_ELSEWHERE.update(dict.fromkeys(("Dict", "List", "Optional", "Tuple", "Union"), "typing"))


def __getattr__(name):
    """What html2text's module has besides its own names, imported when somebody asks for it."""
    if name not in _ELSEWHERE:
        raise AttributeError("module %r has no attribute %r" % (__name__, name))
    import importlib

    module = importlib.import_module(_ELSEWHERE[name])
    return getattr(module, name, module)
