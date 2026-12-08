"""Parser for Wisconsin 2025-27 Biennial Budget (2025 Wisconsin Act 15)."""
from __future__ import annotations

import re
from pathlib import Path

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


# The Act's schedule breaks long appropriation titles across lines with a hyphen
# ("devel- opment"). Rejoin them for display, keeping real compounds ("woman-owned").
_DICT_FILE = Path("/usr/share/dict/words")
_WORDS = {w.strip().lower() for w in _DICT_FILE.read_text().split()} if _DICT_FILE.exists() else set()


def _is_word(w: str) -> bool:
    """Dictionary word, allowing a regular inflection (services, purchased, savings, studies)."""
    w = w.lower()
    cands = {w}
    for suf, rep in (("s", ""), ("es", ""), ("ies", "y"), ("ed", ""), ("ed", "e"), ("d", ""), ("ing", ""), ("ing", "e")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            cands.add(w[: -len(suf)] + rep)
    return any(c in _WORDS for c in cands)


def rejoin_hyphens(name: str) -> str:
    def fix(m: re.Match) -> str:
        a, b = m.group(1), m.group(2)
        # Prefixes the statutes close up ("interoperable", "nonpoint") are not compounds.
        if a.lower() not in {"inter", "non", "re", "pre", "sub", "co", "multi"} and not _is_word(a + b) and a.lower() in _WORDS and _is_word(b) and len(a) > 2 and len(b) > 2:
            return f"{a}-{b}"
        return a + b
    return re.sub(r"\b([A-Za-z]+)- ([a-z]+)\b", fix, name)



def clean_wi_dept_name(raw_name: str) -> str:
    # Convert "Agriculture, Trade and Consumer Protection, Department of" -> "Department of Agriculture, Trade and Consumer Protection"
    s = clean_ws(raw_name)
    for suffix in [", Department of", ", Office of the Commissioner of", ", Office of the", ", Board of"]:
        if s.endswith(suffix):
            prefix = suffix.lstrip(", ")
            base = s[: -len(suffix)]
            return f"{prefix} {base}"
    return s


AMT_TOKEN = re.compile(r"^(-0-|[0-9]{1,3}(?:,[0-9]{3})*)$")
VETO_MARK_RE = re.compile(r"\s{2,}(Vetoed|In Part)\s*$")
PARA_RE = re.compile(r"^\(([a-zA-Z0-9]+)\)")


def veto_shading(pages: set[int]) -> dict[int, dict[str, list]]:
    """Read the Governor's partial vetoes off the enrolled Act's own markup.

    The Act prints a vetoed schedule entry on a light gray band (struck) and a number the Governor
    wrote in on a black band. pdftotext keeps the words but not the bands, so the text alone cannot
    tell a struck row from a kept one. For each page that carries a "Vetoed In Part" margin note,
    return the struck words and the written-in amounts, by page:
      {"struck_items": [(para_code, [amounts])], "struck_amounts": [amount strings], "written": [amount strings]}
    """
    import pdfplumber  # only needed for the few pages that carry vetoes

    out: dict[int, dict[str, list]] = {}
    with pdfplumber.open(RAW_DIR / "wi_act15.pdf") as pdf:
        for pn in sorted(pages):
            pg = pdf.pages[pn - 1]
            words = pg.extract_words()
            rec = {"struck_items": [], "struck_amounts": [], "written": []}
            bands: dict[tuple[str, int], list[str]] = {}
            for r in pg.rects:
                col = r.get("non_stroking_color")
                if not r.get("fill") or not col:
                    continue
                kind = "gray" if col[0] > 0.5 else "black"
                inside = [
                    w for w in words
                    if w["x0"] >= r["x0"] - 1 and w["x1"] <= r["x1"] + 1
                    and w["top"] >= r["top"] - 2 and w["bottom"] <= r["bottom"] + 2
                ]
                bands.setdefault((kind, round(r["top"])), []).extend(
                    w["text"] for w in sorted(inside, key=lambda w: w["x0"])
                )
            for (kind, _top), toks in sorted(bands.items(), key=lambda kv: kv[0][1]):
                amts = [t for t in toks if AMT_TOKEN.match(t)]
                if kind == "black":
                    rec["written"] += amts
                elif toks and PARA_RE.match(toks[0]):
                    rec["struck_items"].append((PARA_RE.match(toks[0]).group(1), amts))
                else:
                    if len(amts) != len(toks):
                        raise ValueError(f"WI veto: unexpected struck words on Act page {pn}: {toks}")
                    rec["struck_amounts"] += amts
            out[pn] = rec
    return out


def parse_wi() -> dict:
    txt = (RAW_DIR / "wi_act15.txt").read_text()
    # pdftotext separates pages with form feeds; keep the page number of every line so the
    # veto markup (below) can be read from the same page of the PDF.
    paged = [(pn, l) for pn, page in enumerate(txt.split("\f"), 1) for l in page.splitlines()]
    lines = [l for _, l in paged]
    if [l for l in lines if l.strip()] != [l for l in txt.splitlines() if l.strip()]:
        raise ValueError("WI: page split changed the line sequence")
    start = next(i for i, l in enumerate(lines) if "Figure: 20.005 (3)" in l)
    end = next(i for i, l in enumerate(lines[start + 1 :], start + 1) if "SECTION 18." in l)
    veto_pages = {pn for pn, l in paged[start + 1 : end] if VETO_MARK_RE.search(l)}
    vetoes = veto_shading(veto_pages)
    vetoed_in_full: list[tuple[str, str, float]] = []  # (paragraph, name, two-year amount struck)

    raw_lines = []
    # Adjustment rows (common.build_state_payload adj="excluded"): every PR-S / SEG-S dollar the
    # parser takes out, recorded against its department so the agency check can add it back.
    # Kept apart from raw_lines and appended at the end so line ids (which carry len(raw_lines))
    # do not move.
    adj_rows = []
    excluded_passthroughs = 0.0
    cur_dept_id = None
    cur_dept_name = None
    cur_prog_id = None
    cur_prog_name = None
    pending_desc: list[str] = []
    in_totals = False

    # Note: some line items are wrapped across 2-3 lines and some sub-lines precede NET APPROPRIATION.
    # Lines inside a totals block (after "(N) PROGRAM TOTALS" or "20.NNN DEPARTMENT TOTALS") don't have SOURCE TYPE.
    for page, raw in paged[start + 1 : end]:
        # Partial vetoes: strip the "Vetoed" / "In Part" margin note, drop the struck amounts the
        # Act prints beside a written-in figure, and skip rows struck in full (gray band).
        if VETO_MARK_RE.search(raw):
            while VETO_MARK_RE.search(raw):
                raw = VETO_MARK_RE.sub("", raw)
            toks = raw.split()
            v = vetoes[page]
            if toks and all(AMT_TOKEN.match(t) for t in toks):
                for t in toks:
                    if t not in v["struck_amounts"]:
                        raise ValueError(f"WI veto: amount {t} on Act page {page} is not on a struck band")
                    v["struck_amounts"].remove(t)
                continue
            # A wrapped description line that also carries a struck amount:
            # "(bq) Major highway development, state  65,884,700"
            m_tail = re.match(r"^(.*?[A-Za-z,;)])\s{2,}((?:[0-9]{1,3}(?:,[0-9]{3})+\s*)+)$", raw)
            if m_tail and not LINE_RE.match(raw):
                for t in m_tail.group(2).split():
                    if t not in v["struck_amounts"]:
                        raise ValueError(f"WI veto: amount {t} on Act page {page} is not on a struck band")
                    v["struck_amounts"].remove(t)
                raw = m_tail.group(1)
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
            struck = [it for it in vetoes.get(page, {}).get("struck_items", []) if it[0] == sub_code]
            if struck:
                # The whole appropriation row sits on a gray band: the Governor struck it.
                if struck[0][1] != [m_line.group("y1"), m_line.group("y2")]:
                    raise ValueError(f"WI veto: struck row ({sub_code}) on Act page {page} reads {struck[0][1]}")
                vetoes[page]["struck_items"].remove(struck[0])
                vetoed_in_full.append((f"{cur_dept_id}({cur_prog_id.split('-')[-1]})({sub_code})", full_desc, tot))
                continue
            if tot == 0:
                continue

            # Exclude internal-service chargebacks (PR-S / SEG-S) consistently across states
            if src in ("PR-S", "SEG-S"):
                excluded_passthroughs += tot
                adj_rows.append({
                    "adj": "excluded",
                    "dept_id": f"wi-{cur_dept_id.replace('.', '_')}",
                    "dept_name": cur_dept_name,
                    "policy_area": WI_DEPT_POLICY.get(cur_dept_id) or classify_policy_area_by_name(cur_dept_name or ""),
                    "general_fund": 0.0,
                    "federal_funds": 0.0,
                    "other_funds": tot,
                })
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
                "program_name": rejoin_hyphens(cur_prog_name),
                "line_id": f"{stat_cite}-{src}-{len(raw_lines)}",
                "line_name": rejoin_hyphens(full_desc),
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

    leftover = {pn: v for pn, v in vetoes.items() if v["struck_items"] or v["struck_amounts"]}
    if leftover:
        raise ValueError(f"WI veto: struck entries not matched to a schedule row: {leftover}")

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
        f"Figures sum FY 2025-26 and FY 2026-27 post-veto Chapter 20 appropriations from Figure 20.005(3) of 2025 Wisconsin Act 15: ${gross_all/1e9:.2f}B gross, less ${excluded_passthroughs/1e9:.2f}B of interagency service billings (PR-S/SEG-S), is ${net_all/1e9:.2f}B net. The LFB's post-veto summary (Table 1) prints ${WI_LFB_GROSS/1e9:.2f}B; the ${(WI_LFB_GROSS - gross_all)/1e6:.1f}M difference is a Transportation item in the Joint Finance supplemental appropriation that the LFB says was left out of the Chapter 20 schedule by mistake, to be corrected in later technical legislation (Summary of Provisions, Program Supplements).",
        f"The Governor's partial vetoes are read from the enrolled Act's own markup: {len(vetoed_in_full)} appropriations struck in full are left out, and amounts he wrote down are used as written. Every agency matches the LFB's post-veto figures (Summary of Provisions, Tables 2 and 7 and the agency budget summaries) except Program Supplements, by the item above.",
        "General Fund maps to General Purpose Revenue (GPR); Federal maps to Federal Program Revenue (PR-F) and Federal Segregated Revenue (SEG-F); Other State Funds combine external Program Revenue (PR) and Segregated Revenue (SEG/SEG-L).",
        "Excludes separate statewide compensation reserves and projected General Fund lapses enacted outside the § 20.005(3) schedule.",
    ]
    meta["note_figures"]["lfb_table1_gap"] = round(WI_LFB_GROSS - gross_all, 2)
    return build_state_payload(
        meta=meta,
        raw_lines=raw_lines + adj_rows,
        notes=notes,
        excluded_passthroughs=excluded_passthroughs,
    )


if __name__ == "__main__":
    p = parse_wi()
    out = write_state_json("WI", p)
    m = p["meta"]
    print(f"WI -> {out}: all=${m['total_all_funds']/1e9:.3f}B gf=${m['total_general_fund']/1e9:.3f}B fed=${m['total_federal_funds']/1e9:.3f}B oth=${m['total_other_funds']/1e9:.3f}B depts={m['dept_count']} lines={m['line_item_count']}")
