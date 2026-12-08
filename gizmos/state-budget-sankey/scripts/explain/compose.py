"""Compose public/data/state-budget-sankey/explain/<st>.json for the click-to-explain panel.

Inputs:
  scripts/explain/<st>.py      extract(payload) -> {"sources": {...}, "nodes": {key: {"quote", "src", "loc"}}}
                               Quotes are official text, copied (after textnorm.norm_text) from a file in
                               pipeline/raw/ that the source entry names in "raw". Keys are "d:<dept id>",
                               "p:<program id>", "l:<line id>" from the state JSON.
  explain_src/abbrev.json      shared abbreviations  {"sources": {...}, "terms": {TERM: {x, src, loc, fix_case}}}
  explain_src/<st>.abbrev.json per-state abbreviations (same shape)
  explain_src/<st>.plain.json  {"<quote hash>": "one plain-English sentence"}; hash = quote_hash(quote)
  explain_src/<st>.withdrawn.json  {"<node key>": "reason"}: official text the independent review found
                               does not describe that node (e.g. a shared program code used by another
                               agency for something else). Those nodes fall back to their parent's text.

Nodes whose quote has no plain sentence yet are left out of the output and listed in
explain_src/<st>.todo.json, so nothing unreviewed ships and the coverage floor catches the gap.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import EXPLAIN_SRC_DIR, OUT_DIR  # noqa: E402
from textnorm import norm_text  # noqa: E402

EXPLAIN_OUT_DIR = OUT_DIR / "explain"


def quote_hash(quote: str) -> str:
    return hashlib.sha1(norm_text(quote).encode()).hexdigest()[:16]


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text()) if path.exists() else {}


def compose(abbr: str, payload: dict[str, Any]) -> dict[str, Any]:
    st = abbr.lower()
    try:
        mod = importlib.import_module(f"explain.{st}")
    except ModuleNotFoundError:
        print(f"  explain {abbr}: no extractor (scripts/explain/{st}.py)")
        return {}
    ext = mod.extract(payload)
    plain = _load(EXPLAIN_SRC_DIR / f"{st}.plain.json")
    shared_ab = _load(EXPLAIN_SRC_DIR / "abbrev.json")
    state_ab = _load(EXPLAIN_SRC_DIR / f"{st}.abbrev.json")

    sources: dict[str, Any] = {}
    for blob in (ext, shared_ab, state_ab):
        for k, v in blob.get("sources", {}).items():
            if k in sources and sources[k] != v:
                raise ValueError(f"explain {abbr}: source key {k} defined twice with different content")
            sources[k] = v

    # Only abbreviations that occur in this state's names ship with it.
    names = " ".join(
        [d["name"] for d in payload["departments"]]
        + [p["name"] for d in payload["departments"] for p in d["programs"]]
        + [ln["name"] for d in payload["departments"] for p in d["programs"] for ln in p["lines"]]
    )
    import re

    abbrev = {}
    for term, a in {**shared_ab.get("terms", {}), **state_ab.get("terms", {})}.items():
        if re.search(rf"\b{re.escape(term)}\b", names):
            abbrev[term] = {"x": a["x"], "src": a["src"], **({"fix_case": True} if a.get("fix_case") else {})}

    withdrawn = {k: v for k, v in _load(EXPLAIN_SRC_DIR / f"{st}.withdrawn.json").items() if not k.startswith("_")}
    known = {"d:" + d["id"] for d in payload["departments"]}
    known |= {"p:" + p["id"] for d in payload["departments"] for p in d["programs"]}
    known |= {"l:" + ln["id"] for d in payload["departments"] for p in d["programs"] for ln in p["lines"]}
    stale_w = sorted(set(withdrawn) - known)
    if stale_w:
        raise ValueError(f"explain {abbr}: withdrawn keys not in the state data: {stale_w[:5]}")

    nodes, todo = {}, {}
    for key, n in ext["nodes"].items():
        if key in withdrawn:
            continue
        q = norm_text(n["quote"])
        h = quote_hash(q)
        if h in plain and plain[h].strip():
            nodes[key] = {"plain": plain[h].strip(), "quote": q, "src": n["src"], "loc": n.get("loc", "")}
        else:
            todo.setdefault(h, {"quote": q, "keys": []})["keys"].append(key)

    used = {n["src"] for n in nodes.values()} | {a["src"] for a in abbrev.values()}
    out = {
        "state": abbr,
        "sources": {k: v for k, v in sources.items() if k in used},
        "abbrev": abbrev,
        "nodes": nodes,
    }
    EXPLAIN_OUT_DIR.mkdir(parents=True, exist_ok=True)
    (EXPLAIN_OUT_DIR / f"{st}.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    todo_f = EXPLAIN_SRC_DIR / f"{st}.todo.json"
    if todo:
        todo_f.write_text(json.dumps(todo, indent=1, ensure_ascii=False))
    elif todo_f.exists():
        todo_f.unlink()
    stale = set(plain) - {quote_hash(n["quote"]) for n in ext["nodes"].values()}
    print(f"  explain {abbr}: {len(nodes)} nodes, {len(todo)} quotes awaiting a plain sentence, {len(stale)} unused plain entries, {len(abbrev)} abbreviations")
    return out
