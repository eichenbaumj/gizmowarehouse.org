"""Parser for Florida FY 2026-27 Enrolled General Appropriations Act (HB 5001-E)."""
from __future__ import annotations

import re

from common import (
    RAW_DIR,
    STATE_POPULATIONS,
    build_state_payload,
    clean_ws,
    slugify_id,
    write_state_json,
)
from parse_fl_vetoes import parse_fl_vetoes

# Departments listed in HB 5001-E Table of Contents (exact order)
FL_DEPARTMENTS = {
    "EDUCATION, DEPARTMENT OF": ("Department of Education", "k12"),
    "AGENCY FOR HEALTH CARE ADMINISTRATION": ("Agency for Health Care Administration", "health"),
    "AGENCY FOR PERSONS WITH DISABILITIES": ("Agency for Persons with Disabilities", "human_services"),
    "CHILDREN AND FAMILIES, DEPARTMENT OF": ("Department of Children and Families", "human_services"),
    "ELDER AFFAIRS, DEPARTMENT OF": ("Department of Elder Affairs", "human_services"),
    "HEALTH, DEPARTMENT OF": ("Department of Health", "health"),
    "VETERANS’ AFFAIRS, DEPARTMENT OF": ("Department of Veterans' Affairs", "human_services"),
    "VETERANS' AFFAIRS, DEPARTMENT OF": ("Department of Veterans' Affairs", "human_services"),
    "CORRECTIONS, DEPARTMENT OF": ("Department of Corrections", "public_safety"),
    "FLORIDA COMMISSION ON OFFENDER REVIEW": ("Commission on Offender Review", "public_safety"),
    "JUSTICE ADMINISTRATION": ("Justice Administration", "public_safety"),
    "JUVENILE JUSTICE, DEPARTMENT OF": ("Department of Juvenile Justice", "public_safety"),
    "LAW ENFORCEMENT, DEPARTMENT OF": ("Department of Law Enforcement", "public_safety"),
    "LEGAL AFFAIRS, DEPARTMENT OF, AND ATTORNEY GENERAL": ("Department of Legal Affairs & Attorney General", "public_safety"),
    "AGRICULTURE AND CONSUMER SERVICES, DEPARTMENT OF,": ("Department of Agriculture & Consumer Services", "natural_econ"),
    "AGRICULTURE AND CONSUMER SERVICES, DEPARTMENT OF": ("Department of Agriculture & Consumer Services", "natural_econ"),
    "ENVIRONMENTAL PROTECTION, DEPARTMENT OF": ("Department of Environmental Protection", "natural_econ"),
    "FISH AND WILDLIFE CONSERVATION COMMISSION": ("Fish and Wildlife Conservation Commission", "natural_econ"),
    "TRANSPORTATION, DEPARTMENT OF": ("Department of Transportation", "transportation"),
    "PROGRAM: ADMINISTERED FUNDS": ("Administered Funds", "general_gov"),
    "ADMINISTERED FUNDS": ("Administered Funds", "general_gov"),
    "BUSINESS AND PROFESSIONAL REGULATION, DEPARTMENT OF": ("Department of Business & Professional Regulation", "natural_econ"),
    "PROGRAM: CITRUS, DEPARTMENT OF": ("Department of Citrus", "natural_econ"),
    "CITRUS, DEPARTMENT OF": ("Department of Citrus", "natural_econ"),
    "COMMERCE, DEPARTMENT OF": ("Department of Commerce", "natural_econ"),
    "FINANCIAL SERVICES, DEPARTMENT OF": ("Department of Financial Services", "general_gov"),
    "GOVERNOR, EXECUTIVE OFFICE OF THE": ("Executive Office of the Governor", "general_gov"),
    "HIGHWAY SAFETY AND MOTOR VEHICLES, DEPARTMENT OF": ("Department of Highway Safety & Motor Vehicles", "transportation"),
    "LEGISLATIVE BRANCH": ("Legislative Branch", "general_gov"),
    "LOTTERY, DEPARTMENT OF THE": ("Department of the Lottery", "general_gov"),
    "MANAGEMENT SERVICES, DEPARTMENT OF": ("Department of Management Services", "general_gov"),
    "MILITARY AFFAIRS, DEPARTMENT OF": ("Department of Military Affairs", "public_safety"),
    "PUBLIC SERVICE COMMISSION": ("Public Service Commission", "natural_econ"),
    "REVENUE, DEPARTMENT OF": ("Department of Revenue", "general_gov"),
    "STATE, DEPARTMENT OF": ("Department of State", "general_gov"),
    "STATE COURT SYSTEM": ("State Court System", "public_safety"),
}

