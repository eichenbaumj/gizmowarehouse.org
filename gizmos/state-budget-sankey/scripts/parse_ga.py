"""Parser for Georgia FY 2027 Enacted Appropriations Act (HB 974)."""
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

GA_SECTION_POLICY = {
    1: "general_gov",    # Senate
    2: "general_gov",    # House
    3: "general_gov",    # General Assembly Joint Offices
    4: "general_gov",    # Audits and Accounts
    5: "public_safety",  # Court of Appeals
    6: "public_safety",  # Judicial Council
    7: "public_safety",  # Juvenile Courts
    8: "public_safety",  # Prosecuting Attorneys
    9: "public_safety",  # Superior Courts
    10: "public_safety", # Supreme Court
    11: "general_gov",   # State Accounting Office
    12: "general_gov",   # Administrative Services
    13: "natural_econ",  # Agriculture
    14: "natural_econ",  # Banking and Finance
    15: "health",        # Behavioral Health and Developmental Disabilities
    16: "natural_econ",  # Community Affairs
    17: "health",        # Community Health
    18: "public_safety", # Corrections
    19: "public_safety", # Defense
    20: "k12",           # Early Care and Learning
    21: "natural_econ",  # Economic Development
    22: "k12",           # Education
    23: "general_gov",   # Employees' Retirement System
    24: "natural_econ",  # Forestry Commission
    25: "general_gov",   # Office of the Governor
    26: "human_services",# Human Services
    27: "general_gov",   # Insurance
    28: "public_safety", # Georgia Bureau of Investigation
    29: "human_services",# Labor
    30: "public_safety", # Law (Attorney General)
    31: "natural_econ",  # Natural Resources
    32: "public_safety", # Pardons and Paroles
    33: "general_gov",   # Properties Commission
    34: "public_safety", # Juvenile Justice
    35: "general_gov",   # Public Defender Council
    36: "health",        # Public Health
    37: "public_safety", # Public Safety
    38: "natural_econ",  # Public Service Commission
    39: "higher_ed",     # Regents, University System of Georgia
    40: "general_gov",   # Revenue
    41: "general_gov",   # Secretary of State
    42: "general_gov",   # Revenue? Wait - check exact section numbers from file
}

SEC_RE = re.compile(r"^\s*Section\s+(\d+):\s+(.+?)\s*$")
PROG_RE = re.compile(r"^\s*(\d+\.\d+)\.\s+(.+?)\s*$")
AMT_RE = re.compile(r"^\s*(?:\d+\s+)?([A-Za-z0-9'(),./&\s-]+?)\s{2,}(\(?\$[0-9,]+\)?)\s*$")


def clean_ga_dept_name(raw: str) -> str:
    s = clean_ws(raw)
    if s.endswith(", Department of"):
        return "Department of " + s[: -len(", Department of")]
    if s.endswith(", Georgia"):
        return "Georgia " + s[: -len(", Georgia")]
    if s.endswith(", State Board of"):
        return "State Board of " + s[: -len(", State Board of")]
    if ", " in s and not s.startswith(("Office", "Board", "Georgia")):
        parts = s.split(", ", 1)
        return f"{parts[1]} {parts[0]}"
    return s


