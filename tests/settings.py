"""Changes of config, of the tables and of class attributes have to work as in html2text."""

import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import html2text as theirs
import html2text_blood as ours

TEXT = (
    "<p>&copy; &#169; &nbsp;&#150; &rarr; &foo; &eacute; http://x.y/ <a href='http://x.y/'>http://x.y/</a> <span style='font-weight:600'>x</span>"
    "<x-raw>a <b>c</b></x-raw><table><tr><td>a<td>bbb<tr><td>cc</table>"
)
checked, wrong = 0, 0


def both(name, use, **options):
    """`use` gets a module and gives a function that undoes the change."""
    global checked, wrong
    results = []
    for m in (theirs, ours):
        h = m.HTML2Text()
        h.google_doc = h.pad_tables = True
        for k, v in options.items():
            setattr(h, k, v)
        before = h.handle(TEXT)
        undo = use(m, h)
        during = h.handle(TEXT)
        new = m.html2text(TEXT)
        undo()
        results.append((before, during, new, h.handle(TEXT), m.html2text(TEXT)))
    checked += 1
    if results[0] != results[1]:
        wrong += 1
        print("DIFFERENT", name, *map(ascii, results), sep="\n  ")
    elif results[0][0] == results[0][1] and name != "nothing":
        print("no effect:", name)


def table(get, key, value):
    def use(m, h):
        t = get(m)
        old = dict(t)
        t[key] = value

        def undo():
            t.clear()
            t.update(old)

        return undo

    return use


def setting(name, value):
    def use(m, h):
        old = getattr(m.config, name)
        setattr(m.config, name, value)
        return lambda: setattr(m.config, name, old)

    return use


def elements(name, value):
    def use(m, h):
        old = getattr(m.HTML2Text, name)
        setattr(m.HTML2Text, name, value)
        return lambda: setattr(m.HTML2Text, name, old)

    return use


def patched(name):
    def use(m, h):
        old = getattr(m.HTML2Text, name)
        setattr(m.HTML2Text, name, lambda self, *a, **k: old(self, *a, **k) if len(self.outtextlist) < 9 else "" if name.endswith("ref") else None)
        return lambda: setattr(m.HTML2Text, name, old)

    return use


def own(name):
    def use(m, h):
        old = getattr(h, name)
        setattr(h, name, lambda *a, **k: old(*a, **k) if len(h.outtextlist) < 9 else None)
        return lambda: delattr(h, name)

    return use


both("nothing", lambda m, h: lambda: None)
both("UNIFIABLE", table(lambda m: m.config.UNIFIABLE, "copy", "COPY"))
both("UNIFIABLE nbsp", table(lambda m: m.config.UNIFIABLE, "nbsp", "~"))
both("unifiable_n", table(lambda m: m.utils.unifiable_n, 169, "copy sign"))
both("control characters", table(lambda m: m.utils.control_character_replacements, 0x96, 0x41))
both("another UNIFIABLE", setting("UNIFIABLE", {"foo": "F", "nbsp": "&nbsp_place_holder;"}))
both("bold", setting("BOLD_TEXT_STYLE_VALUES", ("600",)))
both("bold list", setting("BOLD_TEXT_STYLE_VALUES", ["600"]))
both("marker", setting("TABLE_MARKER_FOR_PAD", "x.y"))
both("CDATA", elements("CDATA_CONTENT_ELEMENTS", ("x-raw",)))
both("RCDATA", elements("RCDATA_CONTENT_ELEMENTS", ["x-raw"]))
for name in ("handle_tag", "handle_data", "o", "outtextf", "charref", "entityref", "p", "handle_endtag"):
    if name != "outtextf":
        both("patched " + name, patched(name))
    if name not in ("outtextf", "charref", "entityref"):
        both("own " + name, own(name))
for change in (lambda: setattr(ours.config, "RE_LINK", re.compile("x")), lambda: setattr(ours.HTML2Text(), "absolute_url_matcher", re.compile("x"))):
    checked += 1
    try:
        change()
        ours.html2text("x")
        wrong += 1
        print("a pattern was replaced without an error")
    except NotImplementedError:
        ours.config.RE_LINK = theirs.config.RE_LINK
ours.html2text("x")
print("%d checks, %d different" % (checked, wrong))
sys.exit(wrong > 0)
