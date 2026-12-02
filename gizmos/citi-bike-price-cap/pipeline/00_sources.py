#!/usr/bin/env python3
"""Fetch every non-trip source the analysis cites, into pipeline/raw/.

Each file is saved as fetched (PDF or HTML) plus a .txt extraction
(pdftotext -layout for PDFs, tag-stripped text for HTML) so the numbers the
pipeline reads can be grepped and diffed. raw/sources_manifest.json records
url, fetched_at, bytes, and sha256 for every file.

Re-running skips files already in the manifest unless --refresh is given.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)

OPERATING_REPORTS_PAGE = "https://citibikenyc.com/system-data/operating-reports"

# name -> url. Names become file stems in raw/.
SOURCES: dict[str, str] = {
    # Deal terms
    "mayor_release_2026-11-23": "https://www.nyc.gov/mayors-office/news/2026/11/mayor-mamdani-and-lyft-cap-citi-bike-member-e-bike-fares-at--3-6",
    "mayor_transcript_2026-11-23": "https://www.nyc.gov/mayors-office/news/2026/11/transcript--mayor-mamdani-and-lyft-cap-citi-bike-member-e-bike-f",
    "citibike_memberebikecap": "https://citibikenyc.com/memberebikecap",
    # Prices and eligibility
    "citibike_pricing": "https://citibikenyc.com/pricing",
    "citibike_pricing_annual": "https://citibikenyc.com/pricing/annual",
    "citibike_pricing_single": "https://citibikenyc.com/pricing/single-ride",
    "citibike_pricechange2026": "https://citibikenyc.com/pricechange2026",
    "citibike_rfbs": "https://citibikenyc.com/RFBS",
    "mayor_release_2023-11-03_60min": "https://www.nyc.gov/mayors-office/news/2023/11/mayor-adams-dot-commissioner-rodriguez-lyft-expansion-improvements-citi-bike-system",
    # Money
    "dot_bikeshare_financials_2025": "https://www.nyc.gov/html/dot/downloads/pdf/2025-report-bike-share-financial-data.pdf",
    "dot_bikeshare_financials_2024": "https://www.nyc.gov/html/dot/downloads/pdf/2024-report-bike-share-financial-data.pdf",
    "osc_audit_2025-12-24": "https://www.osc.ny.gov/state-agencies/audits/2025/12/24/new-york-city-bike-share-program-oversight-revenue-collection-and-monitoring",
    # Council
    "council_committee_report_2026-12-02": "https://legistar.council.nyc.gov/View.ashx?M=F&ID=16170516&GUID=B8645AD3-3C8D-44CB-90ED-89150445B947",
    "council_int656_fis_2026-11-24": "https://legistar.council.nyc.gov/View.ashx?M=F&ID=16174557&GUID=2976B40D-3B8E-4DE9-8C29-1B70FA4B3492",
    # Calculator eligibility constants
    "hhs_poverty_guidelines_2026": "https://www.govinfo.gov/content/pkg/FR-2026-01-15/html/2026-00755.htm",
    "fair_fares_200pct_2026-11-30": "https://council.nyc.gov/press/2026/11/30/3374/",
    "ny_snap_apply": "https://www.ny.gov/services/apply-snap",
    "mta_fare_2026": "https://www.mta.info/press-release/mta-board-adopts-fare-and-toll-increases-take-effect-january-2026",
    # NYC Independent Budget Office, November 2025 (price history, revenue-share tiers, 2024 payments)
    "ibo_citibike_2025-11": "https://www.ibo.nyc.gov/assets/ibo/downloads/pdf/infrastructure/2025/2025-november-citi-bike-lessons-for-the-future-of-nycs-bike-share.pdf",
}


def get(url: str, tries: int = 4) -> tuple[bytes, str]:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read(), r.headers.get("Content-Type", "")
        except Exception as e:  # noqa: BLE001 - report and retry
            last = e
            time.sleep(4 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def html_to_text(raw: bytes) -> str:
    s = raw.decode("utf-8", errors="replace")
    s = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</tr>|</div>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t ]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n\n", s).strip() + "\n"


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def save(name: str, url: str, body: bytes, ctype: str, manifest: dict, sub: str = "") -> Path:
    folder = RAW / sub if sub else RAW
    folder.mkdir(parents=True, exist_ok=True)
    is_pdf = body[:5] == b"%PDF-" or "pdf" in ctype
    path = folder / f"{name}.{'pdf' if is_pdf else 'html'}"
    path.write_bytes(body)
    txt = path.with_suffix(".txt")
    if is_pdf:
        subprocess.run(["pdftotext", "-layout", str(path), str(txt)], check=True)
    else:
        txt.write_text(html_to_text(body))
    manifest[str(path.relative_to(RAW))] = {
        "url": url,
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "bytes": len(body),
        "sha256": sha256(body),
    }
    return path


def operating_report_links() -> dict[str, str]:
    body, _ = get(OPERATING_REPORTS_PAGE)
    links = set(re.findall(r"https://mot-marketing-whitelabel-prod[^\"\s)\\]*?Monthly-Report\.pdf", body.decode("utf-8", "replace")))
    out = {}
    months = "January February March April May June July August September October November December".split()
    for u in links:
        m = re.search(r"/nyc/([A-Za-z]+)-(\d{4})-Citi-Bike", u)
        if not m or m.group(2) not in {"2024", "2025", "2026"}:
            continue
        mon = m.group(1).capitalize()
        mon = {"Jan": "January"}.get(mon, mon)
        if mon not in months:
            continue
        out[f"{m.group(2)}-{months.index(mon) + 1:02d}"] = u
    return dict(sorted(out.items()))


def main() -> None:
    refresh = "--refresh" in sys.argv
    RAW.mkdir(exist_ok=True)
    mpath = RAW / "sources_manifest.json"
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {}
    have_urls = {v["url"] for v in manifest.values()}
    failures: list[str] = []

    for name, url in SOURCES.items():
        if url in have_urls and not refresh:
            continue
        try:
            body, ctype = get(url)
            p = save(name, url, body, ctype, manifest)
            print(f"ok   {p.name} ({len(body) / 1e3:.0f} KB)", flush=True)
        except Exception as e:  # noqa: BLE001
            failures.append(f"{name}: {e}")
            print(f"FAIL {name}: {e}", flush=True)
        time.sleep(1.5)

    for ym, url in operating_report_links().items():
        if url in have_urls and not refresh:
            continue
        try:
            body, ctype = get(url)
            save(f"operating_report_{ym}", url, body, ctype, manifest, sub="operating-reports")
            print(f"ok   operating_report_{ym}", flush=True)
        except Exception as e:  # noqa: BLE001
            failures.append(f"operating_report_{ym}: {e}")
            print(f"FAIL operating_report_{ym}: {e}", flush=True)

    mpath.write_text(json.dumps(dict(sorted(manifest.items())), indent=2) + "\n")
    # raw/ is gitignored; the manifest is copied where git keeps it.
    (HERE / "manifests").mkdir(exist_ok=True)
    (HERE / "manifests" / "sources_manifest.json").write_text(mpath.read_text())
    if failures:
        print("\nFailures:\n  " + "\n  ".join(failures))


if __name__ == "__main__":
    main()
