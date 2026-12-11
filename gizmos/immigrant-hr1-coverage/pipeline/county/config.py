"""County model configuration for the immigrant-hr1-coverage gizmo.

Everything a reviewer might want to change lives here: vintage, paths, state
rules, humanitarian groups, specifications, validation thresholds, anchors.

Validation thresholds and the anchor list are PRE-REGISTERED in PREREG.md.
tests/test_prereg.py fails if anything below drifts from that file, so a
threshold cannot be moved after results are seen without the change showing
up in both places (and in git history).

Every PUMS code below is taken from the official 2020-2024 ACS PUMS data
dictionary (raw/docs/PUMS_Data_Dictionary_2020-2024.csv, downloaded by stage
01). tests/test_codes.py checks each code and its label against that file.
"""
from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
RAW = HERE / "raw"
OUT = HERE / "output"
RAW_PUMS = RAW / "pums"
RAW_DOCS = RAW / "docs"
RAW_ACS = RAW / "acs"
RAW_GEO = RAW / "geo"
RAW_ADMIN = RAW / "admin"
RAW_MANUAL = RAW / "manual"
RAW_KFF = RAW / "kff"

# Read-only reuse from the Medicaid work-requirements pipeline (never written).
MEDICAID_PIPE = REPO / "gizmos" / "medicaid-work-requirements" / "pipeline"
MEDICAID_PUMS = MEDICAID_PIPE / "raw" / "pums"
COUNTY_GEOJSON = MEDICAID_PIPE / "raw" / "cb_2024_counties.geojson"
MEDICAID_CONFIG = MEDICAID_PIPE / "config.py"

STATE_COUNTS_CSV = HERE.parent / "inputs" / "state_counts.csv"
# The county view was cut from the page on 2026-12-01 (it failed 3 of its 4 pre-registered checks), so stage 09
# writes here, inside the gitignored output folder, instead of the site's public data folder.
PUBLIC_DIR = OUT / "published"
ENV_FILE = REPO / ".env.local"

# ---------------------------------------------------------------------------
# Vintage. Rerun with "2021-2025" when the next release lands (tract tables
# expected about December 2026, PUMS about January 2027): set VINTAGE, the two
# URLs and SAMPLE_YEARS, delete output/, run run_all.py.
# ---------------------------------------------------------------------------
VINTAGE = "2020-2024"
ACS_API_YEAR = 2024
SAMPLE_YEARS = [2020, 2021, 2022, 2023, 2024]
PUMS_BASE_URL = "https://www2.census.gov/programs-surveys/acs/data/pums/2024/5-Year"
PUMS_DICT_URL = ("https://www2.census.gov/programs-surveys/acs/tech_docs/pums/data_dict/"
                 "PUMS_Data_Dictionary_2020-2024.csv")
TRACT_PUMA_URL = ("https://www2.census.gov/geo/docs/maps-data/data/rel2020/"
                  "2020_Census_Tract_to_2020_PUMA.txt")
ACS_API = f"https://api.census.gov/data/{ACS_API_YEAR}/acs/acs5"

# ---------------------------------------------------------------------------
# States (50 + DC). Expansion status: KFF "Status of State Medicaid Expansion
# Decisions" as carried in the Medicaid pipeline's STATE_INFO (10 non-expansion
# states). Wisconsin covers adults to 100% FPL through its waiver; Georgia
# Pathways is too small and conditional to model (noted in VALIDATION.md).
# ---------------------------------------------------------------------------
STATES = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT",
    "10": "DE", "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL",
    "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD",
    "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE",
    "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND",
    "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD",
    "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV",
    "55": "WI", "56": "WY",
}
ABBR_TO_FIPS = {v: k for k, v in STATES.items()}
NON_EXPANSION = {"AL", "FL", "GA", "KS", "MS", "SC", "TN", "TX", "WI", "WY"}
WI_ADULT_LIMIT_PCT_FPL = 100   # BadgerCare Plus adults, all adults to 100% FPL
AGED_DISABLED_LIMIT_PCT_FPL = 100  # SSI-related pathways, approximated at 100% FPL

# ICHIA option (children; pregnant women): read in stage 03 from the gizmo's
# sourced input pipeline/inputs/ichia_states.csv (maintained by the main
# pipeline; read-only here). The KFF state indicator saved at
# raw/kff/ichia_indicator.html ("As of January 2026") is parsed as a
# cross-check; stage 03 stops if the two disagree.
ICHIA_INPUT_CSV = HERE.parent / "inputs" / "ichia_states.csv"
KFF_ICHIA_URL = ("https://www.kff.org/affordable-care-act/state-indicator/"
                 "medicaid-chip-coverage-of-lawfully-residing-immigrant-children-and-pregnant-women/")