DOE_SUBDIVISIONS = {
    "PUBLIC SCHOOLS, DIVISION OF": "Public Schools, Division Of",
    "FLORIDA COLLEGES, DIVISION OF": "Florida Colleges, Division Of",
    "UNIVERSITIES, DIVISION OF": "Universities, Division Of",
    "VOCATIONAL REHABILITATION": "Vocational Rehabilitation",
    "BLIND SERVICES, DIVISION OF": "Blind Services, Division Of",
    "EARLY LEARNING SERVICES": "Early Learning Services",
    # Unnumbered DOE budget entities with no "PROGRAM:" line. Without these the previous
    # program stuck: the State Board of Education ($316.1M enrolled) was filed under Florida
    # Colleges in Higher Education, and the Board of Governors under university E&G. The GAA's
    # printed totals ("TOTAL: STATE BOARD OF EDUCATION", "TOTAL: BOARD OF GOVERNORS") and its
    # Education Recap put the State Board under EDUCATION/OTHER, not FL COLLEGES.
    "STATE BOARD OF EDUCATION": "State Board Of Education",
    "BOARD OF GOVERNORS": "Board Of Governors",
}

FEDERAL_TRUST_KEYWORDS = (
    "FEDERAL GRANTS TRUST FUND",
    "MEDICAL CARE TRUST FUND",
    "FOOD AND NUTRITION SERVICES TRUST FUND",
    "CHILD CARE AND DEVELOPMENT BLOCK GRANT TRUST FUND",
    "WELFARE TRANSITION TRUST FUND",
    "SOCIAL SERVICES BLOCK GRANT TRUST FUND",
    "REFUGEE ASSISTANCE TRUST FUND",
    "FEDERAL REHABILITATION TRUST FUND",
    "EMPLOYMENT SECURITY ADMINISTRATION TRUST FUND",
    "UNEMPLOYMENT COMPENSATION BENEFIT TRUST FUND",
    "FEDERAL LAW ENFORCEMENT TRUST FUND",
    "CHILD SUPPORT INCENTIVE TRUST FUND",
    "REEMPLOYMENT ASSISTANCE",
    "U.S. CONTRIBUTIONS TRUST FUND",
    "U S CONTRIBUTIONS TRUST FUND",
    "U S TRUST FUND",
    "ALCOHOL, DRUG ABUSE AND MENTAL HEALTH TRUST FUND",
    "MATERNAL AND CHILD HEALTH BLOCK GRANT",
    "PREVENTIVE HEALTH SERVICES BLOCK GRANT",
    "DRINKING WATER REVOLVING LOAN TRUST FUND",
    "WASTEWATER TREATMENT AND STORMWATER MANAGEMENT REVOLVING LOAN",
)

OM_FEDERAL_DEPTS = {
    "Agency for Persons with Disabilities",
    "Department of Elder Affairs",
    "Department of Veterans' Affairs",
}

SPEC_RE = re.compile(r"^\s{0,6}(\d+[A-Z]?)\s{2,}([A-Z][A-Z0-9 /,&’'().-]+?)\s*$")
FROM_RE = re.compile(r"^\s*(?:FROM\s+|STATE RISK MANAGEMENT TRUST FUND\b)(.+)$")
POSITIONS_RE = re.compile(r"\s+POSITIONS\s+[0-9,]+(?:\.\d+)?\b", re.I)


def clean_fund_name(raw: str) -> str:
    s = re.sub(r"\s*\.+(?:\s*\.)*\s*[0-9,]+\s*$", "", raw)
    return clean_ws(s)


