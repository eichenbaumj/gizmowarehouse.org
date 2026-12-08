"""Parser for Texas FY 2026-27 Enacted General Appropriations Act (SB 1, 89th Legislature)."""
from __future__ import annotations

import re

from common import (
    RAW_DIR,
    STATE_POPULATIONS,
    build_state_payload,
    classify_policy_area_by_name,
    clean_ws,
    slugify_id,
    write_state_json,
)

ARTICLE_POLICY_DEFAULT = {
    "I": "general_gov",
    "II": "health",
    "III": "k12",
    "IV": "public_safety",
    "V": "public_safety",
    "VI": "natural_econ",
    "VII": "natural_econ",
    "VIII": "general_gov",
    "IX": "general_gov",
    "X": "general_gov",
}

NUM_TOK = r"(?:[0-9,]+|UB|Estimated)"
STRAT_RE = re.compile(
    rf"^\s*([A-Z]\.\d+\.\d+)\.\s+Strategy:\s+(.+?)\s{{2,}}(?:\$\s*)?({NUM_TOK})\s+(?:\$\s*)?({NUM_TOK})\s*$"
)
STRAT_START_RE = re.compile(r"^\s*([A-Z]\.\d+\.\d+)\.\s+Strategy:\s+(.+?)\s*$")
TWO_NUMS_RE = re.compile(rf"^\s*(.+?)\s{{2,}}(?:\$\s*)?({NUM_TOK})\s+(?:\$\s*)?({NUM_TOK})\s*$")
JUST_NUMS_RE = re.compile(rf"^\s*(?:\$\s*)?({NUM_TOK})\s+(?:\$\s*)?({NUM_TOK})\s*$")
GOAL_RE = re.compile(r"^\s*([A-Z])\.\s+Goal:\s+(.+?)\s*$")
FOOTER_ART_RE = re.compile(
    r"FSize-up[^\n]*\s+(I|II|III|IV|V|VI|VII|VIII|IX|X)-\d+\s+(?:September|October)"
)
FOOTNOTE_ONLY_RE = re.compile(r"^\d+(?:\s*[,.]+\s*\d+)*$")
# LBB nets every interagency financing source out of its recap: spelled-out
# "Interagency Contracts", DIR's abbreviated "... Account - IAC" revolving funds,
# and "Interagency Transfers to ..." (e.g. TWC's UC Special Administration No. 165).
IAC_RE = re.compile(r"interagency\s+(?:contract|transfer)|\bIAC\b", re.IGNORECASE)


def parse_tx_num(tok: str) -> float:
    t = tok.strip()
    if t in ("UB", "Estimated"):
        return 0.0
    return float(t.replace(",", ""))


def strip_tx_footnotes(raw: str) -> str:
    """Strip inline/trailing LBB footnote digits without mangling real numbers (e.g. K-12, 9-1-1, 2026)."""
    s = clean_ws(raw)
    # Remove digits/lists directly attached to the end of words, e.g. "OPERATIONS1, 2, 6" or "SERVICES1"
    s = re.sub(r"(?<=[A-Za-z)’”])\d+(?:\s*[,.]+\s*\d+)*(?=\s|$)", "", s)
    # Remove isolated trailing footnote numbers like "1, 2" or "1,.2" at end of heading
    # Texas's two Judicial Retirement plans print as "PLAN 21" (Plan 2, footnote 1) and "PLAN 1".
    s = re.sub(r"\b(Plan [12])\d+$", r"\1", s, flags=re.IGNORECASE)
    # Real trailing numbers survive: "Proposition 1, 2014", "Plan 2", "Part 3", "No. 165", and any 4-digit year.
    if not KEEP_TRAILING_NUM_RE.search(s):
        s = re.sub(r"\s+\d{1,2}(?:\s*[,.]+\s*\d{1,2})*$", "", s)
    return clean_ws(s)


KEEP_TRAILING_NUM_RE = re.compile(
    r"(?:\b(?:Proposition|Prop\.?|Plan|Part|Title|Tier|Phase|No\.|Article|Level|Region|District)\s+\d+(?:\s*,\s*\d{4})?$)|(?:\b\d{4}$)",
    re.IGNORECASE,
)


def tx_title(s: str) -> str:
    """str.title() without the "Women'S" / "Governor'S" artifact."""
    t = s.title()
    # Lower-case the letter after an apostrophe: "Women's", "Guid'ce" (LBB's abbreviation of guidance).
    return re.sub(r"(\w)['’]([A-Z])", lambda m: f"{m.group(1)}'{m.group(2).lower()}", t)