ICHIA_CHILD_MAX_AGE = 18       # under 19 = children for this rule

# ---------------------------------------------------------------------------
# PUMS codes (2020-2024 data dictionary)
# ---------------------------------------------------------------------------
CIT_NONCITIZEN = 5               # "Not a citizen of the U.S."
CIT_NATURALIZED = 4              # "U.S. citizen by naturalization"
FER_GAVE_BIRTH = 1               # FER 1 = "Yes" (gave birth in past 12 months)
DIS_WITH = 1                     # DIS 1 = "With a disability"
HINS4_YES = 1                    # HINS4 1 = "Yes" (Medicaid/means-tested coverage)
REL_PARENT_ROLES = {20, 21, 22, 23, 24}   # reference person, spouses, partners
REL_CHILD = {25, 26, 27}                  # biological, adopted, stepchild
REL_GRANDCHILD = 30
REL_CHILD_OR_INLAW = {25, 26, 27, 32}     # adults whose own child is a "grandchild"

PUMS_PERSON_COLS = (
    ["SERIALNO", "SPORDER", "STATE", "PUMA", "PWGTP", "AGEP", "SEX", "CIT", "YOEP",
     "POBP", "ANC1P", "ANC2P", "LANP", "POVPIP", "HINS4", "HICOV", "RELSHIPP", "FER",
     "DIS", "NATIVITY", "MIG", "ESR"]
    + [f"PWGTP{i}" for i in range(1, 81)]
)
N_REPLICATES = 80
# ACS successive-difference replication: Var = 4/80 * sum (Y_r - Y)^2, so a
# replicate deviation scaled by 2 has the sampling variance of the estimate.
REPLICATE_SCALE = 2.0

# ---------------------------------------------------------------------------
# Key definition
# ---------------------------------------------------------------------------
KEY_POVPIP_MAX = 200             # 200 not 138: new arrivals report partial-year income
ENTRY_WINDOW = (2012, 2024)      # asylum piece of h; ACS stock denominator
REFUGEE_ENTRY_WINDOW = (2021, 2024)  # refugee/parolee piece of h (ACS sees through 2024)
GATE_B_ENTRY_WINDOW = (2016, 2024)   # refugee-only key for Gate B (FY16-24 arrivals)
REFUGEE_FY = (2021, 2025)
ASYLUM_FY = (2012, 2024)
GATE_B_FY = (2016, 2024)

# Cohort reweighting: weight x 5 / (sample years at or after YOEP), arrival
# year counted as half. A 2024 entrant can only be in the 2024 sample, half a
# year: factor 5 / 0.5 = 10. Entered before 2020: factor 1.
def cohort_factor(yoep: int) -> float:
    n = 0.0
    for s in SAMPLE_YEARS:
        if s > yoep:
            n += 1.0
        elif s == yoep:
            n += 0.5
    if n == 0:
        raise ValueError(f"YOEP {yoep} is after the last sample year")
    return len(SAMPLE_YEARS) / n if yoep >= SAMPLE_YEARS[0] else 1.0

