"""Compares html2text_blood with html2text itself: compare.py [CASES] [SEED] [FOLDER WITH .html FILES].

Both must give the same text, the same state, or the same exception with the same message.
"""

import copy
import glob
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import html2text as theirs
import html2text_blood as ours
import html2text.utils
import html2text_blood.utils

CASES = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
rnd = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
pick, chance = rnd.choice, lambda p: rnd.random() < p
counts, wrong = {}, 0

FLAGS = [f for f in ours._FLAGS]
STATE = [n for n in ours._STATE]
TAGS = """p div br hr h1 h2 h3 h6 h7 a img em i u strong b del strike s kbd code tt abbr q ul ol li dl dt dd table tr
td th pre blockquote head style script body title textarea sup sub span html P DIV Li xmp iframe noscript plaintext
noembed font form input x-y h h0 a:b""".split()
ATTRS = ["href", "src", "alt", "title", "class", "style", "start", "width", "height", "HREF", "id", "x", "=a", "é", "İ"]
URLS = ["http://a.b/c", "/x/y", "../z?q=1#f", "#top", "mailto:a@b.c", "", " ", "a(b)[c]", "//h/p", "http://[::1", "x:y",
        "http://a.b/ c\nd", "https://é.ü/ß", "HTTP://A/%20", "?q", "http://[1.2.3.4]/", "javascript:x"]
WORDS = ["a", "word", "Hello, world", " ", "  ", "\n", "\n\n", "\t", " x ", "1. item", "12.", "- dash", "+ plus", "* star",
         "--", "---", "-- x", "a | b", "|", "`tick`", "\\", "\\*", "[x](y)", "[x]: y", "(", ")", "{}", "#", "!", ".", "?",
         "é", "ß", "中文字", "\u00a0", "\u200e", "\U0001f600", "\x00", "\x1c", "\x85", "\u2028", "\ud800", "&", "&amp;", "&lt;",
         "&nbsp;", "&copy;", "&copy", "&lrm;", "&mdash;", "&rsquo;", "&eacute;", "&#65;", "&#x41;", "&#x41", "&#0;", "&#150;",
         "&#8217;", "&#x110000;", "&#xD800;", "&#;", "&#x;", "&#", "&#1", "&x-", "&foo;", "&foo.bar-", "&notit;", "&NotEqualTilde;",
         "<", "< b", "<3", ">", "</", "</>", "</ x>", "<!", "<!-- c -->", "<!-->", "<!--->", "<!-- x --!>", "<!-- open", "<!x>",
         "<!DOCTYPE html>", "<!doctype", "<![CDATA[x]]>", "<![CDATA[x", "<?pi?>", "<?pi", "http://a.b/c", "special_marker_for_table_padding",
         "```", "@import x;", ".c{font-weight:bold}", ".d{margin-left:72px;list-style-type:disc}", "p{color:red}}", "x{", "&nbsp_place_holder;",
         "very " * 30, "longword" * 15, "em-dash--here-and-there", "\r\n", "\f", "\v", "2)", "</' + 'script>", "٣. x", "~", "_", "**"]
STYLES = ["font-weight:bold", "font-weight:700", "font-style:italic", "font-family:courier new", "font-family:Consolas",
          "text-decoration:line-through", "margin-left:36px", "margin-left:-50px", "margin-left:x", "margin-left:7", "height:1px",
          "list-style-type:disc", "list-style-type:decimal", ":", "a:b:c", " Font-Weight : BOLD ", "margin-left: ٣٦px"]


def value(name):
    if name in ("href", "src", "HREF"):
        return pick(URLS)
    if name == "style":
        return ";".join(pick(STYLES) for _ in range(rnd.randint(0, 3)))
    if name == "class":
        return pick(["c", "d", "c d", "", "e"])
    if name == "start":
        return pick(["3", "-2", "0", " 5 ", "x", "1_0", "٣", "9" * 30, "", "+7", "9" * 4400 if chance(0.02) else "1"])
    return pick(WORDS + ["10", "http://a.b/c"])


