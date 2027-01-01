from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src import local_patches
from src.build_dataset_v2 import STATION_FILES, WEATHER_VARIABLES


DATES = pd.date_range("2026-01-01", periods=14, freq="D")


def _national_weather() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": DATES,
            **{
                f"{variable}_{station}": 1.0
                for variable in WEATHER_VARIABLES
                for station in STATION_FILES
            },
        }
    )


class LocalPatchTests(unittest.TestCase):
    def test_patch_weather_replaces_only_the_reference_station(self) -> None:
        national = _national_weather()
        patch_weather = pd.DataFrame(
            {"date": DATES, **{variable: 9.0 for variable in WEATHER_VARIABLES}}
        )

        result = local_patches.patch_model_weather(national, patch_weather, DATES)

        for variable in WEATHER_VARIABLES:
            self.assertTrue(result[f"{variable}_225"].eq(9.0).all())
            for station in (235, 242, 310):
                self.assertTrue(result[f"{variable}_{station}"].eq(1.0).all())
        pd.testing.assert_frame_equal(national, _national_weather())
        with self.assertRaisesRegex(ValueError, "missing forecast dates"):
            local_patches.patch_model_weather(
                national, patch_weather.iloc[:-1], DATES
            )

    def test_onshore_wind_weights_patch_score_only(self) -> None:
        # Strong WNW, moderate west, offshore east, calm/variable.
        weather = pd.DataFrame(
            {"date": DATES[:4], "DDVEC": [290, 270, 90, 0], "FG": [120, 60, 120, 50]}
        )
        targets = pd.DataFrame(
            {"date": DATES[:5].strftime("%Y-%m-%d"), "rank": 1, "target_score": 0.2}
        )

        result = local_patches.add_coastal_wind_weighting(targets, weather)

        west = 0.5 + 0.5 * 6.0 * math.cos(math.radians(20)) / 10
        for actual, expected in zip(
            result["coastal_wind_factor"][:4], [1.0, west, 0.5, 0.5]
        ):
            self.assertAlmostEqual(actual, expected)
        self.assertAlmostEqual(result["patch_score"][0], 0.2)
        self.assertTrue(pd.isna(result["patch_score"][4]))
        pd.testing.assert_frame_equal(result[targets.columns], targets)

    def test_failure_is_reported_and_keeps_last_successful_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            previous = Path(directory) / "daily_forecast.csv"
            previous.write_text("previous run", encoding="utf-8")
            with (
                patch.object(
                    local_patches,
                    "download_patch_forecast",
                    side_effect=RuntimeError("API down"),
                ),
                self.assertLogs(local_patches.LOGGER, level="ERROR"),
            ):
                status = local_patches.run_local_patches(
                    _national_weather(), DATES, {}, Path(directory)
                )

            self.assertEqual(status["status"], "failed")
            self.assertIn("API down", status["reason"])
            self.assertEqual(previous.read_text(encoding="utf-8"), "previous run")


if __name__ == "__main__":
    unittest.main()