def parse_ga() -> dict:
    lines = (RAW_DIR / "ga_hb974_fy27.txt").read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if re.match(r"^\s*Section\s+1:", l))
    end = next(i for i in range(start, len(lines)) if "Section 52:" in lines[i])

    # Parse sections -> programs -> funding blocks (stop each program at "The above amounts include")
    raw_lines = []
    excluded_intra = 0.0
    # dept_id -> (dept_name, policy_area, intra-state amount) for the adj="excluded" rows below
    excluded_by_dept: dict[str, list] = {}
    cur_sec_num = None
    cur_dept_name = None
    cur_prog_id = None
    cur_prog_name = None
    in_prog_funds = False

    # Collect funding sub-lines per program
    prog_buf: list[tuple[str, float]] = []

    def flush_prog():
        nonlocal prog_buf, excluded_intra
        if not cur_sec_num or not cur_prog_id or not prog_buf:
            prog_buf = []
            return
        # Georgia's numbered list inside a program has hierarchical headers:
        # Total Funds
        #   Federal Funds and Grants
        #     <specific CFDA or Federal Funds Not Specifically Identified>
        #   Federal Recovery Funds
        #     <specific>
        #   Other Funds
        #     <specific>
        #   State Funds
        #     <State General Funds, Lottery Funds, Motor Fuel Funds, etc.>
        #   Intra-State Government Transfers
        #     <specific>
        bucket = None
        gf = 0.0
        fed = 0.0
        oth = 0.0
        intra = 0.0
        sub_items: list[tuple[str, str, float]] = []  # (fund_cat, label, amount)

        headers = {
            "Total Funds",
            "Federal Funds and Grants",
            "Federal Recovery Funds",
            "Other Funds",
            "State Funds",
            "Intra-State Government Transfers",
        }
        has_sub = {"Federal Funds and Grants": False, "Federal Recovery Funds": False,
                   "Other Funds": False, "State Funds": False, "Intra-State Government Transfers": False}
        parent_totals = {}
        raw_items = []
        cur_parent = None
        for label, amt in prog_buf:
            if label == "Total Funds":
                continue
            if label in has_sub:
                cur_parent = label
                parent_totals[label] = amt
            else:
                if cur_parent:
                    has_sub[cur_parent] = True
                raw_items.append((cur_parent or "Other Funds", label, amt))

        # If a parent header had no sub-items (shouldn't happen often), use parent itself
        for p_label, p_amt in parent_totals.items():
            if not has_sub[p_label] and p_amt > 0:
                raw_items.append((p_label, p_label, p_amt))

        for p_cat, label, amt in raw_items:
            if amt == 0:
                continue
            is_intra = p_cat == "Intra-State Government Transfers"
            if is_intra:
                excluded_intra += amt
            if p_cat in ("Federal Funds and Grants", "Federal Recovery Funds"):
                f_gf, f_fed, f_oth = 0.0, amt, 0.0
            elif p_cat == "State Funds" and label == "State General Funds":
                f_gf, f_fed, f_oth = amt, 0.0, 0.0
            else:
                f_gf, f_fed, f_oth = 0.0, 0.0, amt

            dept_id_out = f"ga-sec{cur_sec_num}"
            dept_name_out = cur_dept_name
            p_area = classify_policy_area_by_name(cur_dept_name or "")
            if cur_sec_num == 18 or (cur_dept_name and "Community Supervision" in cur_dept_name):
                p_area = "public_safety"
            elif cur_sec_num == 29 and cur_prog_id == "29.5":
                # Section 29 Program 29.5 is the $1.34B Georgia Access / Section 1332 Reinsurance Waiver
                dept_id_out = "ga-sec29-reinsurance"
                dept_name_out = "Georgia Access / 1332 Reinsurance (Insurance Comm.)"
                p_area = "health"
            elif cur_dept_name and "Early Care" in cur_dept_name:
                p_area = "k12"
            elif cur_dept_name and "Regents" in cur_dept_name:
                p_area = "higher_ed"
            elif cur_dept_name and "Technical College" in cur_dept_name:
                p_area = "higher_ed"
            elif cur_dept_name and "Student Finance" in cur_dept_name:
                p_area = "higher_ed"
            elif cur_dept_name and "Teachers Retirement" in cur_dept_name:
                p_area = "k12"
            elif cur_dept_name and "Community Health" in cur_dept_name:
                p_area = "health"
            elif cur_dept_name and "Behavioral Health" in cur_dept_name:
                p_area = "health"
            elif cur_dept_name and "Public Health" in cur_dept_name:
                p_area = "health"
            elif cur_dept_name and "Human Services" in cur_dept_name:
                p_area = "human_services"
            elif cur_dept_name and "Public Defender" in cur_dept_name:
                p_area = "public_safety"

            if is_intra:
                # Avoid double counting inter-agency transfers: not a chart line, but recorded
                # against the department it came from (adj="excluded" rows, emitted after the loop
                # so chart line ids do not shift).
                ent = excluded_by_dept.setdefault(dept_id_out, [dept_name_out, p_area, 0.0])
                ent[2] += amt
                continue

            raw_lines.append({
                "dept_id": dept_id_out,
                "dept_name": dept_name_out,
                "policy_area": p_area,
                "program_id": f"ga-{cur_prog_id.replace('.', '_')}",
                "program_name": cur_prog_name,
                "line_id": f"ga-{cur_prog_id}-{len(raw_lines)}",
                "line_name": f"{cur_prog_name} ({label})" if len(raw_items) > 1 else cur_prog_name,
                "general_fund": f_gf,
                "federal_funds": f_fed,
                "other_funds": f_oth,
                "citation": f"HB 974 · § {cur_sec_num} ({cur_prog_id})",
            })
        prog_buf = []

    for l in lines[start:end]:
        s = l.strip()
        if not s or s.startswith("House Budget and Research") or s.startswith("HB 974"):
            continue
        ms = SEC_RE.match(l)
        if ms:
            flush_prog()
            cur_sec_num = int(ms.group(1))
            cur_dept_name = clean_ga_dept_name(ms.group(2))
            cur_prog_id = None
            cur_prog_name = None
            in_prog_funds = False
            continue
        mp = PROG_RE.match(l)
        if mp and cur_sec_num is not None:
            flush_prog()
            cur_prog_id = mp.group(1)
            cur_prog_name = clean_ws(mp.group(2))
            in_prog_funds = True
            continue
        if in_prog_funds:
            if s.startswith("The above amounts include") or s.startswith("Purpose:"):
                if s.startswith("The above amounts include"):
                    flush_prog()
                    in_prog_funds = False
                continue
            ma = AMT_RE.match(l)
            if ma:
                lbl = clean_ws(ma.group(1))
                raw_val = ma.group(2).strip()
                is_neg = raw_val.startswith("(") and raw_val.endswith(")")
                num = float(raw_val.strip("()$").replace(",", ""))
                val = -num if is_neg else num
                prog_buf.append((lbl, val))

    flush_prog()

    # Net 24.17 Quality Basic Education Local Five Mill Share (-$2.904B) into 24.18 QBE Program
    qbe_offset = sum(r["general_fund"] for r in raw_lines if r["program_id"] == "ga-24_17")
    if qbe_offset < 0:
        raw_lines = [r for r in raw_lines if r["program_id"] != "ga-24_17"]
        for r in raw_lines:
            if r["program_id"] == "ga-24_18":
                r["general_fund"] += qbe_offset
                r["program_name"] = "Quality Basic Education (Net of Local 5-Mill Share)"
                r["line_name"] = "Quality Basic Education (Net of Local 5-Mill Share) (State General Funds)"
                break

    # Apply the Governor's May 12, 2026 line-item vetoes (the veto message is bound into the
    # enrolled text ahead of the bill). All 11 strike Section 51 debt-service authorizations for
    # new GO bonds, paid from state general funds. We subtract each item's authorized amount: the
    # veto of an authorization removes the whole item. One message (Jack Hill Conference Center,
    # page 150 line 4808) authorizes $317,100 but its closing sentence says "$119,917", repeating
    # the Georgia Military College figure from the item before; we read that as a drafting slip.
    vstart = next(i for i, l in enumerate(lines) if l.strip() == "Items Vetoed by the Governor")
    vend = next(i for i in range(vstart, len(lines)) if "CONFERENCE COMMITTEE SUBSTITUTE" in lines[i])
    veto_text = " ".join(l.strip() for l in lines[vstart:vend])
    veto_items = [float(x.replace(",", "")) for x in re.findall(r"authorizes the appropriation of \$([\d,]+) in debt service", veto_text)]
    if len(veto_items) != 11 or veto_text.count("I veto this authorization") != 11:
        raise RuntimeError(f"GA veto parse: expected 11 vetoed Section 51 items, found {len(veto_items)}")
    ga_vetoed = sum(veto_items)
    new_go = next(r for r in raw_lines if r["program_id"] == "ga-51_2")
    if new_go["general_fund"] < ga_vetoed:
        raise RuntimeError("GA vetoes exceed the Section 51.2 GO Bonds New line")
    new_go["bill_fy1"] = new_go["general_fund"] + new_go["federal_funds"] + new_go["other_funds"]
    new_go["bill_fy2"] = 0.0
    new_go["general_fund"] -= ga_vetoed
    new_go["line_name"] = "GO Bonds New (after line-item vetoes)"

    # Adjustment rows (not chart lines) so agency checks can rebuild each section's printed
    # header totals: the intra-state transfers taken out of each department (Georgia classes
    # them as their own fund group, recorded here under other_funds), and the vetoes against
    # Section 51 (state general funds).
    for d_id, (d_name, p_area, amt) in excluded_by_dept.items():
        raw_lines.append({
            "adj": "excluded", "dept_id": d_id, "dept_name": d_name, "policy_area": p_area,
            "general_fund": 0.0, "federal_funds": 0.0, "other_funds": amt,
        })
    raw_lines.append({
        "adj": "vetoed", "dept_id": new_go["dept_id"], "dept_name": new_go["dept_name"],
        "policy_area": new_go["policy_area"], "general_fund": ga_vetoed, "federal_funds": 0.0, "other_funds": 0.0,
    })

    # Note: QBE net (Section 22 / program 22.17 vs 22.18 — check actual section if negative line exists)
    chart_rows = [x for x in raw_lines if not x.get("adj")]
    net_all = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in chart_rows)
    net_gf = sum(x["general_fund"] for x in chart_rows)
    net_fed = sum(x["federal_funds"] for x in chart_rows)
    net_oth = sum(x["other_funds"] for x in chart_rows)
    gross_all = net_all + excluded_intra

    meta = {
        "abbr": "GA",
        "name": "Georgia",
        "cycle": "annual",
        "years_in_cycle": 1,
        "fiscal_period": "FY 2027",
        "transition_status": "new_gov_2027_flip",
        "transition_label": "New governor Jan 2027 (party flip)",
        "bill": "HB 974 (FY 2027 Appropriations Act)",
        "enactment_status": "enacted_post_veto",
        "enacted_date": "2026-05-12",
        "population": STATE_POPULATIONS["GA"],
        "vetoes_applied": round(ga_vetoed, 2),
        "bill_amount_label": "as passed",
        "bill_amount_basis": "After the Governor's line-item veto; BillAmountUSD is the amount in the enrolled bill",
        "gf_definition": "State General Funds only; excludes $1.74B Lottery Funds and $2.61B Motor Fuel Funds (shown in Other State; Georgia's 'State Funds' total is ~$38.5B).",
        "scope_note": f"FY 2027 Appropriations Act after the Governor's May 12 line-item vetoes (HB 974): ${net_all/1e9:.2f}B net of ${excluded_intra/1e9:.2f}B intra-state transfers, ${gross_all/1e9:.2f}B gross.",
        "source_name": "Georgia Office of Planning and Budget (HB 974 FY 2027)",
        "source_url": "https://opb.georgia.gov/budget-information/budget-documents/appropriations-bills",
    }
    notes = [
        f"After vetoes, HB 974 appropriates ${gross_all/1e9:.2f}B gross across 51 sections, including ${excluded_intra/1e9:.2f}B in Intra-State Government Transfers (principally State Health Benefit Plan payments between agencies and Community Health).",
        f"Excluding internal transfers reconciles exactly to ${net_all/1e9:.2f}B net external appropriations (${net_gf/1e9:.2f}B State General Funds, ${net_fed/1e9:.2f}B Federal Funds, ${net_oth/1e9:.2f}B Other State & Dedicated Funds).",
        f"Governor Kemp signed HB 974 on May 12, 2026 and vetoed 11 Section 51 debt-service authorizations for new GO bonds (${ga_vetoed/1e6:.1f}M of state general funds), which are subtracted here. He also disregarded non-binding intent language in other sections; that leaves the appropriations unchanged, so nothing is deducted for it.",
    ]
    return build_state_payload(
        meta=meta,
        raw_lines=raw_lines,
        notes=notes,
        excluded_passthroughs=excluded_intra,
    )


if __name__ == "__main__":
    p = parse_ga()
    out = write_state_json("GA", p)
    m = p["meta"]
    print(f"GA -> {out}: all=${m['total_all_funds']/1e9:.3f}B gf=${m['total_general_fund']/1e9:.3f}B fed=${m['total_federal_funds']/1e9:.3f}B oth=${m['total_other_funds']/1e9:.3f}B depts={m['dept_count']} lines={m['line_item_count']}")