def tag():
    t = pick(TAGS)
    if chance(0.4):
        return "</%s%s>" % (t, pick(["", "", "", " ", " x=y", "/", "<"]))
    out = "<" + t
    for _ in range(pick([0, 0, 1, 1, 2, 4])):
        n = pick(ATTRS)
        v = value(n)
        out += pick([" ", " ", " ", "\n", "/", "", "  "]) + n
        out += pick(['="%s"', '="%s"', "='%s'", "=%s", " = %s", '= "%s"', "", '="%s', "= '%s"]).replace("%s", v)
    return out + pick([">", ">", ">", ">", ">", "/>", " />", " / >", "", " "])


def document():
    if FILES and chance(0.1):
        text = pick(FILES)
        n = len(text)
        a = rnd.randrange(n + 1)
        text = text[a : a + rnd.choice([200, 2000, n])]
        for _ in range(rnd.randint(0, 5)):
            i = rnd.randrange(len(text) + 1)
            text = text[:i] + pick([tag(), pick(WORDS), ""]) + text[i + rnd.randint(0, 3) :]
        return text
    n = pick([0, 1, 2, 4, 8, 16, 40])
    return "".join(tag() if chance(0.5) else pick(WORDS) for _ in range(n))


def options():
    out = {}
    if chance(0.7):
        for f in FLAGS:
            if chance(pick([0.05, 0.3])):
                out[f] = chance(0.7)
    if chance(0.3):
        out["google_doc"] = True
    if chance(0.6):
        out["body_width"] = pick([0, 0, 78, 1, 5, 20, 40, -3, None, True, 30.5])
    if chance(0.1):
        out["google_list_indent"] = pick([1, 10, 0, -7])
    for t in ours._TEXTS:
        if chance(0.05):
            out[t] = pick(["", "-", "*", "__", "é", "alt [x]", None])
    if chance(0.2):
        out["baseurl"] = pick(URLS + ["http://base/a/b", None])
    return out


def outcome(f, *args):
    try:
        return f(*args)
    except Exception as err:
        return type(err).__name__, str(err)


def plain(v):
    if isinstance(v, list):
        return [plain(x) for x in v]
    if type(v).__name__ in ("AnchorElement", "ListElement"):
        return tuple(getattr(v, s) for s in v.__slots__)
    return v


def state(h):
    out = {n: plain(outcome(getattr, h, n)) for n in STATE}
    for n in ("cdata_elem", "_escapable", "_support_cdata", "inline_links"):
        out[n] = getattr(h, n)
    out["pos"], out["start"], out["at"] = h.getpos(), h.get_starttag_text(), h.start
    return out


def check(kind, a, b, about, loose=False):
    global wrong
    counts[kind] = counts.get(kind, 0) + 1
    if a == b:
        return True
    if loose and type(a) is type(b) is tuple and b[0] == "TypeError":
        # An option that has to be a string is None: both fail, but with other words.
        return True
    wrong += 1
    if wrong <= 15:
        print("DIFFERENT in %s\n  %s" % (kind, ascii(about)[:1500]))
        if isinstance(a, dict) and isinstance(b, dict):
            b = {k: v for k, v in b.items() if a.get(k) != v}
            a = {k: a[k] for k in b if k in a}
        print("  theirs %s\n  ours   %s" % (ascii(a)[:700], ascii(b)[:700]))
    return False


def pair(make=None):
    make = make or (lambda m: m.HTML2Text)
    return make(theirs), make(ours)


