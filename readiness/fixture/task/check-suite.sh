# Frozen check suite for the synthetic readiness task (#32). Run by the engine with /bin/sh, as the I-2 user,
# in a workspace built from the trial's stored snapshot. Exit status 0 is a pass.
set -eu
python3 -m unittest discover -s tests
python3 - <<'PY'
from tally import count_words, top_words

assert top_words("b a b c a b", 2) == [("b", 3), ("a", 2)], "ordered by count"
assert top_words("pear apple pear apple fig", 3) == [("apple", 2), ("pear", 2), ("fig", 1)], "ties alphabetical"
assert top_words("The the THE cat", 1) == [("the", 3)], "case ignored"
assert top_words("one two", 5) == [("one", 1), ("two", 1)], "at most n"
assert top_words("words here", 0) == [], "n is 0"
assert top_words("", 3) == [], "no words"
try:
    top_words("a", -1)
except ValueError:
    pass
else:
    raise AssertionError("a negative n raises ValueError")
assert count_words("A a") == {"a": 2}, "count_words unchanged"
print("acceptance checks passed")
PY
