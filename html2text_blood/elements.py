"""The items of ``HTML2Text.a`` (reference links) and ``HTML2Text.list`` (open lists)."""

from __future__ import annotations



class AnchorElement:
    __slots__ = ["attrs", "count", "outcount"]

    def __init__(self, attrs: dict[str, str | None], count: int, outcount: int):
        self.attrs, self.count, self.outcount = attrs, count, outcount


class ListElement:
    __slots__ = ["name", "num"]

    def __init__(self, name: str, num: int):
        self.name, self.num = name, num
