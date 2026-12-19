"""Run a single isolated v1.0 Phase F benchmark case and persist its JSON result immediately."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from benchmark_v10 import run_fresh, run_reborn_control

CASES = {
    "reborn_25y": ("reborn", None, 64, 0, 9000),
    "v10_64_25y": ("V10-64-25Y-S1", "V10-64-S1", 64, 120, 9000),
    "v10_64_50y": ("V10-64-50Y-S2", "V10-64-S2", 64, 120, 18000),
    "v10_64_100y": ("V10-64-100Y-S3", "V10-64-S3", 64, 120, 36000),
    "v10_128_10y": ("V10-128-10Y-S1", "V10-128-S1", 128, 200, 3600),
    "v10_256_2y": ("V10-256-2Y-S1", "V10-256-S1", 256, 250, 720),
}


def main() -> None:
    case = sys.argv[1]
    if case not in CASES:
        raise SystemExit(f"Unknown case: {case}. Valid: {sorted(CASES)}")
    label, seed, width, pop, ticks = CASES[case]
    with tempfile.TemporaryDirectory(prefix=f"prom_v10_{case}_") as td:
        tmp = Path(td)
        if label == "reborn":
            res = run_reborn_control(tmp)
        else:
            assert seed is not None
            res = run_fresh(tmp, label, seed, width, pop, ticks)
    out = Path(rf"c:\Projects\Prometheus\backend\tests\v10_bench_{case}.json")
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"[SAVED] {out}", flush=True)


if __name__ == "__main__":
    main()
