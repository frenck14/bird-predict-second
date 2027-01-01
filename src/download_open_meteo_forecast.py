"""Download Open-Meteo forecasts and adapt them to the model input schema."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

if __package__:
    from .build_dataset_v2 import WEATHER_VARIABLES
else:
    from build_dataset_v2 import WEATHER_VARIABLES


ROOT = Path(__file__).resolve().parents[1]
OPEN_METEO_API = "https://api.open-meteo.com/v1/forecast"
DEFAULT_FORECAST_FILE = ROOT / "inputs/open_meteo_forecast_current.csv"
FORECAST_DAYS = 14
REQUEST_TIMEOUT_SECONDS = 60
MAX_RETRIES = 4
RETRY_BACKOFF_SECONDS = 1
OUTPUT_COLUMNS = ("date", "station_id", *WEATHER_VARIABLES)
LOGGER = logging.getLogger(__name__)

# Open-Meteo grid points approximate the locations used by the KNMI model data.
STATION_COORDINATES = {
    235: (52.923, 4.790),  # De Kooy
    242: (53.240, 4.920),  # Vlieland
    225: (52.463, 4.555),  # IJmuiden
    310: (51.442, 3.596),  # Vlissingen
}
# Local birding patches, fetched separately so they never enter the national CSV.
PATCH_LOCATIONS = {
    "kennemerland": ("Kennemerland", 52.42, 4.63),
    "aw_duinen": ("AW Duinen", 52.34, 4.53),  # Amsterdamse Waterleidingduinen
}
# Both patches are closest to IJmuiden, whose model inputs their weather replaces.
PATCH_REFERENCE_STATION = 225
HOURLY_VARIABLES = (
    "temperature_2m",
    "precipitation",
    "pressure_msl",
    "wind_speed_10m",
    "wind_direction_10m",
)


@dataclass(frozen=True)
class DownloadedForecast:
    path: Path
    source_description: str


def _retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return max(0.0, float(int(value)))
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())


def _request_json(url: str) -> dict[str, object] | list[dict[str, object]]:
    request = Request(url, headers={"User-Agent": "Bird-Predict/1.0"})
    for attempt in range(MAX_RETRIES + 1):
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                payload = json.load(response)
        except HTTPError as error:
            retryable = (
                error.code == 408
                or error.code == 429
                or 500 <= error.code < 600
            )
            if not retryable or attempt == MAX_RETRIES:
                LOGGER.error(
                    "Open-Meteo Forecast API request failed with HTTP %s after "
                    "%d attempt(s).",
                    error.code,
                    attempt + 1,
                )
                raise RuntimeError(
                    f"Open-Meteo Forecast API returned HTTP {error.code} "
                    f"after {attempt + 1} attempt(s)."
                ) from error
            retry_after = (
                error.headers.get("Retry-After") if error.headers else None
            )
            delay = _retry_after_seconds(retry_after)
            if delay is None:
                delay = RETRY_BACKOFF_SECONDS * (2**attempt)
            LOGGER.warning(
                "Open-Meteo Forecast API returned HTTP %s; retrying in %.1f "
                "seconds (attempt %d of %d).",
                error.code,
                delay,
                attempt + 1,
                MAX_RETRIES,
            )
        except (URLError, TimeoutError) as error:
            if attempt == MAX_RETRIES:
                LOGGER.error(
                    "Could not reach the Open-Meteo Forecast API after %d "
                    "attempt(s): %s",
                    attempt + 1,
                    error,
                )
                raise RuntimeError(
                    "Could not reach the Open-Meteo Forecast API after "
                    f"{attempt + 1} attempt(s): {error}"
                ) from error
            delay = RETRY_BACKOFF_SECONDS * (2**attempt)
            LOGGER.warning(
                "Temporary Open-Meteo connection failure; retrying in %.1f "
                "seconds (attempt %d of %d): %s",
                delay,
                attempt + 1,
                MAX_RETRIES,
                error,
            )
        except json.JSONDecodeError as error:
            raise ValueError("Open-Meteo returned invalid JSON.") from error
        else:
            if isinstance(payload, dict):
                return payload
            if isinstance(payload, list) and all(
                isinstance(location, dict) for location in payload
            ):
                return payload
            raise ValueError("Open-Meteo returned an unexpected JSON response.")

        sleep(delay)

    raise AssertionError("Open-Meteo retry loop exited unexpectedly.")


def _daily_direction(
    direction: pd.Series, speed: pd.Series
) -> float:
    valid = direction.notna() & speed.notna() & speed.ge(0)
    if not valid.any():
        return np.nan

    angles = np.deg2rad(direction.loc[valid].to_numpy(dtype=float))
    weights = speed.loc[valid].to_numpy(dtype=float)
    east_component = np.sum(weights * np.sin(angles))
    north_component = np.sum(weights * np.cos(angles))
    if np.hypot(east_component, north_component) < 1e-8:
        return 0.0
    return float(np.rad2deg(np.arctan2(east_component, north_component)) % 360)


def normalize_hourly_forecast(
    payload: dict[str, object], station_id: int
) -> pd.DataFrame:
    """Aggregate one forecast point to daily rows in the trained model's units."""
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise ValueError("Open-Meteo response is missing hourly forecast data.")
    missing_fields = set(("time", *HOURLY_VARIABLES)).difference(hourly)
    if missing_fields:
        raise ValueError(
            f"Open-Meteo hourly response is missing fields: "
            f"{sorted(missing_fields)}"
        )

    lengths = {
        len(values)
        for values in hourly.values()
        if isinstance(values, list)
    }
    if len(lengths) != 1 or not lengths:
        raise ValueError(
            "Open-Meteo hourly fields must be equally sized lists."
        )
    expected_length = lengths.pop()
    if any(
        not isinstance(hourly[field], list)
        or len(hourly[field]) != expected_length
        for field in ("time", *HOURLY_VARIABLES)
    ):
        raise ValueError(
            "Open-Meteo hourly fields must be equally sized lists."
        )

    frame = pd.DataFrame(hourly)
    frame["date"] = pd.to_datetime(frame["time"], errors="coerce").dt.normalize()
    if frame["date"].isna().any():
        raise ValueError("Open-Meteo response contains invalid hourly dates.")
    for variable in HOURLY_VARIABLES:
        frame[variable] = pd.to_numeric(frame[variable], errors="coerce")

    daily = frame.groupby("date", sort=True)
    normalized = pd.DataFrame(
        {
            "date": list(daily.groups),
            "station_id": station_id,
            "DDVEC": [
                _daily_direction(group["wind_direction_10m"], group["wind_speed_10m"])
                for _, group in daily
            ],
            "FG": daily["wind_speed_10m"].mean().to_numpy() * 10,
            "FHX": daily["wind_speed_10m"].max().to_numpy() * 10,
            "TG": daily["temperature_2m"].mean().to_numpy() * 10,
            "TN": daily["temperature_2m"].min().to_numpy() * 10,
            "TX": daily["temperature_2m"].max().to_numpy() * 10,
            "RH": daily["precipitation"].sum(min_count=1).to_numpy() * 10,
            "PX": daily["pressure_msl"].max().to_numpy() * 10,
        }
    )
    if normalized[list(WEATHER_VARIABLES)].isna().all(axis=None):
        raise ValueError(
            f"Open-Meteo returned no usable weather values for station "
            f"{station_id}."
        )
    return normalized.loc[:, OUTPUT_COLUMNS]


