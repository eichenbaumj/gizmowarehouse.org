"""Run the county pipeline end to end: python run_all.py [--from 05] [--no-tests]

Stages are idempotent: downloads and the PUMS extract are cached under raw/
and output/pums/, so a rerun after an input change (state_counts.csv, admin
files) takes a few minutes. Delete output/ to rebuild everything.
"""
from __future__ import annotations

import runpy
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGES = ["01_fetch_pums", "02_fetch_acs_geo", "03_ingest_admin", "04_build_h", "05_build_puma_key",
          "06_puma_to_county", "06b_fay_herriot", "07_scale_to_states", "08_validate", "09_publish"]


def main() -> None:
    args = sys.argv[1:]
    start = args[args.index("--from") + 1] if "--from" in args else "01"
    sys.path.insert(0, str(HERE))
    for s in STAGES:
        if s.split("_")[0] < start:
            continue
        t = time.time()
        print(f"== {s}", flush=True)
        runpy.run_path(str(HERE / f"{s}.py"), run_name="__main__")
        print(f"   ({time.time() - t:.0f}s)", flush=True)
    if "--no-tests" not in args:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", str(HERE / "tests")], cwd=HERE)
        sys.exit(r.returncode)


if __name__ == "__main__":
    main()
