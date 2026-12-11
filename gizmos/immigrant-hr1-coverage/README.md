# Covering refugees and asylees after H.R. 1 (source)

DRAFT. Source materials for [the gizmo](../../src/content/immigrant-hr1-coverage.ts): two calculators for states
weighing state-funded replacement coverage for the lawfully present immigrants who lost federal Medicaid on
October 1, 2026, plus a chart and table of what states have done and a state map.

The analysis belongs to Sarah Esty, Zack Wortman and Harrison Phelps (17A), from their white paper "Covering
refugees and asylees after H.R. 1" (WIP, November 2026). Joe built the gizmo. Nothing goes live without the
authors' sign-off and Joe's explicit OK.

## Layout

- `pipeline/inputs/*.csv` — every number the page uses, one row per fact, each with its source and date. These
  are the files to edit when the authors send updates. See `ASSUMPTIONS.md` for what changed and why.
  - `state_counts.csv` — people who lost federal Medicaid, by state (Figure 2 of the WIP paper).
  - `pmpm_by_state.csv` — monthly cost per person, rebuilt by `pipeline/build_pmpm.py` from MACPAC Exhibit 22.
  - `premium_curve.csv` — enrollment retention by monthly premium (Figure 5) plus the three studies behind it.
  - `responses.csv` — what each state has done (Figure 6, as of November 13, 2026).
- `pipeline/build_pmpm.py` — rebuilds the cost benchmark; reproduces the paper's $8,099 national figure,
  ~$800 median and ~$490–$1,340 range.
- `pipeline/build_data.py` — turns the CSVs (plus MACPAC Exhibit 16, each state's own Medicaid spending) into
  `public/data/immigrant-hr1-coverage/*.json`.
- `pipeline/county/` — the county estimation model and its pre-registered validation (`PREREG.md`,
  `VALIDATION.md`).
- `QUESTIONS_FOR_AUTHORS.md` — open questions for the authors (mirror of the shared Claude Doc).

## Rebuild

`pipeline/raw/` is gitignored. Fetch the two MACPAC exhibits first (both download with plain curl):

```bash
cd gizmos/immigrant-hr1-coverage/pipeline && mkdir -p raw
curl -sSA "Mozilla/5.0" -o raw/macpac_exhibit22_fy2023.pdf "https://www.macpac.gov/wp-content/uploads/2026/01/EXHIBIT-22.-Medicaid-Benefit-Spending-Per-Full-Year-Equivalent-FYE-Enrollee-by-State-and-Eligibility-Group-FY-2023.pdf"
curl -sSA "Mozilla/5.0" -o raw/macpac_exhibit16_fy2024.pdf "https://www.macpac.gov/wp-content/uploads/2026/01/EXHIBIT-16.-Medicaid-Spending-by-State-Category-and-Source-of-Funds-FY-2024.pdf"
pdftotext -layout raw/macpac_exhibit22_fy2023.pdf raw/macpac_exhibit22_fy2023.txt
pdftotext -layout raw/macpac_exhibit16_fy2024.pdf raw/macpac_exhibit16_fy2024.txt
cd -
```

Then:

```bash
python3 gizmos/immigrant-hr1-coverage/pipeline/build_pmpm.py
python3 gizmos/immigrant-hr1-coverage/pipeline/build_data.py
npm test
```

## Authors' review preview

Private claude.ai artifact (Joe shares it): https://claude.ai/artifact/4Qw7LZZzJJHQqXpNEHtNbt

Rebuild after changes:

```bash
PREVIEW_OUT=<scratch dir> npx vite build --config gizmos/immigrant-hr1-coverage/preview/vite.config.ts
```

Copy `public/data/immigrant-hr1-coverage/{states,premium_curve,geo-states}.json` into `<scratch dir>/data/`, write
the page fragment (title, stylesheet, `#root`, module script; no html/head/body), and republish to the same URL. The publish refuses
literal U+FFFD characters, which the markdown parser's bundle contains; write them as the `\uFFFD` escape.
