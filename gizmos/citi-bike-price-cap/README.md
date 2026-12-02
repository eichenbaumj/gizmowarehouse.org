# Citi Bike price cap (DRAFT) — source

Source for [the gizmo](../../src/content/citi-bike-price-cap.ts) on the November 23, 2026 Citi Bike deal: rebuilds City Hall's $10,932,958 savings figure from the 2025 trip files, maps where the savings land, prices the city's side of the trade, and scores it on the grocery pieces' yardstick (benefit per public dollar). Methodology for readers: [`public/assets/citi-bike-price-cap-methodology.md`](../../public/assets/citi-bike-price-cap-methodology.md), served as a page at /gizmo/citi-bike-price-cap/methodology (src/pages/CitiBikePriceCapMethodology.tsx).

## Run it

```bash
cd gizmos/citi-bike-price-cap/pipeline
python3 00_sources.py          # PDFs + pages into raw/ (gitignored); manifest copied to manifests/
python3 01_fetch_trips.py      # ~16 GB of monthly trip zips to ~/Downloads/citibike/raw (CITIBIKE_DATA overrides)
python3 02_trips_to_parquet.py # parquet per month + QA vs operating reports; stops if a 2025 month doesn't reconcile
python3 03_stations.py         # stations -> borough, tract income (ACS 2020-24, CENSUS_API_KEY from .env.local), NTA, NYCHA, subway
python3 04_savings.py          # every member e-bike ride priced before/after; histogram; per-station savings
python3 05_ledger.py           # who pays, ratio, freeze value
python3 06_geo.py              # SVG geometry
python3 07_export.py           # public/data/citi-bike-price-cap/*.json + fixtures/prices.json
python3 08_int656.py           # out/int656.json: the Council's $3 bill (Int. 656) on top of the deal (methodology only)
python3 -m pytest tests        # pricing engine
cd ../../.. && npx vitest run gizmos/citi-bike-price-cap   # TS engine vs fixtures, calculator, prose numbers, 750-word cap
```

`pricing.py` is the single source of truth for prices; `src/config/citiBikeCap.ts` mirrors it and is tested against `fixtures/prices.json`.

## Gotchas

- **Operating reports count Jersey City from March 2025.** NYC files alone run ~2% under the reported trip totals from 2025-03 on; NYC + JC files match within 0.03%. `02` reconciles on that basis (`REPORT_INCLUDES_JC_FROM`).
- **"Last year's prices" means 2025 rates with the cap layered on** (`pricing.with_cap`), not the frozen 2026 rates; comparing 2025 rates to the deal would mix in the January 2026 increase.
- **List prices overstate what riders paid** by ~18% on e-bike minutes (model $117.3M vs reported $96.2M for 2025). The ledger's low end scales by that factor.
- **The $5.25M threshold** is read as applying to the city's revenue share (best reading; amended contract unpublished). The disputes panel lays out the competing readings.
- The 2026 trailing-twelve-month run (`forward_ttm`) only runs when twelve consecutive 2026 months reconcile; the headline uses 2025 rides at 2026 prices either way.

## Status (2026-12-02)

LIVE at https://gizmowarehouse.org/gizmo/citi-bike-price-cap (published 8ea96b5 on Joe's "let's push it live"; Lovable Publish clicked, live URL, data files, OG card, and methodology verified; IndexNow pinged). Open: read the Dec 2 Council hearing record for the $5.25M revenue-share mechanics; the 2026 trailing-twelve-month run waits on Citi Bike posting May and October 2026 operating reports.

## Status at draft (2026-12-01)

Draft, localhost preview only (`src/dev/drafts.tsx`). Not wired into gizmos.ts, not mirrored, not live. Publish waits for Joe's explicit OK. Before publish: title is "The Math on the Citi Bike Cap" for now (Joe, 2026-12-01; matches the two grocery pieces), seoTitle drafted in the checklist, metaDescription, OG card, check the Dec 2 Council hearing record for the revenue-share mechanics, spread `cbEmbeds`/`cbEmbedsStatic` into the central registries.
