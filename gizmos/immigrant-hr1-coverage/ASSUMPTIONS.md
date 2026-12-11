# Assumptions and changelog

Every number on the page comes from `pipeline/inputs/*.csv` or the constants block in
`src/config/immigrantCoverage.ts`. Entries marked PENDING wait on the authors (see `QUESTIONS_FOR_AUTHORS.md`;
question numbers in brackets, as renumbered 2026-12-01 when the doc was cut to technical questions). Newest first.

## 2026-12-01 (later still) — Harrison's four cuts, made on Joe's word ("Yes, all four")

- State-responses bar cut: its shares divided by the state figures' sum (~629,000), which runs above the national
  estimate. The headline now counts states (ten acted, six pay for replacement coverage, two standing programs, two
  running out by mid-2027). The table of the ten states stays.
- Five-option delivery table cut to one sentence in the managed-care section (it repeated the paper's Figure 3).
- County view cut from the map: it failed 3 of its 4 pre-registered checks. The model, PREREG.md and VALIDATION.md
  stay in `pipeline/county/`; stage 09 now writes to the gitignored `pipeline/county/output/published/`, and the five
  county files are gone from `public/data/immigrant-hr1-coverage/`.
- Immigration section folded into Choice 1 (the fix is the same: automatic enrollment with notice, an easy opt-out
  and a helpline).

## 2026-12-01 (later) — the authors' companion workbook and Harrison's answers

Harrison sent the companion workbook ("Immigrant Coverage White Paper.xlsx", 17A, Nov 13, 2026; marked confidential, so it
lives in gitignored `pipeline/raw/authors/` and `pipeline/build_from_workbook.py` writes its numbers into
`inputs/state_counts.csv`) and answered questions 1 to 3.

- State figures now come straight from the workbook's State counts tab: reported states use the calibration point,
  others the midpoint of the two models. Most changes are the Figure 2 tiles' rounding (e.g. NJ 10,000 → 10,399, TX
  49,000 → 49,140). Harrison's overrides: **IL 9,300** (was 8,900), **NM 2,350** (was 2,400); MA 2,500, AZ 29,000 and
  CT 3,200 unchanged. NC unresolved (29,000 shown, published range 14,000 to 29,000); VT needs a dated source. New
  total 628,521.
- Every state now carries both models' figures (`model_a`, `model_b`) and a range: the published low and high for
  reported states, the two models' min and max for the rest. The map tooltip and the coverage calculator show them.
- National figure: **520,000 to 560,000** (Harrison: keep reported counts on the map and fix the text). The lead, map
  footnote, state-responses footnote and methodology now say so, and that the state figures add up to more because
  CA, FL, NC and AZ report well above the models. Map headline restated as FL + CA ≈ two-thirds of what states
  reported (325,000 of 484,000), which is what the paper's two-thirds measures.
- Models (methodology): A = share of noncitizens with public coverage, ACS 2024 (B27020); B = share of ORR population
  served FY2022-23 plus Ukrainian parolees; both calibrated to 22 reporting states, excluding CA and FL. Neither
  removes children, pregnant women or green card holders; totals read as mostly adults. Settles [2] and [3].
- Cost: the workbook matches our MACPAC rebuild exactly except **NC and VT**, which it prices from KFF CY2024 expansion
  adults trended 3 years (NC $588, VT $661; were $642 other-adult and $820 national fallback). Adopted. Non-expansion
  states use MACPAC other adults, as we did. Settles [5].
- Coverage calculator gains a typed share who enroll (his calculator has one; his second test case uses 80%).
- Tests: his five cases (two coverage, three charge) are in `test/ihc-compute.test.ts`; all pass, including
  $54,992,002 to the dollar.
- County model rerun from stage 07 on the new totals: verdicts unchanged (A pass, B not evaluable, C 72.6% < 75%,
  D 67%), default view stays states.
- Harrison's proposed cuts (the state-responses bar, the delivery table, the county view, folding the immigration
  section into Choice 1) were addressed to Sarah and Zack; logged here, not acted on without Joe's word.

