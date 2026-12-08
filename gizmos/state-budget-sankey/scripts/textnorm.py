"""Text normalization shared by the explain extractors and the quote-in-source gate.

A quote is "verbatim" when norm_text(quote) is a substring of norm_text(source text), both
normalized with the source's hyphen mode.
Both sides go through the same function, so an extractor may only change what this
function changes: whitespace runs collapse to one space, a word broken across a line
with a hyphen is rejoined, and typographic quotes are folded to ASCII. Nothing else.

Hyphen mode is per source (sources[key]["hyphens"] in an explain file): "join" (default) for
documents that split words across lines ("pro-\\nvide" -> "provide", Wisconsin statutes);
"keep" for documents whose line-end hyphens are real compounds ("Texas-\\nproduced" ->
"Texas-produced", the LBB Fiscal Size-Up).
"""
from __future__ import annotations

import re

_HYPHEN_BREAK = re.compile(r"(?<=[a-z])-[ \t]*\r?\n[ \t]*(?=[a-z])")
HYPHEN_MODES = ("join", "keep")
_WS = re.compile(r"\s+")
_FOLD = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', " ": " ", "­": ""})


def norm_text(s: str, hyphens: str = "join") -> str:
    if hyphens not in HYPHEN_MODES:
        raise ValueError(f"hyphens must be one of {HYPHEN_MODES}")
    s = (s or "").translate(_FOLD)
    s = _HYPHEN_BREAK.sub("" if hyphens == "join" else "-", s)
    return _WS.sub(" ", s).strip()