def one_document(classes, kind):
    text, opts = document(), options()
    more = document() if chance(0.3) else None
    mode = pick(["handle", "handle", "feed", "pieces"])
    cuts = sorted(rnd.randrange(len(text) + 1) for _ in range(rnd.randint(1, 6)))
    results = []
    for cls in classes:
        h = cls()
        for k, v in opts.items():
            setattr(h, k, v)
        if mode == "handle":
            r = [outcome(h.handle, text)]
        elif mode == "feed":
            r = [outcome(h.feed, text), state(h), outcome(h.finish)]
        else:
            r = []
            for a, b in zip([0] + cuts, cuts + [len(text)]):
                r.append(outcome(h.feed, text[a:b]))
                r.append(state(h))
            r += [outcome(h.close), outcome(h.finish)]
        r.append(state(h))
        if more is not None:
            r += [outcome(h.handle, more), state(h)]
        r.append(getattr(h, "log", None))
        results.append(r)
    for i, (a, b) in enumerate(zip(*results)):
        if not check(kind, a, b, (mode, i, opts, text, cuts if mode == "pieces" else "", more), None in [opts.get(t, "") for t in ours._TEXTS]):
            break


# ---- subclasses that change or watch each method ----


def noisy(names, change):
    """A maker of subclasses that log the calls of the methods `names` and pass them on."""

    def make(module):
        base = module.HTML2Text
        body = {}

        def wrapper(name):
            f = getattr(base, name)

            def method(self, *args, **kw):
                self.__dict__.setdefault("log", []).append((name, repr(args), repr(kw), self.quiet, self.p_p, self.getpos()))
                if change == "stop" and len(self.log) % 7 == 0:
                    return "" if name in ("charref", "entityref") else 0 if name == "google_nest_count" else None
                if change == "raise" and len(self.log) % 11 == 0:
                    raise KeyError(name)
                if change == "poke" and len(self.log) % 5 == 0:
                    self.blockquote = len(self.log) % 3
                    self.ignore_links = not self.ignore_links
                    self.outtextlist.append("<poke>")
                    if self.list:
                        self.list[-1].num += 5
                    if self.a:
                        self.a[0].count += 1
                    self.abbr_list["k"] = "v"
                return f(self, *args, **kw)

            return method

        for name in names:
            body[name] = wrapper(name)
        return type("Noisy", (base,), body)

    return make


def callbacks():
    def log_tags(h, tag, attrs, start):
        h.__dict__.setdefault("log", []).append((tag, dict(attrs), start, h.current_tag, len(h.outtextlist)))
        if tag == "a" and start and "href" in attrs:
            attrs["href"] = "http://changed/"
            attrs["title"] = "t"
        if tag == "span":
            h.o("<SPAN>" if start else "</SPAN>")
            return True
        return tag == "b" or None

    def make(module):
        class Watched(module.HTML2Text):
            def __init__(self):
                super().__init__()
                self.tag_callback = log_tags

        return Watched

    def with_out(module):
        class Own(module.HTML2Text):
            def __init__(self):
                self.log = []
                super().__init__(out=self.log.append)

        return Own

    return [pair(make), pair(with_out)]


# ---- the functions ----