## 2026-12-01 — fidelity to Harrison's two calculators (Joe: pull his into ours, keep our improvements)

Harrison shared the authors' own calculators (claude.ai artifacts in the 17A org, read in Joe's browser; both footers say
"DRAFT, not for distribution"). Their cost arithmetic already matched ours exactly ($800 x 12 x 5,000 = $48.0M; year two
$840 at 5%; $98.4M over two years). Changes:

- Automatic-enrollment take-up: 90% placeholder → **100%** (his caption: "Automatic enrollment keeps this close to
  100%"). Settles [4] unless the authors say otherwise.
- Administrative cost: 5% placeholder → **0%, reader fills in** (his caption: "Not estimated in the paper"). Settles [6].
- Years of funding: 1–3 → **1–5**, default 2; note quotes the paper's reason ("limited likelihood of any federal legislative reversal ... before 2029").
- Monthly cost quick picks from his presets: $490 lowest state, $544 California, $800 median, $1,340 highest state.
- Year-by-year table with a tab-separated "Copy table".
- Premiums: the **line is now his Massachusetts curve** (Finkelstein, Hendren and Shepard; NBER WP 23668 Fig. 10:
  $0/$39/$77/$116 → 94/70/50/36% at 150% FPL, FY2011; 2.9/5.7/8.5% of 2011 one-person income $10,890), read at the
  reader's income (2026 HHS guidelines, 91 FR 1797, verified against the Federal Register; AK/HI by state), shown
  relative to $0, straight lines, last segment extended past 8.5% (dashed). Tests reproduce his worked example ($30 at
  100% FPL, one person → 75.1% enrolled, 20% drop, $66.50 cap).
- Kept the paper's Figure 5 band behind the line. "Fewest"/"most leave" now take the outer edge of band and curve together.
  **Open:** the two disagree. At 100% FPL the curve runs along the band's top (93/83/68/44% stay at $10/$25/$50/$100
  against 80–92/60–85/45–72/20–50); at 138% FPL it sits above the band; at 50% FPL it falls to 4% at $100. Which one
  leads is the authors' call (added to [8]).
- Medicaid 5% cap marker and readout (42 CFR 447.56(f)); no premiums at or below 150% FPL (42 CFR 447.55); framed as a
  benchmark, since a state-funded program is not bound.
- Reverse readout: largest charge that keeps the drop under 5/10/20/25% on the curve.
- Methodology now names his sources: CBO Feb 2026 Medicaid baseline and CMS OACT June 2026 projections (trend), California
  LAO 2026-27 spending plan ($544), Agafiev Macambira et al., AER 2026 (Louisiana managed care study).

## 2026-12-01 — reproduced from public sources (Joe: reproduce before asking)

### State counts (`state_counts.csv`: new `counts_what`, `public_check`, `public_source` columns)
- 18 of the 24 reported Figure 2 figures match a public state source. What they count varies: projected (MI, NV, PA,
  VA, KS, TN), disenrolled (NJ 10,399 of 23,633 notified; MD 4,500), identified (FL), lost access (AK).
- Florida's ~177,000 is DCF's pool "identified as potentially affected," not disenrollments. DCF says children, LPRs
  and Cuban/Haitian entrants keep eligibility, yet the figure sits far above every other state. Read as an upper
  bound. I am uncertain how much of it is people who keep eligibility.
- California (~148,000), Oregon (~7,000) and New Mexico (~2,350) count people whose coverage the state continues.
- Mismatches for the authors: Vermont (paper 550 = 2025 projection; ~235 reported in Oct 2026); Massachusetts
  (2,500 = early estimate; MLRI, the Fig. 6 source, says ~7,300 notified); Illinois (no source gives 8,900:
  8,500 HFS, 9,300 Get Covered Illinois, ~10,000 earlier); Arizona (sources run 22,700 to 29,000); North Carolina
  (29,000 appears only in KFF Health News, not in NCDHHS releases); New Mexico (Fig. 6 cites the HB 4 fiscal report,
  which implies ~14,900, not 2,350).
