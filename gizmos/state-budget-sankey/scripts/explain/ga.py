"""Georgia click-to-explain text (HB 974, FY 2027).

Programs (p:): the "Purpose:" statement HB 974 prints under every numbered program, read from the
bill's text directly (the parser does not use it). The bill text is read from
ga_hb974_fy27_body.txt, a second pdftotext -layout rendering of the same PDF cropped to the page
body (-y 40 -H 930), so a purpose that runs across a page break is not interrupted by the running
header and footer. Quotes are checked against both renderings.

Agencies (d:): the opening of each agency's "Roles and Responsibilities" page in OPB's Budget in
Brief (Amended FY 2026 and FY 2027), the executive budget office's post-enactment budget book.
Those pages are set in two columns, so they are read from a reading-order rendering
(pdftotext without -layout, ga_budget_in_brief_fy27_reading.txt). Each agency's span is chosen by
hand below (first and last words) and must lie inside that agency's Roles and Responsibilities text.

Lines (l:): none. Georgia's lines are the fund sources inside a program ("Medical Assistance
Program (CFDA 93.778)", "State General Funds"), so the panel falls back to the program purpose.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import RAW_DIR  # noqa: E402
from textnorm import norm_text  # noqa: E402

BILL_URL = "https://opb.georgia.gov/document/appropriations-bills-current-year/hb-974-fy-2027-appropriations-bill/download"
BRIEF_URL = "https://opb.georgia.gov/document/budget-briefs/fiscal-year-2027-budget-brief/download"
SOURCES = {
    "ga_hb974": {
        "doc": "HB 974 (FY 2027 Appropriations Act), program purpose statements",
        "url": BILL_URL,
        "raw": ["ga_hb974_fy27.txt", "ga_hb974_fy27_body.txt"],
    },
    "ga_bib27": {
        "doc": "Governor's Office of Planning and Budget, Budget in Brief, Amended FY 2026 and FY 2027",
        "url": BRIEF_URL,
        "raw": ["ga_budget_in_brief_fy27_reading.txt", "ga_budget_in_brief_fy27.txt"],
    },
}
MAX_WORDS = 80

# HB 974 section -> (agency heading above "Roles and Responsibilities" in the Brief, first words, last words).
# Spans were read by hand to pick the sentences that say what the agency does; history-only
# openings are skipped where a later sentence on the same page describes the work.
AGENCY_SPANS: dict[int, tuple[str, str, str]] = {
    11: ("State Accounting Office", "The State Accounting Office prescribes", "collection of accounts receivable."),
    12: ("Department of Administrative Services", "The Department of Administrative Services (DOAS) provides", "and surplus property."),
    13: ("Department of Agriculture", "The Georgia Department of Agriculture administers", "protect the consuming public."),
    14: ("Department of Banking and Finance", "The Department of Banking and Finance (DBF) enforces", "state-chartered trust companies."),
    15: ("Department of Behavioral Health and Developmental Disabilities", "The Department of Behavioral Health and Developmental Disabilities (DBHDD) provides", "various other private providers."),
    16: ("Department of Community Affairs", "The Department of Community Affairs (DCA) serves", "community and economic development."),
    17: ("Department of Community Health", "The Department of Community Health (DCH) was created", "and Healthcare Facility Regulation."),
    18: ("Department of Community Supervision", "HB 310 transferred the responsibilities", "the Department of Corrections to DCS."),
    19: ("Department of Corrections", "The Georgia Department of Corrections (GDC) administers", "are serving prison sentences."),
    20: ("Department of Defense", "The Department of Defense serves the nation", "threatening the state and its citizens."),
    21: ("Department of Driver Services", "The Department of Driver Services (DDS) provides", "and DUI course certification."),
    22: ("Bright from the Start: Department of Early Care and Learning", "Bright from the Start: Georgia Department of Early Care and Learning (DECAL) is primarily responsible", "ages birth through five."),
    23: ("Department of Economic Development", "The Georgia Department of Economic Development (GDEcD) serves", "new markets for Georgia products."),
    24: ("Department of Education", "The State Board of Education establishes", "State Charter Schools Commission of Georgia (SCSC)."),
    25: ("Employees’ Retirement System", "ERS is a vehicle for collecting", "retirement benefits to members and beneficiaries."),
    26: ("State Forestry Commission", "The State Forestry Commission protects", "through fire prevention and suppression."),
    27: ("Office of the Governor", "The Governor is the Chief Executive Officer", "Chief Executive Officer of state government."),
    28: ("Department of Human Services", "The Georgia Department of Human Services (DHS) is responsible", "and financial assistance programs."),
    29: ("Office of the Commissioner of Insurance", "The Office of the Commissioner of Insurance is accountable", "fire safety, and manufactured housing."),
    30: ("Georgia Bureau of Investigation", "The Georgia Bureau of Investigation (GBI) serves", "combat drug trafficking and other crimes."),
    32: ("Department of Labor", "The mission of the Georgia Department of Labor (GDOL)", "and Unemployment Insurance."),
    33: ("Department of Law", "The Department of Law is organized", "commissions, and institutions."),
    34: ("Department of Natural Resources", "The Department of Natural Resources provides", "various state and federal laws."),
    35: ("State Board of Pardons and Paroles", "The State Board of Pardons and Paroles is comprised", "the completion of their sentences."),
    36: ("State Properties Commission", "The State Properties Commission (SPC) is the real estate portfolio manager", "and Department of Transportation."),
    37: ("Georgia Public Defender Council", "The Georgia Public Defender Council (GPDC) is responsible", "who are entitled to representation."),
    38: ("Department of Public Health", "DPH has three major functions.", "sound public health policy."),
    39: ("Department of Public Safety", "The Georgia Department of Public Safety (DPS) includes", "the lives and property of the public."),
    40: ("Public Service Commission", "The Public Service Commission (PSC) is responsible", "in the evolving regulatory environment."),
    41: ("Board of Regents of the University System of Georgia", "The University System of Georgia (USG) is charged", "instruction, research, and public service."),
    42: ("Department of Revenue", "The Department of Revenue was created in 1938", "collecting and processing state revenue."),
    43: ("Secretary of State", "The Office of the Secretary of State provides many services", "and monitoring the securities industry."),
    44: ("Georgia Student Finance Commission", "The Georgia Student Finance Commission is responsible", "information and services."),
    45: ("Teachers Retirement System", "The Teachers Retirement System (TRS) collects", "benefits to members and beneficiaries."),
    46: ("Technical College System of Georgia", "TCSG oversees technical colleges", "technical and general instruction."),
    47: ("Department of Transportation", "The Department of Transportation plans", "Georgia's roads and bridges."),
    48: ("Department of Veterans Service", "The Department of Veterans Service (DVS) serves", "pertaining to veterans’ affairs."),
    49: ("State Board of Workers’ Compensation", "The State Board of Workers’ Compensation was created", "to enforce this area of law."),
}
# No usable agency text: Sections 1-10 (legislative and judicial branch; the Brief prints no Roles
# and Responsibilities page for them), 31 (Juvenile Justice: the role statement is a two-column
# bulleted list that does not survive as contiguous text), 50 and 51 (no page).

PROG_RE = re.compile(r"^\s*(\d+\.\d+)\.\s+(.+?)\s*$")
SEC_RE = re.compile(r"^\s*Section\s+(\d+):")
AMT_RE = re.compile(r"^\s*\d+\s+.+?\s{2,}\(?\$[0-9,]+")
# A sentence ends at ". " before a capital, except after a citation abbreviation ("Art. VI",
# "Para. II") or an initial ("U.S."). A roman numeral closing a citation ("Para. II.") does end one.
_NO_SPLIT = {"Art", "Para", "Sec", "Const", "Ga", "No", "St", "Mr", "Ms", "Dr"}


def _sentences(text: str) -> list[str]:
    out, start = [], 0
    for m in re.finditer(r"\.\s+(?=[A-Z])", text):
        tok = re.search(r"([A-Za-z0-9)\]]+)$", text[start:m.start()])
        tok = tok.group(1) if tok else ""
        roman = re.fullmatch(r"[IVX]{2,5}", tok) is not None
        if tok in _NO_SPLIT or (len(tok) == 1 and tok.isupper()) or (tok.isupper() and not roman and len(tok) > 1 and not tok.isdigit()):
            continue
        out.append(text[start:m.start() + 1])
        start = m.end()
    out.append(text[start:])
    return out


def _trim(quote: str) -> str:
    """Cut a long quote at the last sentence end within MAX_WORDS (keep the first sentence whole)."""
    if len(quote.split()) <= MAX_WORDS:
        return quote
    sents = _sentences(quote)
    out = sents[0]
    for s in sents[1:]:
        if len((out + " " + s).split()) > MAX_WORDS:
            break
        out = out + " " + s
    return out


def program_purposes(text: str) -> dict[str, tuple[str, str, str]]:
    """Program number ("17.1") -> (purpose quote, locator), from the body-cropped bill text."""
    lines = text.split("\n")
    start = next(i for i, l in enumerate(lines) if re.match(r"^\s*Section\s+1:", l))
    end = next(i for i in range(start, len(lines)) if "Section 52:" in lines[i])
    out: dict[str, tuple[str, str]] = {}
    cur = None
    sec = None
    for i in range(start, end):
        l = lines[i]
        ms = SEC_RE.match(l)
        if ms:
            sec = int(ms.group(1))
            cur = None
            continue
        mp = PROG_RE.match(l)
        if mp:
            cur = mp.group(1)
            if not cur.startswith(f"{sec}."):
                raise RuntimeError(f"GA explain: program {cur} outside Section {sec}")
            continue
        if cur and cur not in out and l.strip().startswith("Purpose:"):
            buf = [l]
            j = i + 1
            while j < end and lines[j].strip() and not AMT_RE.match(lines[j]) and not PROG_RE.match(lines[j]) \
                    and not lines[j].strip().startswith("The above amounts include"):
                buf.append(lines[j])
                j += 1
            q = norm_text("\n".join(buf))[len("Purpose:"):].strip()
            # The same text with hyphens at line ends kept ("low-\nincome" -> "low-income"). The
            # shared normalizer closes such breaks up ("lowincome"), which is right for a word split
            # by the typesetter but wrong for a hyphenated compound; extract() uses this form when
            # another official printing carries it verbatim.
            keep = re.sub(r"(?<=[a-z])-[ \t]*\n[ \t]*(?=[a-z])", "-", "\n".join(buf))
            q_keep = norm_text(keep)[len("Purpose:"):].strip()
            out[cur] = (_trim(q), f"HB 974 Section {sec}, program {cur}, Purpose", _trim(q_keep))
    return out


def agency_roles(text: str) -> dict[int, tuple[str, str]]:
    lines = text.split("\n")
    heads = {}
    for i, l in enumerate(lines):
        if l.strip() == "Roles and Responsibilities":
            heads[lines[i - 1].strip()] = i
    order = sorted(heads.values())
    out = {}
    for sec, (heading, first, last) in AGENCY_SPANS.items():
        if heading not in heads:
            raise RuntimeError(f"GA explain: no Roles and Responsibilities page for '{heading}'")
        i = heads[heading]
        nxt = next((k for k in order if k > i), len(lines))
        # The agency's text runs until its Program Budgets pages begin.
        stop = next((k for k in range(i, nxt) if lines[k].strip() == "Program Budgets"), nxt)
        body = norm_text("\n".join(lines[i + 1:stop]))
        a = body.find(norm_text(first))
        b = body.find(norm_text(last), a)
        if a < 0 or b < 0:
            raise RuntimeError(f"GA explain: span for Section {sec} ('{first}' ... '{last}') not found under '{heading}'")
        q = body[a: b + len(norm_text(last))]
        out[sec] = (q, f"Budget in Brief, {heading}, Roles and Responsibilities")
    return out


def extract(payload: dict[str, Any]) -> dict[str, Any]:
    bill_body = (RAW_DIR / "ga_hb974_fy27_body.txt").read_text()
    brief = (RAW_DIR / "ga_budget_in_brief_fy27_reading.txt").read_text()
    raw_norm = {k: norm_text("\n".join((RAW_DIR / f).read_text(errors="replace") for f in v["raw"])) for k, v in SOURCES.items()}

    purposes = program_purposes(bill_body)
    roles = agency_roles(brief)

    nodes: dict[str, dict[str, str]] = {}
    prog_ids = {p["id"] for d in payload["departments"] for p in d["programs"]}
    dept_ids = {d["id"] for d in payload["departments"]}
    for num, (q, loc, q_keep) in purposes.items():
        pid = "ga-" + num.replace(".", "_")
        if pid not in prog_ids:
            continue
        if q_keep != q and norm_text(q_keep) in raw_norm["ga_bib27"]:
            # A hyphenated compound broken across a line in the bill ("low-\nincome"): quote the
            # identical purpose as the Budget in Brief prints it, where the compound is whole.
            nodes["p:" + pid] = {"quote": q_keep, "src": "ga_bib27",
                                 "loc": f"Budget in Brief, program purpose (same text as {loc})"}
        else:
            nodes["p:" + pid] = {"quote": q, "src": "ga_hb974", "loc": loc}
    for sec, (q, loc) in roles.items():
        did = f"ga-sec{sec}"
        if did in dept_ids:
            nodes["d:" + did] = {"quote": q, "src": "ga_bib27", "loc": loc}
    for k, n in nodes.items():
        if norm_text(n["quote"]) not in raw_norm[n["src"]]:
            raise RuntimeError(f"GA explain: quote for {k} is not verbatim in {n['src']}")
    return {"sources": SOURCES, "nodes": nodes}
