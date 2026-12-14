# Acceptance criteria

1. `top_words(text, n)` is importable as `from tally import top_words`.
2. Words are counted as `count_words` counts them: case is ignored.
3. The result is a list of `(word, count)` tuples, ordered by count, highest first. Words with equal counts are
   ordered alphabetically.
4. At most `n` entries are returned. When `n` is 0 or the text has no words, the result is an empty list.
5. A negative `n` raises `ValueError`.
6. The existing tests still pass, and new tests cover criteria 2 to 5.
7. No file outside `tally/` and `tests/` changes, except `README.md`, which may mention the new function.