def map_tx_policy(article: str, dept_name: str) -> str:
    n = dept_name.lower()
    if "cancer prevention" in n or "dementia prevention" in n:
        return "health"
    if "emergency management" in n:
        return "public_safety"
    if "education programs - comptroller" in n:
        return "k12"
    if "public utility commission" in n or "utility counsel" in n or "railroad commission" in n:
        return "natural_econ"
    if article == "I":
        if "attorney general" in n:
            return "public_safety"
        if "veterans" in n:
            return "human_services"
        return "general_gov"
    if article == "II":
        if "family and protective" in n:
            return "human_services"
        return "health"
    if article == "III":
        if any(k in n for k in ["education agency", "school for the blind", "school for the deaf", "windham", "permanent school fund", "teacher retirement"]):
            return "k12"
        return "higher_ed"
    if article == "VI":
        if "general land office" in n or "veterans" in n:
            # GLO is predominantly disaster recovery, coastal, energy & Alamo
            return "natural_econ"
        return "natural_econ"
    if article == "VII":
        if any(k in n for k in ["transportation", "motor vehicles"]):
            return "transportation"
        if "workforce" in n or "housing" in n:
            return "human_services"
        return "natural_econ"
    return ARTICLE_POLICY_DEFAULT.get(article) or classify_policy_area_by_name(dept_name)


def clean_tx_dept_name(raw: str) -> str:
    s = strip_tx_footnotes(raw)
    words = s.split(" ")
    out = []
    acronyms = {"A&M", "UT", "II", "III", "IV", "TDCJ", "TxDOT", "HHSC", "TEA", "TRS", "ERS", "BRP", "TSTC"}
    small = {"of", "the", "and", "for", "on", "in", "at", "to", "by"}
    for idx, w in enumerate(words):
        if w in acronyms or ("&" in w and len(w) <= 5):
            out.append(w)
        elif idx > 0 and w.lower() in small:
            out.append(w.lower())
        else:
            out.append(w.capitalize())
    return " ".join(out)


def classify_standalone_mof(full_lbl: str) -> str:
    low = full_lbl.lower()
    if "dedicated" in low:
        return "grd"
    if (
        low.startswith("general revenue")
        or "general revenue fund" in low
        or "gr match" in low
        or "gr moe" in low
        or "earned federal funds" in low
    ):
        return "gf"
    if "federal" in low or "coronavirus" in low or "american rescue" in low:
        return "fed"
    return "oth"


