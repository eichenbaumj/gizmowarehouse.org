"""Wisconsin click-to-explain text: each line's own appropriation paragraph in Wis. Stat. ch. 20.

Every Wisconsin chart line is a numbered appropriation in the Act 15 schedule (s. 20.005 (3)),
e.g. 20.435 (4) (o) "Federal aid; medical assistance". Chapter 20 of the statutes carries, for each
such paragraph, the text that says what the money is for. That text is the quote.

Source: Wisconsin Statutes chapter 20, "2023-24 Wisconsin Statutes updated through 2025 Wis. Act 247"
(published December 4, 2026), so Act 15's creations and amendments to ch. 20 are in it, as are any
later 2025 acts. pipeline/raw/wi_stats_ch20.pdf; text file built by build_text() below:
pdftotext in reading order (the PDF is two columns, so -layout would interleave them), with the
running page headers, footers and blank lines removed so a paragraph that crosses a page or column
reads straight through.

Quote rule: the paragraph's text after its title, cut at sentence boundaries to the first sentence
(the purpose); the title is kept in front when the sentence alone does not say what the money is
for. Later sentences (lapses, transfers, crediting rules) are left out.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import RAW_DIR, STATES_OUT_DIR  # noqa: E402
from textnorm import norm_text  # noqa: E402

PDF = RAW_DIR / "wi_stats_ch20.pdf"
TXT = RAW_DIR / "wi_stats_ch20.txt"
ACT_TXT = RAW_DIR / "wi_act15.txt"
SRC_KEY = "wi_stats_ch20"
SOURCES = {
    SRC_KEY: {
        "doc": "Wisconsin Statutes, ch. 20 (Appropriations and Budget Management), 2023-24 statutes updated through 2025 Wis. Act 247, published Dec. 4, 2026",
        "url": "https://docs.legis.wisconsin.gov/statutes/statutes/20.pdf",
        "raw": [TXT.name],
    },
}

BB_EXEC = RAW_DIR / "wi_bluebook_2025_26_executive.txt"
BB_JUD = RAW_DIR / "wi_bluebook_2025_26_judiciary.txt"
ACT_FLOW = RAW_DIR / "wi_act15_flow.txt"
SOURCES.update({
    "wi_bluebook_exec": {
        "doc": "Wisconsin Blue Book 2025-2026 (Legislative Reference Bureau), Units of State Government: Executive",
        "url": "https://docs.legis.wisconsin.gov/misc/lrb/blue_book/2025_2026/050_executive.pdf",
        "raw": [BB_EXEC.name],
    },
    "wi_bluebook_jud": {
        "doc": "Wisconsin Blue Book 2025-2026 (Legislative Reference Bureau), The Judiciary",
        "url": "https://docs.legis.wisconsin.gov/misc/lrb/blue_book/2025_2026/060_judiciary.pdf",
        "raw": [BB_JUD.name],
    },
    "wi_act15_text": {
        "doc": "2025 Wisconsin Act 15 (enrolled), statutory sections",
        "url": "https://docs.legis.wisconsin.gov/2025/related/acts/15.pdf",
        "raw": [ACT_FLOW.name],
    },
})

# Agency text: the Blue Book's description of what each agency does (the LRB's official
# handbook of state government). (source, first words of the passage, number of sentences).
# Agencies left out: the Blue Book text is broken by photo captions in the PDF (Natural Resources,
# Justice, Military Affairs, Technical College System Board, Veterans Affairs, Secretary of State),
# describes only membership (Elections, Ethics), or the "agency" is a set of appropriations rather
# than a body (Shared Revenue and Tax Relief, Miscellaneous Appropriations, Program Supplements,
# Environmental Improvement Program, Building Commission, District Attorneys, Legislature,
# Office of the Governor).
AGENCY_QUOTES: dict[str, tuple[str, str, int]] = {
    "wi-20_435": ("wi_bluebook_exec", "The Department of Health Services administers a wide range", 1),
    "wi-20_255": ("wi_bluebook_exec", "The department provides guidance and technical assistance to support public elementary", 1),
    "wi-20_285": ("wi_bluebook_exec", "The prime responsibilities of the UW System", 2),
    "wi-20_395": ("wi_bluebook_exec", "The department is responsible for the planning, promotion, and protection of all transportation", 2),
    "wi-20_410": ("wi_bluebook_exec", "The department administers Wisconsin’s state prisons", 2),
    "wi-20_437": ("wi_bluebook_exec", "The department provides or oversees county provision of various services", 1),
    "wi-20_505": ("wi_bluebook_exec", "The department provides a wide range of services to other state agencies", 1),
    "wi-20_145": ("wi_bluebook_exec", "The office supervises the insurance industry in Wisconsin.", 2),
    "wi-20_445": ("wi_bluebook_exec", "The department administers the unemployment insurance program", 1),
    "wi-20_566": ("wi_bluebook_exec", "The department administers all major state tax laws", 1),
    "wi-20_235": ("wi_bluebook_exec", "The board is responsible for administering the state’s higher education student financial aid", 1),
    "wi-20_550": ("wi_bluebook_exec", "The Office of the State Public Defender provides legal representation", 1),
    "wi-20_115": ("wi_bluebook_exec", "The department regulates agriculture, trade, and commercial activity", 1),
    "wi-20_536": ("wi_bluebook_exec", "The board is responsible for investing the assets of the Wisconsin Retirement System", 1),
    "wi-20_515": ("wi_bluebook_exec", "The department administers various benefit programs available to state and local public employees", 1),
    "wi-20_165": ("wi_bluebook_exec", "The department administers and enforces laws to ensure safe and sanitary conditions", 1),
    "wi-20_192": ("wi_bluebook_exec", "The Wisconsin Economic Development Corporation is a public corporation", 1),
    "wi-20_245": ("wi_bluebook_exec", "The society has a statutory duty to collect and preserve", 1),
    "wi-20_155": ("wi_bluebook_exec", "The commission is responsible for regulating Wisconsin’s public utilities", 1),
    "wi-20_380": ("wi_bluebook_exec", "The department formulates and implements a statewide marketing strategy", 1),
    "wi-20_190": ("wi_bluebook_exec", "The State Fair Park Board manages the Wisconsin State Fair Park", 2),
    "wi-20_144": ("wi_bluebook_exec", "The department regulates state-chartered banks", 2),
    "wi-20_225": ("wi_bluebook_exec", "The Educational Communications Board oversees the statewide public broadcasting system.", 1),
    "wi-20_250": ("wi_bluebook_exec", "The college receives state funds for education, training, and research", 1),
    "wi-20_432": ("wi_bluebook_exec", "The Board on Aging and Long-Term Care reports to the governor", 2),
    "wi-20_433": ("wi_bluebook_exec", "The Child Abuse and Neglect Prevention Board administers the Children’s Trust Fund", 1),
    "wi-20_438": ("wi_bluebook_exec", "The Board for People with Developmental Disabilities advises", 1),
    "wi-20_507": ("wi_bluebook_exec", "The board manages the state’s remaining trust lands", 1),
    "wi-20_425": ("wi_bluebook_exec", "The Employment Relations Commission promotes collective bargaining", 1),
    "wi-20_385": ("wi_bluebook_exec", "The Kickapoo Valley Reserve exists to preserve and enhance", 1),
    "wi-20_427": ("wi_bluebook_exec", "The Labor and Industry Review Commission reviews the decisions", 1),
    "wi-20_360": ("wi_bluebook_exec", "The Lower Wisconsin State Riverway Board is responsible for protecting", 1),
    "wi-20_373": ("wi_bluebook_exec", "The Fox River Navigational System Authority is a public corporation", 1),
    "wi-20_540": ("wi_bluebook_exec", "The lieutenant governor is the state’s second-ranking executive officer", 1),
    "wi-20_625": ("wi_bluebook_jud", "The circuit court is the trial court of general jurisdiction in Wisconsin.", 1),
    "wi-20_660": ("wi_bluebook_jud", "The primary function of the court of appeals", 1),
    "wi-20_665": ("wi_bluebook_jud", "The Judicial Commission conducts investigations", 1),
    "wi-20_670": ("wi_bluebook_jud", "The Judicial Council advises the supreme court", 1),
    "wi-20_680": ("wi_bluebook_jud", "The Wisconsin Supreme Court is the highest court in Wisconsin’s court system.", 1),
}

# Lines whose ch. 20 paragraph was created and then repealed by Act 15 itself (so the published
# statutes print only a note): the paragraph text from the Act. line id prefix -> (start, sentences).
ACT_LINE_QUOTES: dict[str, tuple[str, int]] = {
    "20.485(2)(a)-GPR": ("From the general fund, the amounts in the schedule for the department of veterans affairs in fiscal year 2025-26", 1),
}

_HEADER_LINES = [
    re.compile(r"^Updated 2023-24 Wis\. Stats\. Published and certified under s\. 35\.18\. .*$"),
    re.compile(r"^(\d+ )?Updated 23-24 Wis\. Stats\.( \d+)?$"),
    re.compile(r"^APPROPRIATIONS AND BUDGET MANAGEMENT$"),
    re.compile(r"^\d+$"),
    re.compile(r"^20\.\d{3,4}$"),
]
_FOOTER = re.compile(r"^(2023-24 Wisconsin Statutes updated through .*|after December 4, 2026, are designated by NOTES\. \(Published 12-4-26\))$")


def build_text() -> None:
    """wi_stats_ch20.pdf -> wi_stats_ch20.txt (reading order, running heads removed)."""
    flow = subprocess.run(["pdftotext", str(PDF), "-"], check=True, capture_output=True, text=True).stdout
    out: list[str] = []
    for page in flow.split("\f"):
        lines = page.splitlines()
        # Running head: the first few non-blank lines that match a header pattern.
        i = 0
        while i < len(lines) and (not lines[i].strip() or any(p.match(lines[i].strip()) for p in _HEADER_LINES)):
            i += 1
            if i > 12:
                break
        body = lines[i:]
        while body and (not body[-1].strip() or _FOOTER.match(body[-1].strip())):
            body.pop()
        # A bare "20.165" between blank lines is the running head of the second column.
        body = [l for j, l in enumerate(body)
                if not (re.fullmatch(r"20\.\d{3,4}", l.strip())
                        and (j == 0 or not body[j - 1].strip()) and (j + 1 == len(body) or not body[j + 1].strip()))]
        out.extend(body)
    # The running head also lands mid-page where pdftotext reads the second column first.
    out = [l for l in out if not re.fullmatch(r"(\d+ )?Updated 23-24 Wis\. Stats\.( \d+)?", l.strip())]
    # Blank lines are column and page breaks (some fall inside a paragraph or a hyphenated word);
    # paragraphs are delimited by their "(x)" starts, so the blanks carry no structure.
    TXT.write_text("\n".join(l for l in out if l.strip()) + "\n")


# ---------------------------------------------------------------------------------------------
# Statute parse: (section, subsection, paragraph) -> (title, body)

SEC_RE = re.compile(r"^(20\.\d{3,4}) ([A-Z][^.]*?(?:, [a-z ]+ of(?: the)?)?)\. ")
SUB_RE = re.compile(r"^\((\d+[a-z]{0,2})\) ([A-Z][A-Z0-9 ,;:&'’()\-−–]+?)\.(?: |$)")
PARA_RE = re.compile(r"^\(([a-z]{1,2}[a-zA-Z]?)\) ([A-Z0-9“\"].*)$")
STOP_RE = re.compile(r"^(History:|NOTE:|Cross-reference:|SUBCHAPTER [IVX]+$)")

# Abbreviations after which a period does not end a sentence.
_ABBR = {"s", "ss", "sub", "subs", "subd", "subds", "par", "pars", "ch", "chs", "subch", "no", "nos",
         "inc", "wis", "stat", "stats", "u.s.c", "usc", "c.f.r", "cfr", "st", "co", "corp", "dept", "e.g", "i.e",
         "p.l", "pub", "l", "a", "art", "sec", "secs", "adm", "code", "jr", "mt", "ft", "u.s", "d.c", "vs", "etc"}


def split_sentences(text: str) -> list[str]:
    """Split statute prose at sentence ends, not at 's. 20.435' or 'subch. IV' style references."""
    out, cur = [], []
    toks = text.split(" ")
    for i, t in enumerate(toks):
        cur.append(t)
        if not t.endswith("."):
            continue
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        word = t[:-1].lower().strip("(),")
        if not nxt:
            continue
        prev = toks[i - 1] if i else ""
        if re.fullmatch(r"\d{1,2}[a-z]?\.", t) and (prev[-1:] in (":", ";", ",") or prev in ("and", "or")):
            continue  # list enumerator: "... all of the following: 1. To pay ..."
        # "par. (a) 1. a." enumerators and initials ("Tommy G. Thompson"); "World War I." still ends a sentence.
        if word in _ABBR or re.fullmatch(r"[a-z]|[A-HJ-Z]", t[:-1]):
            continue
        if not re.match(r"^[A-Z“\"]", nxt):
            continue
        out.append(" ".join(cur))
        cur = []
    if cur:
        out.append(" ".join(cur))
    return [s.strip() for s in out if s.strip()]


def parse_statutes() -> dict[tuple[str, str, str], dict]:
    if not TXT.exists():
        build_text()
    lines = [l.strip() for l in TXT.read_text().splitlines()]
    # The appropriation sections start after the s. 20.005 schedule tables: the first section heading
    # followed by "There is appropriated".
    begin = next(i for i, l in enumerate(lines)
                 if re.match(r"^20\.\d{3,4} [A-Z][a-z]", l) and "There is appropriated" in " ".join(lines[i:i + 3]))
    paras: dict[tuple[str, str, str], dict] = {}
    sec = sub = None
    cur: dict | None = None

    # A "NOTE:" between paragraphs can introduce another version of the paragraph above it:
    #   "... Prior to 7-1-27 it reads:" -> the next paragraph is the text in effect when Act 15 took
    #       effect; it replaces the printed (later) version.
    #   "... is amended ... to read:"   -> the next paragraph is a future version; it is skipped.
    note: list[str] | None = None
    version = "main"

    def close() -> None:
        nonlocal cur
        if cur and cur.get("para"):
            body = " ".join(cur["lines"])
            body = re.sub(r"(?<=[a-z])- (?=[a-z])", "", body)  # mirror textnorm's line-break rejoin
            cur["text"] = re.sub(r"\s+", " ", body).strip()
            key = (cur["sec"], cur["sub"], cur["para"])
            if cur["version"] == "prior":
                if key not in paras:
                    raise ValueError(f"WI statutes: prior version of {key} with no printed version")
                cur["replaces"] = paras[key]["text"]
                paras[key] = cur
            elif cur["version"] == "future":
                pass
            elif key in paras:
                raise ValueError(f"WI statutes: paragraph {key} found twice")
            else:
                paras[key] = cur
        cur = None

    def start_para(rest: str) -> None:
        nonlocal cur, note, version
        mp = PARA_START.match(rest)
        if mp:
            cur = {"sec": sec, "sub": sub, "para": mp.group(1), "lines": [mp.group(2)] if mp.group(2) else [],
                   "version": version}
        note, version = None, "main"

    i = begin
    while i < len(lines):
        s = lines[i]
        i += 1
        if not s:
            continue
        if STOP_RE.match(s):
            close()
            if s.startswith("SUBCHAPTER X"):
                break
            note = [s] if s.startswith("NOTE:") else None
            continue
        if note is not None and not PARA_START.match(s) and not re.match(r"^\(\d+[a-z]{0,2}\) |^20\.\d{3,4} ", s):
            note.append(s)
            text = " ".join(note)
            if re.search(r"Prior to \S+ it reads:$", text):
                version = "prior"
            elif text.endswith("to read:"):
                version = "future"
            continue
        m = re.match(r"^(20\.\d{3,4}) [A-Z][a-z]", s)
        if m:
            close()
            sec, sub, note, version = m.group(1), None, None, "main"
            # "20.525 Office of the governor. (1) EXECUTIVE ADMINISTRATION. There is appropriated ..."
            ms = re.search(r"\. \((\d+[a-z]{0,2})\) [A-Z][A-Z]", s)
            if ms:
                sub = ms.group(1)
            continue
        m = re.match(r"^\((\d+[a-z]{0,2})\) (?=[A-Z][A-Z])", s)
        if m:
            # Subsection heading in capitals, possibly wrapped: "(1) PUBLIC HEALTH ... AND" / "DELIVERY. (a) ..."
            close()
            sub = m.group(1)
            head = s[m.end():]
            while not re.search(r"^[^a-z]*?\.(?: |$)", head) and i < len(lines):
                head += " " + lines[i]
                i += 1
            mh = re.match(r"^([^a-z]*?)\.(?: (.*))?$", head)
            rest = (mh.group(2) or "").strip() if mh else ""
            if rest:
                start_para(rest)
            continue
        if PARA_START.match(s) and sub is not None:
            close()
            start_para(s)
            continue
        if cur:
            cur["lines"].append(s)
    close()
    for p in paras.values():
        p["title"], p["body"] = split_title(p["text"])
    return paras


PARA_START = re.compile(r"^\(([a-zA-Z]{1,3})\)(?: ((?:[A-Z“\"][^0-9]|\d+ [a-z]).*))?$")


def _looks_like_title(rest: str) -> bool:
    """'(o) Federal aid; medical assistance. All federal ...' is a paragraph start; '(c) 1.' is a cross-reference."""
    return bool(re.match(r"^[A-Z“\"][^.]{0,200}", rest)) and not re.match(r"^\d", rest)


def split_title(text: str) -> tuple[str, str]:
    """Paragraph title is the text up to the first sentence end ('Federal aid; medical assistance.').
    A title may end in 'Inc.' ('Grant to Wisconsin Maritime Museum, Inc. The amounts ...')."""
    m = re.match(r"^(.*?\bInc\.) (?=(?:The|A|All|From|As|Biennially|Annually|For)\b)", text)
    if m and len(split_sentences(m.group(1))) == 1:
        return m.group(1), text[m.end():].strip()
    sents = split_sentences(text)
    if not sents:
        return text, ""
    title = sents[0]
    return title, text[len(title):].strip()


# ---------------------------------------------------------------------------------------------
# Chart lines -> statute paragraphs

LINE_ID_RE = re.compile(r"^(20\.\d{3})\((\d+[a-z]{0,2})\)\(([A-Za-z]+)\)-")


def subline_paragraphs() -> dict[tuple[str, str, float, float], str]:
    """Lines printed under a zero-amount paragraph ("(a) General program operations  GPR  -0-" followed
    by "Food inspection  GPR  4,653,400") carry no paragraph letter in their ids. Recover it from the
    Act schedule: the nearest "(x)" row above the sub-line in the same department and program.
    Returns {(dept section, source, fy1, fy2): paragraph}; a collision raises."""
    out: dict[tuple[str, str, float, float], str] = {}
    sec = para = None
    amt = r"(-0-|[0-9,]+)"
    for raw in ACT_TXT.read_text().splitlines():
        m = re.match(r"^\s*(20\.\d{3}) [A-Z]", raw)
        if m and "TOTALS" not in raw:
            sec, para = m.group(1), None
            continue
        if re.match(r"^\s*\(\d+[a-z]?\)\s+[A-Z0-9 ,.&/'();:-]+$", raw) or "TOTALS" in raw:
            para = None
            continue
        mp = re.match(r"^\s*\(([a-zA-Z]+)\)\s", raw)
        if mp:
            para = mp.group(1)
            continue
        ms = re.match(rf"^\s+\S.*?\s(GPR|PR-F|PR-S|PR|SEG-F|SEG-S|SEG-L|SEG)\s+[ABCS]\s+{amt}\s+{amt}\s*$", raw)
        if ms and sec and para:
            y = [0.0 if v == "-0-" else float(v.replace(",", "")) for v in (ms.group(2), ms.group(3))]
            if y[0] + y[1] == 0:
                continue
            key = (sec, ms.group(1), y[0], y[1])
            # Same amounts under two paragraphs: ambiguous, so neither gets text.
            out[key] = para if out.get(key, para) == para else ""
    return out


def choose_quote(p: dict) -> str:
    body_sents = split_sentences(p["body"])
    if not body_sents:
        return p["title"]
    # The title names the purpose when the sentence gives only a citation ("... grants and programs
    # under s. 255.15 (3)" is titled "Tobacco use control grants."), so it always leads the quote.
    return f"{p['title']} {body_sents[0]}"


_CITE = re.compile(
    r"\b(?:ss?|subs?|subds?|pars?|chs?|subch)\. [0-9A-Z][0-9a-zA-Z.]*(?: \([0-9a-zA-Z]+\))*(?:,? (?:and|or|to) [0-9][0-9a-zA-Z.]*(?: \([0-9a-zA-Z]+\))*)*"
    r"|\b\d+ USC \d+[a-z]*(?: \([0-9a-zA-Z]+\))*|\b(?:of )?ch\. \d+[a-z]*|\b\d{4} stats\.")


def _strip_citations(s: str) -> str:
    return _CITE.sub("", s)


def _overlap(name: str, title: str) -> float:
    """Share of the schedule name's words (3+ letters) that appear in the statute paragraph title."""
    def words(x: str) -> set[str]:
        return set(re.findall(r"[a-z]{3,}", re.sub(r"(?<=[a-z])- (?=[a-z])", "", x.lower())))
    a = words(name)
    return len(a & words(title)) / len(a) if a else 1.0


