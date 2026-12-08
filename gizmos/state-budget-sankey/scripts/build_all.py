"""Build all verified state budget JSONs, catalog index.json, and prose context.json."""
from __future__ import annotations

import datetime as dt
import json

from common import OUT_DIR, write_state_json
from explain.compose import compose
from build_one import run_agency_extractor
from parse_fl import parse_fl
from parse_ga import parse_ga
from parse_oh import parse_oh
from parse_tx import parse_tx
from parse_va import parse_va
from parse_wi import parse_wi


def fmt_billions(v: float) -> str:
    """Same rounding as fmtDollars in src/config/stateBudgetSankey.ts, so prose and chart agree."""
    a = abs(v)
    if a >= 1e9:
        return f"${v / 1e9:.{1 if a >= 1e11 else 2}f}B"
    if a >= 1e6:
        return f"${v / 1e6:.{0 if a >= 1e8 else 1}f}M"
    return f"${v:,.0f}"


def fmt_pct(part: float, whole: float) -> str:
    return f"{round((part / whole) * 100)}%"


def main() -> None:
    # Priority order: 2027 new-gov biennial -> 2027 new-gov annual -> 2026 transition biennial
    builders = [parse_oh, parse_tx, parse_wi, parse_ga, parse_fl, parse_va]
    index_states = []
    by_abbr = {}

    for fn in builders:
        payload = fn()
        abbr = payload["meta"]["abbr"]
        write_state_json(abbr, payload)
        compose(abbr, payload)
        run_agency_extractor(abbr)
        meta_entry = {k: v for k, v in payload["meta"].items() if k != "notes"}
        index_states.append(meta_entry)
        by_abbr[abbr] = payload

    index_obj = {
        "generated_at": dt.date.today().isoformat(),
        "states": index_states,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "index.json").write_text(json.dumps(index_obj, indent=2))

    total_lines = sum(s["line_item_count"] for s in index_states)
    total_depts = sum(s["dept_count"] for s in index_states)
    biennial_count = sum(1 for s in index_states if s["cycle"] == "biennial")
    annual_count = sum(1 for s in index_states if s["cycle"] == "annual")
    new_2027_count = sum(1 for s in index_states if s["transition_status"].startswith("new_gov_2027"))
    post_veto_count = sum(1 for s in index_states if s["enactment_status"] == "enacted_post_veto")
    if post_veto_count != len(index_states):
        raise RuntimeError("Every state should be shown after vetoes; the prose says so.")

    oh = by_abbr["OH"]
    tx = by_abbr["TX"]
    va = by_abbr["VA"]
    ga = by_abbr["GA"]
    fl = by_abbr["FL"]
    wi = by_abbr["WI"]

    oh_mcd = next(d for d in oh["departments"] if "Medicaid" in d["name"])
    tx_dot = next(d for d in tx["departments"] if "Department of Transportation" in d["name"])
    tx_tea = next(d for d in tx["departments"] if "Texas Education Agency" in d["name"])
    tx_hhsc = next(d for d in tx["departments"] if "Health and Human Services Commission" in d["name"])

    # Ohio Medicaid tokens, read from named ALIs so the prose cannot drift from the zoom view.
    oh_mcd_lines = {ln["id"]: ln for p in oh_mcd["programs"] for ln in p["lines"]}
    oh_mcd_grf = next(p for p in oh_mcd["programs"] if p["id"].endswith("-grf"))
    oh_hff = oh_mcd_lines["MCD-651656"]
    if "Franchise" not in oh_hff["name"] and "Hospital" not in oh_hff["name"]:
        raise RuntimeError(f"MCD-651656 is no longer the hospital franchise fee line: {oh_hff['name']}")
    oh_mcd_dpf = next(p for p in oh_mcd["programs"] if p["id"].endswith("-dpf"))
    if max(oh_mcd_dpf["lines"], key=lambda ln: ln["all_funds"])["id"] != "MCD-651656":
        raise RuntimeError("Prose calls the hospital franchise fee ODM's largest dedicated-fund line; it no longer is")
    if abs(oh_mcd_dpf["all_funds"] - oh_mcd["other_funds"]) > 1:
        raise RuntimeError("Prose says ODM's dedicated funds are its whole non-GRF, non-federal share; recheck")

    context = {
        "state_count": len(index_states),
        "biennial_count": biennial_count,
        "annual_count": annual_count,
        "new_2027_count": new_2027_count,
        "post_veto_count": post_veto_count,
        "total_line_items": f"{total_lines:,}",
        "total_depts": f"{total_depts:,}",
        "oh_all": fmt_billions(oh["meta"]["total_all_funds"]),
        "oh_gross": fmt_billions(oh["meta"]["gross_bill_total"]),
        "oh_gf": fmt_billions(oh["meta"]["total_general_fund"]),
        "oh_gf_pct": fmt_pct(oh["meta"]["total_general_fund"], oh["meta"]["total_all_funds"]),
        "oh_fed": fmt_billions(oh["meta"]["total_federal_funds"]),
        "oh_lines": f"{oh['meta']['line_item_count']:,}",
        "oh_medicaid_all": fmt_billions(oh_mcd["all_funds"]),
        "oh_medicaid_gf": fmt_billions(oh_mcd["general_fund"]),
        "oh_medicaid_fed": fmt_billions(oh_mcd["federal_funds"]),
        "oh_medicaid_other": fmt_billions(oh_mcd["other_funds"]),
        "oh_hff": fmt_billions(oh_hff["all_funds"]),
        "oh_grf_fed": fmt_billions(oh_mcd_lines["MCD-651525"]["federal_funds"]),
        "oh_mcd_grf": fmt_billions(oh_mcd_grf["all_funds"]),
        "oh_odot": fmt_billions(next(d for d in oh["departments"] if d["id"] == "oh-dot")["all_funds"]),
        "tx_all": fmt_billions(tx["meta"]["total_all_funds"]),
        "tx_gf": fmt_billions(tx["meta"]["total_general_fund"]),
        "tx_gf_pct": fmt_pct(tx["meta"]["total_general_fund"], tx["meta"]["total_all_funds"]),
        "tx_dot_all": fmt_billions(tx_dot["all_funds"]),
        "tx_dot_gf": fmt_billions(tx_dot["general_fund"]),
        "tx_tea_all": fmt_billions(tx_tea["all_funds"]),
        "tx_tea_gf": fmt_billions(tx_tea["general_fund"]),
        "tx_hhsc_all": fmt_billions(tx_hhsc["all_funds"]),
        "va_all": fmt_billions(va["meta"]["total_all_funds"]),
        "va_gf_pct": fmt_pct(va["meta"]["total_general_fund"], va["meta"]["total_all_funds"]),
        "ga_all": fmt_billions(ga["meta"]["total_all_funds"]),
        "ga_gf_pct": fmt_pct(ga["meta"]["total_general_fund"], ga["meta"]["total_all_funds"]),
        "fl_all": fmt_billions(fl["meta"]["total_all_funds"]),
        "fl_gf_pct": fmt_pct(fl["meta"]["total_general_fund"], fl["meta"]["total_all_funds"]),
        "wi_all": fmt_billions(wi["meta"]["total_all_funds"]),
        "wi_gf_pct": fmt_pct(wi["meta"]["total_general_fund"], wi["meta"]["total_all_funds"]),
    }
    (OUT_DIR / "context.json").write_text(json.dumps(context, indent=2))
    print(f"Built {len(index_states)} states ({biennial_count} biennial, {annual_count} annual), {total_depts} depts, {total_lines:,} line items.")


if __name__ == "__main__":
    main()
