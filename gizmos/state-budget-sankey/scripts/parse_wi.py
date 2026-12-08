"""Parser for Wisconsin 2025-27 Biennial Budget (2025 Wisconsin Act 15)."""
from __future__ import annotations

import re

from common import (
    RAW_DIR,
    STATE_POPULATIONS,
    build_state_payload,
    classify_policy_area_by_name,
    clean_ws,
    write_state_json,
)

WI_DEPT_POLICY = {
    "20.115": "natural_econ",  # Agriculture, Trade and Consumer Protection
    "20.144": "natural_econ",  # Financial Institutions
    "20.145": "general_gov",   # Insurance
    "20.155": "natural_econ",  # Public Service Commission
    "20.165": "natural_econ",  # Safety and Professional Services
    "20.190": "natural_econ",  # State Fair Park Board
    "20.192": "natural_econ",  # Wisconsin Economic Development Corp
    "20.215": "natural_econ",  # Arts Board
    "20.220": "natural_econ",  # Wisconsin Artistic Endowment
    "20.225": "k12",           # Educational Communications Board
    "20.235": "higher_ed",     # Higher Educational Aids Board
    "20.245": "natural_econ",  # Historical Society
    "20.250": "higher_ed",     # Medical College of Wisconsin
    "20.255": "k12",           # Public Instruction
    "20.285": "higher_ed",     # University of Wisconsin System
    "20.292": "higher_ed",     # Technical College System Board
    "20.320": "natural_econ",  # Environmental Improvement Program
    "20.370": "natural_econ",  # Natural Resources
    "20.373": "natural_econ",  # Fox River Navigational System Authority
    "20.380": "natural_econ",  # Tourism
    "20.385": "natural_econ",  # Kickapoo Reserve Management Board
    "20.395": "transportation",# Transportation
    "20.410": "public_safety", # Corrections
    "20.425": "general_gov",   # Employment Relations Commission
    "20.432": "human_services",# Board on Aging and Long-Term Care
    "20.433": "human_services",# Child Abuse and Neglect Prevention Board
    "20.435": "health",        # Health Services (Medicaid + public health)
    "20.437": "human_services",# Children and Families
    "20.438": "human_services",# Board for People with Developmental Disabilities
    "20.440": "health",        # Health and Educational Facilities Authority
    "20.445": "human_services",# Workforce Development
    "20.455": "public_safety", # Justice
    "20.465": "public_safety", # Military Affairs
    "20.475": "public_safety", # District Attorneys
    "20.485": "human_services",# Veterans Affairs
    "20.490": "human_services",# Housing and Economic Development Authority
    "20.505": "general_gov",   # Administration
    "20.507": "natural_econ",  # Board of Commissioners of Public Lands
    "20.510": "general_gov",   # Elections Commission
    "20.511": "general_gov",   # Ethics Commission
    "20.515": "general_gov",   # Employee Trust Funds
    "20.525": "general_gov",   # Office of the Governor
    "20.536": "general_gov",   # Investment Board
    "20.545": "general_gov",   # Lieutenant Governor
    "20.550": "public_safety", # Public Defender Board
    "20.566": "general_gov",   # Revenue
    "20.575": "general_gov",   # Secretary of State
    "20.585": "general_gov",   # Treasurer
    "20.625": "public_safety", # Circuit Courts
    "20.660": "public_safety", # Court of Appeals
    "20.665": "public_safety", # Judicial Commission
    "20.670": "public_safety", # Judicial Council
    "20.680": "public_safety", # Supreme Court
    "20.765": "general_gov",   # Legislature
    "20.835": "general_gov",   # Shared Revenue and Tax Relief
    "20.855": "general_gov",   # Miscellaneous Appropriations
    "20.865": "general_gov",   # Program Supplements
    "20.866": "general_gov",   # Public Debt
    "20.867": "general_gov",   # Building Commission
}

RE_VAL = r"(-0-|\([0-9,]+\)|[0-9,]+)"
LINE_RE = re.compile(
    rf"^(?P<desc>.+?)\s+(?P<src>GPR|PR-F|PR-S|PR|SEG-F|SEG-S|SEG-L|SEG)\s+(?P<typ>[ABCS])\s+(?P<y1>{RE_VAL})\s+(?P<y2>{RE_VAL})\s*$"
)
DEPT_RE = re.compile(r"^\s*(20\.\d{3})\s+(.+?)\s*$")
PROG_RE = re.compile(r"^\s*\((\d+[a-z]?)\)\s+([A-Z0-9][A-Z0-9 ,.&/'();:-]+)\s*$")


