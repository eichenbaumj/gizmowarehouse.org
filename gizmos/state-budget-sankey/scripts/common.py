"""Shared helpers, taxonomy, and canonical JSON builder for state-budget-sankey."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "gizmos" / "state-budget-sankey" / "pipeline" / "raw"
OUT_DIR = REPO_ROOT / "public" / "data" / "state-budget-sankey"
STATES_OUT_DIR = OUT_DIR / "states"
EXPLAIN_SRC_DIR = REPO_ROOT / "gizmos" / "state-budget-sankey" / "explain_src"
ADJ_KINDS = ("excluded", "vetoed", "offsets")

POLICY_AREA_LABELS = {
    "health": "Medicaid & Health",
    "k12": "K-12 Education",
    "higher_ed": "Higher Education",
    "human_services": "Human Services",
    "transportation": "Transportation",
    "public_safety": "Public Safety & Corrections",
    "natural_econ": "Natural Resources & Commerce",
    "general_gov": "General Government & Debt",
}

POLICY_AREA_ORDER = [
    "health",
    "k12",
    "higher_ed",
    "human_services",
    "transportation",
    "public_safety",
    "natural_econ",
    "general_gov",
]

# US Census Bureau Vintage 2024 state population estimates (used for per-resident lens)
STATE_POPULATIONS = {
    "FL": 23372215,
    "GA": 11180878,
    "NC": 11046024,
    "OH": 11883304,
    "TX": 31290831,
    "VA": 8811195,
    "WA": 7958180,
    "WI": 5960975,
}


def clean_ws(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def make_short_name(name: str) -> str:
    s = clean_ws(name)
    replacements = [
        ("Department of ", "Dept. of "),
        ("Department for ", "Dept. for "),
        ("Commission on ", "Comm. on "),
        ("Office of the ", ""),
        ("Office of ", ""),
        ("Administration of ", "Admin. of "),
        ("Board of ", "Bd. of "),
        ("Health and Human Services", "Health & Human Svcs"),
        ("Health & Human Services", "Health & Human Svcs"),
        ("Public Safety and Corrections", "Public Safety & Corr."),
        ("Agriculture and Consumer Services", "Agriculture"),
        ("Behavioral Health and Developmental Services", "Behavioral Health & Dev."),
        ("Developmental Disabilities", "Dev. Disabilities"),
        ("Transportation and Public Facilities", "Transportation"),
        ("Natural and Historic Resources", "Natural & Historic Res."),
        ("Environmental Protection", "Env. Protection"),
        ("Environmental Quality", "Env. Quality"),
        ("Workforce Development", "Workforce Dev."),
        ("Community College System", "Community Colleges"),
        ("University of North Carolina", "UNC"),
        ("Higher Education", "Higher Ed"),
        ("Children and Families", "Children & Families"),
        ("Economic Development", "Econ. Development"),
        ("Administrative Services", "Admin. Services"),
        ("Rehabilitation", "Rehab"),
        ("Management and Budget", "Mgmt & Budget"),
        ("Information Technology", "IT"),
    ]
    for old, new in replacements:
        s = s.replace(old, new)
    return clean_ws(s)


def slugify_id(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:64] or "item"


def classify_policy_area_by_name(dept_name: str, fallback: str = "general_gov") -> str:
    """Keyword heuristic for mapping an agency name into the 8 harmonized policy buckets."""
    n = dept_name.lower()

    # Check K-12 before Higher Ed because "Education" alone usually means K-12
    if any(k in n for k in [
        "public instruction", "public education", "direct aid to public education",
        "school aid", "school facilities", "elementary and secondary", "early learning",
        "educational television", "school for the deaf", "school for the blind",
        "governor morehead school", "school of science and mathematics",
        "early childhood", "teacher retirement", "teachers' retirement",
        "superintendent of public instruction", "k-12", "bright from the start",
    ]):
        return "k12"
    if n in ("department of education", "ohio department of education and workforce",
             "education, department of", "department of education, central office operations",
             "texas education agency"):
        return "k12"

    if any(k in n for k in [
        "university", "college", "higher education", "board of regents", "regents",
        "polytechnic", "community college", "technical college", "student finance",
        "student assistance", "state university", "higher ed", "medical school",
        "medical college", "institute of technology", "a & m", "a&m", "a&t",
        "texas tech", "texas state", "virginia tech", "old dominion", "james madison",
        "william and mary", "george mason", "radford", "longwood", "christopher newport",
        "norfolk state", "virginia state", "virginia military", "richard bland",
        "eastern virginia", "scholarships", "tuition", "state council of higher",
    ]):
        return "higher_ed"

    if any(k in n for k in [
        "medicaid", "medical assistance", "health care", "healthcare",
        "department of health", "public health", "community health",
        "behavioral health", "mental health", "developmental disabilities",
        "developmental services", "substance abuse", "health services",
        "health and family", "health benefits", "opioid", "health professions",
        "cancer", "health facility", "deaf and hard", "blind and vision",
        "aging", "elder affairs", "persons with disabilities", "human services",
        "social services", "children and families", "child", "family and protective",
        "family services", "job and family", "veterans", "housing",
        "vocational rehabilitation", "employment commission", "workforce",
        "opportunities for ohioans", "health and human",
    ]):
        # Split Health vs Human Services cleanly
        if any(k in n for k in [
            "medicaid", "medical assistance", "health care", "healthcare",
            "community health", "public health", "department of health",
            "behavioral health", "mental health", "substance abuse",
            "health services", "health benefits", "health professions",
            "opioid", "health facility", "health service regulation",
            "health and human services commission", "state health services",
        ]):
            return "health"
        return "human_services"

    if any(k in n for k in [
        "transportation", "highway", "motor vehicle", "aviation", "rail",
        "transit", "turnpike", "road", "bridge", "port", "ferry",
    ]):
        return "transportation"

    if any(k in n for k in [
        "correction", "rehabilitation and correction", "prison", "juvenile",
        "youth services", "public safety", "state police", "highway patrol",
        "law enforcement", "criminal justice", "attorney general", "legal affairs",
        "judiciary", "judicial", "court", "supreme court", "indigent defense",
        "public defender", "district attorney", "prosecuting", "emergency management",
        "military", "adjutant general", "fire", "forensic", "homeland security",
        "parole", "pardons", "offender", "crime", "bureau of investigation",
        "peace officer", "sheriff", "marshal", "clemency",
    ]):
        return "public_safety"

    if any(k in n for k in [
        "natural resources", "agriculture", "environmental", "ecology",
        "conservation", "forestry", "wildlife", "fish", "parks", "water",
        "commerce", "economic development", "energy", "tourism", "citrus",
        "labor", "industrial commission", "workers' compensation", "marine",
        "soil", "air quality", "geology", "historic resources", "cultural",
        "arts council", "development", "community affairs", "utility",
        "railroad commission", "oil", "mining", "clean water",
    ]):
        return "natural_econ"

    if any(k in n for k in [
        "education", "school",
    ]):
        return "k12"

    return fallback


def load_abbrev(abbr: str) -> dict[str, dict[str, Any]]:
    """Shared + per-state abbreviation map (explain_src/abbrev.json, explain_src/<st>.abbrev.json).

    Each entry: {"x": expansion, "src": source key, "loc": locator, "fix_case": bool}.
    fix_case=True means the parser's title-casing turns the acronym into a word ("Fsp"),
    so names get it restored to upper case ("FSP").
    """
    out: dict[str, dict[str, Any]] = {}
    for f in (EXPLAIN_SRC_DIR / "abbrev.json", EXPLAIN_SRC_DIR / f"{abbr.lower()}.abbrev.json"):
        if f.exists():
            out.update(json.loads(f.read_text()).get("terms", {}))
    return out


def fix_acronyms(name: str, abbrev: dict[str, dict[str, Any]]) -> str:
    """Restore title-cased acronyms ("Fsp", "Cps") to upper case for terms flagged fix_case."""
    for term, ent in abbrev.items():
        if ent.get("fix_case") and term.isalpha() and term.isupper() and len(term) >= 2:
            name = re.sub(rf"\b{term.capitalize()}\b", term, name)
    return name


def _fund_vec(gf: float, fed: float, oth: float) -> dict[str, float]:
    return {"all": gf + fed + oth, "gf": gf, "fed": fed, "oth": oth}


def build_state_payload(
    *,
    meta: dict[str, Any],
    raw_lines: list[dict[str, Any]],
    notes: list[str] | None = None,
    excluded_passthroughs: float = 0.0,
    describe_offsets: bool = True,
) -> dict[str, Any]:
    """
    Aggregate raw line items into canonical Dept -> Program -> LineItem hierarchy.

    Each item in raw_lines must have:
      dept_id, dept_name, policy_area, program_id, program_name,
      line_id, line_name, general_fund, federal_funds, other_funds
    Optional: fy1, fy2, citation, dept_short_name,
      adj ("excluded" | "vetoed"): the row is not a chart line but an amount the parser took
      out of this department (positive = removed). It is recorded on the department as
      dept["adj"][kind] so agency checks can rebuild the bill's own per-agency figure.
      Negative amounts set aside as offsets are recorded the same way under "offsets".
      bill_fy1, bill_fy2 (the amounts as printed in the bill, kept when a parser
      nets an agency-level deduction out of the line; emitted as bill_* only when
      they differ from the netted line total so the ledger can show both).
    """
    notes = list(notes or [])
    offsets_total = 0.0
    abbrev = load_abbrev(str(meta.get("abbr", "")))
    # dept_id -> kind -> fund vector; dept_id -> (name, policy_area) for departments with no chart lines
    dept_adj: dict[str, dict[str, dict[str, float]]] = {}
    dept_info: dict[str, tuple[str, str]] = {}

    def add_adj(d_id: str, kind: str, gf: float, fed: float, oth: float) -> None:
        v = dept_adj.setdefault(d_id, {}).setdefault(kind, {"all": 0.0, "gf": 0.0, "fed": 0.0, "oth": 0.0})
        for k, x in _fund_vec(gf, fed, oth).items():
            v[k] += x

    # Group raw lines cleanly: consolidate identical (dept, program, line_id, line_name)
    depts_map: dict[str, dict[str, Any]] = {}

    for row in raw_lines:
        gf = float(row.get("general_fund", 0.0) or 0.0)
        fed = float(row.get("federal_funds", 0.0) or 0.0)
        oth = float(row.get("other_funds", 0.0) or 0.0)
        tot = gf + fed + oth
        d_id0 = str(row["dept_id"])
        dept_info.setdefault(d_id0, (fix_acronyms(clean_ws(str(row["dept_name"])), abbrev), str(row["policy_area"])))

        if row.get("adj"):
            if row["adj"] not in ("excluded", "vetoed"):
                raise ValueError(f"Unknown adj kind: {row['adj']}")
            add_adj(d_id0, row["adj"], gf, fed, oth)
            continue

        # Separate strictly negative lines (offsets / lapses / rebates) so Sankey stays positive
        if tot < 0 or gf < 0 or fed < 0 or oth < 0:
            # Clamp negative fund components if net total > 0? No: if any component < 0, check if
            # the whole line is negative vs. a small accounting offset.
            if tot <= 0:
                offsets_total += tot
                add_adj(d_id0, "offsets", gf, fed, oth)
                continue
            # Rare case: positive total with one negative fund adjustment -> track negative component as offset
            if gf < 0:
                offsets_total += gf
                add_adj(d_id0, "offsets", gf, 0.0, 0.0)
                gf = 0.0
            if fed < 0:
                offsets_total += fed
                add_adj(d_id0, "offsets", 0.0, fed, 0.0)
                fed = 0.0
            if oth < 0:
                offsets_total += oth
                add_adj(d_id0, "offsets", 0.0, 0.0, oth)
                oth = 0.0
            tot = gf + fed + oth
            if tot <= 0:
                continue

        if tot == 0:
            continue

        d_id = d_id0
        d_name = dept_info[d_id][0]
        p_area = str(row["policy_area"])
        if p_area not in POLICY_AREA_LABELS:
            raise ValueError(f"Unknown policy_area: {p_area}")

        if d_id not in depts_map:
            depts_map[d_id] = {
                "id": d_id,
                "name": d_name,
                "short_name": row.get("dept_short_name") or make_short_name(d_name),
                "policy_area": p_area,
                "programs_map": {},
            }

        dept = depts_map[d_id]
        prog_id = str(row["program_id"])
        prog_name = fix_acronyms(clean_ws(str(row["program_name"])), abbrev)
        if prog_id not in dept["programs_map"]:
            dept["programs_map"][prog_id] = {
                "id": prog_id,
                "name": prog_name,
                "lines_map": {},
            }

        prog = dept["programs_map"][prog_id]
        line_name = fix_acronyms(clean_ws(str(row["line_name"])), abbrev)
        line_key = (str(row["line_id"]), line_name)
        if line_key not in prog["lines_map"]:
            prog["lines_map"][line_key] = {
                "id": str(row["line_id"]),
                "name": line_name,
                "all_funds": 0.0,
                "general_fund": 0.0,
                "federal_funds": 0.0,
                "other_funds": 0.0,
                "fy1": 0.0,
                "fy2": 0.0,
                "has_fy": False,
                "bill_fy1": 0.0,
                "bill_fy2": 0.0,
                "has_bill": False,
                "citations": set(),
            }
        ln = prog["lines_map"][line_key]
        ln["all_funds"] += tot
        ln["general_fund"] += gf
        ln["federal_funds"] += fed
        ln["other_funds"] += oth
        if row.get("fy1") is not None or row.get("fy2") is not None:
            ln["fy1"] += float(row.get("fy1") or 0.0)
            ln["fy2"] += float(row.get("fy2") or 0.0)
            ln["has_fy"] = True
        if row.get("bill_fy1") is not None or row.get("bill_fy2") is not None:
            ln["bill_fy1"] += float(row.get("bill_fy1") or 0.0)
            ln["bill_fy2"] += float(row.get("bill_fy2") or 0.0)
            ln["has_bill"] = True
        if row.get("citation"):
            ln["citations"].add(str(row["citation"]))

    departments: list[dict[str, Any]] = []
    policy_agg = {
        pid: {
            "id": pid,
            "name": POLICY_AREA_LABELS[pid],
            "all_funds": 0.0,
            "general_fund": 0.0,
            "federal_funds": 0.0,
            "other_funds": 0.0,
            "dept_count": 0,
            "line_item_count": 0,
        }
        for pid in POLICY_AREA_ORDER
    }

    total_prog_count = 0
    total_line_count = 0

    for d_raw in depts_map.values():
        programs: list[dict[str, Any]] = []
        d_all = d_gf = d_fed = d_oth = 0.0
        d_line_count = 0

        for p_raw in d_raw["programs_map"].values():
            lines: list[dict[str, Any]] = []
            p_all = p_gf = p_fed = p_oth = 0.0
            for ln in p_raw["lines_map"].values():
                all_v = round(ln["all_funds"], 2)
                gf_v = round(ln["general_fund"], 2)
                fed_v = round(ln["federal_funds"], 2)
                oth_v = round(ln["other_funds"], 2)
                # Ensure exact float reconciliation
                all_v = round(gf_v + fed_v + oth_v, 2)
                if all_v <= 0:
                    continue
                item: dict[str, Any] = {
                    "id": ln["id"],
                    "name": ln["name"],
                    "all_funds": all_v,
                    "general_fund": gf_v,
                    "federal_funds": fed_v,
                    "other_funds": oth_v,
                }
                if ln["has_fy"]:
                    item["fy1"] = round(ln["fy1"], 2)
                    item["fy2"] = round(ln["fy2"], 2)
                if ln["has_bill"]:
                    bill_total = round(ln["bill_fy1"] + ln["bill_fy2"], 2)
                    if abs(bill_total - all_v) > 1.0:
                        item["bill_fy1"] = round(ln["bill_fy1"], 2)
                        item["bill_fy2"] = round(ln["bill_fy2"], 2)
                        item["bill_total"] = bill_total
                if ln["citations"]:
                    cits = sorted(ln["citations"])
                    item["citation"] = cits[0] if len(cits) == 1 else f"{cits[0]} (+{len(cits)-1})"
                lines.append(item)
                p_all += all_v
                p_gf += gf_v
                p_fed += fed_v
                p_oth += oth_v

            if not lines:
                continue
            lines.sort(key=lambda x: x["all_funds"], reverse=True)
            programs.append({
                "id": p_raw["id"],
                "name": p_raw["name"],
                "all_funds": round(p_all, 2),
                "general_fund": round(p_gf, 2),
                "federal_funds": round(p_fed, 2),
                "other_funds": round(p_oth, 2),
                "lines": lines,
            })
            d_all += p_all
            d_gf += p_gf
            d_fed += p_fed
            d_oth += p_oth
            d_line_count += len(lines)

        if not programs:
            continue
        programs.sort(key=lambda x: x["all_funds"], reverse=True)
        dept_obj = {
            "id": d_raw["id"],
            "name": d_raw["name"],
            "short_name": d_raw["short_name"],
            "policy_area": d_raw["policy_area"],
            "all_funds": round(d_all, 2),
            "general_fund": round(d_gf, 2),
            "federal_funds": round(d_fed, 2),
            "other_funds": round(d_oth, 2),
            "programs": programs,
        }
        if d_raw["id"] in dept_adj:
            dept_obj["adj"] = _round_adj(dept_adj[d_raw["id"]])
        departments.append(dept_obj)
        total_prog_count += len(programs)
        total_line_count += d_line_count

        pa = policy_agg[d_raw["policy_area"]]
        pa["all_funds"] += d_all
        pa["general_fund"] += d_gf
        pa["federal_funds"] += d_fed
        pa["other_funds"] += d_oth
        pa["dept_count"] += 1
        pa["line_item_count"] += d_line_count

    departments.sort(key=lambda x: x["all_funds"], reverse=True)

    # Departments the parser removed whole (every dollar excluded, vetoed or negative): kept so the
    # agency checks can still match the bill's printed figure for them.
    shown = {d["id"] for d in departments}
    adjustment_only = [
        {"id": d_id, "name": dept_info[d_id][0], "policy_area": dept_info[d_id][1], "adj": _round_adj(a)}
        for d_id, a in dept_adj.items()
        if d_id not in shown and any(abs(v["all"]) > 0.5 for v in a.values())
    ]
    adj_totals = {k: 0.0 for k in ADJ_KINDS}
    for a in dept_adj.values():
        for k, v in a.items():
            adj_totals[k] += v["all"]

    policy_areas = []
    for pid in POLICY_AREA_ORDER:
        pa = policy_agg[pid]
        if pa["all_funds"] > 0:
            policy_areas.append({
                "id": pa["id"],
                "name": pa["name"],
                "all_funds": round(pa["all_funds"], 2),
                "general_fund": round(pa["general_fund"], 2),
                "federal_funds": round(pa["federal_funds"], 2),
                "other_funds": round(pa["other_funds"], 2),
                "dept_count": pa["dept_count"],
                "line_item_count": pa["line_item_count"],
            })
    policy_areas.sort(key=lambda x: x["all_funds"], reverse=True)

    tot_all = round(sum(d["all_funds"] for d in departments), 2)
    tot_gf = round(sum(d["general_fund"] for d in departments), 2)
    tot_fed = round(sum(d["federal_funds"] for d in departments), 2)
    tot_oth = round(sum(d["other_funds"] for d in departments), 2)

    if offsets_total < -1 and describe_offsets:
        notes.append(
            f"Negative amounts (offsets, rebates, lapses) totaling ${-offsets_total/1e6:.1f}M are set aside so Sankey ribbons stay positive."
        )

    full_meta = {
        **meta,
        "total_all_funds": tot_all,
        "total_general_fund": tot_gf,
        "total_federal_funds": tot_fed,
        "total_other_funds": tot_oth,
        "excluded_passthroughs": round(excluded_passthroughs, 2),
        # The bill's own total: what the chart shows, plus exclusions, less negative amounts set aside.
        "gross_bill_total": round(tot_all + excluded_passthroughs + offsets_total, 2),
        "offsets_total": round(offsets_total, 2),
        "adj_totals": {k: round(v, 2) for k, v in adj_totals.items()},
        "dept_count": len(departments),
        "program_count": total_prog_count,
        "line_item_count": total_line_count,
        "notes": notes,
    }

    payload: dict[str, Any] = {
        "meta": full_meta,
        "policy_areas": policy_areas,
        "departments": departments,
    }
    if adjustment_only:
        payload["adjustment_only_departments"] = adjustment_only
    return payload


def _round_adj(a: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    return {
        k: {f: round(x, 2) for f, x in v.items()}
        for k, v in a.items()
        if any(abs(x) > 0.005 for x in v.values())
    }


def write_state_json(abbr: str, payload: dict[str, Any]) -> Path:
    STATES_OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = STATES_OUT_DIR / f"{abbr.lower()}.json"
    out.write_text(json.dumps(payload, separators=(",", ":")))
    return out
