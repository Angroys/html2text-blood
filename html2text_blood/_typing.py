class OutCallback:
    """The type of the ``out`` argument: a function that gets each piece of text."""

    def __call__(self, s: str) -> None: ...
