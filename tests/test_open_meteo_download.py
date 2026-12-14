from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import pandas as pd

from src import download_open_meteo_forecast as downloader


def _http_error(status: int, headers: dict[str, str] | None = None) -> HTTPError:
    return HTTPError(
        downloader.OPEN_METEO_API,
        status,
        "temporary API failure",
        headers or {},
        None,
    )


class OpenMeteoRequestTests(unittest.TestCase):
    def test_429_respects_retry_after_and_retries(self) -> None:
        response = BytesIO(json.dumps({"hourly": {}}).encode())
        with (
            patch.object(
                downloader,
                "urlopen",
                side_effect=[_http_error(429, {"Retry-After": "7"}), response],
            ) as urlopen,
            patch.object(downloader, "sleep") as sleep,
        ):
            payload = downloader._request_json(downloader.OPEN_METEO_API)

        self.assertEqual(payload, {"hourly": {}})
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once_with(7.0)

    def test_retry_after_accepts_http_date(self) -> None:
        retry_at = format_datetime(
            datetime.now(timezone.utc) + timedelta(minutes=1),
            usegmt=True,
        )

        delay = downloader._retry_after_seconds(retry_at)

        self.assertIsNotNone(delay)
        self.assertGreater(delay, 0)
        self.assertLessEqual(delay, 60)

    def test_temporary_network_errors_use_exponential_backoff(self) -> None:
        response = BytesIO(json.dumps({"hourly": {}}).encode())
        with (
            patch.object(
                downloader,
                "urlopen",
                side_effect=[URLError("temporary"), _http_error(503), response],
            ) as urlopen,
            patch.object(downloader, "sleep") as sleep,
        ):
            payload = downloader._request_json(downloader.OPEN_METEO_API)

        self.assertEqual(payload, {"hourly": {}})
        self.assertEqual(urlopen.call_count, 3)
        self.assertEqual(
            [call.args[0] for call in sleep.call_args_list],
            [1, 2],
        )

    def test_retries_stop_and_log_after_maximum_attempts(self) -> None:
        failures = [_http_error(429) for _ in range(downloader.MAX_RETRIES + 1)]
        with (
            patch.object(downloader, "urlopen", side_effect=failures) as urlopen,
            patch.object(downloader, "sleep") as sleep,
            self.assertLogs(downloader.LOGGER, level="ERROR"),
        ):
            with self.assertRaisesRegex(RuntimeError, "after 5 attempt"):
                downloader._request_json(downloader.OPEN_METEO_API)

        self.assertEqual(urlopen.call_count, downloader.MAX_RETRIES + 1)
        self.assertEqual(sleep.call_count, downloader.MAX_RETRIES)


class OpenMeteoBatchDownloadTests(unittest.TestCase):
    def test_requests_all_station_locations_once_and_keeps_csv_schema(self) -> None:
        times = pd.date_range("2026-01-01", periods=24 * 14, freq="h")
        hourly = {
            "time": times.strftime("%Y-%m-%dT%H:%M").tolist(),
            "temperature_2m": [10.0] * len(times),
            "precipitation": [0.1] * len(times),
            "pressure_msl": [1012.0] * len(times),
            "wind_speed_10m": [2.0] * len(times),
            "wind_direction_10m": [90.0] * len(times),
        }
        response = [{"hourly": hourly} for _ in downloader.STATION_COORDINATES]

        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "forecast.csv"
            with patch.object(
                downloader, "_request_json", return_value=response
            ) as request_json:
                downloaded = downloader.download_open_meteo_forecast(output_path)

            self.assertEqual(downloaded.path, output_path)
            self.assertEqual(request_json.call_count, 1)
            params = parse_qs(urlsplit(request_json.call_args.args[0]).query)
            self.assertEqual(
                params["latitude"],
                [
                    ",".join(
                        str(latitude)
                        for latitude, _ in downloader.STATION_COORDINATES.values()
                    )
                ],
            )
            self.assertEqual(
                params["longitude"],
                [
                    ",".join(
                        str(longitude)
                        for _, longitude in downloader.STATION_COORDINATES.values()
                    )
                ],
            )
            forecast = pd.read_csv(output_path)

        self.assertEqual(tuple(forecast.columns), downloader.OUTPUT_COLUMNS)
        self.assertEqual(len(forecast), 14 * len(downloader.STATION_COORDINATES))
        self.assertEqual(
            set(forecast["station_id"]),
            set(downloader.STATION_COORDINATES),
        )


if __name__ == "__main__":
    unittest.main()