def _forecast_url(coordinates: list[tuple[float, float]]) -> str:
    params = urlencode(
        {
            "latitude": ",".join(str(latitude) for latitude, _ in coordinates),
            "longitude": ",".join(str(longitude) for _, longitude in coordinates),
            "hourly": ",".join(HOURLY_VARIABLES),
            "forecast_days": FORECAST_DAYS,
            "timezone": "Europe/Amsterdam",
            "wind_speed_unit": "ms",
            "temperature_unit": "celsius",
            "precipitation_unit": "mm",
        }
    )
    return f"{OPEN_METEO_API}?{params}"


def download_patch_forecast() -> pd.DataFrame:
    """Return daily model-unit weather for every local patch."""
    payload = _request_json(
        _forecast_url(
            [(latitude, longitude) for _, latitude, longitude in PATCH_LOCATIONS.values()]
        )
    )
    if not isinstance(payload, list) or len(payload) != len(PATCH_LOCATIONS):
        raise ValueError(
            "Open-Meteo returned an unexpected number of patch forecasts."
        )
    frames = []
    for patch_id, location_payload in zip(PATCH_LOCATIONS, payload, strict=True):
        frame = normalize_hourly_forecast(location_payload, PATCH_REFERENCE_STATION)
        frame = frame.drop(columns="station_id")
        frame.insert(1, "patch_id", patch_id)
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def download_open_meteo_forecast(
    output_path: Path = DEFAULT_FORECAST_FILE,
) -> DownloadedForecast:
    station_frames = []
    payload = _request_json(_forecast_url(list(STATION_COORDINATES.values())))
    if not isinstance(payload, list) or len(payload) != len(STATION_COORDINATES):
        raise ValueError(
            "Open-Meteo returned an unexpected number of location forecasts."
        )
    for (station_id, _), location_payload in zip(
        STATION_COORDINATES.items(), payload, strict=True
    ):
        if not isinstance(location_payload, dict):
            raise ValueError(
                f"Open-Meteo returned an invalid forecast for station {station_id}."
            )
        station_frames.append(
            normalize_hourly_forecast(location_payload, station_id)
        )

    forecast = pd.concat(station_frames, ignore_index=True)
    dates_by_station = {
        station_id: pd.DatetimeIndex(
            sorted(forecast.loc[forecast["station_id"].eq(station_id), "date"])
        )
        for station_id in STATION_COORDINATES
    }
    date_index = dates_by_station[235]
    expected_dates = pd.date_range(
        date_index.min(), periods=FORECAST_DAYS, freq="D"
    )
    if not date_index.equals(expected_dates):
        raise ValueError(
            "Open-Meteo did not return 14 consecutive daily dates for station 235."
        )
    for station_id, dates in dates_by_station.items():
        if not dates.equals(date_index):
            raise ValueError(
                "Open-Meteo stations returned inconsistent forecast dates; "
                f"station {station_id} differs."
            )
    if forecast.duplicated(["date", "station_id"]).any():
        raise ValueError(
            "Open-Meteo aggregation produced duplicate date/station rows."
        )
    if forecast[list(WEATHER_VARIABLES)].isna().all(axis=None):
        raise ValueError("Open-Meteo forecast contains no usable weather values.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    forecast.sort_values(["date", "station_id"]).to_csv(
        output_path, index=False, date_format="%Y-%m-%d"
    )
    return DownloadedForecast(
        path=output_path,
        source_description=(
            "Open-Meteo Forecast API (best-match forecast model; hourly "
            "forecast aggregated to local daily values at four coastal grid "
            "points approximating KNMI stations)"
        ),
    )


if __name__ == "__main__":
    downloaded = download_open_meteo_forecast()
    print(f"Downloaded {downloaded.source_description}")
    print(f"Saved daily model-input CSV to {downloaded.path}")
