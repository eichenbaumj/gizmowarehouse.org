"""Parser for Ohio FY 2026-27 Enacted Main Operating Budget (HB 96, 136th GA)."""
from __future__ import annotations

import re
import subprocess
from collections import defaultdict
import openpyxl

from common import (
    RAW_DIR,
    STATE_POPULATIONS,
    build_state_payload,
    classify_policy_area_by_name,
    write_state_json,
)

OH_AGENCY_OVERRIDES = {
    "OSD": "Ohio School for the Deaf (Consolidated)",
    "PAY": "Employee Benefits & Payroll Funds",
    "PEN": "State Pension & Police/Fire Death Benefits",
    "RDF": "Revenue Distribution Funds (Local & School Aid)",
}

OH_POLICY_OVERRIDES = {
    "MCD": "health",
    "DOH": "health",
    "MHA": "health",
    "AGE": "health",
    "MIH": "health",
    "JMO": "health",
    "MED": "health",
    "NUR": "health",
    "PRX": "health",
    "DEN": "health",
    "CDP": "health",
    "PSY": "health",
    "CHR": "health",
    "PYT": "health",
    "SHP": "health",
    "VPB": "health",
    "EDU": "k12",
    "SBE": "k12",
    "FCC": "k12",
    "OSB": "k12",
    "OSD": "k12",
    "ETC": "k12",
    "BOR": "higher_ed",
    "HEF": "higher_ed",
    "SCR": "higher_ed",
    "JFS": "human_services",
    "DDD": "health",
    "KID": "human_services",
    "OOD": "human_services",
    "DVS": "human_services",
    "VTO": "human_services",
    "HFA": "human_services",
    "CSV": "human_services",
    "DOT": "transportation",
    "DRC": "public_safety",
    "DYS": "public_safety",
    "DPS": "public_safety",
    "ADJ": "public_safety",
    "AGO": "public_safety",
    "JSC": "public_safety",
    "JCO": "public_safety",
    "CLA": "public_safety",
    "PUB": "public_safety",
    "CIV": "public_safety",
    "DNR": "natural_econ",
    "AGR": "natural_econ",
    "EPA": "natural_econ",
    "DEV": "natural_econ",
    "COM": "natural_econ",
    "PUC": "natural_econ",
    "PWC": "natural_econ",
    "AIR": "natural_econ",
    "EBR": "natural_econ",
    "EXP": "natural_econ",
    "LEC": "natural_econ",
    "ART": "natural_econ",
    "OHS": "natural_econ",
    "UST": "natural_econ",
    "RDF": "general_gov",
    "PAY": "general_gov",
    "PEN": "general_gov",
    "CSF": "general_gov",
    "DAS": "general_gov",
    "OBM": "general_gov",
    "TAX": "general_gov",
    "TOS": "general_gov",
    "AUD": "general_gov",
    "LOT": "general_gov",
    "INS": "general_gov",
    "GOV": "general_gov",
    "SEN": "general_gov",
    "REP": "general_gov",
    "LSC": "general_gov",
}

FUND_GROUP_NAMES = {
    "GRF": "General Revenue Fund (GRF)",
    "FED": "Federal Special Revenue (FED)",
    "DPF": "Dedicated Purpose Funds (DPF)",
    "FID": "Fiduciary & Trust Funds (FID)",
    "SLF": "State Lottery Funds (SLF)",
    "RDF": "Revenue Distribution Funds (RDF)",
    "ISA": "Internal Service Activity (ISA)",
    "DSF": "Debt Service Funds (DSF)",
    "HSF": "Highway Safety Funds (HSF)",
    "HLD": "Holding Account Redistribution (HLD)",
    "BRD": "Bond Research & Dev Funds (BRD)",
    "FCE": "Facilities Establishment (FCE)",
    "CPF": "Capital Projects Funds (CPF)",
}


def load_agency_names() -> dict[str, str]:
    txt = subprocess.check_output(
        ["pdftotext", "-layout", str(RAW_DIR / "oh_agency_names.pdf"), "-"],
        text=True,
    )
    agencies = dict(OH_AGENCY_OVERRIDES)
    for line in txt.splitlines():
        m = re.match(r"^\s{1,6}([A-Z0-9]{3})\s{3,}(.+?)\s*$", line)
        if m:
            code = m.group(1)
            rest = re.split(r"\s{4,}", m.group(2).strip())[0].strip()
            if code not in agencies:
                agencies[code] = rest
    return agencies


def load_mcd_651525_split(wb: openpyxl.Workbook) -> tuple[float, float]:
    """Read exact State vs. Federal split for Ohio Medicaid GRF ALI 651525 from ENGRFYearoverYear."""
    ws = wb["ENGRFYearoverYear"]
    state_tot = 0.0
    fed_tot = 0.0
    for r in ws.iter_rows(values_only=True):
        if str(r[0] or "").strip() == "MCD" and str(r[3] or "").strip() == "651525":
            desc = str(r[4] or "").lower()
            v = float(r[7] or 0) + float(r[8] or 0)
            if "state" in desc and "total" not in desc:
                state_tot += v
            elif "federal" in desc and "total" not in desc:
                fed_tot += v
    if state_tot <= 0 or fed_tot <= 0:
        raise RuntimeError(f"Failed to read OH MCD 651525 State/Federal split: state={state_tot}, fed={fed_tot}")
    return state_tot, fed_tot


