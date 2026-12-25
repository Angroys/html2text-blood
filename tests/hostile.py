"""Input meant to break the library: each case has to end as in html2text, or with a Python exception."""

import gc
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import html2text as theirs
import html2text_blood as ours



def cases(n):
    return {
        "nested div": "<div>" * n, "nested b": "<b>" * n + "x", "nested ul": "<ul><li>" * 300 + "x", "nested quote": "<blockquote>" * 300 + "x\ny",
        "closed quotes": "</blockquote>" * (n // 40) + "x", "nested a": "<a href=x>" * (n // 10) + "y", "nested pre": "<pre>" * (n // 40) + "a\nb\n" * 50,
        "open tags": "<a " * n, "open quote": "<a href='" + "x" * n, "lt": "<" * n, "amp": "&" * n, "amp#": "&#" * n, "amp#x": "&#x" * n,
        "digits": "&#" + "9" * 4000 + ";", "too many digits": "&#" + "9" * 5000 + ";", "hex digits": "&#x" + "f" * (n * 5) + ";",
        "cut reference": "&#12ab", "long name": "&" + "a" * n + ";", "comments": "<!--" * n, "dashes": "<!--" + "--" * n, "cdata": "<![CDATA[" * (n // 10),
        "slashes": "<a" + "/" * n + ">", "equals": "<a " + "=" * n + ">", "attributes": "<a " + "x=1 " * n + ">", "same attribute": "<a " + "href='y' " * n + ">z",
        "one word": "x" * (n * 15), "spaces": " " * (n * 5), "lines": "\n" * (n * 5), "nul": "\0" * n, "dots": "1." * n, "dots lines": "1.\n" * 5000,
        "brackets": "[" * n, "brackets 2": "[]" * 5000, "backslashes": "\\" * n, "numbers": "\n1" * 5000, "table": "<table>" + "<tr>" + "<td>x" * (n // 7),
        "rows": "<table>" + "<tr><td>x<td>y" * (n // 10), "list start": "<ol start=%s><li>x" % ("9" * 4300), "list start 2": "<ol start=%s><li>x<li>y" % ("9" * 4301),
        "h1..": "".join("<h%d>x</h%d>" % (i % 10, i % 10) for i in range(n // 7)), "imports": "<style>" + "@import" * (n // 10) + "</style>",
        "css": "<style>" + "a{b:c}" * (n // 7) + "</style>", "css nest": "<style>" + "{" * n + "}" * n + "</style>", "script": "<script>" + "</scrip" * n,
        "surrogates": "\ud83d\ude00\ud800" * 1000, "links": "".join("<a href='%d'>x</a>" % i for i in range(n // 10)), "abbr": "<abbr title=x>" * 1000,
        "marker": "special_marker_for_table_padding\n|\n" * 1001, "bad url": "<a href='http://[1'>x</a>",
    }


OPTIONS = [{}, {"google_doc": True}, {"inline_links": False, "links_each_paragraph": True, "body_width": 0}, {"pad_tables": True, "wrap_tables": True, "wrap_list_items": True, "wrap_links": False, "body_width": 1}, {"convert_charrefs": True, "backquote_code_style": True}]


def outcome(m, text, opts):
    h = m.HTML2Text()
    for k, v in opts.items():
        setattr(h, k, v)
    t = time.perf_counter()
    try:
        r = h.handle(text)
    except Exception as err:
        r = type(err).__name__, str(err)
    return r, time.perf_counter() - t


bad = checked = 0
for name, text in cases(2000).items():
    for i, opts in enumerate(OPTIONS):
        checked += 1
        (a, ta), (b, tb) = outcome(theirs, text, opts), outcome(ours, text, opts)
        if a != b:
            bad += 1
            print("DIFFERENT", name, opts, ascii(a)[:200], ascii(b)[:200])

# Ten times as long: html2text needs minutes for some of these, so only the time is looked at.
for name, text in cases(20000).items():
    for opts in OPTIONS:
        checked += 1
        _, t = outcome(ours, text, opts)
        if t > 1:
            bad += 1
            print("SLOW", name, opts, "%.1f s" % t)

# Arguments of the wrong type, and objects used in ways nobody should.
H = ours.HTML2Text
for f in (
    lambda: H().handle(None), lambda: H().handle(b"x"), lambda: H().handle(5), lambda: H(bodywidth="x").handle("a"),
    lambda: H(baseurl=5).handle("a"), lambda: H().handle_tag(None, {}, True), lambda: H().handle_tag("a", None, True),
    lambda: H().handle_tag("a", {"href": 5}, True), lambda: setattr(H(), "outtextlist", 5), lambda: setattr(H(), "tag_stack", [1]),
    lambda: setattr(H(), "quiet", "x"), lambda: H().o(5), lambda: H().charref(""), lambda: H().parse_starttag(5), lambda: H().parse_starttag(-(1 << 70)),
    lambda: H().parse_starttag(-1), lambda: H().updatepos(3, 99), lambda: H().parse_comment(0), lambda: H.__new__(H).handle("x"),
    lambda: ours.utils.escape_md(None), lambda: ours.utils.reformat_table([], 1), lambda: ours.utils.reformat_table([None], 1),
):
    checked += 1
    try:
        f()
    except Exception:
        pass


class Again(H):
    """Uses itself while it runs."""

    deep = 0

    def handle_data(self, data, entity_char=False):
        self.deep += 1
        if self.deep == 1:
            try:
                self.feed("<b>inner</b>")
            except RuntimeError:
                pass
            self.o("[o]")
            self.reset()
        if self.deep == 2:
            self.__del__()
        super().handle_data(data, entity_char)


for text in ("a<p>b<p>c", "x"):
    checked += 1
    try:
        Again().handle(text)
    except Exception:
        pass


class Endless(H):
    def handle_data(self, data, entity_char=False):
        self.handle_tag("b", {}, True)
        self.handle_data(data)


checked += 1
try:
    Endless().handle("x")
    bad += 1
except RecursionError:
    pass

shared = H()
errors = []


def work(own):
    h = H() if own else shared
    for _ in range(300):
        try:
            r = h.handle("<p>a <b>b</b> <a href=x>c</a></p>" * 5)
        except RuntimeError:
            continue
        if own and r != RIGHT:
            errors.append(r)


RIGHT = H().handle("<p>a <b>b</b> <a href=x>c</a></p>" * 5)
threads = [threading.Thread(target=work, args=(i % 2,)) for i in range(8)]
for t in threads:
    t.start()
for t in threads:
    t.join()
bad += len(errors)
many = [H() for _ in range(3000)]
del many
gc.collect()
for _ in range(100000):
    H()
print("%d cases, %d wrong" % (checked + 2, bad))
sys.exit(bad > 0)
