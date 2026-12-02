#!/usr/bin/env python3
"""Download the Citi Bike NYC monthly trip files this analysis uses.

Source: Lyft's public trip-history bucket, https://s3.amazonaws.com/tripdata
(the "System Data" link on citibikenyc.com). One zip per month; each zip holds
one or more CSVs of individual rides.

Window: January 2025 through the latest month in the bucket (October 2026 at
the time of writing). 2025 is the base year City Hall used ("last year"), and
2026 gives the most recent twelve months at current prices.

The zips are large (~16 GB for the window), so they live outside the repo in
CITIBIKE_DATA (default ~/Downloads/citibike). Downloads resume with curl -C -
and every file is checked against the byte size the bucket listing reports.
Jersey City / Hoboken files (JC-*) are fetched too, only to count rides: from
March 2025 the operating reports' trip totals include the JC system, so the
QA reconciles NYC + JC against them. The analysis itself is NYC only.

A manifest (key, bytes, sha256, fetched_at) is written next to the zips and
copied into pipeline/raw/ so the repo records exactly which files were used.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

BUCKET = "https://s3.amazonaws.com/tripdata"
DATA_ROOT = Path(os.environ.get("CITIBIKE_DATA", Path.home() / "Downloads" / "citibike"))
RAW = DATA_ROOT / "raw"
HERE = Path(__file__).resolve().parent
FIRST_MONTH = "202501"


def bucket_listing() -> dict[str, int]:
    """Return {key: bytes} for every NYC monthly zip in the bucket."""
    xml = urllib.request.urlopen(f"{BUCKET}?list-type=2", timeout=60).read().decode()
    out: dict[str, int] = {}
    for key, size in re.findall(r"<Key>([^<]*)</Key>.*?<Size>(\d+)</Size>", xml):
        m = re.fullmatch(r"(?:JC-)?(\d{6})-citibike-tripdata(?:\.csv)?\.zip", key)
        if m and m.group(1) >= FIRST_MONTH:
            out[key] = int(size)
    if re.search(r"<IsTruncated>true", xml):
        raise SystemExit("Bucket listing is truncated; paginate before trusting it.")
    return dict(sorted(out.items()))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    listing = bucket_listing()
    print(f"{len(listing)} monthly files, {sum(listing.values()) / 1e9:.1f} GB", flush=True)
    manifest_path = RAW / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    for key, size in listing.items():
        dest = RAW / key
        if dest.exists() and dest.stat().st_size == size and key in manifest:
            print(f"ok    {key}", flush=True)
            continue
        print(f"fetch {key} ({size / 1e6:.0f} MB)", flush=True)
        for attempt in range(5):
            r = subprocess.run(
                ["curl", "-sS", "--fail", "-C", "-", "--retry", "5", "-o", str(dest), f"{BUCKET}/{key}"]
            )
            if dest.exists() and dest.stat().st_size == size:
                break
            print(f"  retry {attempt + 1} (curl exit {r.returncode})", flush=True)
        else:
            raise SystemExit(f"{key}: size mismatch after retries")
        manifest[key] = {
            "url": f"{BUCKET}/{key}",
            "bytes": size,
            "sha256": sha256(dest),
            "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        }
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    (HERE / "manifests").mkdir(exist_ok=True)  # raw/ is gitignored; git keeps this copy
    (HERE / "manifests" / "tripdata_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("done", flush=True)


if __name__ == "__main__":
    sys.exit(main())