- KFF Health News (2026-09-30) has no state table, only six figures in text, and its "281,000 from nine states and
  DC" does not reconcile with them.
- New York: no published count. NYC Health Dept (2026-10-01) says affected refugees and asylees stay insured under
  state law. ~725,000 Essential Plan enrollees are lawfully present immigrants (Fiscal Policy Institute, Feb 2026).

### ICHIA (`ichia_states.csv`, new)
- KFF state indicator (Jan 2026), matching KFF's 2026-08-14 brief: 30 states both, 8 children only, 2 pregnant
  only, 11 neither. The paper's "11 states" are KFF's 11 with neither option; the NPR story it cites corrected its
  headline and names only Arizona. Cite KFF.

### Premiums (`premium_curve.csv`, studies now `verified_against_source = yes`)
- Dague 2014 confirmed: −12 percentage points in 12-month retention among NEW Wisconsin enrollees; $10→$29 adds no
  further loss. McIntyre, Shepard and Layton 2024 confirmed: −14% over a year among existing enrollees, attributable
  to nonpayment terminations (the paper's "entirely because people stopped paying" is slightly strong).
  Finkelstein, Hendren and Shepard 2019 confirmed: 94%→70% at $39, ~25% relative per $40, but it measures take-up.
- The band is kept as the authors drew it. For the authors: the $10 high end (92%) sits above every study, the $25
  low end (60%) below them, and the $100 low end (20%) has no study behind it (chaining FHS gives ~46%).
- Adverse selection is now sourced: `leaverCostRatioAdverse` 0.57 = FHS Table 2, marginal enrollee $208/month vs.
  $364 average near a $36 premium. Premium-collection cost: no study quantifies it; default stays $0.

### State budgets (`state_budgets.csv`, `build_budget.py`, added later on 2026-12-01)
- NASBO State Expenditure Report 2025, actual SFY 2024, as republished by KFF ("Total State Expenditures by Fund").
  NASBO's own tables need a paid account. "State funds" = general fund + other state funds + bonds (no federal
  money), since replacement coverage is state-paid. California: $303.2B state funds of $452.7B total.
- The calculator now states cost as a share of the state's own Medicaid spending and of all state-funded spending.

### Green card backlog (calculator note)
- KFF 2026-10-15: 275,737 refugee and asylee I-485s pending (June 30, 2026); completions down ~90% (refugees) and
  ~85% (asylees) in the first three quarters of FY2026; processing 13.3 and 19.9 months.

## 2026-11-30 — first draft, from the WIP paper (November 2026)

### People who lost federal Medicaid (`state_counts.csv`)
- Transcribed from Figure 2's tile labels, which are rounded ("11k"). 24 outlined states are reported counts; the
  rest are the midpoint of two 17A proxy models. Check: the 24 reported values sum to 483,530; the paper says
  "about 484,000."
- Ranges only where the paper states them: TX 39,000–59,000, NY 24,000–69,500, MA ~2,500–~7,300,
  AZ 28,000–29,000. PENDING the companion table [8].
- What each reported count counts (identified, notified, disenrolled, projected) is unknown. PENDING [1].
- Illinois: Figure 2 shows 8.9k; Figure 6 says ~9,300. Draft uses 8,900. PENDING.
- Figure 2's 51 values sum to about 628,000, above the models' 521,000–559,000 national range, mainly because
  Florida's reported 177,000 exceeds its modeled figure. "Two-thirds in Florida and California" is true of the
  reported total (325,000 of 483,530), not of the Figure 2 total. Page copy must say which. PENDING [3].

### Monthly cost per person (`pmpm_by_state.csv`, `build_pmpm.py`)
- MACPAC MACStats Exhibit 22, FY 2023, expansion adults ("new adult group"), full-benefit enrollees; trended
  4 years at 5% (4.4% low, 6.7% high). Reproduces the paper: national $8,099 → $820/month; median expansion
  state $809 (paper: ~$800); range $488–$1,342 (paper: ~$490–$1,340).
