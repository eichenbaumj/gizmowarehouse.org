# Budget Sankey for New Governors (state budget Sankey; was "Where the State's Money Goes")

Source pipeline and checks for [the gizmo](../../src/content/state-budget-sankey.ts). Six enacted state budgets, each shown after the governor's vetoes, traced from fund source to policy area, agency, program, and line item.

| State | Cycle | Period | Bill | Transition | Net all funds | General fund | Lines | Source |
|---|---|---|---|---|---:|---:|---:|---|
| Ohio | Biennial | FY 2026-2027 | HB 96 (136th GA) | New governor Jan 2027 (party flip) | $172.35B | $60.56B | 1,142 | [Ohio Legislative Service Commission](https://www.lsc.ohio.gov/budget/136/main-operating-budget) |
| Texas | Biennial | FY 2026-2027 | SB 1 (89th Leg., 2026-27 GAA) | New governor Jan 2027 (party flip) | $338.17B | $149.79B | 1,152 | [Texas Legislative Budget Board](https://www.lbb.texas.gov/Documents/GAA/General_Appropriations_Act_2026_2027.pdf) |
| Wisconsin | Biennial | FY 2025-26 to FY 2026-27 | 2025 Wisconsin Act 15 (SB 45) | New governor Jan 2027 (open seat) | $108.16B | $45.69B | 1,356 | [Wisconsin Legislature](https://docs.legis.wisconsin.gov/2025/related/acts/15) |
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

`benchmarks.json` holds every state-level figure the data must reproduce, each with its document, a locator, a dollar tolerance, and a kind: `official_printed` (a total printed in a document the parser does not read), `derived_from_official` (arithmetic on printed totals, shown in the locator), `parse_completeness` (a total in the same file the parser reads, or a pin on the current value, which catches regressions but is not independent), or `lower_bound`. Texas is checked by article against the LBB recap for all funds, General Revenue, and federal. Wisconsin matches LFB Table 1 less the $2.6M Program Supplements item LFB's own footnote says was left out of the Chapter 20 schedule (the rest of the old $7.9M gap was a parse error on partially vetoed lines, fixed 2026-12-08). `verify_budgets.py` also checks the hierarchy sums and Texas line names, and that every dollar figure in a state's notes is one of its headline totals, a `note_figures` value, or a cited figure, with no signed or raw-dollar formats. `npm test` runs it.

### Agency checks

Every department in every state (641 of 641, no exemptions) is checked against an official per-agency figure, in `benchmarks_agency/<st>.json`, written by `scripts/agency_checks/<st>.py`. Each extractor reads the printed figures itself (never a parser, never the state JSON except for the name-to-id crosswalk) and fails loudly if the document's own rows don't add to its printed totals.

| State | Per-agency source | Funds checked | Kind |
|---|---|---|---|
| Ohio | Am. Sub. H.B. 96 as enrolled, each agency's "TOTAL ALL BUDGET FUND GROUPS" (the parser reads LSC's workbook) | all, GRF, federal | official_printed (Medicaid row derived: GRF less the federal share of 651525 the Act prints) |
| Texas | SB 1 per-article Recapitulation pages, all five fund pages | all, GR, federal, other | official_printed |
| Wisconsin | LFB Summary of Provisions, Tables 2 and 7 and each agency's Budget Summary | all, GPR, federal, other | official_printed |
| Georgia | OPB Budget in Brief FY 2027 department financial summaries, asserted equal to HB 974's section headers less the vetoes | all, state general, federal, other | official_printed |
| Florida | HB 5001-E "TOTAL:" department blocks (the parser skips them), cross-checked to the bill's summary by department | all, GR | parse_completeness (same file) |
| Virginia | Chapter 1 (HB 30) "Total for" agency lines and fund sources (the parser reads DPB's workbook) | all, GF, federal, other | official_printed |

The chart nets out pass-throughs, interagency contracts and vetoes, so each department carries what was taken out of it (`dept["adj"]`: `excluded`, `vetoed`, `offsets`), and each benchmark file's `basis` says which of those to add back to reach the document's figure. `check_adjustments` requires the per-department amounts to sum to the state figures the notes quote. Rows that share a department are compared as a group. Moving money between two agencies, filing a line under the wrong agency, or inventing a line fails the check: `test/sbs.test.ts` does each of those to a copy of every state's data and requires verify to fail naming the agency.

Known limits: Georgia's Insurance Commissioner and its reinsurance program share one printed section total, so money moved between those two would not be caught. Florida's per-department totals come from the same bill file the parser reads.

### Click-to-explain

Clicking an agency, program or line (or the info button on a ledger row) shows one plain-English sentence summarized from official text, the official text itself, its source and page, and any abbreviations in the name spelled out. A line with no text of its own shows its program's, then its agency's, labeled "Part of ...". Nothing is written from scratch.

- `scripts/explain/<st>.py` pulls each quote from a file in `pipeline/raw/` (the Act, the legislative fiscal office, the budget office, agency plans, state statutes). `scripts/explain/compose.py` joins quotes to `explain_src/<st>.plain.json` (sentences keyed by quote hash) and writes `public/data/state-budget-sankey/explain/<st>.json`, which the page loads on first click.
- `explain_src/<st>.abbrev.json`: abbreviations with official expansions; `fix_case` terms are restored to capitals in names ("Fsp" to "FSP").
- `explain_src/<st>.withdrawn.json`: official text the independent review found does not describe the node it was attached to (shared program codes, division-only plan text). Those nodes fall back to their parent.
- `verify_budgets.py::check_explain` requires every node to exist, every sentence to carry no number its quote lacks (and no colon or em dash), every quote to appear word for word in its source when `pipeline/raw/` is present (`scripts/textnorm.py`, with a per-source hyphen mode), and coverage by dollars to stay above the floors in `explain_src/coverage_floors.json`.

Coverage (share of dollars in lines with their own text / with own, program or agency text / agencies with text): Ohio 100% / 100% / 98%; Texas 63% / 99% / 86%; Wisconsin 99.6% / 99.7% / 71%; Georgia 0% by design (its lines are fund sources; programs carry the purposes) / 98% / 75%; Florida 36% / 97% / 85%; Virginia 94% / 99% / 40%.

The Texas extractor and the Wisconsin name cleanup read `/usr/share/dict/words` (macOS) to tell soft hyphens from real compounds.

```bash
python3 gizmos/state-budget-sankey/scripts/build_all.py
python3 gizmos/state-budget-sankey/verify_budgets.py
```

Downloaded sources live in `pipeline/raw/` (gitignored) and are listed in `pipeline/SOURCES.json`.