def parse_mof_exact(
    lines: list[str], mof_idx: int, end_idx: int
) -> tuple[float, float, float, float, float]:
    """
    Parse exact agency General Revenue, Federal, GR-D + Other, Interagency Contracts, and Total.
    Resets bucket state on `Subtotal,` lines and wraps multi-line fund descriptions cleanly.
    """
    section_totals: dict[str, float] = {}
    in_sec_sums = {"gf": 0.0, "grd": 0.0, "fed": 0.0, "oth": 0.0}
    standalone = {"gf": 0.0, "grd": 0.0, "fed": 0.0, "oth": 0.0}
    has_sub: set[str] = set()
    cur: str | None = None
    tot = 0.0
    iac = 0.0
    pending: list[str] = []

    for j in range(mof_idx + 1, min(end_idx, mof_idx + 240)):
        raw_l = lines[j]
        s = raw_l.strip()
        if not s:
            continue
        if FOOTER_ART_RE.search(raw_l) or s == "(Continued)":
            continue
        if s.startswith(("This bill pattern", "Number of Full-Time", "Items of Appropriation:")):
            break
        if s.startswith("August 31,") or re.match(r"^2026\s+2027$", s) or s == "For the Years Ending":
            continue

        if s.startswith("Total, Method of Financing"):
            m = re.search(rf"({NUM_TOK})\s+(?:\$\s*)?({NUM_TOK})\s*$", s)
            if m:
                tot = parse_tx_num(m.group(1)) + parse_tx_num(m.group(2))
            break

        if s.startswith("Subtotal,"):
            m = re.search(rf"\s{{2,}}(?:\$\s*)?({NUM_TOK})\s+(?:\$\s*)?({NUM_TOK})\s*$", raw_l)
            if m:
                val = parse_tx_num(m.group(1)) + parse_tx_num(m.group(2))
                low = s.lower()
                b = (
                    "grd"
                    if "dedicated" in low
                    else ("gf" if "general revenue" in low else ("fed" if "federal" in low else ("oth" if "other" in low else cur)))
                )
                if b:
                    section_totals[b] = section_totals.get(b, 0.0) + val
                    has_sub.add(b)
            cur = None
            pending = []
            continue

        m_nums = re.search(rf"\s{{2,}}(?:\$\s*)?({NUM_TOK})\s+(?:\$\s*)?({NUM_TOK})\s*$", raw_l)
        if not m_nums:
            if re.match(r"^General Revenue Fund(?:\s*:|\s*$)", s):
                cur = "gf"
                pending = []
                continue
            if s in ("General Revenue Fund - Dedicated", "General Revenue-Dedicated"):
                cur = "grd"
                pending = []
                continue
            if s == "Federal Funds":
                cur = "fed"
                pending = []
                continue
            if s == "Other Funds":
                cur = "oth"
                pending = []
                continue
            if not FOOTNOTE_ONLY_RE.match(s):
                pending.append(s)
            continue

        if m_nums.group(1) == "2026" and m_nums.group(2) == "2027":
            pending = []
            continue

        lbl_tail = re.sub(
            rf"\s{{2,}}(?:\$\s*)?{NUM_TOK}\s+(?:\$\s*)?{NUM_TOK}\s*$", "", s
        ).strip()
        full_lbl = clean_ws(" ".join(pending + [lbl_tail]))
        pending = []
        val = parse_tx_num(m_nums.group(1)) + parse_tx_num(m_nums.group(2))

        if IAC_RE.search(full_lbl):
            iac += val

        if cur is not None:
            in_sec_sums[cur] += val
        else:
            standalone[classify_standalone_mof(full_lbl)] += val

    gf = (section_totals.get("gf", in_sec_sums["gf"]) if "gf" in has_sub else in_sec_sums["gf"]) + standalone["gf"]
    grd = (section_totals.get("grd", in_sec_sums["grd"]) if "grd" in has_sub else in_sec_sums["grd"]) + standalone["grd"]
    fed = (section_totals.get("fed", in_sec_sums["fed"]) if "fed" in has_sub else in_sec_sums["fed"]) + standalone["fed"]
    oth = (section_totals.get("oth", in_sec_sums["oth"]) if "oth" in has_sub else in_sec_sums["oth"]) + standalone["oth"]

    if tot == 0:
        tot = gf + grd + fed + oth
    if abs((gf + grd + fed + oth) - tot) > max(10.0, tot * 1e-6):
        raise RuntimeError(
            f"TX MOF reconciliation error near line {mof_idx}: parts={gf+grd+fed+oth:,.2f} vs tot={tot:,.2f}"
        )
    return gf, fed, grd + oth, iac, tot


