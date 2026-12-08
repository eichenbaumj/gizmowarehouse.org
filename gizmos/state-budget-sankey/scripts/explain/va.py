"""Virginia click-to-explain text, all from the Department of Planning and Budget (DPB).

Lines and programs: DPB's Chart of Accounts report COA3.0, "Programs and Service Areas"
(reports.dpb.virginia.gov/coa30, exported to CSV with the Program Description and Service Area
Description fields; pipeline/raw/va_dpb_coa30_programs_service_areas.csv). These are DPB's
standing definitions of each program code (e.g. 456 Medicaid Program Services) and service area
code (e.g. 45609 Reimbursements for Medical Services). Codes are shared across agencies, so the
same definition can serve several agencies' lines.

  l:<agency>-<service area>  the service area's description.
                             Where DPB leaves a roll-up service area (code ending 00, e.g. 10100
                             Higher Education Instruction) without a description, the COA row for
                             that service area carries its own program's description (program 101);
                             that text is used for the line when the chart files the line under a
                             different program (the workbook files 10100-10700 under program 100).
  p:va-<agency>-<program>    the program's description.

Agencies: DPB's Strategic Planning Agency Display (report p510), the agency's mission statement
(pipeline/raw/va_dpb_p510_agency_missions.txt). Agencies outside DPB's strategic planning process
(the legislature, courts, colleges and universities, several independent agencies) have no page
there and get no agency text.

A description is used only if it says something its name does not: not blank, not "None", at least
five words, and at least two words beyond the name's own words (so a description that only
repeats the name is dropped). SKIP_SA lists service areas left out by hand, with the reason. A line whose description repeats its program's word for word gets no line text (the program's
covers it). Trailing DPB bookkeeping marks ("ATL", "[Rev. eff. ...]", "Rev. eff. ...)", "(Please note: ...)")
are trimmed from the end only, and a description over 80 words keeps only its leading whole
sentences up to 80 words, so every quote stays a contiguous substring of the source.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import RAW_DIR  # noqa: E402
from textnorm import norm_text  # noqa: E402

COA_FILE = "va_dpb_coa30_programs_service_areas.csv"
MISSION_FILE = "va_dpb_p510_agency_missions.txt"

SOURCES = {
    "va_coa30": {
        "doc": "Virginia Department of Planning and Budget, Chart of Accounts report COA3.0: Programs and Service Areas (program and service area descriptions)",
        "url": "https://reports.dpb.virginia.gov/coa30",
        "raw": [COA_FILE],
    },
    "va_p510": {
        "doc": "Virginia Department of Planning and Budget, Strategic Planning Agency Display (report p510), agency mission statements",
        "url": "https://reports.dpb.virginia.gov/p500",
        "raw": [MISSION_FILE],
    },
}

_TRAIL = re.compile(r"(?:\s+(?:ATL|\[[^\]]*\]|\(Please note:[^)]*\)|\(?Rev\. eff\. [\d/]+\)?))+\s*$")
# Service areas whose DPB description is unusable as a quote, with the reason.
SKIP_SA = {
    "80102": "DPB's description is cut off mid-sentence in the source ('... ensure equitable service and service over').",
}
# Agencies whose mission statement is a slogan that does not say what the agency does or pays for.
SKIP_MISSION = {
    "136": "'To deliver sustainable and effective results to our customers ...' names no service.",
    "154": "'Superior Service, Secure Credentials, Saving Lives' is a slogan.",
    "156": "'Securing the Commonwealth through leadership, collaboration, and community engagement.' is a slogan.",
    "182": "'Lifting up Virginia, one unemployed worker at a time.' is a slogan.",
    "200": "'Empowering Communities to Serve Youth' is a slogan.",
}
_STOP = {"efforts", "to", "provide", "the", "for", "of", "and", "a", "an", "in", "on", "by", "with", "this", "service", "area"}


def _adds_info(name: str, desc: str) -> bool:
    """At least two words beyond the name's own words and filler (rejects 'Distribution of X Fund.Revenues')."""
    words = lambda t: set(re.findall(r"[a-z]+", t.lower()))  # noqa: E731
    return len(words(desc) - words(name) - _STOP) >= 2


