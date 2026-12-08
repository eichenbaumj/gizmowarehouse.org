"""Rebuild one state's JSON + explain file (and its agency benchmarks if an extractor exists).

    python3 gizmos/state-budget-sankey/scripts/build_one.py TX

Does not touch index.json or context.json; run build_all.py for those before committing.
"""
from __future__ import annotations

import importlib
import sys

from common import write_state_json
from explain.compose import compose

PARSERS = {"OH": "parse_oh", "TX": "parse_tx", "WI": "parse_wi", "GA": "parse_ga", "FL": "parse_fl", "VA": "parse_va"}


def run_agency_extractor(abbr: str) -> None:
    try:
        mod = importlib.import_module(f"agency_checks.{abbr.lower()}")
    except ModuleNotFoundError:
        print(f"  agency {abbr}: no extractor (scripts/agency_checks/{abbr.lower()}.py)")
        return
    mod.main()


def build_one(abbr: str) -> None:
    abbr = abbr.upper()
    mod = importlib.import_module(PARSERS[abbr])
    payload = getattr(mod, PARSERS[abbr])()
    write_state_json(abbr, payload)
    compose(abbr, payload)
    run_agency_extractor(abbr)


if __name__ == "__main__":
    for a in sys.argv[1:] or PARSERS:
        build_one(a)