def parse_oh() -> dict:
    agencies = load_agency_names()
    wb = openpyxl.load_workbook(
        RAW_DIR / "oh_hb96_enacted.xlsx", read_only=True, data_only=True
    )
    mcd_state_651525, mcd_fed_651525 = load_mcd_651525_split(wb)

    ws = wb["ENYearoverYear"]
    rows = list(ws.iter_rows(values_only=True))
    # Headers: Agency, Fund Group, Fund, ALI, ALI Name, FY 2024, OBM Estimate FY 2025, As Enacted FY 2026, As Enacted FY 2027
    raw_lines = []
    excluded_passthroughs = 0.0
    excl = {"fiduciary": 0.0, "local_option": 0.0, "isa_hld": 0.0, "mcd_651655": 0.0, "go_debt": 0.0}
    mcd_split_applied = False

    # GO bond debt service is appropriated twice in HB 96: once from GRF in the agency that owns
    # the bonds, and again as the Commissioners of the Sinking Fund (CSF) bond-retirement line
    # that GRF payment flows into. We keep the agency GRF line (it is the state money) and drop
    # the CSF side, but only where the two match to the dollar in both years. CSF 155902 Highway
    # is paid from the transportation budget (HB 54), which is outside this gizmo, so it stays.
    GO_DEBT_PAIRS = {
        "155901": ("DVS", "900901"),
        "155903": ("DNR", "725903"),
        "155904": ("PWC", "150904"),
        "155905": ("DEV", "195905"),
        "155906": ("DEV", "195901"),
        "155907": ("PWC", "150907"),
        "155908": ("FCC", "230908"),
        "155909": ("BOR", "235909"),
    }
    grf_debt = {
        (str(r[0]).strip(), str(r[3]).strip()): (float(r[7] or 0), float(r[8] or 0))
        for r in rows[1:]
        if r[0] and str(r[1]).strip() == "GRF"
    }
    # Local-option taxes the state collects and returns to counties, municipalities and school districts.
    LOCAL_OPTION_ALIS = {"110902", "110963", "110967", "110641", "762902"}
    for r in rows[1:]:
        ag, fg, fund, ali, ali_name = r[0], r[1], r[2], r[3], r[4]
        if not ag:
            continue
        fy26 = float(r[7] or 0)
        fy27 = float(r[8] or 0)
        tot = fy26 + fy27
        if tot == 0:
            continue

        ag_s = str(ag).strip()
        fg_s = str(fg).strip()
        ali_s = str(ali or "").strip()
        d_name = agencies.get(ag_s, ag_s)
        p_area = OH_POLICY_OVERRIDES.get(ag_s) or classify_policy_area_by_name(d_name)

        def excluded_row() -> dict:
            """Record a removed line against its agency (by fund) so agency checks can rebuild the Act's totals."""
            return {
                "adj": "excluded",
                "dept_id": f"oh-{ag_s.lower()}",
                "dept_name": d_name,
                "policy_area": p_area,
                "general_fund": tot if fg_s == "GRF" else 0.0,
                "federal_funds": tot if fg_s == "FED" else 0.0,
                "other_funds": tot if fg_s not in ("GRF", "FED") else 0.0,
                "citation": f"HB 96 · {ag_s} {ali_s} ({fund}) excluded",
            }

        # Exclude non-operating fiduciary clearing (tax refunds, county permissive tax distributions,
        # payroll withholding/health plan clearing), internal service billings, holding accounts,
        # and Medicaid interagency pass-through (ALI 651655) so net totals avoid double counting.
        if fg_s in ("FID", "ISA", "HLD") or (ag_s == "MCD" and ali_s == "651655"):
            excluded_passthroughs += tot
            if ag_s == "MCD" and ali_s == "651655":
                excl["mcd_651655"] += tot
            elif fg_s == "FID" and ali_s in LOCAL_OPTION_ALIS:
                excl["local_option"] += tot
            elif fg_s == "FID":
                excl["fiduciary"] += tot
            else:
                excl["isa_hld"] += tot
            raw_lines.append(excluded_row())
            continue
        if ag_s == "CSF" and fg_s == "DSF" and ali_s in GO_DEBT_PAIRS:
            if grf_debt.get(GO_DEBT_PAIRS[ali_s]) != (fy26, fy27):
                raise RuntimeError(f"OH CSF {ali_s} no longer mirrors GRF {GO_DEBT_PAIRS[ali_s]}; recheck the debt-service pairing")
            excluded_passthroughs += tot
            excl["go_debt"] += tot
            raw_lines.append(excluded_row())
            continue

        if ag_s == "MCD" and ali_s == "651525" and fg_s == "GRF":
            if abs((mcd_state_651525 + mcd_fed_651525) - tot) > 5.0:
                raise RuntimeError(
                    f"OH MCD 651525 split mismatch: {mcd_state_651525 + mcd_fed_651525} vs {tot}"
                )
            gf = mcd_state_651525
            fed = mcd_fed_651525
            oth = 0.0
            mcd_split_applied = True
        else:
            gf = tot if fg_s == "GRF" else 0.0
            fed = tot if fg_s == "FED" else 0.0
            oth = tot if fg_s not in ("GRF", "FED") else 0.0

        fg_label = FUND_GROUP_NAMES.get(fg_s, f"{fg_s} Funds")

        raw_lines.append({
            "dept_id": f"oh-{ag_s.lower()}",
            "dept_name": d_name,
            "policy_area": p_area,
            "program_id": f"oh-{ag_s.lower()}-{fg_s.lower()}",
            "program_name": fg_label,
            "line_id": f"{ag_s}-{ali_s}",
            "line_name": str(ali_name or ali_s),
            "general_fund": gf,
            "federal_funds": fed,
            "other_funds": oth,
            "fy1": fy26,
            "fy2": fy27,
            "citation": f"HB 96 · {ag_s} {ali_s} ({fund})",
        })

    if not mcd_split_applied:
        raise RuntimeError("Did not apply OH MCD 651525 State/Federal split")

    chart_lines = [x for x in raw_lines if not x.get("adj")]
    net_all = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in chart_lines)
    net_gf = sum(x["general_fund"] for x in chart_lines)
    net_fed = sum(x["federal_funds"] for x in chart_lines)
    gross_all = net_all + excluded_passthroughs

    meta = {
        "abbr": "OH",
        "name": "Ohio",
        "cycle": "biennial",
        "years_in_cycle": 2,
        "fiscal_period": "FY 2026-2027",
        "transition_status": "new_gov_2027_flip",
        "transition_label": "New governor Jan 2027 (party flip)",
        "incoming_governor": "Amy Acton (D)",
        "bill": "HB 96 (136th GA)",
        "enactment_status": "enacted_post_veto",
        "enacted_date": "2025-06-30",
        "population": STATE_POPULATIONS["OH"],
        "program_label": "Fund group",
        "note_figures": {**{f"excluded_{k}": round(v, 2) for k, v in excl.items()}, "mcd_651525_federal": round(mcd_fed_651525, 2)},
        "gf_definition": "State-source General Revenue Fund (GRF); excludes $29.94B federal Medicaid GRF reimbursement (classified under Federal).",
        "scope_note": f"Main operating budget as enacted after vetoes (HB 96): ${net_all/1e9:.2f}B net of ${excluded_passthroughs/1e9:.2f}B in pass-throughs and double counts, ${gross_all/1e9:.2f}B gross. Excludes the separate transportation budget (HB 54).",
        "source_name": "Ohio Legislative Service Commission (HB 96 As Enacted)",
        "source_url": "https://www.lsc.ohio.gov/budget/136/main-operating-budget",
    }
    notes = [
        f"Figures sum As Enacted FY 2026 and FY 2027 from LSC's HB 96 spreadsheet: ${gross_all/1e9:.2f}B gross, less ${excluded_passthroughs/1e9:.2f}B that is not state spending or is counted twice: local-option taxes the state collects and returns to local governments (${excl['local_option']/1e9:.2f}B), other fiduciary accounts such as tax refunds and payroll withholding (${excl['fiduciary']/1e9:.2f}B), internal service billings and holding accounts (${excl['isa_hld']/1e9:.2f}B), GO bond debt service already appropriated from agency GRF lines (${excl['go_debt']/1e9:.2f}B), and the Medicaid interagency pass-through (${excl['mcd_651655']/1e9:.2f}B). Net: ${net_all/1e9:.2f}B.",
        f"Ohio budgets federal Medicaid reimbursements inside GRF line 651525. Using LSC's ENGRFYearoverYear split, ${mcd_fed_651525/1e9:.2f}B of federal Medicaid reimbursement is reclassified to Federal Funds (totaling ${net_fed/1e9:.2f}B), leaving ${net_gf/1e9:.2f}B in state-source General Revenue Fund.",
        "Ohio enacts its transportation budget (HB 54) and Workers' Compensation budgets in separate bills, which are not included here.",
    ]
    return build_state_payload(
        meta=meta,
        raw_lines=raw_lines,
        notes=notes,
        excluded_passthroughs=excluded_passthroughs,
    )


if __name__ == "__main__":
    p = parse_oh()
    out = write_state_json("OH", p)
    m = p["meta"]
    print(f"OH -> {out}: all=${m['total_all_funds']/1e9:.3f}B gf=${m['total_general_fund']/1e9:.3f}B fed=${m['total_federal_funds']/1e9:.3f}B depts={m['dept_count']} lines={m['line_item_count']}")
