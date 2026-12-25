"""The defaults of html2text: change them before you make an ``HTML2Text`` object.

The regular expressions describe what the Blood library does and are here for programs that use them; the
library does not read them, so replacing one makes the next conversion fail with NotImplementedError.
"""

import re
import sys
import types

from ._native import Table, changes

# Text
UNICODE_SNOB = False  # keep typographic characters instead of ASCII for them
ESCAPE_SNOB = False  # escape every character that Markdown could read as markup
BODY_WIDTH = 78  # 0: no wrapping
SINGLE_LINE_BREAK = False  # one line break after a block; needs BODY_WIDTH = 0
IGNORE_EMPHASIS = False
OPEN_QUOTE = '"'
CLOSE_QUOTE = '"'
INCLUDE_SUP_SUB = False
MARK_CODE = False
BACKQUOTE_CODE_STYLE = False
DECODE_ERRORS = "strict"

# Links
LINKS_EACH_PARAGRAPH = False  # reference links after each paragraph, not at the end
SKIP_INTERNAL_LINKS = True  # leave out links to "#..."
INLINE_LINKS = True
PROTECT_LINKS = False  # <...> around the address
WRAP_LINKS = True
IGNORE_ANCHORS = False
IGNORE_MAILTO_LINKS = False
USE_AUTOMATIC_LINKS = True  # <address> if the text of a link is its address

# Images
IGNORE_IMAGES = False
IMAGES_AS_HTML = False
IMAGES_TO_ALT = False
IMAGES_WITH_SIZE = False
DEFAULT_IMAGE_ALT = ""

# Lists and tables
WRAP_LIST_ITEMS = False
WRAP_TABLES = False
PAD_TABLES = False
TABLE_MARKER_FOR_PAD = "special_marker_for_table_padding"
BYPASS_TABLES = False
IGNORE_TABLES = False

# Google Docs
GOOGLE_LIST_INDENT = 36  # pixels
BOLD_TEXT_STYLE_VALUES = ("bold", "700", "800", "900")

# Patterns: RE_SPACE and the others are compiled when somebody asks for them.
RE_SLASH_CHARS = r"\`*_{}[]()#+-.!"
_LINES = re.MULTILINE | re.VERBOSE
_PATTERNS = {
    "RE_SPACE": (r"\s\+", 0),
    "RE_ORDERED_LIST_MATCHER": (r"\d+\.\s", 0),
    "RE_UNORDERED_LIST_MATCHER": (r"[-\*\+]\s", 0),
    "RE_MD_CHARS_MATCHER": (r"([\\\[\]\(\)])", 0),
    "RE_MD_CHARS_MATCHER_ALL": (r"([`\*_{}\[\]\(\)#!])", 0),
    "RE_LINK": (r"(\[.*?\] ?\(.*?\))|(\[.*?\]:.*?)", 0),
    "RE_TABLE": (r" \| ", 0),
    "RE_MD_DOT_MATCHER": (r"^ (\s*\d+) (\.) (?=\s)", _LINES),
    "RE_MD_PLUS_MATCHER": (r"^ (\s*) (\+) (?=\s)", _LINES),
    "RE_MD_DASH_MATCHER": (r"^ (\s*) (-) (?=\s|\-)", _LINES),
    "RE_MD_BACKSLASH_MATCHER": (r"(\\) (?=[%s])" % re.escape(RE_SLASH_CHARS), re.VERBOSE),
}

# What an entity becomes unless UNICODE_SNOB is set.
UNIFIABLE = Table({"rsquo": "'", "lsquo": "'", "rdquo": '"', "ldquo": '"', "copy": "(C)", "mdash": "--"})
UNIFIABLE.update(nbsp=" ", rarr="->", larr="<-", middot="*", ndash="-", oelig="oe", aelig="ae")
UNIFIABLE.update((name, name[0]) for name in (
    "agrave aacute acirc atilde auml aring egrave eacute ecirc euml igrave iacute icirc iuml "
    "ograve oacute ocirc otilde ouml ugrave uacute ucirc uuml"
).split())
UNIFIABLE.update(lrm="", rlm="")


# The patterns that somebody has replaced: the library cannot use those.
replaced_patterns = set()


class _Config(types.ModuleType):
    def __getattr__(self, name):
        if name not in _PATTERNS:
            raise AttributeError("module %r has no attribute %r" % (self.__name__, name))
        value = self.__dict__[name] = re.compile(*_PATTERNS[name])
        return value

    def __dir__(self):
        return sorted({*self.__dict__, *_PATTERNS})

    def __setattr__(self, name, value):
        changes[0] += 1
        if name in _PATTERNS:
            same = value == re.compile(*_PATTERNS[name])
            (replaced_patterns.discard if same else replaced_patterns.add)(name)
        super().__setattr__(name, value)


sys.modules[__name__].__class__ = _Config
