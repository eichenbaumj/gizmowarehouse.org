"""Texas click-to-explain text: official descriptions for agencies, programs and strategy lines.

Sources (all in pipeline/raw/):
  sizeup  LBB, Fiscal Size-up 2026-27 Biennium (December 2025). Agency text is each agency's printed
          PURPOSE statement; line and program text is LBB's own description of the program a strategy
          funds. pdftotext reads LBB's two-column layout two ways and each way breaks some passages
          (page headers, sidebars), so the PDF is kept as two text files, reading order (.flow.txt) and
          content-stream order (.rawmode.txt). A quote is taken from the first file in which it is one
          clean run of text (no page header, no sidebar, no words run together). The -layout .txt is
          also saved, per the contract, but interleaves columns and is not quoted.
  hrc32   Texas Human Resources Code, Chapter 32 (Medical Assistance Program, i.e. Medicaid), Texas
          Legislative Council statutes site, saved as cleaned text.
  gaa     SB 1, the 2026-27 General Appropriations Act (same file the parser reads), for text the
          bill itself prints about an item.

Every quote is resolved here from the raw text, so it is verbatim by construction; a spec that does
not resolve to exactly one clean run fails the build. The state JSON is used only for node ids.

Two LBB PURPOSE statements are not used because the PDF prints the wrong agency's text under them:
the Department of Transportation box repeats the Department of Motor Vehicles purpose, and the Higher
Education Employees Group Insurance box repeats the Higher Education Coordinating Board purpose.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import RAW_DIR  # noqa: E402
from textnorm import norm_text  # noqa: E402

# Three text versions of the same PDF; Finder takes the cleanest run for each quote. The .mupdf.txt
# is PyMuPDF page.get_text("text") (keeps line-end hyphens; see review/AGENCY_EXPLAIN_CONTRACT.md).
SIZEUP_FILES = ["tx_lbb_fiscal_sizeup_2026_27.flow.txt", "tx_lbb_fiscal_sizeup_2026_27.rawmode.txt", "tx_lbb_fiscal_sizeup_2026_27.mupdf.txt"]
SOURCES = {
    "sizeup": {
        "doc": "Legislative Budget Board, Fiscal Size-up 2026-27 Biennium (December 2025)",
        "url": "https://www.lbb.texas.gov/Documents/Publications/Fiscal_SizeUp/Fiscal_SizeUp.pdf",
        "raw": SIZEUP_FILES,
        # LBB's line-end hyphens are real compounds ("Texas-\nproduced"), so keep them.
        "hyphens": "keep",
    },
    "hrc32": {
        "doc": "Texas Human Resources Code, Chapter 32, Medical Assistance Program",
        "url": "https://statutes.capitol.texas.gov/Docs/HR/htm/HR.32.htm",
        "raw": ["tx_statute_hr_ch32.txt"],
        "hyphens": "keep",
    },
    "gaa": {
        "doc": "General Appropriations Act for the 2026-27 Biennium (SB 1, 89th Legislature), as printed by the LBB",
        "url": "https://www.lbb.texas.gov/Documents/GAA/General_Appropriations_Act_2026_2027.pdf",
        "raw": ["tx_gaa_2026_27.txt"],
        "hyphens": "keep",
    },
}
JUNK = re.compile(r"FISCAL SIZE-UP|LEGISLATIVE BUDGET BOARD STAFF|HEALTHAND|FIGURE \d|ESTABLISHED:|AUTHORIZING STATUTE|GOVERNANCE:")

GAI = """the-university-of-texas-at-arlington the-university-of-texas-at-austin the-university-of-texas-at-dallas
the-university-of-texas-at-el-paso the-university-of-texas-rio-grande-valley the-university-of-texas-permian-basin
the-university-of-texas-at-san-antonio the-university-of-texas-at-tyler stephen-f-austin-state-university
texas-a-m-university texas-a-m-university-at-galveston prairie-view-a-m-university tarleton-state-university
texas-a-m-university-central-texas texas-a-m-university-corpus-christi texas-a-m-university-kingsville
texas-a-m-university-san-antonio texas-a-m-international-university east-texas-a-m-university
west-texas-a-m-university texas-a-m-university-texarkana texas-a-m-university-victoria university-of-houston
university-of-houston-clear-lake university-of-houston-downtown university-of-north-texas
university-of-north-texas-at-dallas texas-southern-university texas-tech-university angelo-state-university
midwestern-state-university texas-woman-s-university lamar-university sam-houston-state-university
texas-state-university sul-ross-state-university sul-ross-state-university-rio-grande-college""".split()
HRI = """the-university-of-texas-southwestern-medical-center the-university-of-texas-medical-branch-at-galveston
the-university-of-texas-health-science-center-at-houston the-university-of-texas-health-science-center-at-san-antonio
the-university-of-texas-rio-grande-valley-school-of-medicine the-university-of-texas-m-d-anderson-cancer-center
the-university-of-texas-health-science-center-at-tyler the-university-of-texas-at-austin-dell-medical-school
texas-a-m-university-system-health-science-center university-of-north-texas-health-science-center-at-fort-worth
texas-tech-university-health-sciences-center texas-tech-university-health-sciences-center-at-el-paso
university-of-houston-college-of-medicine sam-houston-state-university-college-of-osteopathic-medicine""".split()
LAMAR = ["lamar-institute-of-technology", "lamar-state-college-orange", "lamar-state-college-port-arthur"]
TSTC = ["texas-state-technical-college-" + s for s in
        ("harlingen", "west-texas", "marshall", "waco", "ft-bend", "north-texas", "east-williamson-county")]
TAMUS_AGENCIES = ["texas-a-m-agrilife-research", "texas-a-m-agrilife-extension-service",
                  "texas-a-m-engineering-experiment-station", "texas-a-m-transportation-institute",
                  "texas-a-m-engineering-extension-service", "texas-a-m-forest-service",
                  "texas-a-m-veterinary-medical-diagnostic-laboratory", "texas-division-of-emergency-management"]
HEALTH_LICENSING = ["texas-board-of-nursing", "texas-medical-board", "board-of-pharmacy",
                    "texas-state-board-of-dental-examiners", "board-of-veterinary-medical-examiners",
                    "board-of-chiropractic-examiners", "optometry-board",
                    "executive-council-of-physical-therapy-occupational-therapy-exami",
                    "behavioral-health-executive-council", "funeral-service-commission", "health-professions-council"]
COURTS_OF_APPEALS = [f"{n}-court-of-appeals-district-{c}" for n, c in (
    ("first", "houston"), ("second", "fort-worth"), ("third", "austin"), ("fourth", "san-antonio"), ("fifth", "dallas"),
    ("sixth", "texarkana"), ("seventh", "amarillo"), ("eighth", "el-paso"), ("ninth", "beaumont"), ("tenth", "waco"),
    ("eleventh", "eastland"), ("twelfth", "tyler"), ("thirteenth", "corpus-christi-edinburg"),
    ("fourteenth", "houston"), ("fifteenth", "austin"))]
RGI = ["retirement-and-group-insurance"] + [f"retirement-and-group-insurance-{i}" for i in range(2, 10)]
SSBRP = ["social-security-and-benefit-replacement-pay"] + [f"social-security-and-benefit-replacement-pay-{i}" for i in range(2, 10)]

# LBB Size-up PURPOSE box (section title as printed) -> departments it describes. (start, end) anchors
# override the default of quoting the whole PURPOSE text, for long boxes or boxes covering several funds.
PURPOSE_MAP: list[tuple[str, list[str], tuple[str, str] | None]] = [
    ("TEXAS COMMISSION ON THE ARTS", ["commission-on-the-arts"], None),
    ("OFFICE OF THE ATTORNEY GENERAL", ["office-of-the-attorney-general"], ("To defend the constitution", "institutions of higher education.")),
    ("BOND REVIEW BOARD", ["bond-review-board"], None),
    ("CANCER PREVENTION AND RESEARCH INSTITUTE OF TEXAS", ["cancer-prevention-and-research-institute-of-texas"], None),
    ("COMPTROLLER OF PUBLIC ACCOUNTS", ["comptroller-of-public-accounts"], None),
    ("OF THE COMPTROLLER OF PUBLIC ACCOUNTS", ["fiscal-programs-comptroller-of-public-accounts"], None),
    ("DEMENTIA PREVENTION AND RESEARCH INSTITUTE OF TEXAS", ["dementia-prevention-and-research-institute-of-texas"], None),
    ("SOCIAL SECURITY AND BENEFIT REPLACEMENT PAY", SSBRP, None),
    ("COMMISSION ON STATE EMERGENCY COMMUNICATIONS", ["commission-on-state-emergency-communications"], None),
    ("TEXAS EMERGENCY SERVICES RETIREMENT SYSTEM", ["texas-emergency-services-retirement-system"], None),
    ("EMPLOYEES RETIREMENT SYSTEM OF TEXAS", ["employees-retirement-system"] + RGI, None),
    ("TEXAS ETHICS COMMISSION", ["texas-ethics-commission"], None),
    ("TEXAS FACILITIES COMMISSION", ["facilities-commission"], None),
    ("TEXAS PUBLIC FINANCE AUTHORITY", ["public-finance-authority"], None),
    ("OFFICE OF THE GOVERNOR", ["office-of-the-governor"], None),
    ("TRUSTEED PROGRAMS WITHIN THE OFFICE OF THE GOVERNOR", ["trusteed-programs-within-the-office-of-the-governor"], None),
    ("TEXAS HISTORICAL COMMISSION", ["historical-commission"], None),
    ("DEPARTMENT OF INFORMATION RESOURCES", ["department-of-information-resources"], None),
    ("TEXAS STATE LIBRARY AND ARCHIVES COMMISSION", ["library-archives-commission"], None),
    ("PENSION REVIEW BOARD", ["pension-review-board"], None),
    ("STATE PRESERVATION BOARD", ["preservation-board"], None),
    ("STATE OFFICE OF RISK MANAGEMENT", ["state-office-of-risk-management"], None),
    ("SECRETARY OF STATE", ["secretary-of-state"], None),
    ("TEXAS VETERANS COMMISSION", ["veterans-commission"], None),
    ("DEPARTMENT OF FAMILY AND PROTECTIVE SERVICES", ["department-of-family-and-protective-services"], None),
    ("DEPARTMENT OF STATE HEALTH SERVICES", ["department-of-state-health-services"], None),
    ("HEALTH AND HUMAN SERVICES COMMISSION", ["health-and-human-services-commission"], None),
    ("TEXAS EDUCATION AGENCY", ["texas-education-agency"], None),
    ("EDUCATION PROGRAMS – COMPTROLLER OF PUBLIC ACCOUNTS", ["education-programs-comptroller-of-public-accounts"], None),
    ("TEXAS PERMANENT SCHOOL FUND CORPORATION", ["texas-permanent-school-fund-corporation"], None),
    ("TEXAS SCHOOL FOR THE BLIND AND VISUALLY IMPAIRED", ["school-for-the-blind-and-visually-impaired"], None),
    ("TEXAS SCHOOL FOR THE DEAF", ["school-for-the-deaf"], None),
    ("TEACHER RETIREMENT SYSTEM OF TEXAS", ["teacher-retirement-system"], None),
    ("OPTIONAL RETIREMENT PROGRAM", ["optional-retirement-program"], None),
    ("TEXAS HIGHER EDUCATION COORDINATING BOARD", ["higher-education-coordinating-board"], None),
    ("GENERAL ACADEMIC INSTITUTIONS", GAI, None),
    ("HEALTH-RELATED INSTITUTIONS", HRI, None),
    ("PUBLIC COMMUNITY/JUNIOR COLLEGES", ["public-community-junior-colleges"], None),
    ("LAMAR STATE COLLEGES", LAMAR, None),
    ("TEXAS STATE TECHNICAL COLLEGES", TSTC, None),
    ("HIGHER EDUCATION FUNDS", ["available-university-fund", "higher-education-fund"], ("The Available University Fund and Higher Education Fund", "other permanent improvements.")),
    ("HIGHER EDUCATION FUNDS", ["support-for-military-and-veterans-exemptions"], ("The Support for Military and Veterans Exemptions provides", "Hazlewood Legacy Program.")),
    ("HIGHER EDUCATION FUNDS", ["available-texas-university-fund"], ("The Available Texas University Fund (ATUF)", "strengthen the state economy.")),
    ("TEXAS A&M UNIVERSITY SYSTEM AGENCIES", TAMUS_AGENCIES, None),
    ("SUPREME COURT OF TEXAS", ["supreme-court-of-texas"], None),
    ("COURT OF CRIMINAL APPEALS", ["court-of-criminal-appeals"], None),
    ("COURTS OF APPEALS", COURTS_OF_APPEALS, None),
    ("OFFICE OF COURT ADMINISTRATION, TEXAS JUDICIAL COUNCIL", ["office-of-court-administration-texas-judicial-council"], None),
    ("OFFICE OF CAPITAL AND FORENSIC WRITS", ["office-of-capital-and-forensic-writs"], None),
    ("OFFICE OF THE STATE PROSECUTING ATTORNEY", ["office-of-the-state-prosecuting-attorney"], ("The Office of the State Prosecuting Attorney (OSPA) represents", "Court of Criminal Appeals.")),
    ("STATE LAW LIBRARY", ["state-law-library"], None),
    ("STATE COMMISSION ON JUDICIAL CONDUCT", ["state-commission-on-judicial-conduct"], None),
    ("JUDICIARY SECTION, COMPTROLLER’S DEPARTMENT", ["judiciary-section-comptroller-s-department"], None),
    ("TEXAS ALCOHOLIC BEVERAGE COMMISSION", ["alcoholic-beverage-commission"], None),
    ("TEXAS DEPARTMENT OF CRIMINAL JUSTICE", ["department-of-criminal-justice"], ("To incarcerate inmates", "released from prison on parole.")),
    ("TEXAS COMMISSION ON FIRE PROTECTION", ["commission-on-fire-protection"], None),
    ("TEXAS COMMISSION ON JAIL STANDARDS", ["commission-on-jail-standards"], None),
    ("TEXAS JUVENILE JUSTICE DEPARTMENT", ["juvenile-justice-department"], None),
    ("TEXAS COMMISSION ON LAW ENFORCEMENT", ["commission-on-law-enforcement"], None),
    ("TEXAS MILITARY DEPARTMENT", ["military-department"], None),
    ("TEXAS DEPARTMENT OF PUBLIC SAFETY", ["department-of-public-safety"], None),
    ("TEXAS DEPARTMENT OF AGRICULTURE", ["department-of-agriculture"], None),
    ("TEXAS ANIMAL HEALTH COMMISSION", ["animal-health-commission"], None),
    ("TEXAS COMMISSION ON ENVIRONMENTAL QUALITY", ["commission-on-environmental-quality"], None),
    ("GENERAL LAND OFFICE AND VETERANS LAND BOARD", ["general-land-office-and-veterans-land-board"], None),
    ("TEXAS LOW-LEVEL RADIOACTIVE WASTE DISPOSAL COMPACT COMMISSION", ["low-level-radioactive-waste-disposal-compact-commission"], None),
    ("TEXAS PARKS AND WILDLIFE DEPARTMENT", ["parks-and-wildlife-department"], None),
    ("RAILROAD COMMISSION OF TEXAS", ["railroad-commission"], None),
    ("TEXAS STATE SOIL AND WATER CONSERVATION BOARD", ["soil-and-water-conservation-board"], None),
    ("TEXAS WATER DEVELOPMENT BOARD", ["water-development-board"], None),
    ("TEXAS DEPARTMENT OF HOUSING AND COMMUNITY AFFAIRS", ["department-of-housing-and-community-affairs"], None),
    ("TEXAS DEPARTMENT OF MOTOR VEHICLES", ["department-of-motor-vehicles"], None),
    ("TEXAS WORKFORCE COMMISSION", ["texas-workforce-commission"], None),
    ("STATE OFFICE OF ADMINISTRATIVE HEARINGS", ["state-office-of-administrative-hearings"], None),
    ("OFFICE OF INJURED EMPLOYEE COUNSEL", ["office-of-injured-employee-counsel"], None),
    ("TEXAS DEPARTMENT OF INSURANCE", ["department-of-insurance"], None),
    ("OFFICE OF PUBLIC INSURANCE COUNSEL", ["office-of-public-insurance-counsel"], None),
    ("TEXAS DEPARTMENT OF LICENSING AND REGULATION", ["department-of-licensing-and-regulation"], None),
    ("TEXAS RACING COMMISSION", ["racing-commission"], None),
    ("TEXAS STATE SECURITIES BOARD", ["securities-board"], None),
    ("PUBLIC UTILITY COMMISSION OF TEXAS", ["public-utility-commission-of-texas"], None),
    ("OFFICE OF PUBLIC UTILITY COUNSEL", ["office-of-public-utility-counsel"], None),
    ("HEALTH-RELATED LICENSING AGENCIES", HEALTH_LICENSING, None),
    ("OTHER REGULATORY AGENCIES", ["board-of-professional-geoscientists", "board-of-plumbing-examiners"], None),
]
SKIPPED_PURPOSES = {"TEXAS DEPARTMENT OF TRANSPORTATION", "HIGHER EDUCATION EMPLOYEES GROUP INSURANCE"}

# Program and line text: (node keys without the "tx-" prefix, source, start anchor, end anchor, locator).
TXT = "texas-education-agency"
HHSC = "health-and-human-services-commission"
DOT = "department-of-transportation"
TRS = "teacher-retirement-system"
SPECS: list[tuple[list[str], str, str, str, str]] = [
    ([f"l:{HHSC}-A.1.1"], "hrc32", "The purpose of this chapter is to enable the state to provide medical assistance", "any other federal act.", "Sec. 32.001, Purpose of Chapter"),
    ([f"l:{TXT}-A.1.1"], "sizeup", "The FSP is the principal vehicle for distributing state aid", "to provide educational services.", "Texas Education Agency, Programs, Foundation School Program"),
    ([f"l:{TXT}-A.1.2"], "sizeup", "State funding to assist school districts with debt-service costs", "Exemption (ASAHE).", "Texas Education Agency, Public School Facilities"),
    ([f"d:{DOT}"], "sizeup", "The agency carries out its responsibilities through four program areas: (1) highway planning", "(4) debt service payments.", "Department of Transportation, Programs"),
    ([f"l:{DOT}-A.1.1"], "sizeup", "The agency’s transportation planning and design function includes long-range", "the state’s transportation system.", "Department of Transportation, Highway Planning and Construction"),
    ([f"l:{DOT}-A.1.2"], "sizeup", "This function includes planning, design, management, and research activities", "performed by private contractors.", "Department of Transportation, Highway Planning and Construction"),
    ([f"l:{DOT}-A.1.3"], "sizeup", "The agency’s right-of-way acquisition function includes", "business and residential properties.", "Department of Transportation, Highway Planning and Construction"),
    ([f"l:{DOT}-A.1.4", f"l:{DOT}-A.1.5"], "sizeup", "The agency’s highway construction and preservation function supports contracts", "all highway and bridge construction projects.", "Department of Transportation, Highway Planning and Construction"),
    ([f"l:{DOT}-A.1.6"], "sizeup", "Funding provides $8.0 billion from Proposition 1 oil and natural gas", "transfers to the SHF.", "Department of Transportation, Major Funding"),
    ([f"l:{DOT}-A.1.7"], "sizeup", "Funding from Proposition 7 proceeds for the 2026–27 biennium provides", "Proposition 12 GO bonds.", "Department of Transportation, Major Funding"),
    ([f"p:{DOT}-b"], "sizeup", "The agency’s routine transportation system maintenance function provides routine", "ferry facilities maintenance.", "Department of Transportation, Highway Planning and Construction"),
    ([f"p:{DOT}-f"], "sizeup", "The agency’s debt service program area provides funding for debt service payments", "issued by the TTC.", "Department of Transportation, Debt Service"),
    ([f"l:{TRS}-A.1.1", f"l:{TRS}-A.1.2"], "sizeup", "TRS administers a traditional, defined-benefit retirement plan", "employees and their beneficiaries.", "Teacher Retirement System, Programs, Retirement"),
    ([f"l:{TRS}-A.2.1"], "sizeup", "Funding provides a 1.25 percent state contribution to TRS-Care", "the retiree healthcare program.", "Teacher Retirement System, Significant Developments"),
    (["l:public-utility-commission-of-texas-A.4.1"], "sizeup", "Appropriations for the Public Utility Commission of Texas (PUC) include $5.0 billion in Other Funds from the Texas Energy Fund to administer", "Backup Power Package Program.", "Public Utility Commission, Significant Developments"),
    ([f"l:{HHSC}-E.1.2"], "sizeup", "Nutrition services are delivered through the federally funded Special Supplemental Nutrition Program", "low-income pregnant and postpartum women.", "Health and Human Services Commission, Special Supplemental Nutrition Program for Women, Infants, and Children"),
    ([f"l:{HHSC}-G.1.1"], "sizeup", "State Supported Living Centers (SSLC) are large, state-operated", "intellectual disability (ICF/IID).", "Health and Human Services Commission, State Supported Living Centers"),
    ([f"l:{HHSC}-G.2.2"], "sizeup", "Mental Health Community Hospitals funding supports inpatient services", "and medication management.", "Health and Human Services Commission, Mental Health Community Hospitals"),
    ([f"l:{HHSC}-D.2.1"], "sizeup", "HHSC provides community mental health services to adults and children through contracts", "outpatient and inpatient services.", "Health and Human Services Commission, Community Mental Health Services"),
    ([f"l:{HHSC}-D.1.1"], "sizeup", "HHSC operates three women’s health programs", "Cancer Services (BCCS).", "Health and Human Services Commission, Women's Health Services"),
    ([f"l:{HHSC}-D.1.3"], "sizeup", "Early Childhood Intervention (ECI) Services are for eligible children", "private nonprofit entities.", "Health and Human Services Commission, Early Childhood Intervention Services"),
    ([f"l:{HHSC}-F.1.2"], "sizeup", "Non-Medicaid Community Services include services funded by the state", "avoid institutionalization.", "Health and Human Services Commission, Non-Medicaid Community Services"),
    ([f"l:{HHSC}-L.1.2"], "sizeup", "Information Technology Oversight and Program Support includes project management", "information resource procurement review.", "Health and Human Services Commission, System Oversight and Program Support"),
    (["p:department-of-criminal-justice-c"], "sizeup", "The correctional operations program area includes 13 programs", "Texas Correctional Industries (TCI).", "Department of Criminal Justice, Correctional Operations"),
    (["l:texas-workforce-commission-A.3.1"], "sizeup", "The Child Care Services program area provides childcare services", "education and skills training.", "Texas Workforce Commission, Child Care Services"),
    (["l:office-of-the-attorney-general-B.1.1"], "sizeup", "OAG is responsible for the Child Support Enforcement Program", "established support obligations.", "Office of the Attorney General, Child Support"),
    ([f"l:retirement-and-group-insurance{s}-A.1.2" for s in ("", "-2", "-4", "-5", "-6", "-7", "-8", "-9")], "sizeup", "The state pays 100.0 percent of the insurance premium", "of dependent coverage.", "Employees Retirement System of Texas, Group Benefits Program"),
    ([f"l:retirement-and-group-insurance{s}-A.1.1" for s in ("", "-2", "-5", "-6", "-7", "-8", "-9", "-4")], "sizeup", "ERS Retirement is the primary retirement plan", "state employees and elected members.", "Employees Retirement System of Texas, Retirement"),
    (["l:texas-state-technical-college-system-administration-sec12"], "gaa", "Contingent on enactment of a joint resolution or legislation by the Eighty-ninth Legislature, Regular Session, 2025, relating to endowment funding", "managed by the TSTC board of regents.", "SB 1 Art. III, Special Provisions Relating Only to Components of Texas State Technical College, Sec. 12, Contingency for TSTC Endowment Funding, p. III-287"),
    ([f"l:{HHSC}-G.2.1"], "sizeup", "The mental health state hospital system includes 11 existing", "who require intensive treatment.", "Health and Human Services Commission, Mental Health State Hospitals"),
    (["p:fiscal-programs-comptroller-of-public-accounts-c"], "sizeup", "Funding provides $2.4 billion for broadband and telecommunications infrastructure", "Deployment Program.", "Fiscal Programs, Comptroller of Public Accounts, Significant Developments"),
    ([f"l:{HHSC}-I.1.1"], "sizeup", "HHSC is responsible for making eligibility determinations for Medicaid", "(SNAP), and TANF.", "Health and Human Services Commission, Eligibility Determination"),
]


def _load(fn: str) -> str:
    return norm_text((RAW_DIR / fn).read_text(errors="replace"), "keep")


_DICT_FILE = Path("/usr/share/dict/words")
_WORDS = {w.strip().lower() for w in _DICT_FILE.read_text().split()} if _DICT_FILE.exists() else set()
_GLUE = re.compile(r"\b[a-z]{2,}[A-Z][a-z]+")
_HYPH = re.compile(r"\b([A-Za-z]+)-([a-z]+)\b")


def _glitches(txt: str, others: list[str]) -> int:
    """Count extraction glitches in one candidate quote, judged against the other versions."""
    n = len(_GLUE.findall(txt))
    # A hyphen inside a dictionary word is a soft hyphen the PDF kept ("telecom-munication").
    n += sum(1 for x, y in _HYPH.findall(txt) if (x + y).lower() in _WORDS)
    # A closed-up word another version prints hyphenated, and that is no dictionary word,
    # lost a real hyphen ("Texasproduced").
    other_hyph = {(x + y): f"{x}-{y}" for o in others for x, y in _HYPH.findall(o)}
    n += sum(1 for w in re.findall(r"[A-Za-z]+", txt) if w in other_hyph and w.lower() not in _WORDS)
    # A word split by a stray space ("Th e"): two tokens, at least one not a word, that join into one.
    toks = txt.split()
    n += sum(
        1
        for x, y in zip(toks, toks[1:])
        if x.isalpha() and y.isalpha() and (x + y).lower() in _WORDS
        and (len(x) <= 2 or len(y) <= 2) and (x.lower() not in _WORDS or y.lower() not in _WORDS or len(y) == 1)
    )
    return n


class Finder:
    """Resolve (start, end) anchors to one clean contiguous run of a source's text, ignoring whitespace."""

    def __init__(self, files: list[str]):
        self.files = []
        for fn in files:
            t = _load(fn)
            idx = [i for i, c in enumerate(t) if not c.isspace()]
            self.files.append((fn, t, idx, "".join(t[i] for i in idx)))

    def find(self, start: str, end: str, what: str) -> tuple[str, str]:
        # Anchors read from one text file may carry a line-break hyphen ("pari- mutuel") that the
        # other file's norm_text already rejoined; drop it so the anchor matches either way.
        a, b = (re.sub(r"\s+", "", re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "-", norm_text(x, "keep"))) for x in (start, end))
        seen = []
        found: list[tuple[str, str]] = []
        for fn, t, idx, sq in self.files:
            p = sq.find(a)
            while p >= 0:
                q = sq.find(b, p + len(a))
                if q < 0 and sq.find(b, p) >= 0 and sq.find(b, p) + len(b) >= p + len(a):
                    q = sq.find(b, p)
                if q >= 0 and q - p < 2500:
                    txt = t[idx[p]: idx[q + len(b) - 1] + 1]
                    bad = JUNK.search(txt) or any(len(w) > 24 for w in txt.split())
                    if not bad:
                        found.append((txt, fn))
                        break
                    seen.append(f"{fn}: {txt[:120]}")
                p = sq.find(a, p + 1)
        if found:
            # Each text version of the PDF has its own glitches: reading order drops real line-end
            # hyphens ("Texasproduced"), content-stream order glues words ("theTexas") and keeps
            # soft hyphens ("telecom-munication"). Take the cleanest version; ties keep file order.
            return min(found, key=lambda c: (_glitches(c[0], [o[0] for o in found if o is not c]), found.index(c)))
        raise RuntimeError(f"explain TX: no clean text for {what} ({start!r} .. {end!r}); dirty hits: {seen[:3]}")


