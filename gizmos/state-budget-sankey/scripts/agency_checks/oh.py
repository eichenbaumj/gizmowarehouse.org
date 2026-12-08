"""Ohio per-agency benchmarks: the agency totals printed in the enrolled Act, Am. Sub. H.B. 96 (136th G.A.).

Each agency's appropriation table in Sections 203.10 through 4xx.10 of the Act opens with the agency
code and name ("A  MCD DEPARTMENT OF MEDICAID"), lists every appropriation line item (ALI) by fund
group, prints a total for each fund group ("General Revenue Fund Total", "Federal Fund Group Total",
...) and closes with "TOTAL ALL BUDGET FUND GROUPS" for FY 2026 and FY 2027.

Independence. parse_oh.py reads LSC's line-item workbook (oh_hb96_enacted.xlsx), never the Act. The
figures here are the totals the General Assembly printed in the Act itself (a different document,
published by the Legislature, not LSC), so kind = official_printed. The state JSON is read only to
confirm that the explicit agency-code -> department-id crosswalk below names real departments and
covers every department; no value is taken from it.

Vetoes. The Act is the enrolled bill (sent to the Governor June 27, 2025, signed June 30, 2025).
The Governor's 67 line-item vetoes, as listed in LSC's "Index of Vetoed Items" (Comparison Document
as enacted, oh_hb96_comparison_doc_enacted.txt), struck provisions and earmark language; none is an
appropriation line item amount, so the enrolled totals are the enacted totals. (I am fairly but not
fully certain of this: it rests on reading LSC's veto index, not the Governor's veto message.)

Values read (FY 2026 + FY 2027, whole dollars as printed):
  all = TOTAL ALL BUDGET FUND GROUPS
  gf  = General Revenue Fund Total (0 when the agency has no GRF group)
  fed = Federal Fund Group Total (0 when none)
Medicaid (MCD) only: Ohio books federal reimbursement for GRF ALI 651525 inside GRF. The Act prints
the line's state and federal parts ("Medicaid Health Care Services - State / - Federal"), so for MCD
  gf  = General Revenue Fund Total - 651525 Federal
  fed = Federal Fund Group Total + 651525 Federal
(derived_from_official, printed figures only; the extractor asserts State + Federal = the printed Total.)

Basis: the chart nets out fiduciary, internal service and holding-account lines, the Medicaid
interagency pass-through (651655) and the Sinking Fund GO bond-retirement mirror lines; parse_oh.py
records each against its agency as adj.excluded, so chart + excluded reproduces the Act's gross totals.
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
OUT_FILE = GIZMO_DIR / "benchmarks_agency" / "oh.json"
RAW_FILE = RAW_DIR / "oh_hb96_enrolled.txt"

DOCUMENT = "Am. Sub. H.B. 96 (136th General Assembly) as enrolled, operating appropriations, Sections 203.10 to 4xx.10"
SHORT_DOC = "the HB 96 enrolled Act's printed agency totals"
URL = "https://search-prod.lis.state.oh.us/api/v2/general_assembly_136/legislation/hb96/07_EN/pdf/"

# Explicit crosswalk: agency code printed in the Act's table header -> department id in the state JSON.
CROSSWALK = {
    "ACC": "oh-acc", "ADJ": "oh-adj", "AGE": "oh-age", "AGO": "oh-ago", "AGR": "oh-agr", "AIR": "oh-air",
    "ARC": "oh-arc", "ART": "oh-art", "ATH": "oh-ath", "AUD": "oh-aud", "BDP": "oh-bdp", "BOR": "oh-bor",
    "BTA": "oh-bta", "CAC": "oh-cac", "CDP": "oh-cdp", "CEB": "oh-ceb", "CHR": "oh-chr", "CIV": "oh-civ",
    "CLA": "oh-cla", "COM": "oh-com", "COS": "oh-cos", "CRB": "oh-crb", "CSF": "oh-csf", "CSR": "oh-csr",
    "CSV": "oh-csv", "CSW": "oh-csw", "DAS": "oh-das", "DDD": "oh-ddd", "DEN": "oh-den", "DEV": "oh-dev",
    "DNR": "oh-dnr", "DOH": "oh-doh", "DOT": "oh-dot", "DPS": "oh-dps", "DRC": "oh-drc", "DVM": "oh-dvm",
    "DVS": "oh-dvs", "DYS": "oh-dys", "EBR": "oh-ebr", "EDU": "oh-edu", "ELC": "oh-elc", "ENG": "oh-eng",
    "EPA": "oh-epa", "ERB": "oh-erb", "ETC": "oh-etc", "ETH": "oh-eth", "EXP": "oh-exp", "FCC": "oh-fcc",
    "FUN": "oh-fun", "GOV": "oh-gov", "HEF": "oh-hef", "HFA": "oh-hfa", "IGO": "oh-igo", "INS": "oh-ins",
    "JCO": "oh-jco", "JCR": "oh-jcr", "JFS": "oh-jfs", "JLE": "oh-jle", "JMO": "oh-jmo", "JSC": "oh-jsc",
    "KID": "oh-kid", "LCO": "oh-lco", "LEC": "oh-lec", "LIB": "oh-lib", "LOT": "oh-lot", "LSC": "oh-lsc",
    "MCD": "oh-mcd", "MED": "oh-med", "MHA": "oh-mha", "MIH": "oh-mih", "NAI": "oh-nai", "NUR": "oh-nur",
    "OBM": "oh-obm", "OCC": "oh-occ", "OHS": "oh-ohs", "OOD": "oh-ood", "OSB": "oh-osb", "PAY": "oh-pay",
    "PEN": "oh-pen", "PRX": "oh-prx", "PSY": "oh-psy", "PUB": "oh-pub", "PUC": "oh-puc", "PWC": "oh-pwc",
    "PYT": "oh-pyt", "RAC": "oh-rac", "RDF": "oh-rdf", "REP": "oh-rep", "SBE": "oh-sbe", "SCR": "oh-scr",
    "SEN": "oh-sen", "SHP": "oh-shp", "SOS": "oh-sos", "SPA": "oh-spa", "TAX": "oh-tax", "TOS": "oh-tos",
    "UST": "oh-ust", "VPB": "oh-vpb", "VTO": "oh-vto",
}
N_AGENCIES = 99

MONEY = r"\$([\d,]+)"
HEADER_RE = re.compile(r"^\s*A\s+([A-Z]{3}) (\S.*?)\s*$")
TOTAL_RE = re.compile(r"^\s*[A-Z]{1,2}\s+(.*?(?:Fund|Fund Group) Total|TOTAL ALL BUDGET FUND GROUPS)\s+" + MONEY + r"\s+" + MONEY + r"\s*$")
SECTION_RE = re.compile(r"^\s*SECTION (\d+\.\d+)\.")
BILLPAGE_RE = re.compile(r"^Am\. Sub\. H\. B\. No\. 96\s+136th G\.A\.\s*$")
MCD_525_RE = re.compile(r"^\s*[A-Z]{1,2}\s+(?:GRF\s+651525\s+)?Medicaid Health Care Services -\s+" + MONEY + r"\s+" + MONEY + r"\s*$")


def num(s: str) -> int:
    return int(s.replace(",", ""))


def read_act() -> list[dict]:
    lines = RAW_FILE.read_text().split("\n")
    start = next(i for i, l in enumerate(lines) if l.strip() == "SECTION 203.10.")
    pdf_page = 1 + sum(l.count("\f") for l in lines[:start])
    bill_page = None
    section = None
    agencies: list[dict] = []
    cur = None
    for i in range(start, len(lines)):
        l = lines[i]
        pdf_page += l.count("\f")
        l = l.replace("\f", "")
        if BILLPAGE_RE.match(l.strip()) or BILLPAGE_RE.match(l):
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
            if nxt.isdigit():
                bill_page = int(nxt)
        m = SECTION_RE.match(l)
        if m:
            section = m.group(1)
        m = HEADER_RE.match(l)
        if m and (cur is None or "TOTAL ALL BUDGET FUND GROUPS" in cur["groups"]):
            cur = {"code": m.group(1), "name": m.group(2), "section": section, "bill_page": bill_page,
                   "pdf_page": pdf_page, "groups": {}, "lines": {}, "mcd_525": {}}
            agencies.append(cur)
            continue
        if cur is None or "TOTAL ALL BUDGET FUND GROUPS" in cur["groups"]:
            if len(agencies) == N_AGENCIES and "TOTAL ALL BUDGET FUND GROUPS" in agencies[-1]["groups"]:
                break
            continue
        m = TOTAL_RE.match(l)
        if m:
            label = m.group(1).strip()
            if label in cur["groups"]:
                raise RuntimeError(f"OH Act: {cur['code']} prints '{label}' twice")
            cur["groups"][label] = (num(m.group(2)), num(m.group(3)))
            cur["lines"][label] = l.strip().split()[0]
            continue
        if cur["code"] == "MCD":
            m = MCD_525_RE.match(l)
            if m:
                part = lines[i + 1].strip()
                if part not in ("Total", "State", "Federal"):
                    raise RuntimeError(f"OH Act: MCD 651525 row without a Total/State/Federal label: {l!r} / {part!r}")
                cur["mcd_525"][part] = (num(m.group(1)), num(m.group(2)))
    return agencies


def main() -> None:
    agencies = read_act()
    if len(agencies) != N_AGENCIES:
        raise RuntimeError(f"OH Act: expected {N_AGENCIES} agency tables, read {len(agencies)}")

    st = json.loads((OUT_DIR / "states" / "oh.json").read_text())
    known = {d["id"] for d in st["departments"]} | {d["id"] for d in st.get("adjustment_only_departments", [])}

    rows = []
    seen = set()
    for a in agencies:
        code = a["code"]
        if code not in CROSSWALK:
            raise RuntimeError(f"OH Act: agency code {code} ({a['name']}) is not in the crosswalk")
        if code in seen:
            raise RuntimeError(f"OH Act: agency {code} appears twice")
        seen.add(code)
        did = CROSSWALK[code]
        if did not in known:
            raise RuntimeError(f"OH Act: crosswalk maps {code} to {did}, which is not a department in oh.json")
        g = a["groups"]
        tot = g.get("TOTAL ALL BUDGET FUND GROUPS")
        if not tot:
            raise RuntimeError(f"OH Act: {code} has no TOTAL ALL BUDGET FUND GROUPS line")
        # The printed fund-group totals must add up to the printed agency total, year by year.
        for y in (0, 1):
            s = sum(v[y] for k, v in g.items() if k != "TOTAL ALL BUDGET FUND GROUPS")
            if s != tot[y]:
                raise RuntimeError(f"OH Act: {code} fund-group totals add to {s:,} but the Act prints {tot[y]:,} (FY{26 + y})")
        grf = g.get("General Revenue Fund Total", (0, 0))
        fed = g.get("Federal Fund Group Total", (0, 0))
        page = f"p. {a['bill_page']}" if a["bill_page"] == a["pdf_page"] else f"Act p. {a['bill_page']} (PDF p. {a['pdf_page']})"
        locator = (f"Sec. {a['section']}, {page}, line {a['lines']['TOTAL ALL BUDGET FUND GROUPS']} TOTAL ALL BUDGET FUND GROUPS: "
                   f"FY 2026 ${tot[0]:,}; FY 2027 ${tot[1]:,}")
        if grf != (0, 0):
            locator += f"; General Revenue Fund Total ${grf[0]:,} / ${grf[1]:,}"
        if fed != (0, 0):
            locator += f"; Federal Fund Group Total ${fed[0]:,} / ${fed[1]:,}"
        row = {
            "printed_name": f"{code} {a['name']}",
            "dept_ids": [did],
            "locator": locator,
            "values": {"all": sum(tot), "gf": sum(grf), "fed": sum(fed)},
        }
        if code == "MCD":
            p = a["mcd_525"]
            if set(p) != {"Total", "State", "Federal"}:
                raise RuntimeError(f"OH Act: MCD 651525 Total/State/Federal rows not all found: {sorted(p)}")
            for y in (0, 1):
                if p["State"][y] + p["Federal"][y] != p["Total"][y]:
                    raise RuntimeError("OH Act: MCD 651525 State + Federal does not equal the printed Total")
            f525 = sum(p["Federal"])
            row["values"]["gf"] = sum(grf) - f525
            row["values"]["fed"] = sum(fed) + f525
            row["kind"] = "derived_from_official"
            row["note"] = (
                "gf and fed move the federal part of GRF ALI 651525 out of GRF and into Federal, as the chart does, using the Act's own "
                f"printed rows 'Medicaid Health Care Services - Federal' (FY 2026 ${p['Federal'][0]:,}; FY 2027 ${p['Federal'][1]:,}; "
                f"State ${p['State'][0]:,} / ${p['State'][1]:,}; Total ${p['Total'][0]:,} / ${p['Total'][1]:,}). "
                "gf = General Revenue Fund Total - 651525 Federal; fed = Federal Fund Group Total + 651525 Federal. all is printed as is."
            )
        rows.append(row)

    missing = known - {CROSSWALK[c] for c in seen}
    if missing:
        raise RuntimeError(f"OH Act: departments with no printed agency total: {sorted(missing)}")

    out = {
        "state": "OH",
        "document": DOCUMENT,
        "short_doc": SHORT_DOC,
        "url": URL,
        "kind": "official_printed",
        "tol_usd": 2,
        "basis": {"all": ["chart", "excluded"], "gf": ["chart", "excluded"], "fed": ["chart", "excluded"]},
        "note": (
            "Each agency's FY 2026 + FY 2027 totals as printed in the enrolled Act. The parser reads LSC's line-item workbook, "
            "never the Act. The Governor's line-item vetoes struck provisions and earmark language, not appropriation amounts "
            "(LSC Comparison Document as enacted, Index of Vetoed Items), so the enrolled totals are the enacted totals. "
            "Excluded lines (fiduciary, internal service, holding accounts, MCD 651655, CSF GO bond-retirement mirrors) are added back per agency."
        ),
        "rows": rows,
        "exempt": [],
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(out, indent=1) + "\n")
    print(f"  agency OH: {len(rows)} agencies from the enrolled Act -> {OUT_FILE.relative_to(GIZMO_DIR)}")


if __name__ == "__main__":
    main()
