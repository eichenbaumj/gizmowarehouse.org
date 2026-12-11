# County model

Where the people who lost federally funded Medicaid under H.R. 1 sec. 71109 likely live, by county. Modeled, because Census does not record refugee or asylee status. Method, gates and decision rule: `PREREG.md`. Results: `VALIDATION.md` (generated) with reading notes in `VALIDATION_NOTES.md`.

```bash
python run_all.py              # all stages, then pytest
python run_all.py --from 03    # after saving a new admin file or editing state_counts.csv
```

First run downloads about 1 GB (10 PUMS states, ACS tables via `CENSUS_API_KEY` in the repo-root `.env.local`) and takes about 5 minutes; reruns from 03 take under a minute. Needs pandas, pyarrow, scipy, geopandas, shapely 2.1+ (`coverage_simplify`), requests, and `pdftotext` on the path.

| Stage | Does |
|---|---|
| 01_fetch_pums | ACS 2020–24 PUMS persons in households with any noncitizen (reuses the Medicaid pipeline's zips read-only) |
| 02_fetch_acs_geo | B05005, B05006 by tract, PUMA, county, state; 2020 tract-to-PUMA file |
| 03_ingest_admin | ICHIA flags from `../inputs/ichia_states.csv` (checked against the saved KFF page); national refugee, asylum, green-card and parolee flows; county arrival truth; Washington's county split |
| 04_build_h | humanitarian share h by group and entry year, per specification |
| 05_build_puma_key | key mass by PUMA × specification × 81 weights |
| 06_puma_to_county | tract-based split factors, nesting tags, Connecticut join |
| 06b_fay_herriot | small-area smoothing, replicate and model-error draws, split to counties |
| 07_scale_to_states | county share × state total (`../inputs/state_counts.csv`), P10/P50/P90 |
| 08_validate | gates A–D, view decision, `VALIDATION.md` |
| 09_publish | `public/data/immigrant-hr1-coverage/county-*.json|csv|geojson`, `validation-summary.json` |

Missing sources and what to save where: `raw/manual/README.md`. Everything in a pre-registered threshold lives in `config.py` and is tested against `PREREG.md`. Rerun with the 2021–25 vintage by changing the vintage block at the top of `config.py`.
