# Joe to fetch by hand

These sources refused automated download (403, connection reset, certificate failure, bot challenge) or arrived in a form that can't be read without a workaround. Nothing was worked around and nothing was filled in. Save each file untouched at the path given, then rerun `python run_all.py --from 03`. Detail for each item is in the two collectors' notes: `raw/admin/national/MANUAL_NEEDED.md` and `raw/admin/county_arrivals/MANUAL_NEEDED.md`.

Ordered by how much each would change the result.

## 1. County refugee arrivals, to make Gate B evaluable (needs 2 more states)

Gate B, the decisive within-state test, needs at least 4 states with county refugee arrivals FY2016–FY2024. Florida and Wisconsin qualify today; Minnesota's file mixes in Cuban/Haitian entrants without a split; Indiana stops at FY2019; Washington's file counts service applicants for FY2024 only.

- **New York, OTDA Bureau of Refugee and Immigrant Assistance.** otda.ny.gov resets every automated connection. https://otda.ny.gov/programs/bria/publications.asp and https://www.otda.ny.gov/programs/bria/documents/population-report.pdf. Want: county refugee arrivals by FFY 2016–2024 (refugee-only if split). Also NY DOH newcomer dashboards (upstate only, by calendar year): https://www.health.ny.gov/community/refugee_health/data/ (403). Save to `raw/admin/county_arrivals/originals/NY/`.
- **California, CDPH Office of Refugee Health.** Certificate failure on https://www.cdph.ca.gov/Programs/CID/ORH/Pages/Data%20and%20Statistics.aspx. Want: the annual ORH data reports FFY2016 onward with "Number of Arrivals by County". Save to `.../originals/CA/`.
- **Colorado, Office of New Americans.** 403 on https://ona.colorado.gov/resources/data. Save to `.../originals/CO/`.
- **Wisconsin FFY2022–2024** and **Indiana FFY2020–2024**: not posted; a request to each state refugee coordinator (DCF Bureau of Refugee Programs; Indiana Department of Health). Either would also extend an existing state's years.

## 2. Ukrainian humanitarian parolee count (changes Tier 1 directly)

No official count of Ukrainians paroled Feb 24, 2022 to Sep 30, 2024 was reachable. Until one is saved, Tier 1 treats Ukrainian noncitizens who entered 2022–2024 as humanitarian parolees (h = 1). Candidates:
- GAO-26-107815 (HHS assistance for Ukrainian parole beneficiaries; may have a by-state table): https://www.gao.gov/assets/890/884851.pdf (403)
- GAO-26-107433 (DHS humanitarian parole): https://www.gao.gov/products/gao-26-107433
- CRS R47654 and R48514 on congress.gov (503): https://www.congress.gov/crs_external_products/R/PDF/R47654/R47654.4.pdf, https://www.congress.gov/crs_external_products/R/PDF/R48514/R48514.2.pdf

Save to `raw/admin/national/originals/manual/` and add a row to `raw/admin/national/parolee_counts.csv` with `metric = ukrainian_parolees_eligible`, the value, `as_of_date`, `source_url` and the table or page reference. Stage 03 picks it up and the h = 1 rule switches off.

## 3. Smaller items

- Afghan OAW parolees who later received green cards or asylum (no official count found; would net the OAW figure). Same CRS reports as above may cite one; row `metric = afghan_parolees_adjusted_to_lpr`.
- WRAPS refugee arrivals by state and nationality FY2024 and FY2022: downloaded but unreadable (custom font encoding; raster pages). An .xlsx or text copy from RPC, or Joe's OK to OCR the saved PDFs locally. Not used by the current model; would enable state x nationality raking (phase 2).
- HHS certification letters for trafficking victims: https://acf.gov/otip/data/resource/lettersissued (bot challenge). Not used by the current model (no nationality detail published).
- Florida FFY2020 "New Arrivals by Immigration Status and County" Excel from DCF (the published PDF's FY2020 status page carries FY2021 data).

## 4. For Gate A: what each reported state count measures

Not a download. Gate A uses only reported state counts labeled as people identified, notified or disenrolled. Every reported row in `pipeline/inputs/state_counts.csv` currently says `counts_what = unknown (ask authors)`, so Gate A cannot be evaluated until the authors' table behind Figure 2 arrives (question 8 in the questions doc).
