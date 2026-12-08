"""Texas per-agency check: LBB's per-article Recapitulation pages in the 2026-27 GAA.

Each article of SB 1 ends with five RECAPITULATION pages (General Revenue, General Revenue-Dedicated,
Federal Funds, Other Funds, All Funds). Each page prints every agency in the article, the article's
employee-benefit and debt-service blocks ("Retirement and Group Insurance", "Social Security and Benefit
Replacement Pay", "Bond Debt Service Payments", "Lease Payments"), Article III's Sec. 12 TSTC contingency,
and one article-level "Less Interagency Contracts" line, with FY 2026 and FY 2027 columns.

parse_tx.py never reads these pages: it reads each agency's bill pattern (Method of Financing, strategies,
Grand Total). The figures here are LBB's printed per-agency recap amounts, so they are independent of the
lines the parser sums, though they come from the same PDF (kind "official_printed", see note).

Per-agency recap amounts are gross of interagency contracts (LBB subtracts them once per article, on the
"Less Interagency Contracts" line), so the all-funds and other-funds checks add back the interagency share
the parser netted out of each agency (adj "excluded"). General Revenue and federal amounts carry no
interagency money and are checked against the chart directly. Our "other_funds" is GR-Dedicated plus Other
Funds, so the "oth" value is the sum of those two recap pages.

The extractor validates its own read: every block of rows must add to the subtotal LBB prints under it,
every article's subtotals (less interagency contracts) must add to the article TOTAL, the five fund pages
must agree (GR + GR-D + Federal + Other = All Funds per row), and the ten article totals must add to the
printed Recapitulation - All Articles totals.

The state JSON is read only to build the name -> department id crosswalk (names and the article in each
line's citation). No dollar value is taken from it.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import RAW_DIR, STATES_OUT_DIR  # noqa: E402

GIZMO_DIR = HERE.parent.parent
OUT = GIZMO_DIR / "benchmarks_agency" / "tx.json"
SRC = RAW_DIR / "tx_gaa_2026_27.txt"
URL = "https://www.lbb.texas.gov/Documents/GAA/General_Appropriations_Act_2026_2027.pdf"

ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X")
FUNDS = {
    "General Revenue": "gr",
    "General Revenue-Dedicated": "grd",
    "Federal Funds": "fed",
    "Other Funds": "oth",
    "All Funds": "all",
}
HEAD_RE = re.compile(r"^\s*RECAPITULATION - ARTICLE (X|IX|IV|V?I{0,3})\s*$")
FUND_RE = re.compile(r"^\s*\((General Revenue-Dedicated|General Revenue|Federal Funds|Other Funds|All Funds)\)\s*$")
NUMS_RE = re.compile(r"^(?P<lbl>.*?)\s*(?:\$\s*)?(?P<a>\d[\d,]*)\s+(?:\$\s*)?(?P<b>\d[\d,]*)\s*$")
FOOTER_RE = re.compile(r"FSize-up")
BLOCK_NAMES = {
    "Retirement and Group Insurance": "benefits",
    "Social Security and Benefit Replacement Pay": "benefits",
    "Bond Debt Service Payments": "debt",
    "Lease Payments": "debt",
}
TSTC_SEC12 = "Special Provisions Relating to Components of Texas State Technical College, Contingency Appropriations"


def num(s: str) -> int:
    return int(s.replace(",", ""))


def read_recaps(lines: list[str]) -> dict:
    """{article: {fund: {"rows": [(name, fy26, fy27, line_no)], "subtotals": [...], "iac": (a, b), "total": (a, b), "page": str}}}"""
    heads = [i for i, l in enumerate(lines) if HEAD_RE.match(l)]
    out: dict = {}
    for h in heads:
        art = HEAD_RE.match(lines[h]).group(1)
        fund = None
        for k in range(h + 1, h + 5):
            m = FUND_RE.match(lines[k])
            if m:
                fund = FUNDS[m.group(1)]
                break
        if fund is None:
            raise RuntimeError(f"recap header at line {h + 1} has no fund label")
        page = next((re.search(r"\s(" + art + r"-\d+)\s", lines[f]).group(1)
                     for f in range(h - 1, max(0, h - 4), -1)
                     if FOOTER_RE.search(lines[f]) and re.search(r"\s(" + art + r"-\d+)\s", lines[f])), "?")
        sec = out.setdefault(art, {}).setdefault(fund, {"rows": [], "subtotals": [], "iac": None, "total": None, "pages": []})
        # LBB prints the page number in the footer under the page; the footer above a recap header
        # belongs to the previous page, so the recap page is that number + 1.
        if page != "?":
            a, n = page.split("-")
            page = f"{a}-{int(n) + 1}"
        sec["pages"].append(page)
        started = False
        pending: list[str] = []
        j = h + 1
        while j < len(lines):
            raw = lines[j]
            s = raw.strip()
            j += 1
            if HEAD_RE.match(raw):
                break
            if not started:
                # First page: rows start after the "2026  2027" column header; a continued page
                # ("(Continued)" under the fund label) prints no column header.
                if re.match(r"^2026\s+2027$", s) or s == "(Continued)":
                    started = True
                continue
            if not s or FOOTER_RE.search(raw):
                continue
            if s.startswith("Number of Full-Time"):
                break
            m = NUMS_RE.match(raw)
            if not m:
                pending.append(s)
                continue
            lbl = " ".join(pending + ([m.group("lbl").strip()] if m.group("lbl").strip() else []))
            lbl = re.sub(r"\s+", " ", lbl).strip()
            pending = []
            a, b = num(m.group("a")), num(m.group("b"))
            if lbl.startswith("Subtotal,"):
                sec["subtotals"].append((lbl, a, b, j))
            elif lbl.startswith("Less Interagency Contracts"):
                sec["iac"] = (a, b)
            elif lbl.startswith("TOTAL, ARTICLE"):
                sec["total"] = (a, b)
                break
            else:
                sec["rows"].append((lbl, a, b, j))
        if pending:
            raise RuntimeError(f"recap Art. {art} {fund}: unattached text {pending}")
    return out


def validate(recaps: dict, lines: list[str]) -> None:
    for art, funds in recaps.items():
        for fund, sec in funds.items():
            # Blocks: agencies, then benefits, then debt; each block's rows add to the subtotal after it.
            blocks = {"agencies": [0, 0], "benefits": [0, 0], "debt": [0, 0]}
            extra = [0, 0]
            for name, a, b, _ in sec["rows"]:
                if name == TSTC_SEC12:
                    extra[0] += a
                    extra[1] += b
                    continue
                blk = BLOCK_NAMES.get(name, "agencies")
                blocks[blk][0] += a
                blocks[blk][1] += b
            subs = {"Employee Benefits": "benefits", "Debt Service": "debt"}
            seen = set()
            for lbl, a, b, ln in sec["subtotals"]:
                blk = subs.get(lbl.split(",", 1)[1].strip(), "agencies")
                seen.add(blk)
                if (a, b) != tuple(blocks[blk]):
                    raise RuntimeError(f"Art. {art} {fund} {lbl} (line {ln}): rows add to {blocks[blk]} vs printed {(a, b)}")
            for blk, v in blocks.items():
                if blk not in seen and v != [0, 0]:
                    raise RuntimeError(f"Art. {art} {fund}: {blk} rows with no printed subtotal")
            iac = sec["iac"] or (0, 0)
            if sec["total"] is None:
                raise RuntimeError(f"Art. {art} {fund}: no TOTAL line read")
            want = tuple(sum(v[i] for v in blocks.values()) + extra[i] - iac[i] for i in (0, 1))
            if want != sec["total"]:
                raise RuntimeError(f"Art. {art} {fund}: blocks less interagency = {want} vs TOTAL {sec['total']}")
        # The five fund pages agree row by row.
        by_fund = {f: {r[0]: (r[1], r[2]) for r in sec["rows"]} for f, sec in funds.items()}
        for name, (a, b) in by_fund["all"].items():
            parts = [by_fund.get(f, {}).get(name, (0, 0)) for f in ("gr", "grd", "fed", "oth")]
            if (sum(p[0] for p in parts), sum(p[1] for p in parts)) != (a, b):
                raise RuntimeError(f"Art. {art} {name}: fund pages {parts} do not add to All Funds {(a, b)}")
        for f in ("gr", "grd", "fed", "oth"):
            extra_names = set(by_fund.get(f, {})) - set(by_fund["all"])
            if extra_names:
                raise RuntimeError(f"Art. {art} {f}: rows missing from All Funds page: {extra_names}")
    # Article totals add to the printed Recapitulation - All Articles grand totals (SB 1 only, before SB 5).
    all_tot = {}
    for i, l in enumerate(lines[:900]):
        m = re.match(r"^TOTAL, (General Revenue-Dedicated|General Revenue|Federal Funds|Other Funds|All Funds), Senate Bill 1", l)
        if m:
            nm = NUMS_RE.match(l)
            all_tot[FUNDS[m.group(1)]] = (num(nm.group("a")), num(nm.group("b")))
    for f, (a, b) in all_tot.items():
        got = (sum(recaps[r][f]["total"][0] for r in recaps if f in recaps[r]),
               sum(recaps[r][f]["total"][1] for r in recaps if f in recaps[r]))
        if got != (a, b):
            raise RuntimeError(f"article recap totals for {f} add to {got} vs All Articles {(a, b)}")
    if len(all_tot) != 5:
        raise RuntimeError(f"read {len(all_tot)} of 5 All Articles totals")


def norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("&", "and"))


# Recap names that differ from the bill-pattern Grand Total names the parser uses (explicit, checked).
ALIASES: dict[str, str] = {}


def crosswalk(st: dict) -> dict[tuple[str, str], str]:
    """(article, normalized name) -> dept id, from names and line citations only."""
    xw: dict[tuple[str, str], str] = {}
    for d in st["departments"]:
        arts = {re.match(r"SB 1 Art\. ([IVX]+)", ln["citation"]).group(1)
                for p in d["programs"] for ln in p["lines"]}
        if len(arts) != 1:
            raise RuntimeError(f"{d['id']} spans articles {arts}")
        key = (arts.pop(), norm_name(d["name"]))
        if key in xw:
            raise RuntimeError(f"two departments share {key}")
        xw[key] = d["id"]
    for d in st.get("adjustment_only_departments", []):
        raise RuntimeError(f"adjustment-only department {d['id']} needs an explicit article in the crosswalk")
    return xw


def main() -> None:
    lines = SRC.read_text().split("\n")  # not splitlines(): keep line numbers equal to grep -n (form feeds)
    recaps = read_recaps(lines)
    if sorted(recaps, key=ROMAN.index) != [r for r in ROMAN if r != "IX"]:
        raise RuntimeError(f"recap articles read: {sorted(recaps)}")
    validate(recaps, lines)

    st = json.loads((STATES_OUT_DIR / "tx.json").read_text())
    xw = crosswalk(st)
    rows = []
    unmapped = []
    used: set[str] = set()
    tstc_id = None
    for art in ROMAN:
        if art not in recaps:
            continue
        funds = recaps[art]
        get = lambda f, n: next(((a, b) for (nm, a, b, _) in funds.get(f, {}).get("rows", []) if nm == n), (0, 0))  # noqa: E731
        for name, a, b, ln in funds["all"]["rows"]:
            gr, grd, fed, oth = (get(f, name) for f in ("gr", "grd", "fed", "oth"))
            if name == TSTC_SEC12:
                did = xw.get((art, norm_name("Texas State Technical College System Administration")))
            else:
                did = xw.get((art, norm_name(ALIASES.get(name, name))))
            if did is None:
                unmapped.append(f"Art. {art}: {name}")
                continue
            used.add(did)
            pages = "/".join(dict.fromkeys(funds["all"]["pages"]))
            rows.append({
                "printed_name": name if name not in BLOCK_NAMES else f"{name} (Article {art})",
                "dept_ids": [did],
                "locator": (f"SB 1 Recapitulation - Article {art}, All Funds p. {pages} (txt line {ln}); "
                            f"FY2026 {a:,} + FY2027 {b:,}; GR {gr[0]:,} + {gr[1]:,}; GR-D {grd[0]:,} + {grd[1]:,}; "
                            f"Federal {fed[0]:,} + {fed[1]:,}; Other {oth[0]:,} + {oth[1]:,}"),
                "values": {"all": a + b, "gf": gr[0] + gr[1], "fed": fed[0] + fed[1], "oth": grd[0] + grd[1] + oth[0] + oth[1]},
            })
    if unmapped:
        raise RuntimeError("recap rows with no department:\n  " + "\n  ".join(unmapped))
    missing = sorted(set(xw.values()) - used)
    if missing:
        raise RuntimeError(f"departments with no recap row: {missing}")

    iac_note = {art: recaps[art]["all"]["iac"] for art in recaps if recaps[art]["all"]["iac"]}
    bm = {
        "state": "TX",
        "document": "General Appropriations Act for the 2026-27 Biennium (SB 1, 89th Legislature), Recapitulation pages for Articles I-VIII and X, as printed by the Legislative Budget Board",
        "short_doc": "LBB per-article Recapitulation pages in SB 1",
        "url": URL,
        "kind": "official_printed",
        "note": (
            "Same PDF the parser reads, but parse_tx.py reads only agency bill patterns (Method of Financing, strategies, "
            "Grand Total); these are LBB's printed Recapitulation rows, which it never reads. Each per-agency recap figure "
            "is gross of interagency contracts; LBB subtracts them once per article on its 'Less Interagency Contracts' line "
            "(" + "; ".join(f"Art. {a} {v[0]:,} + {v[1]:,}" for a, v in iac_note.items()) + "), so all- and other-funds "
            "checks add back the interagency share netted from each agency. 'oth' = GR-Dedicated page + Other Funds page. "
            "Article IX prints zero in every fund on the All Articles recap and has no per-article recap. The extractor "
            "checks its own read: rows add to every printed subtotal, subtotals less interagency contracts add to each "
            "article TOTAL, the four fund pages add to All Funds row by row, and article totals add to the Recapitulation - "
            "All Articles totals for SB 1."
        ),
        "tol_usd": 2,
        "basis": {"all": ["chart", "excluded"], "gf": ["chart"], "fed": ["chart"], "oth": ["chart", "excluded"]},
        "rows": rows,
        "exempt": [],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(bm, indent=1, ensure_ascii=False) + "\n")
    print(f"  agency TX: {len(rows)} recap rows -> {OUT.relative_to(GIZMO_DIR)}")


if __name__ == "__main__":
    main()
