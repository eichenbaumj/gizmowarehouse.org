"""Wisconsin agency check: every department against the LFB's post-veto per-agency figures.

Source: Legislative Fiscal Bureau, "Summary of Provisions, 2025 Wisconsin Act 15" (July 2025),
pipeline/raw/wi_lfb_act15_summary.txt (pdftotext -layout of wi_lfb_act15_summary.pdf).

Independence: the parser reads the Act's Chapter 20 schedule (wi_act15.txt); this extractor reads
only the LFB document, which the parser never reads. It reads three printed tables per agency and
fails if they disagree with each other:

  Table 2  "Summary of Total All Funds Appropriations by Agency"  -> all funds (2025-26, 2026-27, 2025-27)
  Table 7  "Summary of General Fund Appropriations by Agency"     -> GPR (= our general fund)
  the "Budget Summary" box that opens each agency's section       -> GPR, FED, PR, SEG by year

The state JSON is read only to confirm that every department id in the crosswalk exists and that
every department is covered; no value is taken from it.

LFB's agency figures are appropriations including internal-service program and segregated revenue
(PR-S, SEG-S), which the chart nets out, so all funds and other funds compare on chart + excluded.
LFB's FED is PR-F plus SEG-F, the chart's federal funds; GPR is the chart's general fund.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

GIZMO_DIR = Path(__file__).resolve().parents[2]
RAW = GIZMO_DIR / "pipeline" / "raw" / "wi_lfb_act15_summary.txt"
STATE_JSON = GIZMO_DIR.parents[1] / "public" / "data" / "state-budget-sankey" / "states" / "wi.json"
OUT = GIZMO_DIR / "benchmarks_agency" / "wi.json"
URL = ("https://docs.legis.wisconsin.gov/misc/lfb/budget/2025_27_biennial_budget/"
       "202_summary_of_provisions_2025_act_15_july_2025_entire_document.pdf")

# LFB agency name (as printed in Tables 2 and 7) -> Chapter 20 section(s) of the Act's schedule.
# LFB reports appropriation obligation bond debt service as its own "agency"; the Act schedules it
# in 20.505 (Administration), so both LFB rows map to wi-20_505 and are compared as one group.
CROSSWALK: dict[str, list[str]] = {
    "Administration": ["20.505"],
    "Agriculture, Trade and Consumer Protection": ["20.115"],
    "Appropriation Obligation Bonds": ["20.505"],
    "Board for People with Developmental Disabilities": ["20.438"],
    "Board of Commissioners of Public Lands": ["20.507"],
    "Board on Aging and Long-Term Care": ["20.432"],
    "Building Commission": ["20.867"],
    "Child Abuse and Neglect Prevention Board": ["20.433"],
    "Children and Families": ["20.437"],
    "Circuit Courts": ["20.625"],
    "Compensation Reserves": [],
    "Corrections": ["20.410"],
    "Court of Appeals": ["20.660"],
    "District Attorneys": ["20.475"],
    "Educational Communications Board": ["20.225"],
    "Elections Commission": ["20.510"],
    "Employee Trust Funds": ["20.515"],
    "Employment Relations Commission": ["20.425"],
    "Environmental Improvement Fund": ["20.320"],
    "Ethics Commission": ["20.521"],
    "Financial Institutions": ["20.144"],
    "Fox River Navigational System Authority": ["20.373"],
    "Governor": ["20.525"],
    "Health Services": ["20.435"],
    "Higher Educational Aids Board": ["20.235"],
    "Historical Society": ["20.245"],
    "Insurance": ["20.145"],
    "Investment Board": ["20.536"],
    "Judicial Commission": ["20.665"],
    "Judicial Council": ["20.670"],
    "Justice": ["20.455"],
    "Kickapoo Reserve Management Board": ["20.385"],
    "Labor and Industry Review Commission": ["20.427"],
    "Legislature": ["20.765"],
    "Lieutenant Governor": ["20.540"],
    "Lower Wisconsin State Riverway Board": ["20.360"],
    "Medical College of Wisconsin": ["20.250"],
    "Military Affairs": ["20.465"],
    "Miscellaneous Appropriations": ["20.855"],
    "Natural Resources": ["20.370"],
    "Program Supplements": ["20.865"],
    "Public Defender": ["20.550"],
    "Public Instruction": ["20.255"],
    "Public Service Commission": ["20.155"],
    "Revenue": ["20.566"],
    "Safety and Professional Services": ["20.165"],
    "Secretary of State": ["20.575"],
    "Shared Revenue and Tax Relief": ["20.835"],
    "State Fair Park Board": ["20.190"],
    "State Treasurer": ["20.585"],
    "Supreme Court": ["20.680"],
    "Tourism": ["20.380"],
    "Transportation": ["20.395"],
    "University of Wisconsin System": ["20.285"],
    "Veterans Affairs": ["20.485"],
    "Wisconsin Economic Development Corporation": ["20.192"],
    "Wisconsin Technical College System": ["20.292"],
    "Workforce Development": ["20.445"],
}
# Agency section headings that differ from the Table 2 / Table 7 name.
SECTION_ALIAS = {"STATE FAIR PARK": "State Fair Park Board"}
NO_DEPT_REASON = {
    "Compensation Reserves": "Statewide pay-plan reserves, not an agency appropriation in the Chapter 20 schedule; "
                             "the chart excludes them (see the Wisconsin notes).",
}

ROW_RE = re.compile(
    r"^(?P<name>[A-Z][A-Za-z ,.&'-]+?)\s{2,}(?P<base>\$?[\d,]+|---)\s+\$?(?P<y1>[\d,]+)\s+\$?(?P<y2>[\d,]+)\s+\$?(?P<tot>[\d,]+)(\s|$)"
)
FUND_ROW_RE = re.compile(r"^(?P<fund>GPR|FED|PR-S|PR|SEG-L|SEG-S|SEG|TOTAL)(?: Total)?\s+(?P<rest>[-$\d].*)$")
OTHER_FUNDS = ("PR", "PR-S", "SEG", "SEG-L", "SEG-S")
NUM_RE = re.compile(r"\d[\d,]*")


def _int(s: str) -> int:
    return int(s.replace(",", "").replace("$", ""))


def _norm_name(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def read_pages() -> list[str]:
    if not RAW.exists():
        raise SystemExit(f"WI agency check: missing {RAW} (pdftotext -layout wi_lfb_act15_summary.pdf)")
    return RAW.read_text().split("\f")


def parse_agency_table(pages: list[str], title: str) -> tuple[dict[str, dict], int, int]:
    """Rows of Table 2 or Table 7: {name: {y1, y2, tot, page}}, plus the printed Total and the PDF page."""
    rows: dict[str, dict] = {}
    total = None
    first_page = None
    started = False
    for pn, page in enumerate(pages, 1):
        for line in page.splitlines():
            if title in line:
                started = True
                first_page = first_page or pn
                continue
            if not started:
                continue
            s = re.sub(r"\$\s+", "$", line.strip())
            s = re.sub(r"- (\$?\d)", r"-\1", s)
            if s.startswith("Total "):
                nums = [_int(x) for x in NUM_RE.findall(s)]
                total = nums[3]
                return rows, total, first_page
            m = ROW_RE.match(s)
            if m:
                y1, y2, tot = _int(m["y1"]), _int(m["y2"]), _int(m["tot"])
                if y1 + y2 != tot:
                    raise ValueError(f"WI LFB '{title}': {m['name']} years {y1:,} + {y2:,} != printed {tot:,}")
                rows[m["name"].strip()] = {"y1": y1, "y2": y2, "tot": tot, "page": pn}
    raise ValueError(f"WI LFB: table '{title}' has no Total line")


def parse_budget_summaries(pages: list[str]) -> dict[str, dict]:
    """The 'Budget Summary' box at the head of each agency section: fund -> (2025-26, 2026-27)."""
    out: dict[str, dict] = {}
    flat = [(pn, l) for pn, page in enumerate(pages, 1) for l in page.splitlines()]
    for i, (pn, line) in enumerate(flat):
        if not re.match(r"^\s*Budget Summary( by Funding Source)?\b", line):
            continue
        heading = next(l.strip() for _, l in reversed(flat[max(0, i - 8):i]) if l.strip())
        if heading != heading.upper():
            raise ValueError(f"WI LFB: Budget Summary at PDF p. {pn} has no agency heading (got {heading!r})")
        by_source = "by Funding Source" in line  # Shared Revenue: item rows between "GPR Total" ... "TOTAL"
        funds: dict[str, tuple[int, int]] = {}
        for _, l in flat[i + 1:i + 80]:
            if "Budget Change Item" in l or "TOTAL" in funds:
                break
            m = FUND_ROW_RE.match(l.strip())
            if not m:
                # A plain box prints its fund rows together; the first other line after them ends it.
                # (Indented text is the FTE column's prose, printed beside the fund rows.)
                if funds and l.strip() and not by_source and len(l) - len(l.lstrip()) < 30:
                    break
                continue
            nums = [_int(x) for x in NUM_RE.findall(m["rest"])]
            if m["fund"] in funds:
                raise ValueError(f"WI LFB: {heading}: fund {m['fund']} printed twice in its Budget Summary")
            funds[m["fund"]] = (nums[1], nums[2])
        if not funds:
            raise ValueError(f"WI LFB: {heading}: Budget Summary has no fund rows")
        out[heading] = {"funds": funds, "page": pn}
    return out


def supplement_not_in_schedule(pages: list[str]) -> tuple[int, int]:
    """LFB footnote: a Program Supplements item the LFB says is missing from the Chapter 20 schedule.

    Returns (amount, PDF page). The amount is the 2025-26 + 2026-27 figure of the starred row in
    the 'Joint Committee on Finance Supplemental Appropriations' table.
    """
    for pn, page in enumerate(pages, 1):
        if "inadvertently not included in the Chapter 20" not in page:
            continue
        if "Joint Committee on Finance Supplemental Appropriations" not in page:
            continue
        starred = [l for l in page.splitlines() if re.match(r"^\s*[A-Za-z ]+\*\s{2,}", l)]
        if len(starred) != 1:
            raise ValueError(f"WI LFB: expected one starred supplement row on PDF p. {pn}, found {starred}")
        nums = [_int(x) for x in NUM_RE.findall(starred[0])]
        if not starred[0].rstrip().endswith("GPR") or len(nums) != 2:
            raise ValueError(f"WI LFB: starred supplement row unreadable: {starred[0]!r}")
        return nums[0] + nums[1], pn
    raise ValueError("WI LFB: Program Supplements footnote not found")


def main() -> None:
    pages = read_pages()
    t2, t2_total, t2_page = parse_agency_table(pages, "Summary of Total All Funds Appropriations by Agency")
    t7, t7_total, t7_page = parse_agency_table(pages, "Summary of General Fund Appropriations by Agency")
    summ = parse_budget_summaries(pages)

    # Internal consistency of the LFB document itself.
    if sum(r["tot"] for r in t2.values()) != t2_total:
        raise ValueError(f"WI LFB Table 2 rows sum to {sum(r['tot'] for r in t2.values()):,}, printed Total {t2_total:,}")
    if sum(r["tot"] for r in t7.values()) != t7_total:
        raise ValueError(f"WI LFB Table 7 rows sum to {sum(r['tot'] for r in t7.values()):,}, printed Total {t7_total:,}")
    unmapped = sorted(set(t2) - set(CROSSWALK)) + sorted(set(t7) - set(CROSSWALK))
    if unmapped:
        raise ValueError(f"WI agency check: LFB agency names with no crosswalk entry: {unmapped}")
    missing = sorted(set(CROSSWALK) - set(t2))
    if missing:
        raise ValueError(f"WI agency check: crosswalk names not printed in Table 2: {missing}")
    summ_by_name: dict[str, dict] = {}
    for heading, v in summ.items():
        name = SECTION_ALIAS.get(heading) or next((n for n in CROSSWALK if n.upper() == heading), None)
        if name is None:
            raise ValueError(f"WI agency check: agency section '{heading}' has no crosswalk entry")
        summ_by_name[name] = v

    # Departments in the state JSON (ids and names only).
    st = json.loads(STATE_JSON.read_text())
    dept_names = {d["id"]: d["name"] for d in st["departments"]}
    dept_names.update({d["id"]: d["name"] for d in st.get("adjustment_only_departments", [])})

    sup_amt, sup_page = supplement_not_in_schedule(pages)

    rows = []
    covered: set[str] = set()
    for name, secs in CROSSWALK.items():
        r2 = t2[name]
        ids = [f"wi-{s.replace('.', '_')}" for s in secs]
        for did in ids:
            if did not in dept_names:
                raise ValueError(f"WI agency check: crosswalk maps '{name}' to {did}, not in the state data")
            covered.add(did)
        if not ids:
            rows.append({
                "printed_name": name, "dept_ids": [], "no_dept_reason": NO_DEPT_REASON[name],
                "locator": f"Table 2, PDF p. {r2['page']}", "values": {},
            })
            continue
        sm = summ_by_name.get(name)
        if sm is None:
            raise ValueError(f"WI agency check: no agency Budget Summary for '{name}'")
        f = sm["funds"]
        yrs = lambda k: f.get(k, (0, 0))  # noqa: E731 (a fund the box does not print is zero)
        # The three printed sources must agree before anything is compared with the data.
        box_y1 = sum(yrs(k)[0] for k in ("GPR", "FED", *OTHER_FUNDS))
        box_y2 = sum(yrs(k)[1] for k in ("GPR", "FED", *OTHER_FUNDS))
        if (box_y1, box_y2) != (r2["y1"], r2["y2"]):
            raise ValueError(f"WI LFB {name}: Budget Summary funds {box_y1:,}/{box_y2:,} vs Table 2 {r2['y1']:,}/{r2['y2']:,}")
        if "TOTAL" in f and f["TOTAL"] != (r2["y1"], r2["y2"]):
            raise ValueError(f"WI LFB {name}: Budget Summary TOTAL {f['TOTAL']} vs Table 2")
        gpr = t7.get(name)
        if gpr is None and "GPR" in f and sum(f["GPR"]):
            raise ValueError(f"WI LFB {name}: GPR in its Budget Summary but no Table 7 row")
        if gpr is not None and (gpr["y1"], gpr["y2"]) != yrs("GPR"):
            raise ValueError(f"WI LFB {name}: Table 7 GPR {gpr['y1']:,}/{gpr['y2']:,} vs Budget Summary {yrs('GPR')}")

        values = {
            "all": r2["tot"],
            "gf": gpr["tot"] if gpr else 0,
            "fed": sum(yrs("FED")),
            "oth": sum(sum(yrs(k)) for k in OTHER_FUNDS),
        }
        loc = (f"Table 2, PDF p. {r2['page']} (2025-26 ${r2['y1']:,}; 2026-27 ${r2['y2']:,}); "
               + (f"Table 7, PDF p. {gpr['page']} (GPR ${gpr['y1']:,}; ${gpr['y2']:,}); " if gpr else "Table 7: no row (no GPR); ")
               + f"agency Budget Summary, PDF p. {sm['page']} (FED, PR, SEG by year)")
        row = {"printed_name": name, "dept_ids": ids, "locator": loc, "values": values}
        if name == "Program Supplements":
            # The LFB prints a GPR supplement it says the Act's Chapter 20 schedule left out by
            # mistake; the chart follows the schedule, so the comparison takes that item back out.
            row["values"] = {**values, "all": values["all"] - sup_amt, "gf": values["gf"] - sup_amt}
            row["kind"] = "derived_from_official"
            row["note"] = (
                f"Printed all funds ${values['all']:,} and GPR ${values['gf']:,}, less ${sup_amt:,} GPR: the starred "
                f"Transportation item in the Joint Committee on Finance supplemental appropriations table (PDF p. {sup_page}), "
                "which the LFB footnote says 'was inadvertently not included in the Chapter 20 schedule of appropriations'."
            )
        rows.append(row)

    uncovered = sorted(set(dept_names) - covered)
    if uncovered:
        raise ValueError(f"WI agency check: departments with no LFB row: {[(d, dept_names[d]) for d in uncovered]}")

    out = {
        "state": "WI",
        "document": "Legislative Fiscal Bureau, Summary of Provisions, 2025 Wisconsin Act 15 (2025-27 budget, July 2025)",
        "short_doc": "LFB Summary of Provisions, Act 15 (Tables 2 and 7, agency budget summaries)",
        "url": URL,
        "kind": "official_printed",
        "tol_usd": 5,
        "basis": {"all": ["chart", "excluded"], "gf": ["chart"], "fed": ["chart"], "oth": ["chart", "excluded"]},
        "note": (
            "Post-veto biennial figures printed in whole dollars; values are 2025-26 plus 2026-27. LFB agency "
            "appropriations include internal-service PR-S and SEG-S, which the chart nets out, so all funds and other "
            "funds add the parser's per-department exclusions back. LFB FED = PR-F + SEG-F; GPR = general fund. "
            f"Table 2 total ${t2_total:,} includes Compensation Reserves, which is not an agency appropriation. "
            "Extractor reads only the LFB document; the parser never reads it."
        ),
        "raw": RAW.name,
        "raw_sha256": hashlib.sha256(RAW.with_suffix(".pdf").read_bytes()).hexdigest(),
        "rows": rows,
        "exempt": [],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"  agency WI: {len(rows)} LFB rows -> {len(covered)} departments ({OUT.relative_to(GIZMO_DIR)})")


if __name__ == "__main__":
    main()
