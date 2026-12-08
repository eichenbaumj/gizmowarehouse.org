# Where the State's Money Goes (state budget Sankey)

Source pipeline and checks for [the gizmo](../../src/content/state-budget-sankey.ts). Six enacted state budgets, each shown after the governor's vetoes, traced from fund source to policy area, agency, program, and line item.

| State | Cycle | Period | Bill | Transition | Net all funds | General fund | Lines | Source |
|---|---|---|---|---|---:|---:|---:|---|
| Ohio | Biennial | FY 2026-2027 | HB 96 (136th GA) | New governor Jan 2027 (party flip) | $172.35B | $60.56B | 1,142 | [Ohio Legislative Service Commission](https://www.lsc.ohio.gov/budget/136/main-operating-budget) |
| Texas | Biennial | FY 2026-2027 | SB 1 (89th Leg., 2026-27 GAA) | New governor Jan 2027 (party flip) | $338.17B | $149.79B | 1,152 | [Texas Legislative Budget Board](https://www.lbb.texas.gov/Documents/GAA/General_Appropriations_Act_2026_2027.pdf) |
| Wisconsin | Biennial | FY 2025-26 to FY 2026-27 | 2025 Wisconsin Act 15 (SB 45) | New governor Jan 2027 (open seat) | $108.16B | $45.69B | 1,355 | [Wisconsin Legislature](https://docs.legis.wisconsin.gov/2025/related/acts/15) |
| Georgia | Annual | FY 2027 | HB 974 (FY 2027 Appropriations Act) | New governor Jan 2027 (party flip) | $70.77B | $32.93B | 765 | [Georgia Office of Planning and Budget](https://opb.georgia.gov/budget-information/budget-documents/appropriations-bills) |
| Florida | Annual | FY 2026-2027 | HB 5001-E (FY 2026-27 GAA) | New governor Jan 2027 (open seat) | $113.80B | $51.79B | 3,486 | [Florida Legislature](https://www.flsenate.gov/Session/Bill/2026E/5001) |
| Virginia | Biennial | FY 2027-2028 | Chapter 1 (HB 30, 2026 Sp. Sess. I) | New governor Jan 2026 (2026-28 biennium) | $198.15B | $73.73B | 1,235 | [Virginia Dept. of Planning and Budget](https://dpb.virginia.gov/budget/budget.cfm) |

## How each total is built

Every state is shown net of money that is not state spending or would be counted twice, with the gross bill total and the amount excluded kept in each state's metadata (`gross_bill_total`, `excluded_passthroughs`). Each state's notes list what was excluded.

- **Ohio.** Local-option taxes the state collects and returns, other fiduciary accounts (tax refunds, payroll withholding), internal service billings and holding accounts, the Medicaid interagency pass-through (ALI 651655), and GO bond debt service that is appropriated once from agency GRF lines and again as Sinking Fund bond-retirement lines. Ohio books federal Medicaid reimbursement inside GRF line 651525; LSC's `ENGRFYearoverYear` sheet splits it, and the federal part is shown as Federal so Ohio's general fund means state money, as it does elsewhere. Ohio's middle level is the fund group, and the chart labels it that way.
- **Texas.** Interagency contracts and transfers, netted the way LBB nets them in its Recapitulation, including DIR's "- IAC" revolving accounts. SB 1 sets the Method of Financing per agency, so each strategy's fund split and its interagency share are prorated within the agency. Every Texas line also carries the amount printed in the bill (`bill_fy1`, `bill_fy2`, `bill_total`), which the ledger and CSV show beside the citation.
- **Wisconsin.** Internal-service program and segregated revenue (PR-S, SEG-S).
- **Georgia.** Intra-State Government Transfers (line 47). The Governor's 11 line-item vetoes, all Section 51 GO debt-service authorizations, are subtracted. His disregards of non-binding language leave appropriations unchanged and are not deducted.
- **Florida.** Sections 1-7 of the GAA. The Governor's June 29 line-item vetoes are subtracted at each Specific Appropriation from EDR's itemized list (`scripts/parse_fl_vetoes.py`); the parse reproduces EDR's printed veto Grand Total to the dollar, and taking mixed-line trust vetoes from state trust funds first reproduces Chart 8's state/federal split. Vetoed lines keep their enrolled amount as `bill_total`. Line-level federal money undercounts the bill's recap because some federal aid sits in state-named or mixed trust funds; the notes size the gap.
- **Virginia.** Chapter 1, Part 1 operating appropriations, less internal-service charges. Negative General Fund amounts inside lines ($24.4M) are set aside so every ribbon stays positive. Part 2 capital outlay is not included.

## Checks

`benchmarks.json` holds every figure the data must reproduce, each with its document, a locator, a dollar tolerance, and a kind: `official_printed` (a total printed in a document the parser does not read), `derived_from_official` (arithmetic on printed totals, shown in the locator), `parse_completeness` (a total in the same file the parser reads, or a pin on the current value, which catches regressions but is not independent), or `lower_bound`. Texas is checked by article against the LBB recap for all funds, General Revenue, and federal. Ohio has no outside all-funds total that I have found, so every Ohio check is parse-completeness against LSC's workbook. Wisconsin sits $7.9M below LFB Table 1 (untraced) and is pinned there. `verify_budgets.py` also checks the hierarchy sums and Texas line names, and that every dollar figure in a state's notes is one of its headline totals, a `note_figures` value, or a cited figure, with no signed or raw-dollar formats. `npm test` runs it.

```bash
python3 gizmos/state-budget-sankey/scripts/build_all.py
python3 gizmos/state-budget-sankey/verify_budgets.py
```

Downloaded sources live in `pipeline/raw/` (gitignored) and are listed in `pipeline/SOURCES.json`.