# ---------------------------------------------------------------------------
# Humanitarian groups. Membership: POBP (place of birth), plus ancestry or
# language for people born in a third country (Afghans born in Pakistan or
# Iran; Burmese born in Thai or Malaysian camps; Somalis born in Kenya; etc.).
# Codes from the 2020-2024 PUMS data dictionary. `admin` lists the country
# names (normalized) whose admin flows feed the group's h numerator.
#   keeps_eligibility=True -> h = 0 (Cuban/Haitian entrants, COFA migrants).
# Membership order matters: the first matching group wins, so the
# ancestry/language rules for third-country births sit above plain POBP rules.
# ---------------------------------------------------------------------------
GROUPS: list[dict] = [
    # --- eligibility-keeping groups (h = 0) ---
    {"id": "CUB", "pobp": [327], "anc": [], "lanp": [], "keeps_eligibility": True, "admin": ["Cuba"]},
    {"id": "HTI", "pobp": [332], "anc": [], "lanp": [], "keeps_eligibility": True, "admin": ["Haiti"]},
    {"id": "COFA", "pobp": [511, 512, 554], "anc": [], "lanp": [], "keeps_eligibility": True,
     "admin": ["Marshall Islands", "Micronesia", "Palau"],
     "note": "Palau has no POBP code; Palauans fall in 554 'Other U.S. Island Areas, Oceania' (noncitizens there are COFA migrants, since island-area births are citizens)."},
    # --- third-country births identified by ancestry/language ---
    {"id": "AFG", "pobp": [200], "anc": [600], "lanp": [1292], "third_country_pobp": [231, 212, 253, 254, 249],
     "admin": ["Afghanistan"]},
    {"id": "BUR", "pobp": [205], "anc": [700], "lanp": [2160, 2270, 2350], "third_country_pobp": [242, 226, 210, 202, 254, 249],
     "admin": ["Burma"]},
    {"id": "BTN", "pobp": [203], "anc": [607], "lanp": [], "third_country_pobp": [229],
     "admin": ["Bhutan"]},
    {"id": "SOM", "pobp": [448], "anc": [568], "lanp": [4840], "third_country_pobp": [427, 416, 469, 468, 462, 248],
     "admin": ["Somalia"]},
    {"id": "ERI", "pobp": [417], "anc": [523], "lanp": [], "third_country_pobp": [416, 451, 469, 468, 462],
     "admin": ["Eritrea"]},
    {"id": "COD", "pobp": [459], "anc": [515], "lanp": [], "third_country_pobp": [442, 457, 453, 427, 469, 468, 462, 460, 461],
     "admin": ["Democratic Republic of the Congo"]},
    {"id": "UKR", "pobp": [164], "anc": [171], "lanp": [1260], "third_country_pobp": [165, 163, 162, 160, 166, 169],
     "admin": ["Ukraine"]},
    {"id": "SYR", "pobp": [239], "anc": [429], "lanp": [], "third_country_pobp": [216, 224, 243],
     "admin": ["Syria"]},
    {"id": "IRQ", "pobp": [213], "anc": [417, 483, 484], "lanp": [4560, 4565], "third_country_pobp": [239, 216, 243, 224],
     "admin": ["Iraq"]},
    # --- place of birth only ---
    {"id": "IRN", "pobp": [212], "admin": ["Iran"]},
    {"id": "SDN", "pobp": [451], "admin": ["Sudan"]},
    {"id": "SSD_TUN", "pobp": [464], "admin": ["South Sudan", "Tunisia", "Western Sahara"],
     "note": "POBP 464 lumps Tunisia, Western Sahara and South Sudan."},
    {"id": "ETH", "pobp": [416], "admin": ["Ethiopia"]},
    {"id": "CMR", "pobp": [407], "admin": ["Cameroon"]},
    {"id": "RWA", "pobp": [442], "admin": ["Rwanda"]},
    {"id": "COG", "pobp": [412], "admin": ["Republic of the Congo"]},
    {"id": "GIN", "pobp": [423], "admin": ["Guinea"]},
    {"id": "SEN", "pobp": [444], "admin": ["Senegal"]},
    {"id": "EGY", "pobp": [414], "admin": ["Egypt"]},
    {"id": "YEM", "pobp": [248], "admin": ["Yemen"]},
    {"id": "RUS", "pobp": [163], "admin": ["Russia"]},
    {"id": "BLR", "pobp": [160], "admin": ["Belarus"]},
    {"id": "TUR", "pobp": [243], "admin": ["Turkey"]},
    {"id": "CHN", "pobp": [207, 209], "admin": ["China", "Hong Kong"]},
    {"id": "IND", "pobp": [210], "admin": ["India"]},
    {"id": "NPL", "pobp": [229], "admin": ["Nepal"]},
    {"id": "PAK", "pobp": [231], "admin": ["Pakistan"]},
    {"id": "BGD", "pobp": [202], "admin": ["Bangladesh"]},
    {"id": "CASIA", "pobp": [246, 219, 218], "admin": ["Uzbekistan", "Kyrgyzstan", "Kazakhstan", "Tajikistan", "Turkmenistan"],
     "note": "Tajikistan and Turkmenistan have no POBP code (fall in 253/254); their admin flows are kept in the numerator, a small upward bias for this group."},
    {"id": "CAUC", "pobp": [158, 159, 161, 162], "admin": ["Armenia", "Azerbaijan", "Georgia", "Moldova"]},
    {"id": "VEN", "pobp": [373], "admin": ["Venezuela"]},
    {"id": "NIC", "pobp": [315], "admin": ["Nicaragua"]},
    {"id": "GTM", "pobp": [313], "admin": ["Guatemala"]},
    {"id": "HND", "pobp": [314], "admin": ["Honduras"]},
    {"id": "SLV", "pobp": [312], "admin": ["El Salvador"]},
    {"id": "COL", "pobp": [364], "admin": ["Colombia"]},
    {"id": "ECU", "pobp": [365], "admin": ["Ecuador"]},
    {"id": "PER", "pobp": [370], "admin": ["Peru"]},
    {"id": "MEX", "pobp": [303], "admin": ["Mexico"]},
]
# Every noncitizen not in a listed group falls in OTHER, whose h is computed
# from all admin flows not assigned to a listed group.
OTHER_GROUP = "OTHER"
KEEPS_ELIGIBILITY = {g["id"] for g in GROUPS if g.get("keeps_eligibility")}

