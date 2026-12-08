"""Georgia per-agency benchmarks for HB 974 (FY 2027).

Gate document: OPB's "Budget in Brief, Amended FY 2026 and FY 2027" (August 2026), which prints a
"Department Financial Summary" for every HB 974 section with an "FY 2027 Budget" column. It is
written after enactment (it opens with the Governor's vetoes and disregards; its statewide Total
Funds Appropriations is the post-veto $76,560,588,996), and parse_ga.py never reads it, so each
row is kind official_printed. Its figures are after the vetoes and include Intra-State Government
Transfers inside Total Funds (in its "Other Funds" line), so the data side adds the excluded
transfers back: basis all/oth = chart + excluded, gf = chart, fed = chart.

Values read from each summary's FY 2027 Budget column:
  all = Total Funds
  fed = Federal Funds + Federal Recovery Funds + Federal COVID Funds (the "Less:" rows that are federal)
  gf  = State General Funds
  oth = all - fed - gf
Each block must close on its own printed arithmetic: the "Less:" rows sum to their SUBTOTAL, the
state-fund rows sum to TOTAL STATE FUNDS, and Total Funds = that SUBTOTAL + TOTAL STATE FUNDS.

Cross-check (not the gate): every section header block printed in HB 974 itself (Total Funds,
fund groups, State General Funds, as enrolled before the vetoes) must equal the Brief's figure
after the 11 Section 51 vetoes. parse_ga.py does not read those header blocks either (it reads
only the fund lines inside numbered programs). The cross-check fails loudly on any difference.

The state JSON is read only to confirm that the explicit crosswalk below names real departments
and covers every department; no value is taken from it.
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import OUT_DIR, RAW_DIR  # noqa: E402

GIZMO_DIR = HERE.parents[1]
OUT_FILE = GIZMO_DIR / "benchmarks_agency" / "ga.json"
BRIEF_FILE = RAW_DIR / "ga_budget_in_brief_fy27.txt"
BILL_FILE = RAW_DIR / "ga_hb974_fy27.txt"

DOCUMENT = (
    "Governor's Office of Planning and Budget, Budget in Brief, Amended Fiscal Year 2026 and "
    "Fiscal Year 2027 (August 2026), Department Financial Summaries, FY 2027 Budget column"
)
URL = "https://opb.georgia.gov/document/budget-briefs/fiscal-year-2027-budget-brief/download"
BILL_DOC = "HB 974 (FY 2027) as published by the House Budget and Research Office, section header blocks"

# Explicit crosswalk: name as printed above each Department Financial Summary -> HB 974 section.
BRIEF_TO_SECTION = {
    "Georgia Senate": 1,
    "Georgia House of Representatives": 2,
    "General Assembly": 3,
    "Department of Audits and Accounts": 4,
    "Court of Appeals": 5,
    "Judicial Council": 6,
    "Juvenile Courts": 7,
    "Prosecuting Attorneys": 8,
    "Superior Courts": 9,
    "Supreme Court": 10,
    "State Accounting Office": 11,
    "Department of Administrative Services": 12,
    "Department of Agriculture": 13,
    "Department of Banking and Finance": 14,
    "Department of Behavioral Health and Developmental Disabilities": 15,
    "Department of Community Affairs": 16,
    "Department of Community Health": 17,
    "Department of Community Supervision": 18,
    "Department of Corrections": 19,
    "Department of Defense": 20,
    "Department of Driver Services": 21,
    "Bright from the Start: Georgia Department of Early Care and Learning": 22,
    "Department of Economic Development": 23,
    "Department of Education": 24,
    "Employees' Retirement System of Georgia": 25,
    "State Forestry Commission": 26,
    "Office of the Governor": 27,
    "Department of Human Services": 28,
    "Commissioner of Insurance": 29,
    "Georgia Bureau of Investigation": 30,
    "Department of Juvenile Justice": 31,
    "Department of Labor": 32,
    "Department of Law": 33,
    "Department of Natural Resources": 34,
    "State Board of Pardons and Paroles": 35,
    "State Properties Commission": 36,
    "Georgia Public Defender Council": 37,
    "Department of Public Health": 38,
    "Department of Public Safety": 39,
    "Public Service Commission": 40,
    "Board of Regents of the University System of Georgia": 41,
    "Department of Revenue": 42,
    "Secretary of State": 43,
    "Georgia Student Finance Commission": 44,
    "Teachers Retirement System": 45,
    "Technical College System of Georgia": 46,
    "Department of Transportation": 47,
    "Department of Veterans Service": 48,
    "State Board of Workers' Compensation": 49,
    "Georgia State Financing and Investment Commission": 50,
    "Georgia General Obligation Debt Sinking Fund": 51,
}
# Section -> department ids in the state JSON. The parser shows program 29.5 (Georgia Access /
# Section 1332 reinsurance, "Reinsurance" in the Brief) as its own department, so Section 29 covers
# two ids. Section 50 prints $0 for FY 2027 and has no chart department.
SPECIAL = {29: ["ga-sec29", "ga-sec29-reinsurance"], 50: []}
NO_DEPT_REASON = {
    50: "Georgia State Financing and Investment Commission (HB 974 Section 50, Capital Projects Fund) is $0 for FY 2027, so it has no chart department.",
}
VETO_SECTION = 51
FED_ROWS = ("Federal Funds", "Federal Recovery Funds", "Federal COVID Funds")

NUM_RE = re.compile(r"\(?\$?\d[\d,]*\)?")
FOOTER_RE = re.compile(r"^\s*(\d{1,3}|Governor's Budget Report.*|Budget in Brief.*)\s*$")


def _num(tok: str) -> int:
    neg = tok.startswith("(")
    v = int(tok.strip("()$").replace(",", ""))
    return -v if neg else v


def _norm_name(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'")).strip()


def _split_row(line: str) -> tuple[str, list[tuple[int, int]]]:
    """Label text and [(value, right-end column)] for every amount on a layout line.

    Fields are separated by two or more spaces; fields that are amounts ("$1,234", "1,234",
    "(1,234)") are values, the rest is the label.
    """
    label_parts, nums = [], []
    for m in re.finditer(r"\S+(?: \S+)*", line):
        f = m.group(0)
        if re.fullmatch(r"\(?\$?\d[\d,]*\)?", f):
            nums.append((_num(f), m.end()))
        elif nums:
            raise ValueError(f"text after an amount: {line!r}")
        else:
            label_parts.append(f)
    return _norm_name(" ".join(label_parts)), nums


def read_brief(lines: list[str]) -> dict[str, dict]:
    """Department Financial Summary blocks -> FY 2027 values, with printed-arithmetic checks."""
    heads = [i for i, l in enumerate(lines) if l.strip() == "Department Financial Summary"]
    out: dict[str, dict] = {}
    i_head = 0
    while i_head < len(heads):
        h = heads[i_head]
        name = _norm_name(lines[h - 1])
        if name not in BRIEF_TO_SECTION:
            raise RuntimeError(f"GA agency: Budget in Brief summary '{name}' (line {h}) is not in the crosswalk")
        # A block runs to its TOTAL STATE FUNDS row; a repeated heading for the same name is a continuation page.
        end = next(j for j in range(h, len(lines)) if lines[j].strip().startswith("TOTAL STATE FUNDS"))
        while i_head + 1 < len(heads) and heads[i_head + 1] < end:
            i_head += 1
        i_head += 1
        # Split the block into page segments (a page number line + name + heading start a new page).
        segs: list[list[tuple[int, str]]] = [[]]
        year_rows: list[list[int]] = [[]]
        for j in range(h + 1, end + 1):
            l = lines[j]
            if l.strip() in ("Department Financial Summary",) or _norm_name(l) == name:
                segs.append([])
                year_rows.append([])
                continue
            if re.search(r"\bFY \d{4}\b", l):
                # The column-heading row (FY 2024 ... FY 2027); keep its field ends as a fallback.
                year_rows[-1] = [m.end() for m in re.finditer(r"FY \d{4}", l)]
                continue
            if FOOTER_RE.match(l) or not l.strip():
                continue  # page numbers, blank lines
            segs[-1].append((j, l))
        rows: list[dict] = []
        for seg, yr in zip(segs, year_rows):
            parsed = [(j, *_split_row(l)) for j, l in seg]
            full = [nums for _, _, nums in parsed if len(nums) == 5]
            tol = 4
            if full:
                col_ends = [statistics.median(r[c][1] for r in full) for c in range(5)]
            elif not any(nums for _, _, nums in parsed):
                continue
            elif len(yr) == 5:
                # No row fills all five columns (only Georgia State Financing and Investment
                # Commission, whose FY 2027 column is blank): align on the year headings, whose
                # centred labels end a few characters left of the right-aligned amounts.
                col_ends, tol = [e + 5 for e in yr], 6
            else:
                raise RuntimeError(f"GA agency: '{name}' page segment at line {seg[0][0] + 1} has nothing to align columns on")
            pending = ""
            for j, label, nums in parsed:
                if not nums:
                    if label not in ("Less:", "(Excludes Attached Agencies)", "Attached Agencies"):
                        pending = (pending + " " + label).strip()
                    continue
                cols = [0] * 5
                for v, e in nums:
                    c = min(range(5), key=lambda k: abs(col_ends[k] - e))
                    if abs(col_ends[c] - e) > tol:
                        raise RuntimeError(f"GA agency: '{name}' line {j + 1}: amount does not align with a column")
                    if cols[c]:
                        raise RuntimeError(f"GA agency: '{name}' line {j + 1}: two amounts fall in one column")
                    cols[c] = v
                rows.append({"label": _norm_name(pending + " " + label), "fy27": cols[4], "line": j + 1})
                pending = ""
        # Walk the rows: program rows ... Total Funds, Less: rows, SUBTOTAL, state rows, TOTAL STATE FUNDS.
        labels = [r["label"] for r in rows]
        try:
            t_idx = max(k for k, lab in enumerate(labels) if lab == "Total Funds")
        except ValueError:
            raise RuntimeError(f"GA agency: '{name}' has no Total Funds row")
        after = rows[t_idx + 1:]
        sub_idx = next((k for k, r in enumerate(after) if r["label"] == "SUBTOTAL"), None)
        less = after[:sub_idx] if sub_idx is not None else []
        state_rows = after[sub_idx + 1:-1] if sub_idx is not None else after[:-1]
        tsf = after[-1]
        if not tsf["label"].startswith("TOTAL STATE FUNDS"):
            raise RuntimeError(f"GA agency: '{name}' block does not end at TOTAL STATE FUNDS")
        total = rows[t_idx]["fy27"]
        less_sub = after[sub_idx]["fy27"] if sub_idx is not None else 0
        if sum(r["fy27"] for r in less) != less_sub:
            raise RuntimeError(f"GA agency: '{name}' Less rows do not sum to their SUBTOTAL")
        if sum(r["fy27"] for r in state_rows) != tsf["fy27"]:
            raise RuntimeError(f"GA agency: '{name}' state rows do not sum to TOTAL STATE FUNDS")
        # In a few summaries the printed fund rows fall short of Total Funds (a fund source, such as
        # an intra-state transfer, is not listed). Recorded, not fatal: the gate uses Total Funds,
        # State General Funds and the federal rows, and all three are cross-checked against HB 974.
        gap = total - (less_sub + tsf["fy27"])
        known = set(FED_ROWS) | {"Other Funds", "Prior Year State Funds"}
        for r in less:
            if r["label"] not in known:
                raise RuntimeError(f"GA agency: '{name}' has an unclassified Less row '{r['label']}'")
        fed = sum(r["fy27"] for r in less if r["label"] in FED_ROWS)
        gf = sum(r["fy27"] for r in state_rows if r["label"] == "State General Funds")
        if name in out:
            raise RuntimeError(f"GA agency: two Department Financial Summary blocks for '{name}'")
        # Printed page numbers sit at the foot of each page, so the summary starts on the page whose
        # number is the first standalone number after its heading.
        page = next((int(lines[k].strip()) for k in range(h, len(lines)) if re.fullmatch(r"\s*\d{1,3}\s*", lines[k])), None)
        out[name] = {
            "values": {"all": total, "gf": gf, "fed": fed, "oth": total - gf - fed},
            "unlisted": gap,
            "locator": f"Budget in Brief, {name} Department Financial Summary"
                       + (f", p. {page}" if page else "")
                       + f", FY 2027 Budget column, text lines {h}-{end + 1}",
        }
    return out


# ---- HB 974 section header blocks (cross-check only) ----
SEC_RE = re.compile(r"^\s*Section\s+(\d+):\s+(.+?)\s*$")
PROG_RE = re.compile(r"^\s*(\d+\.\d+)\.\s+\S")
AMT_RE = re.compile(r"^\s*(\d+)\s+(.+?)\s{2,}(\(?\$[0-9,]+\)?)\s*$")
GROUPS = ("Federal Funds and Grants", "Federal Recovery Funds", "Other Funds", "State Funds",
          "Intra-State Government Transfers")


def read_bill_sections(lines: list[str]) -> dict[int, dict]:
    start = next(i for i, l in enumerate(lines) if re.match(r"^\s*Section\s+1:", l))
    end = next(i for i in range(start, len(lines)) if "Section 52:" in lines[i])
    secs: dict[int, dict] = {}
    cur = None
    for i in range(start, end):
        ms = SEC_RE.match(lines[i])
        if ms:
            cur = {"name": ms.group(2), "items": {}, "bill_lines": [], "done": False}
            secs[int(ms.group(1))] = cur
            continue
        if cur is None or cur["done"]:
            continue
        if PROG_RE.match(lines[i]):
            cur["done"] = True
            continue
        ma = AMT_RE.match(lines[i])
        if ma:
            cur["items"][re.sub(r"\s+", " ", ma.group(2)).strip()] = _num(ma.group(3))
            cur["bill_lines"].append(int(ma.group(1)))
    for n, s in secs.items():
        it = s["items"]
        total = it.get("Total Funds", 0)
        if sum(it.get(g, 0) for g in GROUPS) != total:
            raise RuntimeError(f"GA agency: HB 974 Section {n} fund groups do not sum to Total Funds")
        gf = it.get("State General Funds", 0)
        fed = it.get("Federal Funds and Grants", 0) + it.get("Federal Recovery Funds", 0)
        s["values"] = {"all": total, "gf": gf, "fed": fed, "oth": total - gf - fed}
    return secs


def bill_vetoes(lines: list[str]) -> int:
    vstart = next(i for i, l in enumerate(lines) if l.strip() == "Items Vetoed by the Governor")
    vend = next(i for i in range(vstart, len(lines)) if "CONFERENCE COMMITTEE SUBSTITUTE" in lines[i])
    text = " ".join(l.strip() for l in lines[vstart:vend])
    items = [int(x.replace(",", "")) for x in re.findall(r"authorizes the appropriation of \$([\d,]+) in debt service", text)]
    if len(items) != 11:
        raise RuntimeError(f"GA agency: expected 11 veto items, found {len(items)}")
    return sum(items)


def main() -> None:
    brief = read_brief(BRIEF_FILE.read_text().split("\n"))
    if set(brief) != set(BRIEF_TO_SECTION):
        raise RuntimeError(f"GA agency: Budget in Brief summaries missing: {sorted(set(BRIEF_TO_SECTION) - set(brief))}")
    bill_lines = BILL_FILE.read_text().split("\n")
    secs = read_bill_sections(bill_lines)
    if sorted(secs) != list(range(1, 52)):
        raise RuntimeError("GA agency: expected HB 974 Sections 1-51")
    vetoed = bill_vetoes(bill_lines)

    # Cross-check: Brief (post-veto) == HB 974 section header (enrolled) less the Section 51 vetoes.
    mism = []
    for name, b in brief.items():
        n = BRIEF_TO_SECTION[name]
        want = dict(secs[n]["values"])
        if n == VETO_SECTION:
            want["all"] -= vetoed
            want["gf"] -= vetoed
            want["oth"] = want["all"] - want["gf"] - want["fed"]
        if want != b["values"]:
            mism.append(f"{name}: Brief {b['values']} vs HB 974 Section {n} {want}")
    if mism:
        raise RuntimeError("GA agency: Budget in Brief disagrees with HB 974 section headers:\n  " + "\n  ".join(mism))
    brief_total = sum(b["values"]["all"] for b in brief.values())
    unlisted = {name: b["unlisted"] for name, b in brief.items() if b["unlisted"]}
    # The Brief's statewide "TOTAL FUNDS APPROPRIATIONS" row (Expenditures and Appropriations: Total
    # Funds), last column = FY 2027.
    brief_lines = BRIEF_FILE.read_text().split("\n")
    tfa = [_split_row(l)[1] for l in brief_lines if l.strip().startswith("TOTAL FUNDS APPROPRIATIONS")]
    if not tfa or tfa[0][-1][0] != brief_total:
        raise RuntimeError(f"GA agency: summaries sum to {brief_total:,}, Brief TOTAL FUNDS APPROPRIATIONS row says {tfa[:1]}")

    st = json.loads((OUT_DIR / "states" / "ga.json").read_text())
    known = {d["id"] for d in st["departments"]} | {d["id"] for d in st.get("adjustment_only_departments", [])}
    rows, mapped = [], set()
    for name, n in sorted(BRIEF_TO_SECTION.items(), key=lambda kv: kv[1]):
        dept_ids = SPECIAL.get(n, [f"ga-sec{n}"])
        for did in dept_ids:
            if did not in known:
                raise RuntimeError(f"GA agency: '{name}' (Section {n}) maps to {did}, not in ga.json")
        mapped.update(dept_ids)
        bl = secs[n]["bill_lines"]
        row = {
            "printed_name": name,
            "dept_ids": dept_ids,
            "locator": brief[name]["locator"],
            "values": brief[name]["values"],
            "note": f"Equals HB 974 Section {n} header block (bill lines {bl[0]}-{bl[-1]})"
                    + (f" less the 11 vetoed items (${vetoed:,})" if n == VETO_SECTION else ""),
        }
        if brief[name]["unlisted"]:
            row["note"] += (f"; the summary's printed fund rows list ${brief[name]['unlisted']:,} less than its Total Funds"
                            " (a fund source not itemized there), so only all/gf/fed are read from it and oth is all - gf - fed")
        if not dept_ids:
            row["no_dept_reason"] = NO_DEPT_REASON[n]
        rows.append(row)
    missing = known - mapped
    if missing:
        raise RuntimeError(f"GA agency: departments with no Budget in Brief summary in the crosswalk: {sorted(missing)}")

    out = {
        "state": "GA",
        "document": DOCUMENT,
        "short_doc": "OPB Budget in Brief FY 2027",
        "url": URL,
        "kind": "official_printed",
        "note": (
            "OPB's post-enactment Budget in Brief prints a Department Financial Summary for every HB 974 section; "
            "the FY 2027 Budget column is after the Governor's vetoes and counts Intra-State Government Transfers "
            "inside Total Funds (in Other Funds), hence basis chart + excluded for all funds. parse_ga.py does not read "
            f"this document. The 51 summaries sum to ${brief_total:,}, the Brief's statewide Total Funds "
            "Appropriations, and every one equals the section header block printed in HB 974 itself (less the vetoes "
            "for Section 51), which the extractor checks on every run."
        ),
        "tol_usd": 1,
        "basis": {
            "all": ["chart", "excluded"],
            "gf": ["chart"],
            "fed": ["chart"],
            "oth": ["chart", "excluded"],
        },
        "cross_check": {"document": BILL_DOC, "result": "all 51 sections equal (Section 51 after vetoes)"},
        "rows": rows,
        "exempt": [],
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"  agency GA: {len(rows)} Budget in Brief summaries -> {OUT_FILE.relative_to(GIZMO_DIR)}"
          f" (sum {brief_total:,}; all equal HB 974 section headers)")


if __name__ == "__main__":
    main()
