"""Strict verification suite for state-budget-sankey JSON data and prose."""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "public" / "data" / "state-budget-sankey"
PROSE_FILE = REPO_ROOT / "src" / "content" / "state-budget-sankey.ts"

BENCHMARKS_FILE = Path(__file__).resolve().parent / "benchmarks.json"
BENCHMARKS = json.loads(BENCHMARKS_FILE.read_text())["states"]
ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X")
DOLLAR_RE = re.compile(r"\$(\d[\d,]*(?:\.\d+)?)\s?([BMK])?\b")
# Number formats notes must not use: signed dollars, or raw "N dollars".
BAD_NUMBER_RE = re.compile(r"\$-|-\$|\d[\d,]{3,}\s+dollars")
NOTE_VALUE_KEYS = (
    "total_all_funds", "total_general_fund", "total_federal_funds", "total_other_funds",
    "gross_bill_total", "excluded_passthroughs", "vetoes_applied",
)


def numeric_values(obj) -> list[float]:
    """Every number anywhere inside a (nested) meta dict."""
    if isinstance(obj, bool):
        return []
    if isinstance(obj, (int, float)):
        return [float(obj)]
    if isinstance(obj, dict):
        return [v for x in obj.values() for v in numeric_values(x)]
    if isinstance(obj, list):
        return [v for x in obj for v in numeric_values(x)]
    return []


def literal_matches(num: str, unit: str | None, allowed: list[float]) -> bool:
    scale = {"B": 1e9, "M": 1e6, "K": 1e3, None: 1.0}[unit]
    dec = len(num.split(".")[1]) if "." in num else 0
    target = float(num.replace(",", ""))
    return any(round(a / scale, dec) == target for a in allowed)


def metric_value(metric: str, meta: dict, art: dict[str, dict[str, float]]) -> float:
    off = meta.get("offsets_total", 0.0) or 0.0
    nf = meta.get("note_figures", {}) or {}
    if metric.startswith("nf:"):
        return float(nf[metric[3:]])
    if metric.startswith("article_"):
        kind, a = metric.split(":")
        return art[kind.removeprefix("article_")].get(a, 0.0)
    return {
        "net_all": meta["total_all_funds"],
        "gross": meta["gross_bill_total"],
        "gf": meta["total_general_fund"],
        "fed": meta["total_federal_funds"],
        "fed_max": meta["total_federal_funds"],
        "excluded": meta.get("excluded_passthroughs", 0.0),
        "gf_with_offsets": meta["total_general_fund"] + off,
    }[metric]


