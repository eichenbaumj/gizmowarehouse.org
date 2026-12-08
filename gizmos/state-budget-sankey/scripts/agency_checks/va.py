"""Virginia per-agency benchmarks: the "Total for <agency>" lines printed in the enacted
Appropriation Act, Chapter 1 (HB 30, 2026 Special Session I), Part 1: Operating Expenses.

Source: the Chapter 1 PDF from the LIS State Budget portal (pipeline/raw/va_ch1_act.pdf, text via
pdftotext -layout in va_ch1_act.txt). parse_va.py never reads this file; it reads DPB's Chapter 1
operating workbook (va_ch1_operating.xlsx). The two are separate official publications of the same
law, so the check is kind = official_printed. Both come out of the same state budget system, so this
proves the workbook agrees with the printed Act agency by agency and fund by fund; it cannot catch
an error the two share.

What the Act prints for every agency (each "§ 1-N. NAME (code)" section, and each sub-agency
heading "Name (code)" inside a section, e.g. the institutions under a university or the divisions
under the Supreme Court):
    Total for <agency>                      <FY 2027>  <FY 2028>
    ...positions...
    Fund Sources: General                   <FY 2027>  <FY 2028>
                  Federal Trust             ...
                  <other fund groups>       ...
"Grand Total for" lines (a section plus its sub-agencies) are used only as an internal cross-check.

Values read (FY 2027 + FY 2028, both printed years kept in the locator):
  all = Total for <agency>
  gf  = Fund Sources: General
  fed = Fund Sources: Federal Trust
  oth = every other printed fund group (Special, Higher Education Operating, Commonwealth
        Transportation, Enterprise, Internal Service, Trust and Agency, Debt Service, Dedicated
        Special Revenue); asserted equal to all - gf - fed
The extractor fails loudly unless, for every agency, the printed fund groups add to the printed
total in each year, every "Grand Total for" equals its parts, and the agency totals add to the
printed Part 1 total ($102,511,360,895 FY 2027; $101,020,354,690 FY 2028).

Basis. The Act counts internal-service charges (fund group "Internal Service") inside the agencies
that bill them; the chart removes them (adj.excluded, by agency, from parse_va.py). The chart also
sets aside negative General Fund amounts (adj.offsets). So the Act's figure is
chart + excluded + offsets for all funds and other funds, chart + offsets for GF and federal.
Part 2 (capital) is outside the range read here. The Act prints no veto marks, and the Reenrolled
bill's Part 1 totals on the LIS portal equal Chapter 1's, so there is no veto term.

Crosswalk is by the three-digit agency code the Act prints in each heading, which is the code
parse_va.py uses for department ids (va-<code>). Explicit exceptions are in CODE_OVERRIDES. The
state JSON is read only to confirm every mapped id exists and every department is covered; no value
is taken from it.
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
OUT_FILE = GIZMO_DIR / "benchmarks_agency" / "va.json"
RAW_FILE = RAW_DIR / "va_ch1_act.txt"

DOCUMENT = "Virginia Acts of Assembly, 2026 Special Session I, Chapter 1 (HB 30), Part 1: Operating Expenses"
SHORT_DOC = "Chapter 1 (HB 30) agency totals"
URL = "https://budget.lis.virginia.gov/get/budget/5311/HB30/"

PART1_PRINTED = (102_511_360_895, 101_020_354_690)

# Act heading code -> department ids, where it is not simply va-<code>.
CODE_OVERRIDES: dict[str, list[str]] = {
    # The Act appropriates one agency, General Assembly of Virginia (101), in Item 1. DPB's workbook
    # splits Item 1 into Senate of Virginia (100) and House of Delegates (101).
    "101": ["va-100", "va-101"],
}
# Act agencies with no department in the chart, and why. Each must print $0 in both years.
NO_DEPT = {
    "941": "Virginia College Building Authority: Item 244 carries authority language only; the Act prints $0 for both years in Part 1.",
    "986": "State Grants to Nonstate Entities-Nonstate Agencies: Item 494 prints $0 for both years.",
}

FUND_NAMES = (
    "General", "Federal Trust", "Special", "Higher Education Operating", "Commonwealth Transportation",
    "Enterprise", "Internal Service", "Trust and Agency", "Debt Service", "Dedicated Special Revenue",
)
SEC_RE = re.compile(r"^\s+§ 1-[\d.]+\.\s+(.*\S)\s*$")
SUB_RE = re.compile(r"^\s{20,}(\S.*?)\s*\((\d{3})\)\s*$")
TOTAL_RE = re.compile(r"^\s+(Grand )?Total for (.*)$")
AMT_RE = re.compile(r"\$[\d,]+")
GOOD_AMT = re.compile(r"^\$\d{1,3}(,\d{3})*$")
FUND_RE = re.compile(r"^\s+(?:Fund Sources:\s+)?(" + "|".join(FUND_NAMES) + r")\s+(\$[\d,]+)\s+(\$[\d,]+)\s*$")
# Lines a page break inserts inside a block.
JUNK_RE = re.compile(r"^\s*$|^_+$|^\s*\d+\s*$|^\s+Item Details|^\s+ITEM \d+\.|^\s+FY2027|^\s+First Year")


def _amounts(lines: list[str], i: int) -> list[int]:
    """Dollar amounts on line i, repairing the PDF's wrap of a too-wide number's last digit(s)
    onto the next line (e.g. '$102,511,360,89' + '5' below it)."""
    out = []
    for m in AMT_RE.finditer(lines[i]):
        tok, end = m.group(0), m.end()
        if not GOOD_AMT.match(tok):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            carry = re.match(r"\d+", nxt[end - 2:end + 3].strip()) if len(nxt) > end - 2 else None
            if carry:
                tok += carry.group(0)
            if not GOOD_AMT.match(tok):
                raise ValueError(f"VA agency: malformed amount {tok!r} at text line {i + 1}: {lines[i]!r}")
        out.append(int(tok[1:].replace(",", "")))
    return out


def _headings(lines: list[str], s: int, e: int) -> list[tuple[int, str, str]]:
    heads, i = [], s
    while i < e:
        m = SEC_RE.match(lines[i])
        if m:
            txt, j = m.group(1), i
            while not re.search(r"\(\d{3}\)$", txt):
                j += 1
                txt += " " + lines[j].strip()
            mm = re.match(r"(.*?)\s*\((\d{3})\)$", txt)
            heads.append((i, mm.group(2), mm.group(1)))
            i = j + 1
            continue
        m = SUB_RE.match(lines[i])
        if m and "$" not in lines[i]:
            heads.append((i, m.group(2), m.group(1)))
        i += 1
    return heads


def _total_block(lines: list[str], t: int) -> tuple[str, list[int], dict[str, list[int]], int]:
    """Parse a 'Total for' line (name may wrap), its two amounts, and the Fund Sources block after it."""
    name = TOTAL_RE.match(lines[t]).group(2)
    name = AMT_RE.split(name)[0].strip()
    amts, k = _amounts(lines, t), t
    while len(amts) < 2:
        k += 1
        nm = AMT_RE.split(lines[k])[0].strip()
        name = (name + nm if name.endswith("-") else f"{name} {nm}").strip()
        amts = _amounts(lines, k)
    funds: dict[str, list[int]] = {}
    j, in_fs = k + 1, False
    while j < len(lines):
        ln = lines[j]
        if "Fund Sources:" in ln:
            in_fs = True
        m = FUND_RE.match(ln) if in_fs else None
        if m:
            vals = _amounts(lines, j)
            if m.group(1) in funds:
                raise ValueError(f"VA agency: fund {m.group(1)} twice after 'Total for {name}' (line {j + 1})")
            funds[m.group(1)] = vals
        elif JUNK_RE.match(ln) or re.match(r"^\s+(General|Nongeneral) Fund Positions|^\s+Position Level", ln):
            pass
        else:
            break
        j += 1
    return name, amts, funds, j


def _page_of(text: str) -> list[int]:
    """PDF page number for every text line (pdftotext separates pages with form feeds)."""
    pages, p = [], 1
    for ln in text.split("\n"):
        pages.append(p)
        p += ln.count("\f")
    return pages


def main() -> None:
    text = RAW_FILE.read_text()
    lines = text.replace("\f", "").split("\n")
    page = _page_of(text)
    s = next(i for i, ln in enumerate(lines) if ln.strip() == "PART 1: OPERATING EXPENSES")
    e = next(i for i, ln in enumerate(lines) if ln.strip() == "PART 2: CAPITAL PROJECT EXPENSES")
    heads = _headings(lines, s, e)
    totals = [i for i in range(s, e) if TOTAL_RE.match(lines[i])]

    # Each heading owns exactly one "Total for"; "Grand Total for" closes the § section above it.
    agencies = []
    for n, (h, code, hname) in enumerate(heads):
        nxt = heads[n + 1][0] if n + 1 < len(heads) else e
        own = [t for t in totals if h < t < nxt and not TOTAL_RE.match(lines[t]).group(1)]
        if len(own) != 1:
            raise ValueError(f"VA agency: heading {hname} ({code}) has {len(own)} 'Total for' lines")
        name, amts, funds, _ = _total_block(lines, own[0])
        if sum(amts) != 0 and not funds:
            raise ValueError(f"VA agency: no Fund Sources after 'Total for {name}'")
        for y in (0, 1):
            fs = sum(v[y] for v in funds.values())
            if funds and fs != amts[y]:
                raise ValueError(f"VA agency: {name} FY{2027 + y} fund sources {fs:,} != total {amts[y]:,}")
        agencies.append({"code": code, "heading": hname, "name": name, "line": own[0], "amts": amts, "funds": funds})

    # Cross-checks: Grand Totals equal their parts; agencies add to the printed Part 1 total.
    for t in totals:
        if not TOTAL_RE.match(lines[t]).group(1):
            continue
        name, amts, _, _ = _total_block(lines, t)
        sec_start = max(h for h, _, _ in heads if h < t and SEC_RE.match(lines[h]))
        parts = [a for a in agencies if sec_start <= a["line"] < t]
        for y in (0, 1):
            if sum(a["amts"][y] for a in parts) != amts[y]:
                raise ValueError(f"VA agency: Grand Total for {name} FY{2027 + y} {amts[y]:,} != parts")
    for y in (0, 1):
        got = sum(a["amts"][y] for a in agencies)
        if got != PART1_PRINTED[y]:
            raise ValueError(f"VA agency: agency totals FY{2027 + y} {got:,} != Part 1 total {PART1_PRINTED[y]:,}")

    st = json.loads((OUT_DIR / "states" / "va.json").read_text())
    known = {d["id"] for d in st["departments"]} | {d["id"] for d in st.get("adjustment_only_departments", [])}
    rows, mapped = [], set()
    for a in agencies:
        code = a["code"]
        two = lambda v: v[0] + v[1]  # noqa: E731
        gf = a["funds"].get("General", [0, 0])
        fed = a["funds"].get("Federal Trust", [0, 0])
        oth = [sum(v[y] for f, v in a["funds"].items() if f not in ("General", "Federal Trust")) for y in (0, 1)]
        if two(a["amts"]) != two(gf) + two(fed) + two(oth):
            raise ValueError(f"VA agency: {a['name']} all != gf + fed + oth")
        fs_note = "; ".join(f"{f} ${v[0]:,} / ${v[1]:,}" for f, v in a["funds"].items())
        row = {
            "printed_name": a["name"],
            "locator": f"PDF p. {page[a['line']]}, heading '{a['heading']} ({code})', 'Total for' line: "
                       f"FY 2027 ${a['amts'][0]:,} + FY 2028 ${a['amts'][1]:,}; Fund Sources: {fs_note or 'none printed'}",
            "values": {"all": two(a["amts"]), "gf": two(gf), "fed": two(fed), "oth": two(oth)},
        }
        if code in NO_DEPT:
            if any(row["values"].values()):
                raise ValueError(f"VA agency: {a['name']} ({code}) listed as no-department but prints nonzero amounts")
            row["dept_ids"] = []
            row["no_dept_reason"] = NO_DEPT[code]
        else:
            ids = CODE_OVERRIDES.get(code, [f"va-{code}"])
            missing = [d for d in ids if d not in known]
            if missing:
                raise ValueError(f"VA agency: Act agency {a['name']} ({code}) maps to {missing}, not in va.json; add to CODE_OVERRIDES or NO_DEPT")
            row["dept_ids"] = ids
            mapped.update(ids)
        if code in CODE_OVERRIDES:
            row["note"] = "Item 1 appropriates the General Assembly as one agency; DPB's workbook splits it into the Senate (100) and House of Delegates (101)."
        rows.append(row)
    unmapped = sorted(known - mapped)
    if unmapped:
        raise ValueError(f"VA agency: departments with no Act agency: {unmapped}")

    out = {
        "state": "VA",
        "document": DOCUMENT,
        "short_doc": SHORT_DOC,
        "url": URL,
        "kind": "official_printed",
        "tol_usd": 2,
        "basis": {
            "all": ["chart", "excluded", "offsets"],
            "gf": ["chart", "offsets"],
            "fed": ["chart", "offsets"],
            "oth": ["chart", "excluded", "offsets"],
        },
        "note": (
            "Printed per-agency totals in the enacted Act (LIS Chapter 1 PDF), FY 2027 + FY 2028, whole dollars. "
            "parse_va.py reads DPB's Chapter 1 workbook, not this file. The Act counts internal-service charges inside "
            "the billing agencies (added back from adj.excluded) and nets negative GF amounts the chart sets aside "
            "(added back from adj.offsets). Extraction asserts fund groups = agency total, Grand Totals = parts, and "
            "agency totals = printed Part 1 total in both years."
        ),
        "rows": rows,
        "exempt": [],
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"  agency VA: {len(rows)} Act agencies -> {len(mapped)} departments; {OUT_FILE.name} written")


if __name__ == "__main__":
    main()