def parse_amt(s: str) -> float:
    s = s.strip()
    if s == "-0-":
        return 0.0
    if s.startswith("(") and s.endswith(")"):
        return -float(s[1:-1].replace(",", ""))
    return float(s.replace(",", ""))


def clean_wi_dept_name(raw_name: str) -> str:
    # Convert "Agriculture, Trade and Consumer Protection, Department of" -> "Department of Agriculture, Trade and Consumer Protection"
    s = clean_ws(raw_name)
    for suffix in [", Department of", ", Office of the Commissioner of", ", Office of the", ", Board of"]:
        if s.endswith(suffix):
            prefix = suffix.lstrip(", ")
            base = s[: -len(suffix)]
            return f"{prefix} {base}"
    return s


def parse_wi() -> dict:
    txt = (RAW_DIR / "wi_act15.txt").read_text()
    lines = txt.splitlines()
    start = next(i for i, l in enumerate(lines) if "Figure: 20.005 (3)" in l)
    end = next(i for i, l in enumerate(lines[start + 1 :], start + 1) if "SECTION 18." in l)

    raw_lines = []
    excluded_passthroughs = 0.0
    cur_dept_id = None
    cur_dept_name = None
    cur_prog_id = None
    cur_prog_name = None
    pending_desc: list[str] = []
    in_totals = False

    # Note: some line items are wrapped across 2-3 lines and some sub-lines precede NET APPROPRIATION.
    # Lines inside a totals block (after "(N) PROGRAM TOTALS" or "20.NNN DEPARTMENT TOTALS") don't have SOURCE TYPE.
    for raw in lines[start + 1 : end]:
        s = raw.strip()
        if not s:
            continue
        # Skip page headers/footers and column headers
        if (
            s.startswith("2025 Wisconsin Act 15")
            or s.startswith("2025 Senate Bill 45")
            or s.startswith("STATUTE, AGENCY AND PURPOSE")
            or s.startswith("Figure: 20.005")
            or re.match(r"^-\s*\d+\s*-$", s)
        ):
            continue

        # Check Totals blocks
        if "PROGRAM TOTALS" in s or "DEPARTMENT TOTALS" in s or "SECTION TOTALS" in s:
            pending_desc = []
            in_totals = True
            continue

        # Check Department header: "20.115 Agriculture, ..."
        m_dept = DEPT_RE.match(raw)
        if m_dept and "TOTALS" not in m_dept.group(2):
            cur_dept_id = m_dept.group(1)
            cur_dept_name = clean_wi_dept_name(m_dept.group(2))
            cur_prog_id = f"{cur_dept_id}-1"
            cur_prog_name = "General Operations"
            pending_desc = []
            in_totals = False
            continue

        # Check Program header: "(1) FOOD SAFETY AND CONSUMER PROTECTION"
        m_prog = PROG_RE.match(raw)
        if m_prog and cur_dept_id:
            # Make sure it's not a lowercase subsection like (1g)
            p_num = m_prog.group(1)
            p_title = clean_ws(m_prog.group(2)).title()
            cur_prog_id = f"{cur_dept_id}-{p_num}"
            cur_prog_name = p_title
            pending_desc = []
            in_totals = False
            continue

        if in_totals:
            continue

        if s.startswith("NET APPROPRIATION"):
            pending_desc = []
            continue

        m_line = LINE_RE.match(raw)
        if m_line and cur_dept_id:
            desc_part = clean_ws(m_line.group("desc"))
            full_desc = clean_ws(" ".join(pending_desc + [desc_part]))
            pending_desc = []

            # Strip leading statute paragraph letter e.g. "(gb) "
            sub_code = ""
            m_sub = re.match(r"^\(([a-zA-Z0-9]+)\)\s*(.+)$", full_desc)
            if m_sub:
                sub_code = m_sub.group(1)
                full_desc = m_sub.group(2).strip()

            src = m_line.group("src")
            y1 = parse_amt(m_line.group("y1"))
            y2 = parse_amt(m_line.group("y2"))
            tot = y1 + y2
            if tot == 0:
                continue

            # Exclude internal-service chargebacks (PR-S / SEG-S) consistently across states
            if src in ("PR-S", "SEG-S"):
                excluded_passthroughs += tot
                continue

            gf = tot if src == "GPR" else 0.0
            fed = tot if src in ("PR-F", "SEG-F") else 0.0
            oth = tot if src not in ("GPR", "PR-F", "SEG-F") else 0.0

            p_area = WI_DEPT_POLICY.get(cur_dept_id) or classify_policy_area_by_name(cur_dept_name or "")
            stat_cite = f"{cur_dept_id}({cur_prog_id.split('-')[-1]})({sub_code})" if sub_code else cur_dept_id

            raw_lines.append({
                "dept_id": f"wi-{cur_dept_id.replace('.', '_')}",
                "dept_name": cur_dept_name,
                "policy_area": p_area,
                "program_id": f"wi-{cur_prog_id.replace('.', '_')}",
                "program_name": cur_prog_name,
                "line_id": f"{stat_cite}-{src}-{len(raw_lines)}",
                "line_name": full_desc,
                "general_fund": gf,
                "federal_funds": fed,
                "other_funds": oth,
                "fy1": y1,
                "fy2": y2,
                "citation": f"Act 15 · § {stat_cite} ({src})",
            })
        else:
            # Ignore single-word functional category headers right above 20.xxx (e.g., "Commerce", "Education", "General Executive Functions")
            if re.match(r"^\s{30,}[A-Z][a-zA-Z ,&-]+$", raw):
                continue
            # Ignore summary lines like "GENERAL PURPOSE REVENUE ..." if still somehow reached
            if any(s.startswith(p) for p in [
                "GENERAL PURPOSE REVENUE", "PROGRAM REVENUE", "SEGREGATED REVENUE",
                "TOTAL-ALL SOURCES", "FEDERAL", "OTHER", "STATE", "LOCAL", "SERVICE"
            ]):
                continue
            if cur_dept_id and not s.startswith("(") or re.match(r"^\([a-zA-Z0-9]+\)", s):
                pending_desc.append(s)
            elif cur_dept_id:
                pending_desc.append(s)

    net_all = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in raw_lines)
    gross_all = net_all + excluded_passthroughs

    meta = {
        "abbr": "WI",
        "name": "Wisconsin",
        "cycle": "biennial",
        "years_in_cycle": 2,
        "fiscal_period": "FY 2025-26 to FY 2026-27",
        "transition_status": "new_gov_2027_open",
        "transition_label": "New governor Jan 2027 (open seat)",
        "incoming_governor": "David Crowley (D)",
        "bill": "2025 Wisconsin Act 15 (SB 45)",
        "enactment_status": "enacted_post_veto",
        "enacted_date": "2025-07-03",
        "population": STATE_POPULATIONS["WI"],
        "note_figures": {},
        "gf_definition": "General Purpose Revenue (GPR) per 2025 Wisconsin Act 15 (§ 20.005(3)).",
        "scope_note": f"Post-veto Chapter 20 appropriations schedule (${net_all/1e9:.2f}B net of ${excluded_passthroughs/1e9:.2f}B internal service PR-S/SEG-S; ${gross_all/1e9:.2f}B gross; excludes separate compensation reserves).",
        "source_name": "Wisconsin Legislature (2025 Act 15, § 20.005(3))",
        "source_url": "https://docs.legis.wisconsin.gov/2025/related/acts/15",
    }
    WI_LFB_GROSS = 110_571_491_500  # LFB, Summary of Provisions, 2025 Act 15, Table 1 (benchmarks.json)
    notes = [
        f"Figures sum FY 2025-26 and FY 2026-27 post-veto Chapter 20 appropriations from Figure 20.005(3) of 2025 Wisconsin Act 15: ${gross_all/1e9:.2f}B gross, less ${excluded_passthroughs/1e9:.2f}B of interagency service billings (PR-S/SEG-S), is ${net_all/1e9:.2f}B net. The LFB's post-veto summary (Table 1) prints ${WI_LFB_GROSS/1e9:.2f}B; the ${(WI_LFB_GROSS - gross_all)/1e6:.1f}M difference is under 0.01% and I have not traced it.",
        "General Fund maps to General Purpose Revenue (GPR); Federal maps to Federal Program Revenue (PR-F) and Federal Segregated Revenue (SEG-F); Other State Funds combine external Program Revenue (PR) and Segregated Revenue (SEG/SEG-L).",
        "Excludes separate statewide compensation reserves and projected General Fund lapses enacted outside the § 20.005(3) schedule.",
    ]
    meta["note_figures"]["lfb_table1_gap"] = round(WI_LFB_GROSS - gross_all, 2)
    return build_state_payload(
        meta=meta,
        raw_lines=raw_lines,
        notes=notes,
        excluded_passthroughs=excluded_passthroughs,
    )


if __name__ == "__main__":
    p = parse_wi()
    out = write_state_json("WI", p)
    m = p["meta"]
    print(f"WI -> {out}: all=${m['total_all_funds']/1e9:.3f}B gf=${m['total_general_fund']/1e9:.3f}B fed=${m['total_federal_funds']/1e9:.3f}B oth=${m['total_other_funds']/1e9:.3f}B depts={m['dept_count']} lines={m['line_item_count']}")