def check_budgets() -> list[str]:
    errors: list[str] = []
    idx = json.loads((DATA_DIR / "index.json").read_text())
    states = idx["states"]
    if len(states) < 6:
        errors.append(f"Expected >= 6 states, got {len(states)}")

    for entry in states:
        abbr = entry["abbr"]
        st_path = DATA_DIR / "states" / f"{abbr.lower()}.json"
        if not st_path.exists():
            errors.append(f"Missing state JSON: {st_path}")
            continue
        st = json.loads(st_path.read_text())
        meta = st["meta"]

        if meta["line_item_count"] < 100:
            errors.append(f"{abbr}: expected >= 100 line items, got {meta['line_item_count']}")
        if not meta.get("gf_definition"):
            errors.append(f"{abbr}: missing gf_definition")
        if meta.get("enactment_status") not in ("enacted_post_veto", "enrolled_pre_veto"):
            errors.append(f"{abbr}: invalid enactment_status={meta.get('enactment_status')}")

        dept_sum_all = dept_sum_gf = dept_sum_fed = dept_sum_oth = 0.0
        line_count = 0
        tx_art: dict[str, dict[str, float]] = {"all": defaultdict(float), "gf": defaultdict(float), "fed": defaultdict(float)}

        for d in st["departments"]:
            if "…" in d["short_name"]:
                errors.append(f"{abbr}: pre-truncated short_name found: {d['short_name']}")
            if abbr == "TX" and re.search(r"[A-Za-z]\d+$", d["name"]):
                errors.append(f"TX: footnote digit left on agency name: {d['name']}")
            if abbr == "FL" and "POSITIONS " in d["name"].upper():
                errors.append(f"FL: POSITIONS token left on agency name: {d['name']}")
            if d["all_funds"] <= 0:
                errors.append(f"{abbr} dept {d['name']} non-positive all_funds={d['all_funds']}")
            p_all = p_gf = p_fed = p_oth = 0.0
            for p in d["programs"]:
                names = [ln["name"] for ln in p["lines"]]
                if abbr == "TX" and len(names) != len(set(names)):
                    dups = sorted({n for n in names if names.count(n) > 1})
                    errors.append(f"TX: duplicate line names in {d['name']} / {p['name']}: {dups}")
                l_all = l_gf = l_fed = l_oth = 0.0
                for ln in p["lines"]:
                    line_count += 1
                    if abbr == "TX" and re.search(r"[A-Za-z]\d+(?:,\s*\d+)*$", ln["name"]):
                        errors.append(f"TX: footnote digit left on line name: {ln['name']}")
                    if abbr == "FL" and re.search(r"\bPOSITIONS\s+\d", ln["name"], re.I):
                        errors.append(f"FL: POSITIONS token left on line name: {ln['name']}")
                    if abbr == "TX":
                        ma = re.search(r"Art\.\s+(I|II|III|IV|V|VI|VII|VIII|IX|X)\b", ln.get("citation", ""))
                        if ma:
                            tx_art["all"][ma.group(1)] += ln["all_funds"]
                            tx_art["gf"][ma.group(1)] += ln["general_fund"]
                            tx_art["fed"][ma.group(1)] += ln["federal_funds"]
                    fsum = ln["general_fund"] + ln["federal_funds"] + ln["other_funds"]
                    if abs(ln["all_funds"] - fsum) > 1.0:
                        errors.append(f"{abbr} line {ln['id']} fund mismatch: {ln['all_funds']} vs {fsum}")
                    l_all += ln["all_funds"]
                    l_gf += ln["general_fund"]
                    l_fed += ln["federal_funds"]
                    l_oth += ln["other_funds"]
                if abs(p["all_funds"] - l_all) > 5.0:
                    errors.append(f"{abbr} prog {p['id']} mismatch: {p['all_funds']} vs {l_all}")
                p_all += p["all_funds"]
                p_gf += p["general_fund"]
                p_fed += p["federal_funds"]
                p_oth += p["other_funds"]
            if abs(d["all_funds"] - p_all) > 10.0:
                errors.append(f"{abbr} dept {d['id']} mismatch: {d['all_funds']} vs {p_all}")
            dept_sum_all += d["all_funds"]
            dept_sum_gf += d["general_fund"]
            dept_sum_fed += d["federal_funds"]
            dept_sum_oth += d["other_funds"]

        if abs(meta["total_all_funds"] - dept_sum_all) > 100.0:
            errors.append(f"{abbr} total_all_funds mismatch: {meta['total_all_funds']} vs {dept_sum_all}")
        if abs(meta["total_general_fund"] - dept_sum_gf) > 100.0:
            errors.append(f"{abbr} total_general_fund mismatch: {meta['total_general_fund']} vs {dept_sum_gf}")
        if line_count != meta["line_item_count"]:
            errors.append(f"{abbr} line_item_count mismatch: {meta['line_item_count']} vs {line_count}")

        pa_sum = sum(pa["all_funds"] for pa in st["policy_areas"])
        if abs(meta["total_all_funds"] - pa_sum) > 100.0:
            errors.append(f"{abbr} policy_areas sum mismatch: {meta['total_all_funds']} vs {pa_sum}")

        blob = json.dumps(meta)
        if "\u2014" in blob:
            errors.append(f"{abbr}: em dash found in state metadata/notes")

        bm = BENCHMARKS.get(abbr)
        if not bm:
            errors.append(f"{abbr}: no entry in benchmarks.json")
            continue
        for chk in bm["checks"]:
            got = metric_value(chk["metric"], meta, tx_art)
            if chk["kind"] == "lower_bound":
                if got > chk["value"] + chk["tol_usd"]:
                    errors.append(f"{abbr} {chk['metric']}: {got:,.0f} exceeds {chk['value']:,.0f} ({chk['document']})")
                continue
            if abs(got - chk["value"]) > chk["tol_usd"]:
                errors.append(
                    f"{abbr} {chk['metric']}: {got:,.2f} vs {chk['value']:,.0f} (off {got - chk['value']:+,.0f}; tol ${chk['tol_usd']:,}) [{chk['document']}; {chk['locator']}]"
                )

        # Every dollar figure in a scope note, GF definition or note must be a value the data
        # carries (meta, note_figures) or a figure cited in benchmarks.json.
        # Allowed: the headline totals, note_figures, and figures cited in benchmarks.json.
        # Not every number in meta (population, counts), so a wrong figure cannot pass by
        # colliding with something unrelated.
        allowed = [float(meta[k]) for k in NOTE_VALUE_KEYS if isinstance(meta.get(k), (int, float))]
        allowed += numeric_values(meta.get("note_figures", {}))
        allowed += [-float(meta.get("offsets_total", 0.0) or 0.0)]
        allowed += [c["value"] for c in bm["checks"]] + [c["value"] for c in bm.get("cited_figures", [])]
        for field in [meta.get("scope_note", ""), meta.get("gf_definition", ""), *meta.get("notes", [])]:
            for bad in BAD_NUMBER_RE.findall(field):
                errors.append(f"{abbr}: note uses a signed or raw-dollar figure ({bad!r}): {field[:90]}...")
            for num, unit in DOLLAR_RE.findall(field):
                if not literal_matches(num, unit or None, allowed):
                    errors.append(f"{abbr}: note figure ${num}{unit} matches no data value or cited figure: {field[:90]}...")

        print(
            f"  OK {abbr}: net=${meta['total_all_funds']/1e9:.2f}B gross=${meta['gross_bill_total']/1e9:.2f}B | "
            f"gf=${meta['total_general_fund']/1e9:.2f}B fed=${meta['total_federal_funds']/1e9:.2f}B | "
            f"{meta['dept_count']} depts, {meta['line_item_count']} lines, {len(bm['checks'])} official checks ({meta['enactment_status']})"
        )

    return errors