# Tier 0 sensitivity: plain yes/no humanitarian list (h = 1 for members who
# entered in the window, 0 otherwise). Groups whose recent US arrivals are
# predominantly refugee, asylee or special-parolee flows.
TIER0_YES = {"AFG", "BUR", "BTN", "SOM", "ERI", "COD", "UKR", "SYR", "IRQ", "SDN", "SSD_TUN",
             "RUS", "BLR", "VEN", "NIC", "CMR"}

# ---------------------------------------------------------------------------
# Specifications. BAND specs feed P10/P90; SENSITIVITY specs are reported in
# VALIDATION.md only.
# ---------------------------------------------------------------------------
SPEC_MAIN = "tier1"
BAND_SPECS = ["tier1", "tier0", "tier1_gross"]
SENSITIVITY_SPECS = ["hins4", "pov138", "no_fy25"]
GATE_SPECS = ["refugee_only", "baseline_lowinc_recent"]
ALL_SPECS = BAND_SPECS + SENSITIVITY_SPECS + GATE_SPECS
SPEC_NOTES = {
    "tier1": "Main. h from admin flows net of LPR adjustment; POVPIP<=200; eligibility weights; cohort reweighting.",
    "tier0": "h = 1 for TIER0_YES groups entered 2012-2024, else 0.",
    "tier1_gross": "Tier 1 without netting out green cards (refugee, asylee and parolee numerators gross).",
    "hins4": "Tier 1 restricted to people reporting Medicaid/means-tested coverage (HINS4=1).",
    "pov138": "Tier 1 with a 138% poverty cutoff instead of 200%.",
    "no_fy25": "Tier 1 without FY2025 refugee arrivals in the numerators (post-2024 arrivals rule off).",
    "refugee_only": "Gate B: refugee arrivals FY16-24 / group stock entered 2016-2024, citizens by naturalization included, no income or eligibility rules.",
    "baseline_lowinc_recent": "Gate A baseline: noncitizens entered 2012-2024 at POVPIP<=200, plain weights.",
}

# State-total draw for the uncertainty band: triangular(low, estimate, high).
STATE_TOTAL_DRAW = "triangular"
RANDOM_SEED = 20261130

# ---------------------------------------------------------------------------
# Fay-Herriot (PUMA level, arcsine-square-root of the key rate per noncitizen)
# ---------------------------------------------------------------------------
FH_TRANSFORM = "arcsine_sqrt"
FH_MIN_N = 1   # PUMAs with fewer noncitizen respondents get the synthetic estimate only

# ---------------------------------------------------------------------------
# PRE-REGISTERED validation thresholds (mirror of PREREG.md; tested)
# ---------------------------------------------------------------------------
GATE_A_SPEARMAN_MIN = 0.80
GATE_A_MEDIAN_ABS_LOG_RATIO_MAX = 0.5
GATE_A_BASELINE_IMPROVEMENT_MIN = 0.20     # key's median |ln ratio| <= (1 - 0.20) x each baseline's
GATE_A_INCLUDED_COUNTS = ["identified", "notified", "disenrolled"]  # reported kinds only; projections out
GATE_A_EXCLUDED_STATES = ["FL"]            # definitional outlier; with-FL result reported as sensitivity
GATE_B_D_MAX = 0.30
GATE_B_BASELINE_IMPROVEMENT_MIN = 0.15     # D <= (1 - 0.15) x baseline D
GATE_B_MIN_STATES = 4
GATE_B_STATE_PASS_SHARE = 0.75             # at least 75% of evaluated states (and >= 4) must pass both
GATE_C_P50_MIN = 50
GATE_C_REL_WIDTH_MAX = 1.0                 # (P90 - P10) / P50
GATE_D_TOP_K = 3
GATE_D_PASS_SHARE = 0.80
DECISION_ADEQUATE_SHARE_MIN = 0.75
SUPPRESS_P50_BELOW = 50