def passage(path: Path, start: str, n: int) -> str:
    """The first n sentences of the passage beginning with `start`, from a raw text file (normalized
    whitespace, as the quote gate reads it). Fails if `start` is missing or appears twice."""
    flat = norm_text(path.read_text())
    st = norm_text(start)
    if flat.count(st) != 1:
        raise ValueError(f"WI explain: passage start found {flat.count(st)} times in {path.name}: {start!r}")
    sents = split_sentences(flat[flat.index(st):flat.index(st) + 4000])
    text = " ".join(sents[:n])
    # A Blue Book running head ("208 | Wisconsin Blue Book 2025–2026", "Units of State Government:
    # Executive | 227") can sit between two sentences; the quote stops before it.
    m = re.search(r" (?:\d+ \| Wisconsin Blue Book|Units of State Government)", text)
    return text[:m.start()] if m else text


def extract(payload: dict) -> dict:
    paras = parse_statutes()
    raw_norm = norm_text(TXT.read_text())
    sub = subline_paragraphs()
    nodes: dict[str, dict] = {}
    missing: list[str] = []
    for d in payload["departments"]:
        sec_id = d["id"].removeprefix("wi-").replace("_", ".")
        for pr in d["programs"]:
            sub_id = pr["id"].rsplit("-", 1)[-1]
            for ln in pr["lines"]:
                m = LINE_ID_RE.match(ln["id"])
                if m:
                    key = (m.group(1), m.group(2), m.group(3))
                else:
                    src = ln["id"].split("-", 1)[1].rsplit("-", 1)[0]
                    para = sub.get((sec_id, src, ln["fy1"], ln["fy2"]))
                    key = (sec_id, sub_id, para) if para else None
                p = paras.get(key) if key else None
                if not p:
                    missing.append(f"{ln['id']} {ln['name']}: no statute paragraph")
                    continue
                if not p["body"]:
                    # e.g. 20.437 (2) (mf): the statute prints only a title and a note that Act 15 repealed it.
                    missing.append(f"{ln['id']} {ln['name']}: statute paragraph has no text ({p['title']})")
                    continue
                if m and _overlap(ln["name"], p["title"]) < 0.5:
                    missing.append(f"{ln['id']} {ln['name']}: statute title differs ({p['title']})")
                    continue
                q = choose_quote(p)
                if norm_text(q) not in raw_norm:
                    missing.append(f"{ln['id']} quote not verbatim")
                    continue
                nodes["l:" + ln["id"]] = {
                    "quote": q,
                    "src": SRC_KEY,
                    "loc": f"s. {key[0]} ({key[1]}) ({key[2]})",
                }
    for prefix, (start, n) in ACT_LINE_QUOTES.items():
        hits = [ln for d in payload["departments"] for pr in d["programs"] for ln in pr["lines"]
                if ln["id"].startswith(prefix + "-")]
        if len(hits) != 1:
            raise ValueError(f"WI explain: Act 15 line quote {prefix} matches {len(hits)} lines")
        nodes["l:" + hits[0]["id"]] = {"quote": passage(ACT_FLOW, start, n), "src": "wi_act15_text",
                                       "loc": f"Act 15, s. {prefix.split('-')[0].replace('(', ' (')} as created"}
        missing[:] = [m for m in missing if not m.startswith(hits[0]["id"])]
    dept_ids = {d["id"] for d in payload["departments"]}
    files = {"wi_bluebook_exec": BB_EXEC, "wi_bluebook_jud": BB_JUD}
    for did, (src, start, n) in AGENCY_QUOTES.items():
        if did not in dept_ids:
            raise ValueError(f"WI explain: agency quote for unknown department {did}")
        nodes["d:" + did] = {"quote": passage(files[src], start, n), "src": src,
                             "loc": "Wisconsin Blue Book 2025-2026, " + ("Executive" if src.endswith("exec") else "Judiciary")}
    extract.missing = missing  # type: ignore[attr-defined]
    return {"sources": SOURCES, "nodes": nodes}


if __name__ == "__main__":
    st = json.loads((STATES_OUT_DIR / "wi.json").read_text())
    ex = extract(st)
    print(len(ex["nodes"]), "nodes;", len(extract.missing), "missing")  # type: ignore[attr-defined]
    for m in extract.missing[:80]:  # type: ignore[attr-defined]
        print("  ", m)
