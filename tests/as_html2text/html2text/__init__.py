"""Lets the tests of html2text run on html2text_blood: ``import html2text`` gives that package."""

import importlib
import sys

for _name in ("", ".cli", ".config", ".elements", ".utils", "._typing", "._version"):
    sys.modules["html2text" + _name] = importlib.import_module("html2text_blood" + _name)