def is_page_noise(s: str) -> bool:
    return (
        s == "ENROLLED"
        or s.startswith("HB 5001E")
        or s.startswith("____")
        or bool(re.match(r"^\d{1,4}$", s))
    )


def is_federal_trust(fund_name: str, dept_name: str) -> bool:
    u = fund_name.upper()
    if any(k in u for k in FEDERAL_TRUST_KEYWORDS):
        return True
    if "OPERATIONS AND MAINTENANCE TRUST FUND" in u and dept_name in OM_FEDERAL_DEPTS:
        return True
    return False


def resolve_fl_dept(raw_s: str, next_s: str = "") -> str | None:
    if raw_s in FL_DEPARTMENTS:
        return raw_s
    if raw_s == "BUSINESS AND PROFESSIONAL REGULATION, DEPARTMENT" and next_s == "OF":
        return "BUSINESS AND PROFESSIONAL REGULATION, DEPARTMENT OF"
    if raw_s == "AGRICULTURE AND CONSUMER SERVICES, DEPARTMENT" and next_s.startswith("OF"):
        return "AGRICULTURE AND CONSUMER SERVICES, DEPARTMENT OF"
    return None


def apply_fl_vetoes(raw_lines: list[dict]) -> dict[str, float]:
    """Subtract the Governor's June 29, 2026 line-item vetoes (EDR's itemized list) from the
    matching Specific Appropriation. General Revenue comes off the GR column. The Trust Funds
    amount comes off the line's trust funds: when the line draws on only state trust funds or
    only federal ones, that is exact; when it draws on both, it comes off the state trust funds
    first (counted in `trust_mixed`). That reproduces EDR's Chart 8 split ($118.5M state,
    $38.4M federal). The enrolled amount is kept as bill_fy1 so the ledger can show both."""
    by_spec: dict[str, dict] = {}
    for r in raw_lines:
        spec = r["line_id"].removeprefix("fl-sa-")
        if spec in by_spec:
            raise RuntimeError(f"FL Specific Appropriation {spec} appears twice")
        by_spec[spec] = r
    vetoes, _back_of_bill, _grand = parse_fl_vetoes()
    out = {"general_revenue": 0.0, "state_trust": 0.0, "federal_trust": 0.0, "trust_mixed": 0.0, "rows": 0, "cuts": []}
    for v in vetoes:
        r = by_spec.get(v.spec_id)
        if r is None:
            raise RuntimeError(f"FL veto {v.spec_id} ({v.title}) has no matching Specific Appropriation")
        if "bill_fy1" not in r:
            r["bill_fy1"] = r["general_fund"] + r["federal_funds"] + r["other_funds"]
            r["bill_fy2"] = 0.0
        if v.general_revenue:
            if r["general_fund"] + 0.5 < v.general_revenue:
                raise RuntimeError(f"FL veto {v.spec_id} GR {v.general_revenue:,.0f} exceeds line GR {r['general_fund']:,.0f}")
            r["general_fund"] -= v.general_revenue
            out["general_revenue"] += v.general_revenue
        if v.trust_funds:
            fed, oth = r["federal_funds"], r["other_funds"]
            if fed + oth + 0.5 < v.trust_funds:
                raise RuntimeError(f"FL veto {v.spec_id} trust {v.trust_funds:,.0f} exceeds line trust {fed + oth:,.0f}")
            if fed > 0 and oth > 0:
                fed_cut = max(0.0, v.trust_funds - oth)
                out["trust_mixed"] += v.trust_funds
            else:
                fed_cut = v.trust_funds if fed > 0 else 0.0
            r["federal_funds"] -= fed_cut
            r["other_funds"] -= v.trust_funds - fed_cut
            out["federal_trust"] += fed_cut
            out["state_trust"] += v.trust_funds - fed_cut
        else:
            fed_cut = 0.0
        # One adj='vetoed' row per veto, against the department the Specific Appropriation sits in,
        # so the per-department vetoed sums add back to meta.vetoes_applied.
        out["cuts"].append({
            "adj": "vetoed",
            "dept_id": r["dept_id"],
            "dept_name": r["dept_name"],
            "policy_area": r["policy_area"],
            "general_fund": v.general_revenue,
            "federal_funds": fed_cut,
            "other_funds": v.trust_funds - fed_cut,
        })
        out["rows"] += 1
    return out