# Gate D anchors: known refugee-resettlement concentrations, listed before any
# model output was seen. The first nine are the plan's examples.
GATE_D_ANCHORS = [
    ("06067", "Sacramento County, CA"),
    ("36029", "Erie County, NY"),
    ("36065", "Oneida County, NY"),
    ("21227", "Warren County, KY"),
    ("42049", "Erie County, PA"),
    ("38017", "Cass County, ND"),
    ("16083", "Twin Falls County, ID"),
    ("13089", "DeKalb County, GA"),
    ("53063", "Spokane County, WA"),
    ("27123", "Ramsey County, MN"),
    ("18003", "Allen County, IN"),
    ("31109", "Lancaster County, NE"),
    ("04019", "Pima County, AZ"),
    ("47037", "Davidson County, TN"),
    ("26081", "Kent County, MI"),
]

# Gate B: states whose county refugee-arrival files are usable truth.
# Filled from raw/admin/county_arrivals/county_arrivals.csv at run time; a
# state is evaluated only if it has refugee-only (or refugee-dominated, see
# PREREG) county counts covering at least GATE_B_MIN_YEARS of FY2016-FY2024.
GATE_B_MIN_YEARS = 5

# ---------------------------------------------------------------------------
# Fay-Herriot synthetic covariate: B05006 (foreign-born by place of birth)
# leaves mapped to groups. Rate per group = national key mass of the group /
# national foreign-born born in its leaves; every unmapped leaf shares the
# residual rate (all other key mass / all other foreign-born). Labels checked
# against raw/acs/B05006_vars.json in tests/test_codes.py.
# ---------------------------------------------------------------------------
B05006_LEAVES = {
    "CUB": {"B05006_143E": "Cuba"}, "HTI": {"B05006_147E": "Haiti"},
    "COFA": {"B05006_135E": "Marshall Islands", "B05006_136E": "Micronesia"},
    "AFG": {"B05006_057E": "Afghanistan"}, "BUR": {"B05006_069E": "Burma (Myanmar)"},
    "BTN": {"B05006_059E": "Bhutan"}, "SOM": {"B05006_100E": "Somalia"}, "ERI": {"B05006_097E": "Eritrea"},
    "COD": {"B05006_108E": "Democratic Republic of Congo (Zaire)"}, "UKR": {"B05006_044E": "Ukraine"},
    "SYR": {"B05006_089E": "Syria"}, "IRQ": {"B05006_083E": "Iraq"}, "IRN": {"B05006_061E": "Iran"},
    "SDN": {"B05006_114E": "Sudan"}, "ETH": {"B05006_098E": "Ethiopia"}, "CMR": {"B05006_106E": "Cameroon"},
    "COG": {"B05006_107E": "Congo"}, "SEN": {"B05006_125E": "Senegal"}, "EGY": {"B05006_112E": "Egypt"},
    "YEM": {"B05006_092E": "Yemen"}, "RUS": {"B05006_042E": "Russia"}, "BLR": {"B05006_030E": "Belarus"},
    "TUR": {"B05006_090E": "Turkey"},
    "CHN": {"B05006_050E": "China, excluding Hong Kong and Taiwan", "B05006_051E": "Hong Kong"},
    "IND": {"B05006_060E": "India"}, "NPL": {"B05006_063E": "Nepal"}, "PAK": {"B05006_064E": "Pakistan"},
    "BGD": {"B05006_058E": "Bangladesh"},
    "CASIA": {"B05006_062E": "Kazakhstan", "B05006_066E": "Uzbekistan"},
    "CAUC": {"B05006_080E": "Armenia", "B05006_081E": "Azerbaijan", "B05006_082E": "Georgia", "B05006_038E": "Moldova"},
    "VEN": {"B05006_174E": "Venezuela"}, "NIC": {"B05006_161E": "Nicaragua"}, "GTM": {"B05006_158E": "Guatemala"},
    "HND": {"B05006_159E": "Honduras"}, "SLV": {"B05006_157E": "El Salvador"}, "COL": {"B05006_169E": "Colombia"},
    "ECU": {"B05006_170E": "Ecuador"}, "PER": {"B05006_172E": "Peru"}, "MEX": {"B05006_160E": "Mexico"},
}
