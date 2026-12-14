"""Word counting."""

import re

_WORD = re.compile(r"[a-z0-9']+")


def words(text: str) -> list[str]:
    """The words of ``text``, lowercased, in order."""
    return _WORD.findall(text.lower())


def count_words(text: str) -> dict[str, int]:
    """How many times each word occurs in ``text``, ignoring case."""
    counts: dict[str, int] = {}
    for word in words(text):
        counts[word] = counts.get(word, 0) + 1
    return counts