def purposes(rawmode: str) -> dict[str, tuple[str, str]]:
    """Section title -> (first words, last words) of its PURPOSE box, read in content-stream order."""
    lines = (RAW_DIR / rawmode).read_text(errors="replace").split("\n")
    out: dict[str, tuple[str, str]] = {}
    for i, l in enumerate(lines):
        if "PURPOSE:" not in l:
            continue
        # The title is the last thing before the box: after the page's form feed, or after the end of
        # the previous paragraph when pdftotext runs them together on one line.
        prev = lines[i - 1].split("\f")[-1].strip()
        title = re.sub(r"^.*?(Legislative Budget Board\.|positions\.|biennium\.|reserve\.|duties\.)\s*", "", prev)
        title = title.strip() or lines[i - 2].strip()
        body = []
        j = i
        while j < len(lines) and not re.search(r"ESTABLISHED|AUTHORIZING|GOVERNANCE", lines[j]):
            body.append(lines[j])
            j += 1
        text = re.sub(r"\s+", " ", " ".join(body)).split("PURPOSE:", 1)[1].strip()
        words = text.split()
        out[title] = (" ".join(words[:5]), " ".join(words[-3:]))
    return out


def extract(payload: dict) -> dict:
    nodes_ok = set()
    for d in payload["departments"]:
        nodes_ok.add("d:" + d["id"])
        for p in d["programs"]:
            nodes_ok.add("p:" + p["id"])
            for ln in p["lines"]:
                nodes_ok.add("l:" + ln["id"])
    finders = {k: Finder(v["raw"]) for k, v in SOURCES.items()}
    flow_pages = (RAW_DIR / SIZEUP_FILES[0]).read_text(errors="replace")
    boxes = purposes(SIZEUP_FILES[1])
    nodes: dict[str, dict] = {}

    def put(key: str, quote: str, src: str, loc: str) -> None:
        if key not in nodes_ok:
            raise RuntimeError(f"explain TX: node {key} is not in the state data")
        if key in nodes:
            raise RuntimeError(f"explain TX: node {key} given text twice")
        nodes[key] = {"quote": quote, "src": src, "loc": loc}

    def page_of(quote: str) -> str:
        # PDF page in the reading-order text (pdftotext ends each page with a form feed).
        head = re.sub(r"\s+", " ", quote[:60])
        for n, pg in enumerate(flow_pages.split("\f"), start=1):
            if head in re.sub(r"\s+", " ", norm_text(pg)):
                return f"PDF p. {n}"
        return "PDF page not located"

    used_titles = set()
    for title, depts, anchors in PURPOSE_MAP:
        if title not in boxes:
            raise RuntimeError(f"explain TX: no PURPOSE box titled {title!r}; have {sorted(boxes)[:5]}...")
        used_titles.add(title)
        start, end = anchors or boxes[title]
        quote, _ = finders["sizeup"].find(start, end, title)
        loc = f"{title.title()}, Purpose, {page_of(quote)}"
        for did in depts:
            put(f"d:tx-{did}", quote, "sizeup", loc)
    missing = set(boxes) - used_titles - SKIPPED_PURPOSES
    if missing:
        raise RuntimeError(f"explain TX: PURPOSE boxes neither mapped nor skipped: {sorted(missing)}")

    for keys, src, start, end, loc in SPECS:
        quote, _ = finders[src].find(start, end, keys[0])
        loc = f"{loc}, {page_of(quote)}" if src == "sizeup" else loc
        for k in keys:
            k = k[:2] + "tx-" + k[2:]
            put(k, quote, src, loc)

    return {"sources": SOURCES, "nodes": nodes}
