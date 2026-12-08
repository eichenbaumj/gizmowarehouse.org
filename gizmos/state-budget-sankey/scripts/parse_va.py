"""Parser for Virginia FY 2026-28 Enacted Operating Budget (Chapter 1, 2026 Sp. Sess. I)."""
from __future__ import annotations

from collections import defaultdict
import openpyxl

from common import (
    RAW_DIR,
    STATE_POPULATIONS,
    build_state_payload,
    classify_policy_area_by_name,
    slugify_id,
    write_state_json,
)

VA_SECRETARIAT_MAP = {
    "Transportation": "transportation",
    "Public Safety and Homeland Security": "public_safety",
    "Judicial": "public_safety",
    "Agriculture and Forestry": "natural_econ",
    "Natural and Historic Resources": "natural_econ",
    "Commerce and Trade": "natural_econ",
    "Administration": "general_gov",
    "Finance": "general_gov",
    "Legislative": "general_gov",
    "Central Appropriations": "general_gov",
    "Executive Offices": "general_gov",
    "Independent Agencies": "general_gov",
}


def map_va_policy(sec: str, dept_name: str) -> str:
    n = dept_name.lower()
    if sec == "Education":
        if any(k in n for k in ["medical center"]):
            return "health"
        if any(k in n for k in ["direct aid to public education", "department of education", "school for the deaf"]):
            return "k12"
        if any(k in n for k in ["museum", "library", "arts", "frontier culture", "gunston", "jamestown", "historic"]):
            return "natural_econ"
        return "higher_ed"
    if sec == "Health and Human Resources":
        if any(k in n for k in ["medical assistance", "health", "behavioral health", "opioid", "grants to localities"]):
            return "health"
        return "human_services"
    if sec == "Veterans and Defense Affairs":
        if "military" in n:
            return "public_safety"
        return "human_services"
    if sec == "Labor":
        if "workforce" in n or "employment commission" in n:
            return "human_services"
        return "natural_econ"
    if sec == "Executive Offices" and "attorney general" in n:
        return "public_safety"
    if sec == "Commerce and Trade" and "housing" in n:
        return "human_services"
    return VA_SECRETARIAT_MAP.get(sec) or classify_policy_area_by_name(dept_name)