def one_function():
    a, b = html2text.utils, html2text_blood.utils
    text = "".join(pick(WORDS) for _ in range(rnd.randint(0, 6)))
    if chance(0.3):
        text = " ".join(pick(["|", "-", "---|---", "a", " ", "\n", "x{y:z}", "}", ";", ":", "@import", "e\n"]) for _ in range(rnd.randint(0, 12)))
    style = {pick(["font-weight", "font-style", "text-decoration", "font-family", "height", "list-style-type", "x"]):
             pick(["bold", "italic", "consolas", "courier new", "none", "disc", "1", ""]) for _ in range(rnd.randint(0, 4))}
    flags = [chance(0.5) for _ in range(3)]
    attrs = {}
    for n in ("class", "style", "start"):
        if chance(0.5):
            attrs[n] = value(n) if chance(0.9) else None
    sheet = {"." + k: dict(style) for k in "cd" if chance(0.6)}
    lines = [pick(["a|b", "", "---|---", "x", "é |  y | z", "-|-", "a\nb|c"]) for _ in range(rnd.randint(0, 5))]
    margin = pick([0, 1, 3, -1])
    calls = [
        ("hn", pick(TAGS + ["", "hé", "h10"])), ("dumb_property_dict", text), ("dumb_css_parser", text),
        ("element_style", attrs, sheet, style), ("google_list_style", style), ("google_has_height", style),
        ("google_text_emphasis", style), ("google_fixed_width_font", style), ("list_numbering_start", attrs),
        ("skipwrap", text, *flags), ("escape_md", text), ("escape_md_section", text), ("escape_md_section", text, True),
        ("reformat_table", lines, margin), ("pad_tables_in_text", text), ("pad_tables_in_text", "\n".join([theirs.config.TABLE_MARKER_FOR_PAD, *lines, theirs.config.TABLE_MARKER_FOR_PAD, text]), margin),
    ]
    for name, *args in calls:
        check("utils." + name, outcome(getattr(a, name), *args), outcome(getattr(b, name), *args), (name, args))
    x, y = pair()
    x, y = x(), y()
    snob, width = chance(0.3), pick([0, 5, 20, 78])
    number = pick(["65", "x41", "X9f", "0", "", "x", "٣", "-1", "1_0", "x_1", "zz", "128", "8217", "9" * 30, " 65", "é"])
    entity = pick(["amp", "nbsp", "copy", "lrm", "zz", "", "é", "amp;", "NotEqualTilde", "rsquo"])
    for h in (x, y):
        h.unicode_snob, h.body_width = snob, width
    for name, *args in [("charref", number), ("entityref", entity), ("optwrap", text), ("google_nest_count", {"margin-left": pick(["36px", "72", "", "x", "-5px"])}),
                        ("previousIndex", attrs), ("o", text), ("o", text, True), ("o", text, False, True), ("p",), ("handle_charref", number),
                        ("handle_tag", pick(TAGS + [""]), attrs, True), ("handle_data", text), ("handle_entityref", entity),
                        ("handle_emphasis", True, style, {}), ("handle_endtag", "a"), ("handle_starttag", "img", [("src", text)]), ("soft_br",),
                        ("pbr",), ("outtextf", text), ("finish",)]:
        check("method " + name, outcome(getattr(x, name), *copy.deepcopy(args)), outcome(getattr(y, name), *copy.deepcopy(args)), (name, args))
        if not check("state after a method", state(x), state(y), (name, args, text, attrs)):
            break


def one_copy():
    a, b = document(), document()
    out = []
    for h in (theirs.HTML2Text(), ours.HTML2Text()):
        outcome(h.feed, a)
        if h.outtextlist is not h.outtextlist:
            out.append("not the same list")
        c = copy.deepcopy(h) if chance(0.5) else pickle.loads(pickle.dumps(h))
        # html2text's copy keeps writing to the list it had; compare the state, then the work of the original.
        out.append((state(c), outcome(h.feed, b), outcome(h.finish)))
    check("copies", out[0], out[1], (a, b))


FILES = []
if len(sys.argv) > 3:
    for path in sorted(glob.glob(os.path.join(sys.argv[3], "*.html"))):
        with open(path, encoding="utf-8", errors="replace") as fp:
            FILES.append(fp.read())
normal = pair()
WATCH = [callbacks()[0], callbacks()[1]]
for names in [[n] for n in ours._ALL if n not in ("goahead", "updatepos")] + [list(ours._METHODS[:17]), ["handle_tag", "o"], ["parse_starttag", "handle_data"]]:
    WATCH.append(pair(noisy(names, "watch")))
    if names[0] in ours._METHODS:
        WATCH += [pair(noisy(names, how)) for how in ("stop", "raise", "poke")]
for n in range(CASES):
    one_document(normal, "documents")
    if n % 4 == 0:
        one_document(WATCH[n // 4 % len(WATCH)], "documents with own methods")
    if n % 20 == 0:
        one_function()
    if n % 50 == 0:
        one_copy()
for kind, n in sorted(counts.items()):
    print("%8d %s" % (n, kind))
print("%d comparisons, %d different" % (sum(counts.values()), wrong))
sys.exit(wrong > 0)
