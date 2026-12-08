"""Strict verification suite for state-budget-sankey JSON data and prose."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

GIZMO_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(GIZMO_DIR / "scripts"))
from textnorm import norm_text  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "public" / "data" / "state-budget-sankey"
PROSE_FILE = REPO_ROOT / "src" / "content" / "state-budget-sankey.ts"
RAW_DIR = GIZMO_DIR / "pipeline" / "raw"
AGENCY_DIR = GIZMO_DIR / "benchmarks_agency"
EXPLAIN_SRC_DIR = GIZMO_DIR / "explain_src"

BENCHMARKS_FILE = GIZMO_DIR / "benchmarks.json"
BENCHMARKS = json.loads(BENCHMARKS_FILE.read_text())["states"]
FUND_KEY = {"all": "all_funds", "gf": "general_fund", "fed": "federal_funds", "oth": "other_funds"}
BASIS_TERMS = ("chart", "excluded", "vetoed", "offsets")
NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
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


def check_budgets(only: set[str] | None = None) -> list[str]:
    errors: list[str] = []
    idx = json.loads((DATA_DIR / "index.json").read_text())
    states = idx["states"]
    if len(states) < 6:
        errors.append(f"Expected >= 6 states, got {len(states)}")

    for entry in states:
        abbr = entry["abbr"]
        if only and abbr not in only:
            continue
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

        errs_adj = check_adjustments(abbr, meta)
        errs_ag, ag_summary = check_agencies(abbr, st)
        errs_ex, ex_summary = check_explain(abbr, st, DATA_DIR)
        errors += errs_adj + errs_ag + errs_ex

        print(
            f"  {'OK' if not (errs_adj or errs_ag or errs_ex) else '!!'} {abbr}: net=${meta['total_all_funds']/1e9:.2f}B gross=${meta['gross_bill_total']/1e9:.2f}B | "
            f"gf=${meta['total_general_fund']/1e9:.2f}B fed=${meta['total_federal_funds']/1e9:.2f}B | "
            f"{meta['dept_count']} depts, {meta['line_item_count']} lines, {len(bm['checks'])} official checks ({meta['enactment_status']})"
            f"\n       {ag_summary}\n       {ex_summary}"
        )

    return errors


def dept_index(st: dict) -> dict[str, dict]:
    """Every department the bill has: chart departments plus ones removed whole by the parser."""
    out = {d["id"]: d for d in st["departments"]}
    for d in st.get("adjustment_only_departments", []):
        out[d["id"]] = {**d, "all_funds": 0.0, "general_fund": 0.0, "federal_funds": 0.0, "other_funds": 0.0}
    return out


def dept_value(d: dict, fund: str, basis: list[str]) -> float:
    v = 0.0
    for term in basis:
        if term == "chart":
            v += float(d.get(FUND_KEY[fund], 0.0))
        else:
            v += float(d.get("adj", {}).get(term, {}).get(fund, 0.0))
    return v


def check_adjustments(abbr: str, meta: dict) -> list[str]:
    """Per-department adjustments must add back to the state-level figures the notes quote."""
    errors: list[str] = []
    at = meta.get("adj_totals")
    if at is None:
        return [f"{abbr}: meta.adj_totals missing (rebuild with common.build_state_payload)"]
    pairs = [("excluded", meta.get("excluded_passthroughs", 0.0) or 0.0),
             ("vetoed", meta.get("vetoes_applied", 0.0) or 0.0),
             ("offsets", meta.get("offsets_total", 0.0) or 0.0)]
    for kind, want in pairs:
        if abs(at.get(kind, 0.0) - want) > 2.0:
            errors.append(
                f"{abbr}: per-department '{kind}' adjustments sum to {at.get(kind, 0.0):,.0f} but the state figure is {want:,.0f}"
                f" (parser must emit adj='{kind}' rows for every dollar it removes)"
            )
    return errors


def check_agencies(abbr: str, st: dict) -> tuple[list[str], str]:
    """Every department checked against an official per-agency figure (benchmarks_agency/<st>.json)."""
    f = AGENCY_DIR / f"{abbr.lower()}.json"
    if not f.exists():
        return [f"{abbr}: no agency benchmarks ({f.relative_to(GIZMO_DIR)})"], "no agency checks"
    bm = json.loads(f.read_text())
    errors: list[str] = []
    depts = dept_index(st)
    default_basis = bm["basis"]
    tol_default = float(bm["tol_usd"])
    for fund, terms in default_basis.items():
        if fund not in FUND_KEY or any(t not in BASIS_TERMS for t in terms):
            errors.append(f"{abbr}: bad basis {fund}={terms} in {f.name}")
    exempt = {e["dept_id"]: e for e in bm.get("exempt", [])}
    for e in exempt.values():
        if not e.get("reason"):
            errors.append(f"{abbr}: exemption for {e['dept_id']} has no reason")
        if e["dept_id"] not in depts:
            errors.append(f"{abbr}: exemption names unknown department {e['dept_id']}")

    rows = bm["rows"]
    # Union rows that share a department, so many-to-one and one-to-many matches compare whole groups.
    parent = list(range(len(rows)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner: dict[str, int] = {}
    for i, r in enumerate(rows):
        if not r.get("dept_ids"):
            tol_r = float(r.get("tol_usd", tol_default))
            if not r.get("no_dept_reason") or any(abs(float(v)) > tol_r for v in r["values"].values()):
                errors.append(f"{abbr}: official row '{r['printed_name']}' ({r['locator']}) maps to no department")
            continue
        for did in r["dept_ids"]:
            if did not in depts:
                errors.append(f"{abbr}: official row '{r['printed_name']}' maps to unknown department {did}")
                continue
            if did in exempt:
                errors.append(f"{abbr}: {did} is both exempt and mapped to '{r['printed_name']}'")
            if did in owner:
                parent[find(i)] = find(owner[did])
            else:
                owner[did] = i
    for did, d in depts.items():
        if did not in owner and did not in exempt:
            errors.append(f"{abbr}: department '{d['name']}' ({did}, ${d.get('all_funds', 0)/1e6:,.1f}M) has no official per-agency figure and no exemption")

    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(len(rows)):
        groups[find(i)].append(i)
    checked = 0
    for idxs in groups.values():
        grp = [rows[i] for i in idxs]
        dids = sorted({did for r in grp for did in r.get("dept_ids", []) if did in depts})
        if not dids:
            continue
        bases = {json.dumps(r.get("basis", default_basis), sort_keys=True) for r in grp}
        if len(bases) > 1:
            errors.append(f"{abbr}: rows {[r['printed_name'] for r in grp]} share departments but use different bases")
            continue
        basis = json.loads(bases.pop())
        tol = sum(float(r.get("tol_usd", tol_default)) for r in grp)
        funds = set.intersection(*[set(r["values"]) for r in grp])
        for fund in sorted(funds):
            want = sum(float(r["values"][fund]) for r in grp)
            got = sum(dept_value(depts[did], fund, basis.get(fund, basis.get("all", ["chart"]))) for did in dids)
            if abs(got - want) > tol:
                names = "; ".join(f"{r['printed_name']} [{r['locator']}]" for r in grp)
                errors.append(
                    f"{abbr} agency {fund}: {names}: data {got:,.0f} vs official {want:,.0f} (off {got - want:+,.0f}; tol ${tol:,.0f}) [{bm['document']}]"
                )
        checked += len(dids)
    ex_total = sum(depts[d].get("all_funds", 0.0) for d in exempt if d in depts)
    summary = f"{checked}/{len(depts)} agencies checked against {bm['short_doc']}" + (
        f", {len(exempt)} exempt (${ex_total/1e6:,.1f}M)" if exempt else "")
    return errors, summary


def node_index(st: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for d in st["departments"]:
        out["d:" + d["id"]] = d
        for p in d["programs"]:
            out["p:" + p["id"]] = p
            for ln in p["lines"]:
                out["l:" + ln["id"]] = ln
    return out


def check_explain(abbr: str, st: dict, data_dir: Path) -> tuple[list[str], str]:
    """Click-to-explain text: every node real, every plain sentence grounded in its quote, every
    quote word for word in its source (when pipeline/raw/ is present), coverage pinned."""
    f = data_dir / "explain" / f"{abbr.lower()}.json"
    if not f.exists():
        return [f"{abbr}: missing explain/{abbr.lower()}.json"], "no explanations"
    ex = json.loads(f.read_text())
    errors: list[str] = []
    nodes = node_index(st)
    sources = ex.get("sources", {})
    raw_texts: dict[str, str] = {}
    have_raw = RAW_DIR.exists()
    for key, src in sources.items():
        if not src.get("doc") or not src.get("url"):
            errors.append(f"{abbr}: explain source {key} needs doc and url")
        if have_raw:
            files = src.get("raw") or []
            files = [files] if isinstance(files, str) else files
            if not files:
                errors.append(f"{abbr}: explain source {key} names no raw text file")
            text = ""
            for fn in files:
                rp = RAW_DIR / fn
                if not rp.exists():
                    errors.append(f"{abbr}: explain source {key}: pipeline/raw/{fn} missing")
                else:
                    text += "\n" + rp.read_text(errors="replace")
            raw_texts[key] = norm_text(text, src.get("hyphens", "join"))

    for key, n in ex.get("nodes", {}).items():
        if key not in nodes:
            errors.append(f"{abbr}: explain node {key} is not in the state data (stale after a rebuild?)")
        q, pl = n.get("quote", ""), n.get("plain", "")
        if not q or not pl:
            errors.append(f"{abbr}: explain node {key} needs both quote and plain")
            continue
        if n.get("src") not in sources:
            errors.append(f"{abbr}: explain node {key} cites unknown source {n.get('src')}")
            continue
        if "\u2014" in pl:
            errors.append(f"{abbr}: em dash in plain sentence for {key}")
        if ":" in pl:
            errors.append(f"{abbr}: colon in plain sentence for {key}: {pl}")
        if len(pl.split()) > 45:
            errors.append(f"{abbr}: plain sentence for {key} runs {len(pl.split())} words (max 45)")
        qnums = {x.replace(",", "") for x in NUM_RE.findall(q)}
        for x in NUM_RE.findall(pl):
            if x.replace(",", "") not in qnums:
                errors.append(f"{abbr}: plain sentence for {key} has a number ({x}) its quote does not")
        if have_raw and n["src"] in raw_texts and norm_text(q) not in raw_texts[n["src"]]:
            errors.append(f"{abbr}: quote for {key} not found word for word in {n['src']}: {q[:80]}...")

    for term, a in ex.get("abbrev", {}).items():
        if not a.get("x") or a.get("src") not in sources:
            errors.append(f"{abbr}: abbreviation {term} needs an expansion and a known source")
        elif have_raw and a["src"] in raw_texts and norm_text(a["x"]).lower() not in raw_texts[a["src"]].lower():
            errors.append(f"{abbr}: abbreviation {term} = '{a['x']}' not found in {a['src']}")
        if a.get("fix_case") and term.isalpha():
            pat = re.compile(rf"\b{term.capitalize()}\b")
            for nk, nd in nodes.items():
                if pat.search(nd["name"]):
                    errors.append(f"{abbr}: title-cased '{term.capitalize()}' left in name {nd['name']!r}")
                    break

    # Coverage by dollars: lines with their own text, and lines covered by their own, program or agency text.
    keys = set(ex.get("nodes", {}))
    tot = own = anyc = 0.0
    for d in st["departments"]:
        for p in d["programs"]:
            for ln in p["lines"]:
                tot += ln["all_funds"]
                if "l:" + ln["id"] in keys:
                    own += ln["all_funds"]
                    anyc += ln["all_funds"]
                elif "p:" + p["id"] in keys or "d:" + d["id"] in keys:
                    anyc += ln["all_funds"]
    dept_cov = sum(1 for d in st["departments"] if "d:" + d["id"] in keys) / max(len(st["departments"]), 1)
    floors_f = EXPLAIN_SRC_DIR / "coverage_floors.json"
    floors = json.loads(floors_f.read_text()).get(abbr, {}) if floors_f.exists() else {}
    cov = {"own": own / tot, "any": anyc / tot, "agencies": dept_cov}
    for k, v in cov.items():
        if k in floors and v + 1e-4 < floors[k]:
            errors.append(f"{abbr}: explain coverage '{k}' fell to {v:.1%} (floor {floors[k]:.1%})")
    if not floors:
        errors.append(f"{abbr}: no coverage floor pinned in explain_src/coverage_floors.json")
    quote_note = "quotes checked against source" if have_raw else "quote check skipped (no pipeline/raw)"
    summary = (f"explain: {len(keys)} entries, lines with own text {cov['own']:.1%} of $, "
               f"with own/program/agency text {cov['any']:.1%}, agencies {cov['agencies']:.0%}; {quote_note}")
    return errors, summary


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
    global DATA_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", action="append", default=None,
                    help="Check only these states (repeatable); prose is still checked")
    ap.add_argument("--data-dir", type=Path, default=None,
                    help="Check a copy of public/data/state-budget-sankey (used by the perturbation tests)")
    args = ap.parse_args()
    if args.data_dir:
        DATA_DIR = args.data_dir.resolve()
    print("Verifying state budget JSONs...")
    errs = check_budgets({s.upper() for s in args.state} if args.state else None)
    errs.extend(check_prose())
    if errs:
        print("\nVERIFICATION FAILED:")
        for e in errs:
            print(" -", e)
        sys.exit(1)
    print("\nALL BUDGET CHECKS PASSED.")


if __name__ == "__main__":
    main()