def parse_va() -> dict:
    wb = openpyxl.load_workbook(
        RAW_DIR / "va_ch1_operating.xlsx", read_only=True, data_only=True
    )
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    hdr = rows[21]
    i_sec = hdr.index("Branch / Secretarial Area")
    i_acode = hdr.index("Agency Code")
    i_aname = hdr.index("Agency Name")
    i_item = hdr.index("CH 1 Item")
    i_pcode = hdr.index("Program Code")
    i_pname = hdr.index("Program Name")
    i_scode = hdr.index("Service Area Code")
    i_sname = hdr.index("Service Area Name")
    i_gfngf = hdr.index("GF_NGF")
    i_fgrp = hdr.index("Fund Group Name")
    i_27 = hdr.index("FY 2027 \nDollars")
    i_28 = hdr.index("FY 2028 \nDollars")

    # Aggregate base + amendments by (agency, program, service_area) so reductions net cleanly
    grouped: dict[tuple, dict] = {}
    excluded_passthroughs = 0.0
    excluded_by_agency: dict[tuple, dict[str, float]] = {}
    for r in rows[22:]:
        acode = r[i_acode]
        if not acode:
            continue
        fy27 = float(r[i_27] or 0)
        fy28 = float(r[i_28] or 0)
        tot = fy27 + fy28
        if tot == 0:
            continue

        sec = str(r[i_sec] or "")
        aname = str(r[i_aname] or acode)
        pcode = str(r[i_pcode] or "0")
        pname = str(r[i_pname] or "General Operations")
        scode = str(r[i_scode] or pcode)
        sname = str(r[i_sname] or pname)
        item = str(r[i_item] or "")
        gf_flag = str(r[i_gfngf] or "")
        fgrp = str(r[i_fgrp] or "")

        if fgrp == "Internal Service":
            # Removed from the chart, but recorded against the agency (by fund) so the agency
            # check can rebuild the Act's printed agency total (chart + excluded + offsets).
            excluded_passthroughs += tot
            ex = excluded_by_agency.setdefault(
                (str(acode), aname, sec), {"gf": 0.0, "fed": 0.0, "oth": 0.0}
            )
            if gf_flag == "GF":
                ex["gf"] += tot
            elif fgrp == "Federal Trust":
                ex["fed"] += tot
            else:
                ex["oth"] += tot
            continue

        key = (str(acode), aname, sec, pcode, pname, scode, sname)
        if key not in grouped:
            grouped[key] = {
                "gf": 0.0,
                "fed": 0.0,
                "oth": 0.0,
                "fy1": 0.0,
                "fy2": 0.0,
                "items": set(),
            }
        g = grouped[key]
        if gf_flag == "GF":
            g["gf"] += tot
        elif fgrp == "Federal Trust":
            g["fed"] += tot
        else:
            g["oth"] += tot
        g["fy1"] += fy27
        g["fy2"] += fy28
        if item:
            g["items"].add(item)

    raw_lines = []
    for (acode, aname, sec, pcode, pname, scode, sname), g in grouped.items():
        p_area = map_va_policy(sec, aname)
        items = sorted(g["items"])
        cit = f"Ch. 1 Item {items[0]}" if items else f"Agency {acode}"
        raw_lines.append({
            "dept_id": f"va-{acode}",
            "dept_name": aname,
            "policy_area": p_area,
            "program_id": f"va-{acode}-{pcode}",
            "program_name": pname,
            "line_id": f"{acode}-{scode}",
            "line_name": sname,
            "general_fund": g["gf"],
            "federal_funds": g["fed"],
            "other_funds": g["oth"],
            "fy1": g["fy1"],
            "fy2": g["fy2"],
            "citation": cit,
        })

    net_all = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in raw_lines)
    # build_state_payload sets aside negative amounts so ribbons stay positive: whole lines
    # that net to zero or below, and negative fund parts inside lines that net positive.
    # Count them the same way so the notes state the total the chart shows.
    uva_med = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in raw_lines if x["dept_id"] == "va-209")
    dbhds_grants = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in raw_lines if x["dept_id"] == "va-790")
    def _neg(x: dict) -> float:
        parts = (x["general_fund"], x["federal_funds"], x["other_funds"])
        tot = sum(parts)
        return tot if tot <= 0 else sum(p for p in parts if p < 0)

    neg_lines = sum(_neg(x) for x in raw_lines)
    # Adjustment rows (not chart lines): internal-service amounts taken out of each agency.
    # Appended after the chart lines so department names come from chart rows where both exist.
    for (acode, aname, sec), ex in sorted(excluded_by_agency.items()):
        raw_lines.append({
            "adj": "excluded",
            "dept_id": f"va-{acode}",
            "dept_name": aname,
            "policy_area": map_va_policy(sec, aname),
            "general_fund": ex["gf"],
            "federal_funds": ex["fed"],
            "other_funds": ex["oth"],
        })
    gross_all = net_all + excluded_passthroughs
    shown_all = net_all - neg_lines

    meta = {
        "abbr": "VA",
        "name": "Virginia",
        "cycle": "biennial",
        "years_in_cycle": 2,
        "fiscal_period": "FY 2027-2028",
        "transition_status": "new_gov_2026",
        "transition_label": "New governor Jan 2026 (2026-28 biennium)",
        "incoming_governor": "Abigail Spanberger (D)",
        "bill": "Chapter 1 (HB 30, 2026 Sp. Sess. I)",
        "enactment_status": "enacted_post_veto",
        "enacted_date": "2026-06-29",
        "population": STATE_POPULATIONS["VA"],
        "note_figures": {"operating_signed_net": round(net_all, 2), "negative_adjustments": round(-neg_lines, 2), "uva_medical_center": round(uva_med, 2), "dbhds_grants_to_localities": round(dbhds_grants, 2)},
        "gf_definition": "General Fund (GF) per Virginia DPB Chapter 1 Operating Details.",
        "scope_note": f"Biennial operating budget as enacted after the Governor's amendments and vetoes (Chapter 1, Part 1): ${gross_all/1e9:.2f}B, less ${excluded_passthroughs/1e9:.2f}B of internal-service charges. The chart shows ${shown_all/1e9:.2f}B, setting aside ${-neg_lines/1e6:.1f}M of negative adjustments. Part 2 capital outlay ($3.38B) is not included.",
        "source_name": "Virginia Dept. of Planning and Budget (Chapter 1 Operating Details)",
        "source_url": "https://dpb.virginia.gov/budget/budget.cfm",
    }
    notes = [
        f"Figures sum FY 2027 and FY 2028 operating appropriations from DPB's Chapter 1 spreadsheet: ${gross_all/1e9:.2f}B, less ${excluded_passthroughs/1e9:.2f}B of internal-service billings, is ${net_all/1e9:.2f}B. Negative adjustments inside lines (${-neg_lines/1e6:.1f}M, all General Fund) are set aside to keep every ribbon positive, so the chart itself totals ${shown_all/1e9:.2f}B.",
        "General Fund matches DPB's GF flag; Federal corresponds to Fund Group 'Federal Trust'; Other State Funds combine Higher Education Operating, Commonwealth Transportation, Dedicated Special Revenue, Enterprise, and Trust & Agency funds.",
        f"Virginia places University of Virginia Medical Center (${uva_med/1e9:.2f}B of hospital operating revenues) inside the Education secretariat and DBHDS Grants to Localities (${dbhds_grants/1e9:.2f}B for community behavioral health) under Health and Human Resources; both are classified into Medicaid & Health here for cross-state comparability.",
    ]
    return build_state_payload(
        meta=meta,
        raw_lines=raw_lines,
        notes=notes,
        excluded_passthroughs=excluded_passthroughs,
        describe_offsets=False,
    )


if __name__ == "__main__":
    p = parse_va()
    out = write_state_json("VA", p)
    m = p["meta"]
    print(f"VA -> {out}: all=${m['total_all_funds']/1e9:.3f}B gf=${m['total_general_fund']/1e9:.3f}B fed=${m['total_federal_funds']/1e9:.3f}B depts={m['dept_count']} lines={m['line_item_count']} offsets=${m['offsets_total']/1e6:.2f}M")