- The four-year trend period is inferred: it is the one that reproduces the paper's published range.
- Non-expansion states (AL, FL, GA, KS, MS, NC, SC, TN, TX, WI, WY in FY 2023) use MACPAC's "other adult"
  full-benefit figure. This puts Florida at $346/month. PENDING [5].
- Texas reports a $67,810 "new adult" figure for a very small group; treated as non-expansion.
- Vermont's row is suppressed in the exhibit; uses the national figure.

### Enrollment (calculator constants)
- Reapply take-up 56%: New Jersey, where 44% of people sent a records-review letter did not respond.
- Automatic-enrollment take-up: PLACEHOLDER 90%, no source. PENDING [4]. (Superseded 2026-12-01: 100%.)
- Administrative cost: PLACEHOLDER 5% of benefit cost, no source. PENDING [6]. (Superseded 2026-12-01: 0%, reader fills in. Superseded 2026-12-09: 3%, Sarah.)
- Share leaving per year 0%; cost adjustment off; provider rate 100%; retro months 0. Share leaving PENDING [7]; the other three are design defaults, not questions.

### Premiums (`premium_curve.csv`)
- Band from Figure 5: $10 → 80–92% still enrolled after 12 months, $25 → 60–85%, $50 → 45–72%,
  $100 → 20–50%. Mid line = arithmetic midpoint (matches the figure's plotted line). Linear between points.
  The paper's "$30 premium → 15% to 45% leave" is close to, not exactly, the linear interpolation (18%–43%).
  PENDING [8].
- Study points are the paper's characterizations, not yet checked against the studies. Dague's result is a
  12 percentage-point drop, plotted here as 88% retained, which assumes full retention at $0.

### State responses (`responses.csv`)
- Figure 6 as of November 13, 2026, coded into response and funding-horizon categories. PENDING [9].

## 2026-12-09 — Sarah Esty's pre-publish edits

- Map headline in Sarah's words: "Florida and California account for about two-thirds of the people states have
  reported losing federal Medicaid. 45 of 51 states have fewer than 15,000 affected immigrants." Checked against
  states.json: FL 177,000 + CA 148,000 = 325,000 of 484,331 reported (67%); 45 of 51 states under 15,000 (the count
  is computed live, not typed).
- Administrative cost: 0% → **3% of coverage cost** (Sarah: "a default admin % of 3% or 4% (b/c 0% is unrealistic)").
  3% is the low end of her range; the field note gives the 3%-4% range. Harrison's fidelity test now sets admin to 0
  explicitly, since his calculator has no admin line.
- Per-tool links for the authors' PDF (Joe: we own them, not Harrison): stable anchors `#map`, `#state-responses`,
  `#coverage-needs`, `#affordability`, `#choices` (IHC_ANCHORS), a "Link to this tool" button on each card that copies
  the clean public address, the same ids on the prerendered page, and a load-time scroll that holds the tool in view
  while the embeds above it finish loading. The calculators' old "Copy link" (which carries the settings) is now
  "Copy link to these settings". A state can be preloaded with `?state=XX` before the anchor.

## 2026-12-11 — Go-live against the final paper (vF, 17 pages)

- Final paper hosted at `public/assets/immigrant-hr1-coverage/covering-refugees-and-asylees-after-hr1.pdf`; `IHC_PAPER_URL`
  and the header "Read the full paper" button point at it. Its six links (page 15) are the page plus the five
  IHC_ANCHORS, exactly.
- Checked against vF: 24 reported states sum to 484,331 (paper: "about 484,000"); FL 177,000, CA 148,000, NC 29,000,
  AZ 28,000-29,000; TX 39,000-59,000 and NY 24,000-69,500 modeled; national 521,000-559,000. All match states.json.
- vF says "about a dozen states had taken some action" (the draft said ten). Prose now quotes the dozen; the chart's
  count of ten is the states in the paper's Figure 6 table and now says so. "Pregnant women" follows vF's "pregnant people".
- Draft banner removed.
