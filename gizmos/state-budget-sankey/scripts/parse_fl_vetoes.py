"""Florida FY 2026-27 line-item vetoes from EDR's Fiscal Analysis in Brief 2026.

Source: Florida Office of Economic and Demographic Research, "Fiscal Analysis in Brief,
2026 Legislative Sessions", section "Fiscal Year 2026-27 Vetoed Appropriations"
(pp. 27-49), downloaded to pipeline/raw/fl_edr_fiscal_analysis_in_brief_2026.pdf and
converted with `pdftotext -layout`.

Each row is keyed by its GAA line number (the Specific Appropriation, e.g. "16 A"),
with General Revenue and Trust Funds columns. Rows keyed "Section NNN" are back-of-bill
items outside Sections 1-7; the gizmo covers Sections 1-7 only, so they are returned
separately and not applied.

The column a lone number belongs to is decided by where it ends on the line, compared
with where the "Revenue" and "Funds" header words end on that page.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from common import RAW_DIR

EDR_TXT = RAW_DIR / "fl_edr_fiscal_analysis_in_brief_2026.txt"
PAGE_TITLE = "Fiscal Year 2026-27 Vetoed Appropriations"
NUM_RE = re.compile(r"\d{1,3}(?:,\d{3})+|\d+")
# "16 A College of ..." / "22 A     Orange ..." (suffix letter one space after the number)
# or "17    Florida State ..." (no suffix, 2+ spaces).
ROW_RE = re.compile(r"^\s{0,6}(\d{1,4})(?: ([A-Z]) +| +)(\S.*)$")
# Amount columns are separated from the title and each other by 2+ spaces.
TAIL_RE = re.compile(r"(?:\s{2,}\d{1,3}(?:,\d{3})*)+\s*$")
SECTION_ROW_RE = re.compile(r"^\s{0,4}Section\s+(\S.*)$")


@dataclass
class Veto:
    spec_id: str  # e.g. "16A" or "Sec 261"
    title: str
    general_revenue: float
    trust_funds: float

    @property
    def total(self) -> float:
        return self.general_revenue + self.trust_funds


def _amounts(line: str, gr_end: int, tf_end: int) -> tuple[float, float, float] | None:
    """Return (gr, tf, total) from the numbers at the right of a row, or None."""
    mt = TAIL_RE.search(line)
    if not mt:
        return None
    tail = [(float(m.group(0).replace(",", "")), mt.start() + m.end()) for m in NUM_RE.finditer(mt.group(0))]
    if len(tail) == 3:
        return tail[0][0], tail[1][0], tail[2][0]
    if len(tail) == 2:
        (v, end), (tot, _) = tail
        if abs(v - tot) > 0.5:
            raise ValueError(f"EDR veto row does not add up: {line.strip()}")
        if abs(end - gr_end) <= abs(end - tf_end):
            return v, 0.0, tot
        return 0.0, v, tot
    return None


def parse_fl_vetoes() -> tuple[list[Veto], list[Veto], dict[str, float]]:
    """Return (section_1_7_vetoes, back_of_bill_vetoes, printed_grand_total)."""
    lines = EDR_TXT.read_text().splitlines()
    starts = [i for i, l in enumerate(lines) if l.strip() == PAGE_TITLE]
    if not starts:
        raise RuntimeError("EDR veto list not found")
    in_sections: list[Veto] = []
    back_of_bill: list[Veto] = []
    grand: dict[str, float] = {}

    for n, st in enumerate(starts):
        stop = starts[n + 1] if n + 1 < len(starts) else min(len(lines), st + 80)
        hdr = next(i for i in range(st, stop) if re.match(r"^\s*Number\b", lines[i]))
        gr_end = lines[hdr].index("Revenue") + len("Revenue")
        tf_end = lines[hdr].index("Funds") + len("Funds")
        cur: Veto | None = None
        for raw in lines[hdr + 1 : stop]:
            if raw.startswith("Fiscal Analysis in Brief"):
                break
            s = raw.strip()
            if not s:
                continue
            if s.startswith("Grand Total"):
                gr, tf, tot = _amounts(raw, gr_end, tf_end)
                grand = {"general_revenue": gr, "trust_funds": tf, "total": tot}
                break
            if s.startswith("Subtotal"):
                continue
            m = ROW_RE.match(raw)
            ms = SECTION_ROW_RE.match(raw)
            amts = _amounts(raw, gr_end, tf_end) if (m or ms) else None
            if m and amts:
                spec = f"{m.group(1)}{m.group(2) or ''}"
                cur = Veto(spec, m.group(3), amts[0], amts[1])
                in_sections.append(cur)
                continue
            if ms and amts:
                ttl = ms.group(1)
                mnum = re.match(r"(\d{1,3})\s+(.*)$", ttl)
                # "Section 8 Department of ..." carries the number inline; "Section Debt ..." puts it on the next line.
                cur = Veto(f"Sec {mnum.group(1)}" if mnum else "Sec", mnum.group(2) if mnum else ttl, amts[0], amts[1])
                back_of_bill.append(cur)
                continue
            if cur is not None and cur.spec_id == "Sec" and re.match(r"^\s*\d{3}\b", raw):
                cur.spec_id = f"Sec {s.split()[0]}"
    if not grand:
        raise RuntimeError("EDR veto list grand total not found")
    # GAA Section 8 pay adjustments are funded inside Sections 1-7 (Section 8(b) names the
    # Specific Appropriation, e.g. "funds are provided in Specific Appropriation 2153 in the
    # amount of $91,564,540"), and EDR counts their vetoes in its Sections 1-7 total.
    # Re-key each Section 8 row to the Specific Appropriation the GAA text names for that amount.
    gaa = " ".join((RAW_DIR / "fl_hb5001e_enacted.txt").read_text().split())
    for v in [v for v in back_of_bill if v.spec_id == "Sec 8"]:
        amt = f"${v.total:,.0f}"
        m = re.search(r"Specific Appropriation (\d+[A-Z]?) in the amount of " + re.escape(amt), gaa)
        if not m:
            raise RuntimeError(f"No Specific Appropriation found for Section 8 veto {v.title} {amt}")
        back_of_bill.remove(v)
        in_sections.append(Veto(m.group(1), f"{v.title} (GAA Section 8)", v.general_revenue, v.trust_funds))
    # The printed Grand Total covers both groups; the parse must reproduce it to the dollar.
    for key, attr in (("general_revenue", "general_revenue"), ("trust_funds", "trust_funds")):
        got = sum(getattr(v, attr) for v in in_sections + back_of_bill)
        if abs(got - grand[key]) > 0.5:
            raise RuntimeError(f"EDR veto parse {key}: {got:,.0f} vs printed Grand Total {grand[key]:,.0f}")
    return in_sections, back_of_bill, grand


if __name__ == "__main__":
    a, b, g = parse_fl_vetoes()
    print(f"Sections 1-7: {len(a)} rows, GR {sum(v.general_revenue for v in a):,.0f}, TF {sum(v.trust_funds for v in a):,.0f}, total {sum(v.total for v in a):,.0f}")
    print(f"Back of bill: {len(b)} rows, total {sum(v.total for v in b):,.0f}")
    print("Grand total", g)
