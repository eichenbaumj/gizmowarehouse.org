"""Florida per-agency benchmarks: the department totals printed in Enrolled HB 5001-E (FY 2026-27 GAA).

Every department in Sections 1-7 closes with a "TOTAL: <DEPARTMENT>" block that prints its
General Revenue, its Trust Funds and its TOTAL ALL FUNDS in dollars. parse_fl.py never reads
these blocks: it reads Specific Appropriation fund lines and skips every "TOTAL:" block. So a
printed department total is a figure the parser does not use, in the same document (kind =
parse_completeness, said so in the note). The bill also prints a "SUMMARY BY SECTION BY
DEPARTMENT" in millions; each dollar total read here is asserted against it to $0.05M, so the
right block was picked.

The Department of Education is one GAA department, but the chart splits it three ways (K-12 and
the rest of DOE; Colleges, Universities & Student Aid; Vocational Rehab & Blind Services). The
DOE total block prints an "EDUCATION RECAP" (Early Learning, Public Schools, FL Colleges,
Universities, Other) and every DOE program or division prints its own total, so the three chart
departments are checked against printed pieces that together equal the printed DOE total
(asserted to the dollar below):
  K-12 and rest of DOE  = recap EARLY LEARNING + recap PUBLIC SCHOOLS (FEFP, non-FEFP, federal
                          K-12 grants, educational media, workforce, both sections)
                          + Education Fixed Capital Outlay (Sections 1 and 2) + State Board of Education
  Higher education      = recap FL COLLEGES + recap UNIVERSITIES (E&G, both sections)
                          + Board of Governors + Private Colleges and Universities
                          + Student Financial Aid State (Sections 1 and 2) + Student Financial Aid Federal
  Voc Rehab & Blind     = Vocational Rehabilitation + Blind Services, Division of

The bill prints amounts as enrolled, before the Governor's June 29 line-item vetoes; the chart
subtracts them, and parse_fl.py records each veto on its department as adj "vetoed". So the
data side adds vetoes back: basis all/gf = chart + vetoed. General Revenue is the chart's
general fund. Trust Funds (federal and state trust together) = all - gf and is not checked
separately; the bill prints no per-department federal figure.

The state JSON is read only to confirm that the explicit name -> department id crosswalk below
names real departments and covers every department; no value is taken from it.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import OUT_DIR, RAW_DIR  # noqa: E402

GIZMO_DIR = HERE.parents[1]
OUT_FILE = GIZMO_DIR / "benchmarks_agency" / "fl.json"
RAW_FILE = RAW_DIR / "fl_hb5001e_enacted.txt"
STATE_JSON = OUT_DIR / "states" / "fl.json"

DOCUMENT = "Enrolled HB 5001-E, General Appropriations Act for FY 2026-27 (2026 Special Session E), Florida Legislature"
URL = "https://www.flsenate.gov/Session/Bill/2026E/5001E/BillText/er/PDF"

DOE = "fl-department-of-education"
HIED = "fl-higher-education-doe"
VR = "fl-voc-rehab-blind-doe"

# Printed "TOTAL: <name>" -> (chart department id, row in the millions summary for the cross-check).
# The name is the block title with wrapped lines joined.
DEPT_TOTALS = {
    "AGENCY FOR HEALTH CARE ADMINISTRATION": ("fl-agency-for-health-care-administration", "AGENCY/HEALTH CARE ADMIN"),
    "AGENCY FOR PERSONS WITH DISABILITIES": ("fl-agency-for-persons-with-disabilities", "AGENCY/PERSONS WITH DISABL"),
    "CHILDREN AND FAMILIES, DEPARTMENT OF": ("fl-department-of-children-and-families", "CHILDREN & FAMILIES"),
    "ELDER AFFAIRS, DEPARTMENT OF": ("fl-department-of-elder-affairs", "ELDER AFFAIRS, DEPT OF"),
    "HEALTH, DEPARTMENT OF": ("fl-department-of-health", "HEALTH, DEPT OF"),
    "VETERANS' AFFAIRS, DEPARTMENT OF": ("fl-department-of-veterans-affairs", "VETERANS' AFFAIRS, DEPT OF"),
    "CORRECTIONS, DEPARTMENT OF": ("fl-department-of-corrections", "CORRECTIONS, DEPT OF"),
    "FLORIDA COMMISSION ON OFFENDER REVIEW": ("fl-commission-on-offender-review", "FL COMMISN/OFFENDER REVIEW"),
    "JUSTICE ADMINISTRATION": ("fl-justice-administration", "JUSTICE ADMINISTRATION"),
    "JUVENILE JUSTICE, DEPARTMENT OF": ("fl-department-of-juvenile-justice", "JUVENILE JUSTICE, DEPT OF"),
    "LAW ENFORCEMENT, DEPARTMENT OF": ("fl-department-of-law-enforcement", "LAW ENFORCEMENT, DEPT OF"),
    "LEGAL AFFAIRS, DEPARTMENT OF, AND ATTORNEY GENERAL": ("fl-department-of-legal-affairs-attorney-general", "LEGAL AFFAIRS/ATTY GENERAL"),
    "AGRICULTURE AND CONSUMER SERVICES, DEPARTMENT OF, AND COMMISSIONER OF AGRICULTURE": ("fl-department-of-agriculture-consumer-services", "AGRIC/CONSUMER SVCS/COMMR"),
    "ENVIRONMENTAL PROTECTION, DEPARTMENT OF": ("fl-department-of-environmental-protection", "ENVIR PROTECTION, DEPT OF"),
    "FISH AND WILDLIFE CONSERVATION COMMISSION": ("fl-fish-and-wildlife-conservation-commission", "FISH/WILDLIFE CONSERV COMM"),
    "TRANSPORTATION, DEPARTMENT OF": ("fl-department-of-transportation", "TRANSPORTATION, DEPT OF"),
    "PROGRAM: ADMINISTERED FUNDS": ("fl-administered-funds", "ADMINISTERED FUNDS"),
    "BUSINESS AND PROFESSIONAL REGULATION, DEPARTMENT OF": ("fl-department-of-business-professional-regulation", "BUSINESS/PROFESSIONAL REG"),
    "PROGRAM: CITRUS, DEPARTMENT OF": ("fl-department-of-citrus", "CITRUS, DEPT OF"),
    "COMMERCE, DEPARTMENT OF": ("fl-department-of-commerce", "COMMERCE"),
    "FINANCIAL SERVICES, DEPARTMENT OF": ("fl-department-of-financial-services", "FINANCIAL SERVICES"),
    "GOVERNOR, EXECUTIVE OFFICE OF THE": ("fl-executive-office-of-the-governor", "GOVERNOR, EXECUTIVE OFFICE"),
    "HIGHWAY SAFETY AND MOTOR VEHICLES, DEPARTMENT OF": ("fl-department-of-highway-safety-motor-vehicles", "HIWAY SAFETY/MTR VEH, DEPT"),
    "LEGISLATIVE BRANCH": ("fl-legislative-branch", "LEGISLATIVE BRANCH"),
    "LOTTERY, DEPARTMENT OF THE": ("fl-department-of-the-lottery", "LOTTERY, DEPARTMENT OF THE"),
    "MANAGEMENT SERVICES, DEPARTMENT OF": ("fl-department-of-management-services", "MANAGEMENT SRVCS, DEPT OF"),
    "MILITARY AFFAIRS, DEPARTMENT OF": ("fl-department-of-military-affairs", "MILITARY AFFAIRS, DEPT OF"),
    "PUBLIC SERVICE COMMISSION": ("fl-public-service-commission", "PUBLIC SERVICE COMMISSION"),
    "REVENUE, DEPARTMENT OF": ("fl-department-of-revenue", "REVENUE, DEPARTMENT OF"),
    "STATE, DEPARTMENT OF": ("fl-department-of-state", "STATE, DEPT OF"),
    "STATE COURT SYSTEM": ("fl-state-court-system", "STATE COURT SYSTEM"),
}

# Department of Education pieces: (printed block title, section 1 or 2, chart department id).
DOE_PROGRAM_TOTALS = [
    ("PROGRAM: EDUCATION - FIXED CAPITAL OUTLAY", 1, DOE),
    ("PROGRAM: EDUCATION - FIXED CAPITAL OUTLAY", 2, DOE),
    ("STATE BOARD OF EDUCATION", 2, DOE),
    ("BOARD OF GOVERNORS", 2, HIED),
    ("PROGRAM: PRIVATE COLLEGES AND UNIVERSITIES", 2, HIED),
    ("PROGRAM: STUDENT FINANCIAL AID PROGRAM - STATE", 1, HIED),
    ("PROGRAM: STUDENT FINANCIAL AID PROGRAM - STATE", 2, HIED),
    ("PROGRAM: STUDENT FINANCIAL AID PROGRAM - FEDERAL", 2, HIED),
    ("VOCATIONAL REHABILITATION", 2, VR),
    ("BLIND SERVICES, DIVISION OF", 2, VR),
]
DOE_RECAP = {
    "EDUCATION/EARLY LEARNING": DOE,
    "EDUCATION/PUBLIC SCHOOLS": DOE,
    "EDUCATION/FL COLLEGES": HIED,
    "EDUCATION/UNIVERSITIES": HIED,
    # EDUCATION/OTHER is not used: it is the FCO, State Board, Board of Governors, private
    # colleges, student aid, and vocational rehabilitation/blind services blocks read above.
}
DOE_TOTAL_TITLE = "EDUCATION, DEPARTMENT OF (SECTIONS 1 AND 2)"

GR_RE = re.compile(r"FROM GENERAL REVENUE FUND[ .]*?([\d,]+)\s*$")
TF_RE = re.compile(r"FROM TRUST FUNDS[ .]*?([\d,]+)\s*$")
ALL_RE = re.compile(r"TOTAL ALL FUNDS[ .]*?([\d,]+)\s*$")
PAGE_RE = re.compile(r"^\s{20,}(\d{1,3})\s*$")


def _num(s: str) -> int:
    return int(s.replace(",", ""))


def _fold(s: str) -> str:
    return s.replace("’", "'")


def read_blocks(lines: list[str]) -> list[dict]:
    """Every 'TOTAL: <title>' block in Sections 1-7: title (wrapped lines joined), text line,
    printed page, section, GR, trust funds, all funds."""
    sec_starts = []  # (line index, section number) from the "TOTAL OF SECTION n" closers
    for i, l in enumerate(lines):
        m = re.match(r"^TOTAL OF SECTION (\d)\s*$", l.strip())
        if m:
            sec_starts.append((i, int(m.group(1))))
    blocks = []
    for i, l in enumerate(lines):
        if not l.startswith("TOTAL: "):
            continue
        title = l[len("TOTAL: "):].strip()
        j = i + 1
        # wrapped title: continuation lines that are not fund lines
        while j < len(lines) and lines[j].strip() and not lines[j].strip().startswith(("FROM ", "TOTAL", "EDUCATION")):
            title += " " + lines[j].strip()
            j += 1
        gr = tf = tot = None
        recap: dict[str, dict[str, int]] = {}
        cur_recap = None
        for k in range(j, min(len(lines), j + 40)):
            s = lines[k].strip()
            if s.startswith("TOTAL: ") or lines[k].startswith("TOTAL: "):
                break
            if s.startswith("EDUCATION/") or s == "EDUCATION RECAP":
                cur_recap = s
                recap[cur_recap] = {}
                continue
            mg, mt, ma = GR_RE.search(s), TF_RE.search(s), ALL_RE.search(s)
            if cur_recap and (mg or mt):
                recap[cur_recap]["gf" if mg else "tf"] = _num((mg or mt).group(1))
                continue
            if mg:
                gr = _num(mg.group(1))
            elif mt:
                tf = _num(mt.group(1))
            elif ma:
                tot = _num(ma.group(1))
                break
        if tot is None:
            raise RuntimeError(f"FL agency: no TOTAL ALL FUNDS under 'TOTAL: {title}' (text line {i + 1})")
        if "EDUCATION RECAP" in recap and gr is None and tf is None:
            # The DOE total prints its fund split only as the recap's grand line.
            gr, tf = recap["EDUCATION RECAP"].get("gf"), recap["EDUCATION RECAP"].get("tf")
        gr = gr or 0
        tf = tf or 0
        if gr + tf != tot:
            raise RuntimeError(f"FL agency: 'TOTAL: {title}' GR {gr:,} + TF {tf:,} != all {tot:,}")
        page = next((int(PAGE_RE.match(lines[k]).group(1)) for k in range(i, min(len(lines), i + 200)) if PAGE_RE.match(lines[k])), None)
        section = next((n for idx, n in sec_starts if idx > i), None)
        blocks.append({"title": _fold(clean(title)), "line": i + 1, "page": page, "section": section,
                       "gf": gr, "tf": tf, "all": tot, "recap": recap})
    return blocks


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def read_summary_millions(lines: list[str]) -> dict[str, tuple[float, float]]:
    """'SUMMARY BY SECTION BY DEPARTMENT', OPERATING AND FIXED CAPITAL OUTLAY part: name -> (GR, ALL) in $M."""
    # The part runs from its first header after the last "TOTAL FIXED CAPITAL OUTLAY" to "TOTAL OPERATING AND FCO".
    fco_end = max(i for i, l in enumerate(lines) if l.startswith("TOTAL FIXED CAPITAL OUTLAY"))
    start = next(i for i in range(fco_end, len(lines)) if lines[i].strip() == "OPERATING AND FIXED CAPITAL OUTLAY")
    stop = next(i for i in range(start, len(lines)) if lines[i].startswith("TOTAL OPERATING AND FCO"))
    out = {}
    for l in lines[start:stop]:
        m = re.match(r"^\s*([A-Z][A-Z/&,’' .]+?)\.{2,}\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)", l)
        if m:
            name = _fold(m.group(1).strip())
            gr, allf = float(m.group(2).replace(",", "")), float(m.group(7).replace(",", ""))
            out.setdefault(name, []).append((gr, allf))
    return out


def main() -> None:
    # split on newlines only (str.splitlines also splits on the form feeds between pages), so text line numbers match the file
    lines = RAW_FILE.read_text().split("\n")
    blocks = read_blocks(lines)
    summary = read_summary_millions(lines)
    rows = []

    def one(title: str, section: int | None = None) -> dict:
        hits = [b for b in blocks if b["title"] == _fold(title) and (section is None or b["section"] == section)]
        if len(hits) != 1:
            raise RuntimeError(f"FL agency: expected one 'TOTAL: {title}' block (section {section}), found {len(hits)}")
        return hits[0]

    def loc(b: dict, extra: str = "") -> str:
        return f"p. {b['page']}, 'TOTAL: {b['title']}' (text line {b['line']}, Section {b['section']}){extra}"

    for title, (did, sum_name) in DEPT_TOTALS.items():
        b = one(title)
        s = summary.get(_fold(sum_name))
        if not s or len(s) != 1:
            raise RuntimeError(f"FL agency: summary row {sum_name} not found once")
        sgr, sall = s[0]
        if abs(b["gf"] / 1e6 - sgr) > 0.051 or abs(b["all"] / 1e6 - sall) > 0.051:
            raise RuntimeError(f"FL agency: {title} {b['gf']:,}/{b['all']:,} disagrees with summary {sgr}/{sall} ($M)")
        rows.append({
            "printed_name": title.removeprefix("PROGRAM: "),
            "dept_ids": [did],
            "locator": loc(b, f"; GR ${b['gf']:,}, Trust Funds ${b['tf']:,}; summary by department ${sall:,.1f}M"),
            "values": {"all": b["all"], "gf": b["gf"]},
        })

    # Department of Education: three chart departments, printed pieces that add to the DOE total.
    doe_total = one(DOE_TOTAL_TITLE)
    doe_rows = []
    for title, sec, did in DOE_PROGRAM_TOTALS:
        b = one(title, sec)
        doe_rows.append({
            "printed_name": f"Education: {title.removeprefix('PROGRAM: ')} (Section {sec})",
            "dept_ids": [did],
            "locator": loc(b, f"; GR ${b['gf']:,}, Trust Funds ${b['tf']:,}"),
            "values": {"all": b["all"], "gf": b["gf"]},
        })
    for name, did in DOE_RECAP.items():
        r = doe_total["recap"].get(name)
        if r is None:
            raise RuntimeError(f"FL agency: recap line {name} missing under the DOE total")
        gf, tf = r.get("gf", 0), r.get("tf", 0)
        doe_rows.append({
            "printed_name": f"Education recap: {name}",
            "dept_ids": [did],
            "locator": f"p. {doe_total['page']}, 'TOTAL: {DOE_TOTAL_TITLE}' block, EDUCATION RECAP line {name} (text line {doe_total['line']}+); GR ${gf:,}, Trust Funds ${tf:,}",
            "values": {"all": gf + tf, "gf": gf},
        })
    # The pieces must add to the printed DOE total, and EDUCATION/OTHER must equal the pieces it holds.
    for fund in ("all", "gf"):
        got = sum(r["values"][fund] for r in doe_rows)
        if got != doe_total[fund]:
            raise RuntimeError(f"FL agency: DOE pieces {fund} {got:,} != printed DOE total {doe_total[fund]:,}")
    other = doe_total["recap"]["EDUCATION/OTHER"]
    other_pieces = [r for r in doe_rows if not r["printed_name"].startswith("Education recap")]
    # EDUCATION/OTHER = FCO + State Board + Board of Governors + private colleges + student aid + VR/blind
    for fund, key in (("all", None), ("gf", "gf")):
        want = other["gf"] + other["tf"] if key is None else other["gf"]
        if sum(r["values"][fund] for r in other_pieces) != want:
            raise RuntimeError(f"FL agency: EDUCATION/OTHER {fund} does not equal the program blocks read for it")
    sall = summary[_fold("EDUCATION, DEPT OF")]
    if abs(doe_total["all"] / 1e6 - sum(a for _, a in sall)) > 0.11:
        raise RuntimeError("FL agency: DOE total disagrees with the summary by department")
    rows += doe_rows

    # Coverage: every printed department total in Sections 1-7 is used, and the rows add to the
    # printed TOTAL OF SECTION 1..7 figures.
    sec_totals = []
    for i, l in enumerate(lines):
        if re.match(r"^TOTAL OF SECTION [1-7]\s*$", l.strip()):
            tot = next(_num(ALL_RE.search(lines[k].strip()).group(1)) for k in range(i, i + 12) if ALL_RE.search(lines[k].strip()))
            sec_totals.append(tot)
    if len(sec_totals) != 7:
        raise RuntimeError(f"FL agency: found {len(sec_totals)} section totals, expected 7")
    if sum(r["values"]["all"] for r in rows) != sum(sec_totals):
        raise RuntimeError(f"FL agency: rows sum {sum(r['values']['all'] for r in rows):,} != Sections 1-7 {sum(sec_totals):,}")

    # Crosswalk check against the state JSON (ids only).
    st = json.loads(STATE_JSON.read_text())
    ids = {d["id"] for d in st["departments"]} | {d["id"] for d in st.get("adjustment_only_departments", [])}
    mapped = {d for r in rows for d in r["dept_ids"]}
    if mapped - ids:
        raise RuntimeError(f"FL agency: crosswalk names unknown departments {sorted(mapped - ids)}")
    if ids - mapped:
        raise RuntimeError(f"FL agency: departments with no printed total in the crosswalk {sorted(ids - mapped)}")

    out = {
        "state": "FL",
        "document": DOCUMENT,
        "short_doc": "GAA department totals (HB 5001-E)",
        "url": URL,
        "kind": "parse_completeness",
        "note": (
            "Department totals printed in the enrolled GAA ('TOTAL: <department>' blocks, in dollars), the same file "
            "parse_fl.py reads; the parser reads only Specific Appropriation fund lines and skips every TOTAL block, "
            "so these are printed figures it does not use. Each is cross-checked against the bill's Summary by Section "
            f"by Department ($M), and all rows add to the seven printed section totals (${sum(sec_totals):,}). "
            "Printed before the June 29 vetoes, so basis = chart + vetoed. The Department of Education is split across "
            "three chart departments using its printed recap and program totals, which add to the printed DOE total."
        ),
        "tol_usd": 2,
        "basis": {"all": ["chart", "vetoed"], "gf": ["chart", "vetoed"]},
        "rows": rows,
        "exempt": [],
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"  agency FL: {len(rows)} printed rows -> {len(mapped)} departments, Sections 1-7 ${sum(sec_totals):,}")


if __name__ == "__main__":
    main()
