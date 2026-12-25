"""Compares the names, signatures and defaults of html2text_blood and html2text, and their commands."""

import importlib
import inspect
import os
import subprocess
import sys

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, root)
os.environ["PYTHONPATH"] = root
checked, wrong = 0, []


def check(what, ok):
    global checked
    checked += 1
    if not ok:
        wrong.append(what)


def signature(f):
    try:
        return [(p.name, p.kind, p.default) for p in inspect.signature(f).parameters.values()]
    except (TypeError, ValueError):
        return None


for part in ("", ".config", ".utils", ".elements", ".cli", "._typing", "._version"):
    a, b = importlib.import_module("html2text" + part), importlib.import_module("html2text_blood" + part)
    for name, v in vars(a).items():
        if name.startswith("__") and name != "__version__" or part == ".elements" and v.__module__ == "typing":
            continue
        check(part + "." + name, hasattr(b, name))
        w = getattr(b, name, None)
        if part == ".config" and not inspect.ismodule(v):
            if hasattr(v, "pattern"):
                check("flags of " + name, v.flags == w.flags and v.groups == w.groups)
            else:
                check("value of " + name, v == w)
        if inspect.isfunction(v):
            check("signature of " + name, signature(v) == signature(w))
        if name == "HTML2Text":
            x, y = v(), w()
            # Private to html.parser: when to look at text again that was not complete.
            for n in sorted(set(dir(x)) - {"_pending", "_pending_len", "_parse_threshold"}):
                check("attribute " + n, hasattr(y, n))
                if callable(getattr(v, n, None)) and not n.startswith("__"):
                    check("signature of " + n, signature(getattr(v, n)) == signature(getattr(w, n, None)))
                elif not callable(getattr(x, n)) and not n.startswith("__") and type(getattr(x, n)) in (int, bool, str, list, dict, tuple, type(None)):
                    check("start value of " + n, getattr(x, n) == getattr(y, n, "?"))


def run(module, args, text):
    r = subprocess.run([sys.executable, "-m", module, *args], input=text, capture_output=True)
    err = r.stderr.decode().strip().splitlines()[-1:]
    out = r.stdout.replace(module.encode(), b"NAME")
    if args == ["--help"]:
        # The longer name moves the line breaks.
        out = b" ".join(out.split())
    return r.returncode, out, [e.replace(module, "NAME") for e in err]


TEXT = "<h1>T\u00e9</h1><p>a <em>b</em> <strong>c</strong> <a href=/x>l</a><img src=i width=3><ul><li>x</ul><q>q</q>".encode()
for args in (["--help"], ["--version"], [], ["-"], ["-d", "-e"], ["-b", "10"], ["-b", "x"], ["--nope"], ["-g", "-s", "-i", "3"], ["-", "latin-1"],
             ["--open-quote", "<", "--close-quote", ">"], ["--reference-links", "--no-wrap-links", "--images-with-size"], ["/no/such/file"],
             ["--decode-errors", "ignore", "-", "ascii"], ["-", "ascii"], ["-", "no-such-codec"], ["--single-line-break", "--body-width=0", "--escape-all"]):
    check("command %r" % args, run("html2text", args, TEXT) == run("html2text_blood", args, TEXT))
print("%d checks, %d different" % (checked, len(wrong)))
for w in wrong:
    print("  " + w)
sys.exit(bool(wrong))
