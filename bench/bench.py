"""Times html2text and html2text_blood in one process, or (--memory NAME) shows the peak memory of one of them."""

import os
import random
import resource
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

SMALL = """<h1>Release notes</h1><p>Version <b>2.4</b> is out. See the <a href="https://example.org/changes">list of
changes</a> &amp; the <em>upgrade guide</em>.</p><ul><li>Faster start</li><li>Fewer bugs</li></ul>"""
WORDS = """time year people way day man thing woman life child world school state family student group country problem hand
part place case week company system program question work government number night point home water room mother area
money story fact month lot right study book eye job word business issue side kind head house service friend father""".split()


def article(size, seed=7):
    """An article with links, lists, tables, code and entities, `size` characters or a little more."""
    rnd = random.Random(seed)

    def text(n):
        return " ".join(rnd.choice(WORDS) for _ in range(n))

    def inline(n):
        t = text(n).split()
        for i in range(0, len(t), 7):
            t[i] = rnd.choice([
                "<b>%s</b>", "<em>%s</em>", "<a href='/p/%s' title='t'>more</a>", "%s&nbsp;", "%s &mdash;", "<code>%s</code>", "%s, caf\u00e9", "%s.\n",
                "%s (1)", "<img src='%s.png' alt='pic'>",
            ]) % t[i]
        return " ".join(t)

    out, n = ["<!DOCTYPE html><html><head><title>x</title><style>p{color:red}</style></head><body>"], 0
    while n < size:
        out.append(rnd.choice([
            lambda: "<h2 class='h'>%s</h2>\n" % text(4), lambda: "<p>%s</p>\n" % inline(60), lambda: "<p class=\"b\">%s</p>\n" % inline(90),
            lambda: "<ul>%s</ul>\n" % "".join("<li>%s</li>\n" % inline(8) for _ in range(5)),
            lambda: "<blockquote><p>%s</p></blockquote>\n" % inline(30), lambda: "<pre>%s\n  %s</pre>\n" % (text(6), text(5)),
            lambda: "<table>%s</table>\n" % "".join("<tr><td>%s</td><td>%s</td></tr>" % (text(2), text(2)) for _ in range(4)),
        ])())
        n += len(out[-1])
    return "".join(out) + "</body></html>"


def load(name):
    if name == "html2text":
        import html2text as m
    else:
        import html2text_blood as m
    return m


if sys.argv[1:2] == ["--memory"]:
    name, what = sys.argv[2:4]
    data = article(1000000)
    if what != "input":
        m = load(name)
    if what == "large":
        m.html2text(data)
    elif what == "many":
        for _ in range(2000):
            m.html2text(SMALL)
    print("%-16s %-7s %6.1f MB" % (name, what, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1 << 20 if sys.platform == "darwin" else 1024)))
    sys.exit()

MIDDLE, LARGE = article(10000), article(1000000)
theirs, ours = load("html2text"), load("html2text_blood")


def with_options(text, **options):
    def run(m):
        h = m.HTML2Text()
        for k, v in options.items():
            setattr(h, k, v)
        return h.handle(text)

    return run


def with_tag_method(m):
    class Own(m.HTML2Text):
        def handle_tag(self, tag, attrs, start):
            if tag != "img":
                super().handle_tag(tag, attrs, start)

    return Own().handle(MIDDLE)


def with_callback(m):
    h = m.HTML2Text()
    h.tag_callback = lambda h, tag, attrs, start: tag == "img"
    return h.handle(MIDDLE)


CASES = [
    ("html2text(), %d characters" % len(SMALL), lambda m: m.html2text(SMALL), 200),
    ("html2text(), %d KB" % (len(MIDDLE) // 1000), lambda m: m.html2text(MIDDLE), 10),
    ("html2text(), %d KB" % (len(LARGE) // 1000), lambda m: m.html2text(LARGE), 1),
    ("the same without wrapping", with_options(LARGE, body_width=0), 1),
    ("the same, reference links, padded tables", with_options(LARGE[:200000], inline_links=False, pad_tables=True), 1),
    ("10 KB with a tag_callback", with_callback, 5),
    ("10 KB with an own handle_tag method", with_tag_method, 5),
    ("utils.escape_md_section, 60 characters", lambda m: m.escape_md_section("1. It costs - as they say - 5 (five) dollars; a+b is fine too"), 2000),
    ("HTML2Text()", lambda m: m.HTML2Text() and None, 500),
]
RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 9
print("%-44s %12s %12s %8s" % ("median of %d runs, ms" % RUNS, "html2text", "Blood", "faster"))
for name, f, repeat in CASES:
    assert f(theirs) == f(ours), name
    times = {theirs: [], ours: []}
    for _ in range(RUNS):
        for m in times:
            start = time.perf_counter()
            for _ in range(repeat):
                f(m)
            times[m].append((time.perf_counter() - start) * 1000 / repeat)
    a, b = (statistics.median(t) for t in times.values())
    print("%-44s %12.4f %12.4f %7.1fx" % (name, a, b, a / b))