_SENT = re.compile(r"(?<=[a-z0-9)][.!?])\s+(?=[A-Z])")
MAX_WORDS = 80


def _trim(d: str) -> str:
    """Keep whole leading sentences up to MAX_WORDS (always at least the first sentence)."""
    if len(d.split()) <= MAX_WORDS:
        return d
    sents = _SENT.split(d)
    out = sents[0]
    for s in sents[1:]:
        if len((out + " " + s).split()) > MAX_WORDS:
            break
        out += " " + s
    return out


def _clean(desc: str) -> str:
    d = norm_text(desc)
    prev = None
    while prev != d:
        prev = d
        d = _TRAIL.sub("", d).strip()
    return _trim(d)


def _usable(name: str, desc: str) -> bool:
    if not desc or desc.strip().lower() in ("none", "n/a") or '"' in desc:
        return False
    if len(desc.split()) < 5:
        return False
    return desc.lower().strip(" .") != norm_text(name).lower().strip(" .") and _adds_info(name, desc)


def _load_coa() -> tuple[dict[str, tuple[str, str, str]], dict[str, tuple[str, str]]]:
    sa: dict[str, tuple[str, str, str]] = {}
    pg: dict[str, tuple[str, str]] = {}
    with open(RAW_DIR / COA_FILE, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            pc, sc = r["Program Code"].strip(), r["Service Area Code"].strip()
            pg.setdefault(pc, (r["Program Name"], _clean(r["Program Description"])))
            if sc:
                sa.setdefault(sc, (r["Service Area Name"], _clean(r["ServiceAreaDescription"]), pc))
    return sa, pg


def _load_missions() -> dict[str, str]:
    text = (RAW_DIR / MISSION_FILE).read_text()
    out = {}
    for m in re.finditer(r"p510\?AgencyCode=(\d{3})\n(.*?)\n", text):
        mm = re.search(r"Mission:\s*(.+)$", m.group(2))
        if mm and len(mm.group(1).split()) >= 5:
            out[m.group(1)] = _trim(mm.group(1).strip())
    return out


def extract(payload: dict[str, Any]) -> dict[str, Any]:
    sa, pg = _load_coa()
    missions = _load_missions()
    nodes: dict[str, dict[str, str]] = {}
    for d in payload["departments"]:
        acode = d["id"].split("-")[1]
        if acode in missions and acode not in SKIP_MISSION:
            nodes["d:" + d["id"]] = {"quote": missions[acode], "src": "va_p510",
                                     "loc": f"report p510, agency {acode}, Mission"}
        for p in d["programs"]:
            pcode = p["id"].split("-")[2]
            if pcode in pg and _usable(pg[pcode][0], pg[pcode][1]):
                nodes["p:" + p["id"]] = {"quote": pg[pcode][1], "src": "va_coa30",
                                         "loc": f"COA3.0, program {pcode} {norm_text(pg[pcode][0])}, Program Description"}
            for ln in p["lines"]:
                scode = ln["id"].split("-")[1]
                if scode not in sa or scode in SKIP_SA:
                    continue
                sname, sdesc, spc = sa[scode]
                prog_q = nodes.get("p:" + p["id"], {}).get("quote")
                if _usable(sname, sdesc) and sdesc != prog_q:
                    nodes["l:" + ln["id"]] = {"quote": sdesc, "src": "va_coa30",
                                              "loc": f"COA3.0, service area {scode} {norm_text(sname)}, Service Area Description"}
                elif scode.endswith("00") and spc != pcode and spc in pg and _usable(pg[spc][0], pg[spc][1]):
                    nodes["l:" + ln["id"]] = {"quote": pg[spc][1], "src": "va_coa30",
                                              "loc": f"COA3.0, service area {scode} row, Program Description of program {spc} {norm_text(pg[spc][0])}"}
    return {"sources": SOURCES, "nodes": nodes}