def parse_tx() -> dict:
    lines = (RAW_DIR / "tx_gaa_2026_27.txt").read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if "A BILL TO BE ENTITLED" in l)
    end = next((i for i in range(start, len(lines)) if re.match(r"^\s*ARTICLE\s+XI\b", lines[i])), len(lines))

    # Build LBB page-footer index so riders mentioning "ARTICLE VII" never misclassify Article I agencies
    footer_positions: list[tuple[int, str]] = []
    for i in range(start, end):
        mf = FOOTER_ART_RE.search(lines[i])
        if mf:
            footer_positions.append((i, mf.group(1)))

    def article_at(idx: int) -> str:
        # Closest page footer after `idx` on that agency's page, falling back to prior footer
        for pos, a in footer_positions:
            if idx <= pos <= idx + 450:
                return a
        best = "I"
        for pos, a in footer_positions:
            if pos <= idx:
                best = a
            else:
                break
        return best

    items_idxs = [i for i in range(start, end) if lines[i].strip() == "Items of Appropriation:"]
    raw_lines = []
    adj_rows: list[dict] = []  # adj="excluded" rows: not chart lines, kept out of the totals below
    seen_agencies: dict[str, int] = {}
    excluded_iac = 0.0
    parsed_blocks = 0

    for k, items_idx in enumerate(items_idxs):
        next_limit = items_idxs[k + 1] if k + 1 < len(items_idxs) else end

        mof_idx = None
        for b in range(items_idx - 1, max(start, items_idx - 200), -1):
            if lines[b].strip().startswith("Method of Financing:"):
                mof_idx = b
                break
        if mof_idx is None:
            raise RuntimeError(f"No Method of Financing header before Items of Appropriation at line {items_idx}")

        grand_idx = None
        agency_raw = ""
        grand_tot = 0.0
        grand_y = (0.0, 0.0)
        for f in range(items_idx + 1, next_limit):
            if "Grand Total," in lines[f]:
                grand_idx = f
                chunk = lines[f].strip()
                m = re.search(rf"Grand Total,\s*(.+?)\s{{2,}}(?:\$\s*)?({NUM_TOK})\s+(?:\$\s*)?({NUM_TOK})\s*$", chunk)
                if m:
                    agency_raw = m.group(1)
                    grand_y = (parse_tx_num(m.group(2)), parse_tx_num(m.group(3)))
                    grand_tot = sum(grand_y)
                else:
                    m_part = re.search(r"Grand Total,\s*(.+)$", chunk)
                    agency_raw = m_part.group(1) if m_part else ""
                    if f + 1 < next_limit:
                        m2 = re.search(rf"^\s*(.+?)\s{{2,}}(?:\$\s*)?({NUM_TOK})\s+(?:\$\s*)?({NUM_TOK})\s*$", lines[f + 1])
                        if m2:
                            agency_raw += " " + m2.group(1)
                            grand_y = (parse_tx_num(m2.group(2)), parse_tx_num(m2.group(3)))
                            grand_tot = sum(grand_y)
                break

        if not grand_idx:
            raise RuntimeError(f"No Grand Total line after Items of Appropriation at line {items_idx}")

        gf, fed, oth, iac, mof_tot = parse_mof_exact(lines, mof_idx, items_idx)
        parsed_blocks += 1
        if mof_tot <= 0:
            continue

        # Deduct Interagency Contracts out of Other Funds into excluded_passthroughs to match LBB net totals
        iac_deduct = min(oth, iac)
        excluded_iac += iac_deduct
        net_oth = oth - iac_deduct
        net_agency = gf + fed + net_oth

        gf_r = gf / mof_tot
        fed_r = fed / mof_tot
        oth_r = net_oth / mof_tot
        net_scale = net_agency / mof_tot

        art = article_at(items_idx)
        dept_name = clean_tx_dept_name(agency_raw)
        d_slug = f"tx-{slugify_id(dept_name)}"
        if d_slug in seen_agencies:
            seen_agencies[d_slug] += 1
            d_slug = f"{d_slug}-{seen_agencies[d_slug]}"
        else:
            seen_agencies[d_slug] = 1

        p_area = map_tx_policy(art, dept_name)

        if iac < -0.5 or iac_deduct + 0.5 < iac:
            raise RuntimeError(f"TX interagency amount {iac:,.0f} not fully inside Other Funds {oth:,.0f} for {dept_name}")
        if iac_deduct > 0:
            # The interagency share netted out above, recorded against this agency (it all sits in
            # Other Funds) so the agency check can rebuild the bill's gross per-agency figure.
            adj_rows.append({
                "adj": "excluded",
                "dept_id": d_slug,
                "dept_name": dept_name,
                "policy_area": p_area,
                "general_fund": 0.0,
                "federal_funds": 0.0,
                "other_funds": iac_deduct,
            })

        cur_goal_id = "A"
        cur_goal_name = "Appropriations"
        strat_rows: list[tuple[str, str, str, str, float, float]] = []
        j = items_idx + 1
        while j < grand_idx:
            l = lines[j]
            s = l.strip()
            if not s or "For the Years Ending" in s or "August 31" in s or s == "(Continued)" or FOOTER_ART_RE.search(l):
                j += 1
                continue
            mg = GOAL_RE.match(l)
            if mg:
                cur_goal_id = mg.group(1)
                cur_goal_name = tx_title(strip_tx_footnotes(mg.group(2)))
                j += 1
                continue

            ms = STRAT_RE.match(l)
            if ms:
                st_code = ms.group(1)
                st_name = tx_title(strip_tx_footnotes(ms.group(2)))
                y1 = parse_tx_num(ms.group(3))
                y2 = parse_tx_num(ms.group(4))
                strat_rows.append((cur_goal_id, cur_goal_name, st_code, st_name, y1, y2))
                j += 1
                continue

            ms0 = STRAT_START_RE.match(l)
            if ms0 and j + 1 < grand_idx:
                st_code = ms0.group(1)
                parts = [ms0.group(2)]
                k = j + 1
                matched = False
                while k < min(grand_idx, j + 6):
                    nxt = lines[k]
                    ns = nxt.strip()
                    if not ns:
                        k += 1
                        continue
                    if FOOTER_ART_RE.search(nxt) or FOOTNOTE_ONLY_RE.match(ns):
                        k += 1
                        continue
                    if (
                        ns.startswith(("Total,", "Subtotal,", "Grand Total,"))
                        or GOAL_RE.match(nxt)
                        or STRAT_START_RE.match(nxt)
                    ):
                        break
                    mt = TWO_NUMS_RE.match(nxt)
                    mj = JUST_NUMS_RE.match(nxt)
                    if mt:
                        parts.append(mt.group(1))
                        y1 = parse_tx_num(mt.group(2))
                        y2 = parse_tx_num(mt.group(3))
                        strat_rows.append((cur_goal_id, cur_goal_name, st_code, tx_title(strip_tx_footnotes(" ".join(parts))), y1, y2))
                        matched = True
                        j = k + 1
                        break
                    if mj:
                        y1 = parse_tx_num(mj.group(1))
                        y2 = parse_tx_num(mj.group(2))
                        strat_rows.append((cur_goal_id, cur_goal_name, st_code, tx_title(strip_tx_footnotes(" ".join(parts))), y1, y2))
                        matched = True
                        j = k + 1
                        break
                    parts.append(ns)
                    k += 1
                if matched:
                    continue

            j += 1

        if not strat_rows:
            # No strategy list (lump-sum agencies such as universities): use the printed Grand Total years.
            strat_rows.append(("A", "Appropriations", "A.1.1", f"{dept_name} Appropriations", grand_y[0], grand_y[1]))

        # Every agency's strategies must add to its printed Method of Financing total and its
        # Grand Total, to the dollar. A dropped strategy fails the build instead of being papered
        # over with a residual line.
        strat_sum = sum(r[4] + r[5] for r in strat_rows)
        if abs(strat_sum - mof_tot) > 2.0:
            raise RuntimeError(
                f"TX strategy sum mismatch for {dept_name}: strat_sum={strat_sum:,.0f} vs mof_tot={mof_tot:,.0f}"
            )
        if grand_tot and abs(grand_tot - mof_tot) > 2.0:
            raise RuntimeError(f"TX Grand Total {grand_tot:,.0f} != Method of Financing {mof_tot:,.0f} for {dept_name}")

        for gid, gname, scode, sname, y1, y2 in strat_rows:
            tot = y1 + y2
            if tot <= 0:
                continue
            raw_lines.append({
                "dept_id": d_slug,
                "dept_name": dept_name,
                "policy_area": p_area,
                "program_id": f"{d_slug}-{gid.lower()}",
                "program_name": gname,
                "line_id": f"{d_slug}-{scode}",
                "line_name": sname,
                "general_fund": tot * gf_r,
                "federal_funds": tot * fed_r,
                "other_funds": tot * oth_r,
                "fy1": y1 * net_scale,
                "fy2": y2 * net_scale,
                "bill_fy1": y1,
                "bill_fy2": y2,
                "citation": f"SB 1 Art. {art} · {scode}",
            })

    if parsed_blocks != len(items_idxs):
        raise RuntimeError(f"Expected {len(items_idxs)} TX blocks parsed, got {parsed_blocks}")

    # Article III Sec. 12: TSTC Endowment Contingency ($850M FY26 GR included in LBB Article III & Statewide GR totals)
    tstc_admin = next((r for r in raw_lines if "texas-state-technical-college-system" in r["dept_id"]), None)
    tstc_id = tstc_admin["dept_id"] if tstc_admin else "tx-texas-state-technical-college-system-administration"
    tstc_name = tstc_admin["dept_name"] if tstc_admin else "Texas State Technical College System Administration"
    raw_lines.append({
        "dept_id": tstc_id,
        "dept_name": tstc_name,
        "policy_area": "higher_ed",
        "program_id": f"{tstc_id}-sec12",
        "program_name": "TSTC Endowment Funding (Art. III Sec. 12 Contingency)",
        "line_id": f"{tstc_id}-sec12",
        "line_name": "TSTC Endowment Funding (Contingency)",
        "general_fund": 850_000_000.0,
        "federal_funds": 0.0,
        "other_funds": 0.0,
        "fy1": 850_000_000.0,
        "fy2": 0.0,
        "citation": "SB 1 Art. III · Sec. 12",
    })

    net_all = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in raw_lines)
    net_gf = sum(x["general_fund"] for x in raw_lines)
    gross_all = net_all + excluded_iac

    meta = {
        "abbr": "TX",
        "name": "Texas",
        "cycle": "biennial",
        "years_in_cycle": 2,
        "fiscal_period": "FY 2026-2027",
        "transition_status": "new_gov_2027_flip",
        "transition_label": "New governor Jan 2027 (party flip)",
        "incoming_governor": "Gina Hinojosa (D)",
        "bill": "SB 1 (89th Leg., 2026-27 GAA)",
        "enactment_status": "enacted_post_veto",
        "enacted_date": "2025-06-22",
        "population": STATE_POPULATIONS["TX"],
        "line_fund_splits_estimated": True,
        "bill_amount_label": "bill",
        "bill_amount_basis": "Net of the agency's interagency-contract share; BillAmountUSD is the amount printed in the bill",
        "gf_definition": "General Revenue (GR) only; excludes $8.16B General Revenue-Dedicated accounts (classified under Other State).",
        "scope_note": f"Post-veto 2026-27 General Appropriations Act as printed by LBB (SB 1, Articles I-X plus the Art. III Sec. 12 TSTC contingency): ${net_all/1e9:.2f}B net of ${excluded_iac/1e9:.2f}B interagency contracts and transfers, ${gross_all/1e9:.2f}B gross. Excludes the $283.1M SB 5 disaster supplemental.",
        "source_name": "Texas Legislative Budget Board (SB 1 2026-27 GAA, post-veto)",
        "source_url": "https://www.lbb.texas.gov/Documents/GAA/General_Appropriations_Act_2026_2027.pdf",
    }
    iac_agencies = len({r["dept_id"] for r in raw_lines if abs(r.get("bill_fy1", r["fy1"]) + r.get("bill_fy2", r["fy2"]) - (r["fy1"] + r["fy2"])) > 1.0}) if raw_lines else 0
    brp_total = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in raw_lines if x["dept_name"].startswith("Social Security and Benefit Replacement Pay"))
    rgi_total = sum(x["general_fund"] + x["federal_funds"] + x["other_funds"] for x in raw_lines if x["dept_name"].startswith("Retirement and Group Insurance"))
    notes = [
        f"Parsed from all {parsed_blocks} agency bill patterns ({len({r['dept_id'] for r in raw_lines})} with appropriations) in Articles I-X of the post-veto 2026-27 GAA plus the Article III Sec. 12 TSTC endowment contingency ($850M). Net All Funds (${net_all/1e9:.2f}B) and General Revenue (${net_gf/1e9:.2f}B) equal LBB's Recapitulation - All Articles, which nets out the ${excluded_iac/1e9:.2f}B of interagency contracts and transfers one agency pays another (${gross_all/1e9:.2f}B gross).",
        f"SB 1 sets the Method of Financing per agency, not per strategy, so each strategy's fund columns are prorated by its agency's shares. For the {iac_agencies} agencies partly funded by interagency contracts, the chart shows each strategy net of that agency's interagency share; the ledger and CSV also carry the amount as printed in the bill.",
        f"Statewide employee benefits sit in per-article informational blocks: Social Security and Benefit Replacement Pay (${brp_total/1e9:.2f}B in all) and Retirement and Group Insurance (${rgi_total/1e9:.2f}B in all) appear once per article, matching LBB's layout.",
    ]
    meta["note_figures"] = {"brp_total": round(brp_total, 2), "rgi_total": round(rgi_total, 2), "iac_agencies": iac_agencies}
    return build_state_payload(
        meta=meta,
        raw_lines=raw_lines + adj_rows,
        notes=notes,
        excluded_passthroughs=excluded_iac,
    )


if __name__ == "__main__":
    p = parse_tx()
    out = write_state_json("TX", p)
    m = p["meta"]
    print(f"TX -> {out}: all=${m['total_all_funds']/1e9:.3f}B gf=${m['total_general_fund']/1e9:.3f}B fed=${m['total_federal_funds']/1e9:.3f}B oth=${m['total_other_funds']/1e9:.3f}B iac=${m['excluded_passthroughs']/1e9:.3f}B depts={m['dept_count']} lines={m['line_item_count']}")