def parse_fl() -> dict:
    lines = (RAW_DIR / "fl_hb5001e_enacted.txt").read_text().splitlines()
    start = next(i for i in range(60, len(lines)) if 'SECTION 1 - EDUCATION ENHANCEMENT "LOTTERY"' in lines[i])
    end = next(i for i in range(100, len(lines)) if "ITEMIZATION OF EXPENDITURE TOTALS" in lines[i])

    raw_lines = []
    cur_dept_key = "EDUCATION, DEPARTMENT OF"
    cur_dept_name, cur_policy = FL_DEPARTMENTS[cur_dept_key]
    cur_subdiv = ""
    cur_prog = "General Operations"

    i = start
    while i < end:
        l = lines[i]
        s = l.strip()
        if not s or is_page_noise(s):
            i += 1
            continue

        if re.match(r"^SECTION\s+[1-7]\s+-", s):
            i += 1
            continue

        # Check top-level department header before generic PROGRAM: handling (handles Administered Funds & Citrus)
        next_s = lines[i + 1].strip() if i + 1 < end else ""
        dept_match = resolve_fl_dept(s, next_s)
        if dept_match:
            cur_dept_key = dept_match
            cur_dept_name, cur_policy = FL_DEPARTMENTS[dept_match]
            cur_subdiv = ""
            cur_prog = "General Operations"
            i += 2 if dept_match != s else 1
            continue

        # Track sub-divisions inside Department of Education so programs never stick across divisions
        if cur_dept_key == "EDUCATION, DEPARTMENT OF" and s in DOE_SUBDIVISIONS:
            cur_subdiv = s
            cur_prog = DOE_SUBDIVISIONS[s]
            i += 1
            continue

        if s.startswith("PROGRAM:"):
            cur_prog = clean_ws(s[len("PROGRAM:"):]).title()
            if cur_dept_key == "EDUCATION, DEPARTMENT OF" and "EARLY LEARNING" in cur_prog.upper():
                cur_subdiv = "EARLY LEARNING SERVICES"
            i += 1
            continue

        # Skip rollup TOTAL: blocks cleanly across page breaks
        if s.startswith("TOTAL:"):
            i += 1
            while i < end:
                ns = lines[i].strip()
                if not ns or is_page_noise(ns) or re.match(r"^SECTION\s+[1-7]\s+-", ns):
                    i += 1
                    continue
                if ns.startswith("FROM ") or ns.startswith("TOTAL ALL FUNDS") or ("FUND" in ns and not SPEC_RE.match(lines[i])):
                    i += 1
                    continue
                break
            continue

        ms = SPEC_RE.match(l)
        if ms:
            spec_id = ms.group(1)
            cat_title = clean_ws(POSITIONS_RE.sub("", ms.group(2)))
            cat_title = re.sub(r"\s+POSITIONS$", "", cat_title, flags=re.I)
            desc_parts = []
            j = i + 1
            while j < end:
                nl = lines[j]
                ns = nl.strip()
                if is_page_noise(ns) or re.match(r"^SECTION\s+[1-7]\s+-", ns):
                    j += 1
                    continue
                if not ns or FROM_RE.match(nl) or SPEC_RE.match(nl) or ns.startswith("TOTAL:"):
                    break
                if "POSITIONS" in ns:
                    cleaned = clean_ws(POSITIONS_RE.sub("", ns))
                    if cleaned:
                        desc_parts.append(cleaned)
                    j += 1
                    continue
                if re.match(r"^\s{2}[A-Z][a-z]", nl):
                    break
                desc_parts.append(ns)
                j += 1

            item_name = clean_ws(POSITIONS_RE.sub("", " ".join(desc_parts))) or cat_title
            item_name = item_name.title()

            gf = fed = oth = 0.0
            funds: list[tuple[str, float, str]] = []
            while j < end:
                fl_line = lines[j]
                fs = fl_line.strip()
                if not fs or is_page_noise(fs) or re.match(r"^SECTION\s+[1-7]\s+-", fs):
                    j += 1
                    continue
                if fs.startswith("FROM ") or (
                    ("TRUST FUND" in fs or "GENERAL REVENUE FUND" in fs)
                    and not SPEC_RE.match(fl_line)
                    and not fs.startswith("TOTAL:")
                    and not re.match(r"^\s{2}[A-Z][a-z]", fl_line)
                ):
                    chunk = fs[5:] if fs.startswith("FROM ") else fs
                    k = j + 1
                    while not re.search(r"\d[\d,]*\s*$", chunk) and k < end and k <= j + 6:
                        ks = lines[k].strip()
                        if not ks or is_page_noise(ks) or re.match(r"^SECTION\s+[1-7]\s+-", ks):
                            k += 1
                            continue
                        chunk += " " + ks
                        k += 1
                    m2 = re.match(r"^(.+?)\s+([0-9,]+)\s*$", clean_ws(chunk.replace(".", " ")))
                    if m2:
                        fname = clean_fund_name(m2.group(1))
                        val = float(m2.group(2).replace(",", ""))
                        if "GENERAL REVENUE FUND" in fname.upper():
                            gf += val
                            funds.append((fname, val, "gf"))
                        elif is_federal_trust(fname, cur_dept_name):
                            fed += val
                            funds.append((fname, val, "fed"))
                        else:
                            oth += val
                            funds.append((fname, val, "oth"))
                        j = k
                        continue
                break

            if gf + fed + oth > 0:
                p_area = cur_policy
                d_id = f"fl-{slugify_id(cur_dept_name)}"
                d_name = cur_dept_name
                prog_up = cur_prog.upper()
                if cur_dept_key == "EDUCATION, DEPARTMENT OF":
                    if cur_subdiv in ("UNIVERSITIES, DIVISION OF", "FLORIDA COLLEGES, DIVISION OF", "BOARD OF GOVERNORS") or any(
                        kw in prog_up for kw in ["UNIVERSIT", "COLLEGE", "STUDENT FINANCIAL", "PRIVATE COLLEGES", "HIGHER"]
                    ):
                        p_area = "higher_ed"
                        d_id = "fl-higher-education-doe"
                        d_name = "Colleges, Universities & Student Aid (DOE)"
                    elif cur_subdiv in ("VOCATIONAL REHABILITATION", "BLIND SERVICES, DIVISION OF") or any(
                        kw in prog_up for kw in ["VOCATIONAL REHAB", "BLIND SERVICES"]
                    ):
                        p_area = "human_services"
                        d_id = "fl-voc-rehab-blind-doe"
                        d_name = "Vocational Rehab & Blind Services (DOE)"

                raw_lines.append({
                    "dept_id": d_id,
                    "dept_name": d_name,
                    "policy_area": p_area,
                    "program_id": f"{d_id}-{slugify_id(cur_prog)}",
                    "program_name": cur_prog,
                    "line_id": f"fl-sa-{spec_id}",
                    "line_name": item_name,
                    "general_fund": gf,
                    "federal_funds": fed,
                    "other_funds": oth,
                    "citation": f"HB 5001-E · Spec. Approp. {spec_id}",
                    "funds": funds,
                })
            i = j
            continue

        i += 1

    enrolled_all = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in raw_lines)
    enrolled_gf = sum(x["general_fund"] for x in raw_lines)
    vetoed = apply_fl_vetoes(raw_lines)

    net_all = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in raw_lines)
    net_gf = sum(x["general_fund"] for x in raw_lines)
    net_fed = sum(x["federal_funds"] for x in raw_lines)

    meta = {
        "abbr": "FL",
        "name": "Florida",
        "cycle": "annual",
        "years_in_cycle": 1,
        "fiscal_period": "FY 2026-2027",
        "transition_status": "new_gov_2027_open",
        "transition_label": "New governor Jan 2027 (open seat)",
        "bill": "HB 5001-E (FY 2026-27 GAA)",
        "enactment_status": "enacted_post_veto",
        "enacted_date": "2026-06-29",
        "vetoes_applied": round(vetoed["general_revenue"] + vetoed["state_trust"] + vetoed["federal_trust"], 2),
        "bill_amount_label": "as passed",
        "bill_amount_basis": "After the Governor's line-item veto; BillAmountUSD is the amount in the enrolled bill",
        "population": STATE_POPULATIONS["FL"],
        "gf_definition": "General Revenue Fund (GR); excludes Educational Enhancement Lottery Trust Fund ($2.46B) and state trust funds.",
        "scope_note": f"FY 2026-27 General Appropriations Act (HB 5001-E), Sections 1-7, after the Governor's June 29 line-item vetoes: ${net_all/1e9:.2f}B, of which ${net_gf/1e9:.2f}B is General Revenue.",
        "source_name": "Florida Legislature (Enrolled HB 5001-E, 2026E)",
        "source_url": "https://www.flsenate.gov/Session/Bill/2026E/5001",
    }
    # Federal reference figures printed in HB 5001-E's fund-source recap (fl_hb5001e_enacted.txt,
    # "TOTAL ALL SECTIONS") and Section 5 recap ("STATE CAPITAL OUTLAY - DOT ... FEDERAL FUNDS"),
    # and EDR's federal veto total (Fiscal Analysis in Brief 2026, Chart 8, "Less Vetoed Items").
    FL_RECAP_FEDERAL = 34_904_905_559 + 314_482_895
    FL_FDOT_FEDERAL_IN_STTF = 3_047_131_954
    fed_gap = FL_RECAP_FEDERAL - vetoed["federal_trust"] - net_fed
    vetoed_all = vetoed["general_revenue"] + vetoed["state_trust"] + vetoed["federal_trust"]
    notes = [
        f"Sums every Specific Appropriation in Sections 1-7 of HB 5001-E as passed (${enrolled_all/1e9:.2f}B, ${enrolled_gf/1e9:.2f}B General Revenue), less the ${vetoed_all/1e6:.1f}M the Governor vetoed in those sections on June 29 (${vetoed['general_revenue']/1e6:.1f}M General Revenue), matched line by line from EDR's itemized veto list. EDR's post-veto total, adding back-of-bill sections, a supplemental bill, and transfers made under other laws, is $114.9B. The Governor's office announced a $117.6B budget; EDR does not reproduce that figure and I have not found what it includes.",
        f"Line items paid from federal-named trust funds sum to ${net_fed/1e9:.2f}B. The bill's fund-source recap reports ${FL_RECAP_FEDERAL/1e9:.2f}B of federal money (direct plus transferred), including ${FL_FDOT_FEDERAL_IN_STTF/1e9:.2f}B of FDOT capital outlay budgeted from the State Transportation Trust Fund. The rest of the gap sits in trust funds that mix state and federal money and are not split by line, so this view undercounts federal money by about ${fed_gap/1e9:.1f}B.",
        "Inside the Department of Education, Universities & Colleges (incl. E&G and Bright Futures) are grouped under Higher Education, and Vocational Rehabilitation & Blind Services under Human Services.",
    ]
    meta["note_figures"] = {
        "enrolled_all": round(enrolled_all, 2),
        "enrolled_gf": round(enrolled_gf, 2),
        "vetoed_gr": round(vetoed["general_revenue"], 2),
        "vetoed_trust": round(vetoed["state_trust"] + vetoed["federal_trust"], 2),
        "vetoed_federal_trust": round(vetoed["federal_trust"], 2),
        "vetoed_state_trust": round(vetoed["state_trust"], 2),
        "federal_gap": round(fed_gap, 2),
    }
    for r in raw_lines:
        r.pop("funds", None)
    raw_lines.extend(vetoed["cuts"])
    return build_state_payload(meta=meta, raw_lines=raw_lines, notes=notes)


if __name__ == "__main__":
    p = parse_fl()
    out = write_state_json("FL", p)
    m = p["meta"]
    print("FL vetoes:", {k: round(v) for k, v in p["meta"].items() if k == "vetoes_applied"})
    print(f"FL -> {out}: all=${m['total_all_funds']/1e9:.3f}B gf=${m['total_general_fund']/1e9:.3f}B fed=${m['total_federal_funds']/1e9:.3f}B oth=${m['total_other_funds']/1e9:.3f}B depts={m['dept_count']} lines={m['line_item_count']}")
