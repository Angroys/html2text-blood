# html2text-blood: an html2text alternative in Blood for converting HTML to Markdown

html2text-blood is an independent rewrite of [html2text](https://github.com/Alir3z4/html2text) 2025.4.15 in [Blood](https://github.com/anomalyco/blood) that converts HTML into Markdown text. It keeps the original names, arguments, defaults, results, errors, and command-line options under the import name `html2text_blood`, and installing the wheel also redirects `import html2text`. It is for Python users who want faster HTML-to-Markdown conversion while keeping existing html2text code, with the parser, converter, line wrapping, and table padding running in Blood through ctypes.

```python
import html2text_blood as html2text

print(html2text.html2text("<p>Hello, <b>world</b>!"))

h = html2text.HTML2Text()
h.ignore_links = True
print(h.handle("<p>Hello, <a href='https://example.org'>world</a>!"))
```

The command is `python -m html2text_blood [options] [file] [encoding]`, with the options of `html2text`.

Part of [Mac on Blood](https://github.com/Angroys/mac-on-blood), a collection of open source tools and Python libraries rebuilt in Blood.

## Install

Needs a Mac with Apple silicon, macOS 15 or later. No compiler, no Blood and no setup. Download the `.whl` file from the
[latest release](../../releases/latest), then:

```sh
pip install html2text_blood-2025.4.15-py3-none-macosx_15_0_arm64.whl
```

Your code stays the same: `import html2text` now uses this version, whether or not the original is installed.

- `BLOOD_OFF=html2text` in the environment uses the original for one run, if it is installed.
- `pip uninstall html2text-blood` brings the original back.

The original's own tests, run on the installed package with `import html2text` unchanged: 196 of 196 pass.
In one mixed task with equal results it took 0.253 ms, the original 10.3 ms, with a peak memory of 26 MB against 26 MB
(fastest runs, Python 3.13, M4 Mac). More cases, also slower ones, are under the measurements below.

## Build

You need Blood 0.0.23 and Python 3.9 or later (tested: Python 3.15.2 on macOS, arm64).

```sh
./build.sh                 # writes html2text_blood/_core.dylib (.so on Linux); BLOOD=... names the compiler
pip install .              # or put this folder on PYTHONPATH
```

## How it works

The HTML parser, the conversion, the line wrapping, the table padding, `urljoin` and the functions of `utils` are in
`blood/`. The Python files load that library with ctypes, hold the options and call your methods: a method that a
subclass or an object replaces, `tag_callback` and `out` are called from Blood at the same points as in html2text.
The state (`outtextlist`, `p_p`, `list`, `a`, ...) lives in the library and can be read and set from Python.

## Differences

- The converter does not see replaced functions of the module, such as `html2text.utils.escape_md = ...`. Methods,
  options, `config` values and the tables `UNIFIABLE`, `unifiable_n` and `control_character_replacements` do work.
- Replacing a regular expression of `config` or `absolute_url_matcher` raises `NotImplementedError`.
- The parser is `html.parser` of Python 3.15.2, whatever Python runs it. html2text itself gives other results for
  malformed HTML on Pythons with another `html.parser`. If you override an internal method of the parser (such as
  `parse_starttag`), the `html.parser` of your Python runs instead, on the state in the library.
- The private counters `_pending`, `_pending_len` and `_parse_threshold` of `html.parser` do not exist.
- An option that must be a string but is not gives a `TypeError` with another message (html2text: a `TypeError` or
  an `AttributeError`, depending on the place).
- Counters such as `quiet` are cut off at 2^62.

## Tests

```sh
pip install html2text==2025.4.15 pytest
tests/run_original_tests.sh FOLDER      # html2text's own tests, FOLDER is its unpacked source: 196 of 196 pass
python tests/compare.py 25000 1 FOLDER/test   # random documents, options, pieces, subclasses, functions
python tests/hostile.py                 # huge and malformed input, wrong types, threads, re-entry
python tests/surface.py                 # names, signatures, defaults, command line
python tests/settings.py                # changes of config, tables, class attributes and methods
```

## Measurements

`python bench/bench.py`: both libraries in one process, medians of 9 runs, Python 3.15.2 on an Apple silicon Mac that
was busy with other work. Between runs of the benchmark the factors moved a lot (last column).

| Case | html2text, ms | Blood, ms | faster, in three runs |
| --- | ---: | ---: | --- |
| `html2text()`, 204 characters | 0.141 | 0.028 | 4 to 6 times |
| `html2text()`, 10 KB | 4.48 | 0.138 | 22 to 66 times |
| `html2text()`, 1 MB | 475 | 15.4 | 31 to 60 times |
| 1 MB without wrapping | 642 | 16.0 | 32 to 40 times |
| 200 KB, reference links, padded tables | 197 | 3.18 | 27 to 62 times |
| 10 KB with a `tag_callback` | 5.95 | 5.76 | 1.0 to 3.7 times |
| 10 KB with an overridden `handle_tag` | 10.4 | 8.02 | 0.9 to 1.3 times |
| `escape_md_section`, 60 characters | 0.0041 | 0.0021 | 1.7 to 2.6 times |
| `HTML2Text()` | 0.0053 | 0.0056 | 0.8 to 1.2 times |

Each call from Blood to a Python method costs a few microseconds, so programs that override methods gain little.
Peak memory of a process that converts the 1 MB document: 32.2 MB with html2text, 32.4 MB with this package.

## Questions

### Can html2text-blood replace html2text as a drop-in library?

It passes all 196 of html2text's own tests with import html2text unchanged, and you can switch back per run using BLOOD_OFF=html2text. However, replacing regexes on config or absolute_url_matcher raises NotImplementedError, monkey-patching module functions like html2text.utils.escape_md has no effect, private html.parser counters are absent, and counters like quiet cap at 2^62. It is an independent derived work under GPL-3.0-or-later and is not affiliated with html2text.

### How much faster is html2text-blood than html2text?

In benchmarks measured by this project on an M4 Mac with Python 3.13, a mixed task took 0.253 ms versus 10.3 ms for html2text at 26 MB peak memory for both. In separate medians of 9 runs on Python 3.15.2, converting 1 MB took 15.4 ms versus 475 ms, though code that overrides Python methods gains little because each callback from Blood costs a few microseconds.

### How do you install html2text-blood as an html2text replacement on macOS or Linux?

On macOS 15 or later with Apple silicon, you can download the wheel from the latest release and install it with pip without needing Blood or a compiler. To build from source, you need Blood 0.0.23 and Python 3.9 or later to run ./build.sh, which writes a .dylib on macOS or .so on Linux.

## Licence

GPL-3.0-or-later, as html2text (see `COPYING`): this is a derived work, so programs that ship it have to follow the
same terms. html2text is by Aaron Swartz, Alireza Savand and the others in `AUTHORS`. `tools/gen_tables.py` makes
`blood/tables.blood` from the tables of Python.
