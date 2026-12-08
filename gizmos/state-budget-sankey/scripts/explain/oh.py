"""Ohio click-to-explain text, all copied from official sources in pipeline/raw/.

Lines (l:):    LSC's Catalog of Budget Line Items (COBLI), 2026 edition, which covers every operating ALI
               in H.B. 96. Each ALI entry prints Source, Legal Basis and Purpose; the quote is the opening of
               the Purpose paragraph (whole sentences, at least ~30 words where the paragraph has them, at
               most ~80). ALIs are matched by number (unique statewide) and the entry's fund code is
               asserted equal to the fund in the line's citation.
Agencies (d:): the agency description in LSC's Greenbook for H.B. 96 as enacted ("Agency overview" or
               "Quick look"), chosen by hand per agency below (an anchor phrase plus a sentence count), so
               the text says what the agency does rather than how much it got.
Fund groups (p:): OBM's definitions of the budget fund groups, "The State's Budget Fund Groups", Executive
               Budget for Fiscal Years 2026-2027, p. 17 (two-column page; the raw text file is that page
               extracted in reading order). The same definition attaches to every agency's node for that
               fund group. Holding Account is not used: OBM's printed text for it repeats the Highway
               Operating definition, and Ohio's chart excludes that fund group anyway.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import RAW_DIR  # noqa: E402
from textnorm import norm_text  # noqa: E402

COBLI_FILE = "oh_cobli_2026.txt"
COBLI_URL = "https://www.lsc.ohio.gov/assets/organizations/legislative-service-commission/files/2026-catalog-of-budget-line-items.pdf"
GB_URL = "https://www.lsc.ohio.gov/assets/legislation/136/hb96/en0/files/hb96-{code}-greenbook-as-enacted-136th-general-assembly.pdf"
OBM_FILE = "oh_obm_bluebook_fy2026_27_p17.txt"
OBM_URL = "https://search-prod.lis.state.oh.us/api/v2/general_assembly_136/committees/cmte_h_finance_1/meetings/cmte_h_finance_1_2025-02-04-1030_15/submissions/fy2026-27obmbluebook.pdf"

# ---------------------------------------------------------------- sentence handling
_ABBR = {
    "R.C", "H.B", "S.B", "Am", "Sub", "No", "Nos", "Dept", "U.S", "e.g", "i.e", "St", "Inc", "Co", "G.A", "Sec",
    "v", "vs", "Jr", "Sr", "Mr", "Mrs", "Dr", "etc", "approx", "Corp", "Ltd", "P.L", "U.S.C", "C.F.R", "Pub", "Stat",
    "Ch", "sec", "seq", "al", "Admin", "O.A.C", "F.R", "D.C", "Fed", "Reg", "N.E", "Ct", "Rev", "Jan", "Feb", "Mar",
    "Apr", "Aug", "Sept", "Oct", "Nov", "Dec", "pp", "p", "G.O",
}
_BOUND = re.compile(r'([.!?])(["\')\]]?)(\d{1,2})?\s+(?=[A-Z("])')


def sentences(t: str) -> list[str]:
    out, start = [], 0
    for m in _BOUND.finditer(t):
        prev = t[start:m.start(1)]
        tok = re.findall(r"([A-Za-z0-9][A-Za-z0-9.]*)$", prev)
        if tok:
            w = tok[0]
            if w in _ABBR or w.rstrip(".") in _ABBR or (len(w) == 1 and w.isupper()) or (w.isdigit() and len(w) <= 2):
                continue
        out.append(t[start:m.end(2)].strip())
        start = m.end()
    if t[start:].strip():
        out.append(t[start:].strip())
    return out


def take(t: str, lo: int = 30, hi: int = 80) -> str:
    q: list[str] = []
    n = 0
    for s in sentences(t):
        w = len(s.split())
        if q and n + w > hi:
            break
        q.append(s)
        n += w
        if n >= lo:
            break
    return " ".join(q)


# ---------------------------------------------------------------- COBLI (line items)
_HDR = re.compile(r"^\s{0,4}([A-Z0-9]{3,4})\s+(\d{3}[0-9A-Z]{3})\s+(\S.*?)\s*$")
_FOOT = re.compile(r"Legislative Budget Office of the (Ohio )?Legislative Service Commission")
_AGENCY_HDR = re.compile(r"^\s{10,}(\S.*?)\s{2,}AIId-\d+\s*$")


def read_cobli() -> dict[str, dict]:
    lines = (RAW_DIR / COBLI_FILE).read_text().split("\n")
    entries: dict[str, dict] = {}
    last = None
    page = 1
    agency = ""
    i = 0
    while i < len(lines):
        raw = lines[i]
        page += raw.count("\f")
        line = raw.replace("\f", "")
        m = _AGENCY_HDR.match(line)
        if m:
            agency = m.group(1)
        m = _HDR.match(line)
        if m:
            last = (m.group(1), m.group(2), re.sub(r"\s+IId-\d+$", "", m.group(3)).strip(), page, agency)
            i += 1
            continue
        if line.startswith("Purpose:") and last:
            buf = [line[len("Purpose:"):]]
            j = i + 1
            while j < len(lines):
                x = lines[j]
                if "\f" in x or _FOOT.search(x) or not x.strip() or _HDR.match(x):
                    break
                buf.append(x)
                j += 1
            fund, ali, name, pg, ag = last
            if ali in entries:
                raise RuntimeError(f"OH COBLI: ALI {ali} has two entries")
            entries[ali] = {"fund": fund, "name": name, "page": pg, "agency": ag, "text": norm_text("\n".join(buf))}
            last = None
            i = j
            continue
        i += 1
    return entries


# ---------------------------------------------------------------- Greenbooks (agencies)
# code -> (anchor phrase where the quote starts, number of sentences)
AGENCY_TEXT: dict[str, tuple[str, int]] = {
    "acc": ("The Accountancy Board (ACC) protects the public", 1),
    "adj": ("The Adjutant General (ADJ) serves as the military chief", 1),
    "age": ("The Ohio Department of Aging (ODA) serves and advocates", 2),
    "ago": ("The Office of the Attorney General: (1) serves as the legal counsel", 1),
    "agr": ("The Ohio Department of Agriculture (AGR) safeguards", 2),
    "air": ("The Ohio Air Quality Development Authority (OAQDA) assists businesses", 1),
    "arc": ("The Ohio Architects Board and the Ohio Landscape Architects Board are two boards", 2),
    "art": ("The Ohio Arts Council promotes the visual and performing arts", 1),
    "ath": ("The Ohio Athletic Commission (ATH) regulates boxing", 2),
    "aud": ("The Auditor of State (AOS) is an elected official responsible", 2),
    "bdp": ("The Board's major functions are to designate qualified financial institutions", 1),
    "bor": ("The Ohio Department of Higher Education (ODHE) oversees and coordinates", 1),
    "bta": ("As an independent, quasi-judicial, single-purpose body, BTA provides", 1),
    "cac": ("The Ohio Casino Control Commission (CAC) was established in 2011", 2),
    "cdp": ("The Ohio Chemical Dependency Professionals Board was established in 2002", 2),
    "chr": ("The Board issues licenses for chiropractors", 1),
    "civ": ("The Ohio Civil Rights Commission is charged with enforcing", 1),
    "cla": ("The Court of Claims, established in 1975, is the only statutory court", 2),
    "com": ("The Department of Commerce (COM) regulates a wide array", 1),
    "cos": ("The State Cosmetology and Barber Board (COS), headquartered in Grove City", 2),
    "crb": ("The Ohio Board of Motor Vehicle Repair is responsible for the registration", 1),
    "csf": ("All moneys appropriated to the Board are used to make principal and interest payments", 1),
    "csr": ("The Capitol Square Review and Advisory Board (CSRAB) oversees", 1),
    "csv": ("The mission of the Ohio Commission on Service and Volunteerism (ServeOhio) is", 1),
    "csw": ("Originally responsible for licensing counselors and social workers", 2),
    "das": ("The Department of Administrative Services (DAS) is responsible for providing", 1),
    "ddd": ("The Ohio Department of Developmental Disabilities (DODD) is the primary state service agency", 2),
    "den": ("The Board issues licenses to dentists, dental hygienists", 2),
    "dev": ("The Department of Development (DEV) is organized into seven program divisions", 2),
    "dnr": ("The Ohio Department of Natural Resources (ODNR) oversees the use", 1),
    "doh": ("ODH is now responsible for, among other things", 2),
    "dot": ("H.B. 96 provides the Ohio Department of Transportation (ODOT) with a total of", 1),
    "dps": ("The Ohio Department of Public Safety's (ODPS) duties and responsibilities generally involve", 1),
    "drc": ("The Department of Rehabilitation and Correction (DRC) can be viewed as the administrator", 1),
    "dvm": ("The seven-member Ohio Veterinary Medical Licensing Board (DVM) ensures", 2),
    "dvs": ("The Ohio Department of Veterans Services' (DVS) primary charge is", 1),
    "dys": ("The Department's role is to enhance public safety through the confinement", 1),
    "ebr": ("The Environmental Review Appeals Commission (EBR) is an appellate review body", 1),
    "edu": ("The Department of Education and Workforce (DEW) oversees a public education system", 2),
    "elc": ("The Ohio Elections Commission (ELC) issues advisory opinions", 1),
    "eng": ("The State Board of Registration for Professional Engineers and Surveyors, established in 1933, regulates", 1),
    "epa": ("The Ohio Environmental Protection Agency (Ohio EPA) is charged with protecting", 2),
    "erb": ("The State Employment Relations Board (SERB) acts as a neutral party", 2),
    "etc": ("The Broadcast Educational Media Commission (BEMC) promotes access", 1),
    "eth": ("The Ohio Ethics Commission administers, interprets, and enforces", 2),
    "exp": ("The Ohio Expositions Commission (EXP) is responsible for maintaining", 1),
    "fcc": ("The Ohio Facilities Construction Commission (OFCC) guides capital construction", 2),
    "fun": ("The State Board of Embalmers and Funeral Directors (FUN) regulates", 1),
    "gov": ("Major duties include formulating and implementing administrative policy", 1),
    "hef": ("The Higher Educational Facility Commission (HEFC) assists independent", 1),
    "hfa": ("The Ohio Housing Finance Agency (OHFA) facilitates financing", 2),
    "igo": ("The Office of the Inspector General, created by executive order in 1988, investigates", 1),
    "ins": ("The Department of Insurance regulates and licenses", 1),
    "jco": ("The Judicial Conference of Ohio's primary charge is", 1),
    "jcr": ("The Joint Committee on Agency Rule Review (JCARR), created in 1977", 1),
    "jfs": ("The Ohio Department of Job and Family Services' (ODJFS) mission is", 2),
    "jle": ("The Joint Legislative Ethics Committee (JLEC) was created to serve", 1),
    "jmo": ("The Joint Medicaid Oversight Committee (JMOC) has been responsible", 2),
    "jsc": ("The Judiciary/Supreme Court's (JSC) budget consists of three major components", 1),
    "kid": ("The Ohio Department of Children and Youth's (DCY) mission is", 2),
    "lco": ("The Liquor Control Commission (LCO) is the rulemaking", 1),
    "lec": ("The Lake Erie Commission's mission is", 1),
    "lib": ("The State Library Board (LIB) provides library and information services", 1),
    "lot": ("The Ohio Lottery (LOT) operates a variety", 2),
    "lsc": ("The Legislative Service Commission (LSC) is a nonpartisan agency", 1),
    "mcd": ("Medicaid is a joint federal-state program that provides health insurance coverage", 1),
    "med": ("Originally responsible for licensing Doctors of Medicine", 1),
    "mha": ("The Ohio Department of Behavioral Health (DBH) provides statewide leadership", 1),
    "mih": ("OCMH is dedicated to eliminating disparities in minority health", 1),
    "nai": ("Its purpose is to advocate for the development and implementation of policies", 1),
    "nur": ("The Board of Nursing licensed or certified over 320,000 professionals", 1),
    "obm": ("The mission of the Office of Budget and Management (OBM) is to provide", 1),
    "occ": ("The Office of the Ohio Consumers' Counsel (OCC) is the statewide legal representative", 2),
    "ohs": ("The Ohio History Connection (OHC) is a state-chartered nonprofit corporation", 1),
    "ood": ("The Opportunities for Ohioans with Disabilities (OOD) Agency's mission is to provide", 1),
    "osb": ("Ohio Deaf and Blind Education Services (ODBES) oversees the Ohio School for the Deaf", 1),
    "prx": ("The State Board of Pharmacy's (PRX) functions include licensing", 1),
    "psy": ("The Ohio State Board of Psychology licensed about", 1),
    "pub": ("The Ohio Public Defender Commission (OPD) provides, supervises, and coordinates", 1),
    "puc": ("The Public Utilities Commission of Ohio (PUCO) regulates providers", 2),
    "pwc": ("The Public Works Commission (PWC) administers three programs", 1),
    "pyt": ("The Occupational Therapy, Physical Therapy, and Athletic Trainers (OTPTAT) Board licenses", 1),
    "rac": ("The Ohio State Racing Commission (RAC) promotes and regulates horse racing", 1),
    "rep": ("Article II of the Ohio Constitution gives the General Assembly three fundamental legislative powers", 1),
    "sbe": ("The State Board carries out responsibilities associated with educator licensure", 1),
    "scr": ("The State Board of Career Colleges and Schools (SCR) monitors and regulates", 1),
    "sen": ("Based on Article II of the Ohio Constitution, the General Assembly has three fundamental", 1),
    "shp": ("The Board licenses speech-language pathologists, audiologists", 2),
    "sos": ("The Secretary of State (SOS) supervises the administration of election laws", 2),
    "spa": ("The purpose of the Ohio Commission on Hispanic/Latino Affairs (OCHLA) is to advise", 2),
    "tax": ("In administering and enforcing taxes, the Department of Taxation (TAX) performs", 1),
    "tos": ("The Treasurer serves as the state's cash manager and chief investment officer", 2),
    "ust": ("The Board serves Ohio's UST owners and operators by overseeing", 1),
    "vpb": ("The Board, among other things, issues optometry and optical dispenser licenses", 1),
    "vto": ("The budget provides GRF subsidies to 13 veterans' organizations.", 1),
}


_BREAK = re.compile(r"[\u2022\u25aa\u27a2\ue000-\uf8ff]|Legislative Budget Office of the|FY 2024 FY 2025")


def agency_quote(code: str, anchor: str, n: int) -> tuple[str, str]:
    text = norm_text((RAW_DIR / f"oh_gb_{code}.txt").read_text())
    i = text.find(norm_text(anchor))
    if i < 0:
        raise RuntimeError(f"OH explain: Greenbook anchor for {code} not found: {anchor!r}")
    chunk = text[i:i + 3000]
    # A quote never runs past a bullet glyph, a page footer or a table: those end the paragraph.
    stop = _BREAK.search(chunk)
    if stop:
        chunk = chunk[:stop.start()]
    ss = sentences(chunk)
    q = " ".join(ss[:n])
    head = text[:i]
    loc = "Quick look" if head.rfind("Quick look...") > max(head.rfind("Agency overview"), head.rfind("Overview")) else "Agency overview"
    return q, f"Greenbook (LBO Analysis of Enacted Budget, H.B. 96), {loc}"


# ---------------------------------------------------------------- OBM fund-group definitions
# program-id suffix -> (heading on OBM p. 17, anchor where the definition starts, end phrase)
FUND_GROUPS: dict[str, tuple[str, str, str]] = {
    "grf": ("General Revenue", "Consists only of the General Revenue Fund.", "specific human service programs."),
    "dpf": ("Dedicated Purpose", "Receive specific revenues for activities conducted", "for specific purposes."),
    "fed": ("Federal", "Receive federal grants or awards.", "state and federal laws."),
    "slf": ("State Lottery", "Consists of funds used to operate the Ohio Lottery Commission", "license fees."),
    "rdf": ("Revenue Distribution", "Includes funds that receive tax and fees for distribution", "local governmental entities."),
    "hsf": ("Highway Safety", "These funds receive federal grants, fees and fines related to motor", "law enforcement programs."),
    "brd": ("Bond Research and Development", "Consists of funds that receive state bond proceeds to fund research", "commercialization projects."),
    "fce": ("Facilities Establishment", "Consists of funds that receive proceeds from the sale of revenue bonds", "repayments of those loans."),
    "cpf": ("Capital Projects", "Comprised of funds that receive proceeds from general obligation", "capital improvements."),
    "dsf": ("Debt Service", "Consists of several debt service funds", "associated costs."),
}


def fund_group_quote(key: str) -> str:
    text = norm_text((RAW_DIR / OBM_FILE).read_text())
    _, start, end = FUND_GROUPS[key]
    i = text.find(start)
    j = text.find(end, i)
    if i < 0 or j < 0:
        raise RuntimeError(f"OH explain: OBM fund-group definition for {key} not found")
    return text[i:j + len(end)]


# ---------------------------------------------------------------- extract
def _name_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def extract(payload: dict) -> dict:
    sources = {
        "oh_cobli": {"doc": "LSC, Catalog of Budget Line Items (COBLI), 2026 edition (H.B. 96 of the 136th G.A.)",
                     "url": COBLI_URL, "raw": [COBLI_FILE]},
        "oh_obm_fund_groups": {"doc": "OBM, Executive Budget for Fiscal Years 2026-2027, \"The State's Budget Fund Groups\" (p. 17)",
                               "url": OBM_URL, "raw": [OBM_FILE]},
    }
    nodes: dict[str, dict] = {}
    cobli = read_cobli()

    for d in payload["departments"]:
        code = d["id"].split("-", 1)[1]
        if code in AGENCY_TEXT:
            anchor, n = AGENCY_TEXT[code]
            q, loc = agency_quote(code, anchor, n)
            key = f"oh_gb_{code}"
            sources[key] = {"doc": f"LSC Greenbook, LBO Analysis of Enacted Budget (H.B. 96): {d['name']}",
                            "url": GB_URL.format(code=code), "raw": [f"oh_gb_{code}.txt"]}
            nodes["d:" + d["id"]] = {"quote": q, "src": key, "loc": loc}
        for p in d["programs"]:
            fg = p["id"].rsplit("-", 1)[1]
            if fg in FUND_GROUPS:
                nodes["p:" + p["id"]] = {"quote": fund_group_quote(fg), "src": "oh_obm_fund_groups",
                                         "loc": f"p. 17, {FUND_GROUPS[fg][0]}"}
            for ln in p["lines"]:
                ali = ln["id"].split("-", 1)[1]
                e = cobli.get(ali)
                if not e or not e["text"]:
                    continue
                fund = re.search(r"\(([^)]+)\)\s*$", ln.get("citation", ""))
                note = ""
                if fund and fund.group(1) != e["fund"]:
                    # COBLI (Nov 2026) can show a fund moved after enactment; accept only when the ALI name still matches.
                    if _name_key(e["name"]) != _name_key(ln["name"]):
                        raise RuntimeError(f"OH explain: COBLI ALI {ali} is Fund {e['fund']} '{e['name']}', line is Fund {fund.group(1)} '{ln['name']}'")
                    note = f" (H.B. 96 enacted it in Fund {fund.group(1)})"
                q = take(e["text"])
                if q:
                    nodes["l:" + ln["id"]] = {"quote": q, "src": "oh_cobli",
                                              "loc": f"COBLI PDF p. {e['page']}, {e['agency']}, Fund {e['fund']} ALI {ali}{note}, Purpose"}
    return {"sources": sources, "nodes": nodes}