def check_prose() -> list[str]:
    errors: list[str] = []
    if not PROSE_FILE.exists():
        print("  (Prose file not written yet; skipping prose check)")
        return errors
    raw = PROSE_FILE.read_text()
    m = re.search(r"export default `(.*)`", raw, re.S)
    if not m:
        return ["Could not extract template string from src/content/state-budget-sankey.ts"]
    md = m.group(1)
    if "\u2014" in md:
        errors.append("Em dash found in prose!")
    if "<state-budget-sankey></state-budget-sankey>" not in md:
        errors.append("Missing <state-budget-sankey></state-budget-sankey> embed tag")

    ctx = json.loads((DATA_DIR / "context.json").read_text())
    tokens = re.findall(r"\{([a-zA-Z0-9_]+)\}", md)
    for tok in tokens:
        if tok not in ctx:
            errors.append(f"Unresolved prose token: {{{tok}}}")
        else:
            md = md.replace("{" + tok + "}", str(ctx[tok]))

    prose_only = re.sub(r"<[^>]+>", " ", md)
    words = re.findall(r"\b[\w$.%-]+\b", prose_only)
    print(f"  Prose word count (outside interactive): {len(words)} words (limit < 500)")
    if len(words) >= 500:
        errors.append(f"Prose too long: {len(words)} words (must be < 500)")
    return errors


def main() -> None:
    print("Verifying state budget JSONs...")
    errs = check_budgets()
    errs.extend(check_prose())
    if errs:
        print("\nVERIFICATION FAILED:")
        for e in errs:
            print(" -", e)
        sys.exit(1)
    print("\nALL BUDGET CHECKS PASSED.")


if __name__ == "__main__":
    main()
