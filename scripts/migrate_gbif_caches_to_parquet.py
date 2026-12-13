#!/usr/bin/env python3
"""Create Parquet mirrors of the GBIF occurrence CSV caches."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.build_atlantic_vagrancy_dataset import (  # noqa: E402
    _ensure_parquet_cache,
)
from src.forecast_location import (  # noqa: E402
    LOCATION_OCCURRENCES_FILE,
    _write_location_parquet,
)


def _write_location_cache(csv_path: Path) -> Path:
    parquet_path = csv_path.with_suffix(".parquet")
    if (
        parquet_path.is_file()
        and parquet_path.stat().st_mtime >= csv_path.stat().st_mtime
    ):
        return parquet_path
    _write_location_parquet(pd.read_csv(csv_path), parquet_path)
    return parquet_path


def main() -> None:
    csv_paths = sorted(
        (ROOT / "data/raw/atlantic_vagrancy_occurrences").glob("*_raw.csv")
    )
    if LOCATION_OCCURRENCES_FILE.is_file():
        csv_paths.append(LOCATION_OCCURRENCES_FILE)

    converted = 0
    skipped = 0
    bytes_before = 0
    bytes_after = 0
    for csv_path in csv_paths:
        bytes_before += csv_path.stat().st_size
        parquet_path = csv_path.with_suffix(".parquet")
        up_to_date = (
            parquet_path.is_file()
            and parquet_path.stat().st_mtime >= csv_path.stat().st_mtime
        )
        if up_to_date:
            skipped += 1
        elif csv_path == LOCATION_OCCURRENCES_FILE:
            _write_location_cache(csv_path)
            converted += 1
        else:
            _ensure_parquet_cache(csv_path)
            converted += 1
        bytes_after += parquet_path.stat().st_size

    print(f"converted: {converted}")
    print(f"skipped: {skipped}")
    print(f"bytes before: {bytes_before}")
    print(f"bytes after: {bytes_after}")


if __name__ == "__main__":
    main()
