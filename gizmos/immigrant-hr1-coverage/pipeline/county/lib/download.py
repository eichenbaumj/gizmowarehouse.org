"""Download helpers shared by the county pipeline stages.

The PUMS downloader follows the pattern in
gizmos/medicaid-work-requirements/pipeline/04b_fetch_pums_workdoc_breakdown.py
(lines 442-563): stream to a .partial file, check the zip magic bytes (the
Census WAF answers bursts with HTTP 200 and an HTML "Request Rejected" page),
back off and retry. It is copied rather than imported because importing that
module pulls in the Medicaid pipeline's own config and path setup.
"""
from __future__ import annotations

import random
import time
import zipfile
from pathlib import Path

import requests

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 (research pipeline)"
)


def zip_ok(path: Path) -> bool:
    try:
        with zipfile.ZipFile(path) as z:
            return z.testzip() is None
    except (zipfile.BadZipFile, OSError):
        return False


def download(url: str, dest: Path, *, expect_zip: bool = False, max_retries: int = 4,
             timeout: int = 900) -> Path:
    """Fetch url to dest unless a valid copy is already there.

    Raises RuntimeError after max_retries. Never writes a partial file to dest.
    """
    if dest.exists() and (not expect_zip or zip_ok(dest)):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"}
    last_err = ""
    for attempt in range(1, max_retries + 1):
        tmp = dest.with_name(dest.name + ".partial")
        try:
            with requests.get(url, stream=True, timeout=timeout, headers=headers) as r:
                if r.status_code != 200:
                    raise RuntimeError(f"HTTP {r.status_code}")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        f.write(chunk)
            if expect_zip:
                with open(tmp, "rb") as f:
                    if f.read(2) != b"PK":
                        preview = tmp.read_bytes()[:200].decode("utf-8", errors="replace")
                        raise RuntimeError(f"non-zip response (WAF block?): {preview!r}")
            tmp.rename(dest)
            return dest
        except (requests.RequestException, RuntimeError) as e:
            last_err = str(e)[:200]
            if tmp.exists():
                tmp.unlink()
            wait = min(60, 2 ** attempt + random.uniform(0, 5))
            print(f"  {dest.name}: attempt {attempt}/{max_retries} failed ({last_err}); retry in {wait:.0f}s")
            time.sleep(wait)
    raise RuntimeError(f"download failed after {max_retries} attempts: {url} ({last_err})")
