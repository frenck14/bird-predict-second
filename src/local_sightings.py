"""Recent bird sightings for the Kennemerland and AW Duinen local patches.

eBird API v2 is the primary source. Exports from Waarneming.nl or
Observation.org placed in ``inputs/sightings/`` are used only when eBird is
unavailable (no ``EBIRD_API_KEY`` or a failed request).
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

if __package__:
    from .download_open_meteo_forecast import PATCH_LOCATIONS
    from .forecast_atlantic_species_locations import SPECIES_LAYERS
    from .forecast_eastern_species_locations import EASTERN_SPECIES_LAYERS
    from .goose_module import RARE_GOOSE_WEIGHTS
    from .next_dutch_firsts_ebird import EBirdAdapter
    from .rarity_index import RARITY_WEIGHTS
else:
    from download_open_meteo_forecast import PATCH_LOCATIONS
    from forecast_atlantic_species_locations import SPECIES_LAYERS
    from forecast_eastern_species_locations import EASTERN_SPECIES_LAYERS
    from goose_module import RARE_GOOSE_WEIGHTS
    from next_dutch_firsts_ebird import EBirdAdapter
    from rarity_index import RARITY_WEIGHTS


ROOT = Path(__file__).resolve().parents[1]
SIGHTINGS_OUTPUT = ROOT / "outputs/local_patches/sightings.csv"
EXPORT_DIRECTORY = ROOT / "inputs/sightings"
LOGGER = logging.getLogger(__name__)
LOCAL_TIMEZONE = ZoneInfo("Europe/Amsterdam")

REGION_LATITUDE, REGION_LONGITUDE, REGION_RADIUS_KM = 52.38, 4.58, 15
# Records this close to the AW Duinen centre are tagged AW Duinen; the rest of
# the region is Kennemerland.
AW_DUINEN_RADIUS_KM = 4
AW_DUINEN_NAME = re.compile(r"waterleidingduinen|\baw duinen\b|\bawd\b", re.IGNORECASE)
LOOKBACK_DAYS = 7

SIGHTING_COLUMNS = [
    "species", "scientific_name", "country", "observation_date",
    "observation_time", "location", "observation_count", "decimalLatitude",
    "decimalLongitude", "patch_id", "patch", "rarity_status", "source",
    "record_id",
]

_SCIENTIFIC_NAMES = {
    "Northern Fulmar": ["Fulmarus glacialis"],
    "Manx Shearwater": ["Puffinus puffinus"],
    "European Storm-petrel": ["Hydrobates pelagicus"],
    "Sooty Shearwater": ["Ardenna grisea", "Puffinus griseus"],
    "Great Shearwater": ["Ardenna gravis", "Puffinus gravis"],
    "Lesser White-fronted Goose": ["Anser erythropus"],
    "Red-breasted Goose": ["Branta ruficollis"],
    "Snow Goose": ["Anser caerulescens"],
    "Ross's Goose": ["Anser rossii"],
    "Black Brant": ["Branta bernicla nigricans"],
}
_COMMON_NAME_ALIASES = {
    "Siberian Chiffchaff": ["Common Chiffchaff (Siberian)"],
    "Black Brant": ["Brant (Black)"],
}


def _name_key(name: str) -> str:
    return " ".join(str(name).replace("-", " ").split()).casefold()


def _watchlist() -> tuple[dict[str, str], dict[str, str]]:
    """Map forecast species to their indicator group, and name keys to species."""
    groups: dict[str, str] = {}
    keys: dict[str, str] = {}
    for label, layers in (
        ("Eastern target", EASTERN_SPECIES_LAYERS),
        ("Atlantic target", SPECIES_LAYERS),
    ):
        for layer in layers:
            groups.setdefault(layer["species"], label)
            keys[_name_key(layer["scientific_name"])] = layer["species"]
    groups.update({species: "Seabird target" for species in RARITY_WEIGHTS})
    groups.update({species: "Rare goose" for species in RARE_GOOSE_WEIGHTS})
    for species in groups:
        keys[_name_key(species)] = species
    for aliases in (_SCIENTIFIC_NAMES, _COMMON_NAME_ALIASES):
        for species, names in aliases.items():
            keys.update({_name_key(name): species for name in names})
    return groups, keys


WATCHLIST, _WATCHLIST_KEYS = _watchlist()


def project_species(common_name: str, scientific_name: str = "") -> str:
    """Use the forecast's species name when a record matches one of its targets."""
    return (
        _WATCHLIST_KEYS.get(_name_key(scientific_name))
        or _WATCHLIST_KEYS.get(_name_key(common_name))
        or common_name
        or scientific_name
    )


def _distance_km(latitude: float, longitude: float, to_lat: float, to_lon: float) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (latitude, longitude, to_lat, to_lon))
    a = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(a))


def assign_patch(
    latitude: float | None, longitude: float | None, location: str
) -> str | None:
    """Return the patch id, or None for a record outside the region."""
    named = bool(AW_DUINEN_NAME.search(location or ""))
    if latitude is None or longitude is None:
        if named:
            return "aw_duinen"
        return "kennemerland" if "kennemer" in (location or "").casefold() else None
    if _distance_km(latitude, longitude, REGION_LATITUDE, REGION_LONGITUDE) > REGION_RADIUS_KM:
        return None
    _, awd_lat, awd_lon = PATCH_LOCATIONS["aw_duinen"]
    if named or _distance_km(latitude, longitude, awd_lat, awd_lon) <= AW_DUINEN_RADIUS_KM:
        return "aw_duinen"
    return "kennemerland"


def _number(value: object) -> float | None:
    try:
        number = float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _record(
    *, common_name: str, scientific_name: str, timestamp: pd.Timestamp,
    has_time: bool, location: str, count: object, latitude: object,
    longitude: object, rarity: str, source: str, record_id: str,
) -> dict[str, object] | None:
    latitude, longitude = _number(latitude), _number(longitude)
    patch_id = assign_patch(latitude, longitude, location)
    species = project_species(common_name, scientific_name)
    if patch_id is None or not species:
        return None
    count = _number(count)
    return {
        "species": species,
        "scientific_name": scientific_name,
        "country": "Netherlands",
        "observation_date": timestamp.strftime("%Y-%m-%d"),
        "observation_time": timestamp.strftime("%H:%M") if has_time else "",
        "location": location,
        "observation_count": None if count is None else int(count),
        "decimalLatitude": latitude,
        "decimalLongitude": longitude,
        "patch_id": patch_id,
        "patch": PATCH_LOCATIONS[patch_id][0],
        "rarity_status": rarity,
        "source": source,
        "record_id": record_id,
    }


def _frame(records: list[dict[str, object]], now: datetime) -> pd.DataFrame:
    frame = pd.DataFrame(records, columns=SIGHTING_COLUMNS)
    earliest = (now - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d")
    latest = now.strftime("%Y-%m-%d")
    frame = frame.loc[frame["observation_date"].between(earliest, latest)]
    # Later records win, so notable reports replace their "recent" duplicates.
    frame = frame.drop_duplicates(["source", "record_id"], keep="last")
    frame["observation_count"] = frame["observation_count"].astype("Int64")
    return frame.sort_values(
        ["observation_date", "observation_time", "species"],
        ascending=[False, False, True],
    ).reset_index(drop=True)


def _ebird_record(item: dict, notable: bool) -> dict[str, object] | None:
    # Reviewed and not accepted by an eBird reviewer.
    if item.get("obsReviewed") and item.get("obsValid") is False:
        return None
    observed = str(item["obsDt"])
    rarity = "Reported"
    if notable:
        rarity = "Notable" if item.get("obsValid", True) else "Notable (unconfirmed)"
    return _record(
        common_name=str(item["comName"]),
        scientific_name=str(item.get("sciName", "")),
        timestamp=pd.Timestamp(observed),
        has_time=":" in observed,
        location=str(item.get("locName", "")),
        count=item.get("howMany"),
        latitude=item.get("lat"),
        longitude=item.get("lng"),
        rarity=rarity,
        source="eBird",
        record_id=f"{item.get('subId', observed)}:{item['speciesCode']}",
    )


def fetch_ebird_sightings(
    adapter: EBirdAdapter, now: datetime | None = None
) -> pd.DataFrame:
    """Recent and notable eBird observations for the region, patch tagged."""
    now = now or datetime.now(LOCAL_TIMEZONE)
    region = {
        "lat": REGION_LATITUDE, "lng": REGION_LONGITUDE,
        "dist": REGION_RADIUS_KM, "back": LOOKBACK_DAYS,
    }
    _, awd_lat, awd_lon = PATCH_LOCATIONS["aw_duinen"]
    # "recent" returns only the latest report per species, so AW Duinen is also
    # queried alone to stop newer reports elsewhere from hiding its own.
    awd = {**region, "lat": awd_lat, "lng": awd_lon, "dist": AW_DUINEN_RADIUS_KM}
    records = []
    for path, params, notable in (
        ("data/obs/geo/recent", region, False),
        ("data/obs/geo/recent", awd, False),
        ("data/obs/geo/recent/notable", {**region, "detail": "full"}, True),
    ):
        for item in adapter._get(path, params):
            try:
                record = _ebird_record(item, notable)
            except (KeyError, TypeError, ValueError, AttributeError) as error:
                raise ValueError(f"Invalid eBird observation from {path}") from error
            if record:
                records.append(record)
    return _frame(records, now)


_EXPORT_ALIASES = {
    "common_name": ("species", "species name", "species_name", "common name", "name", "soort", "naam"),
    "scientific_name": ("scientific name", "scientific_name", "wetenschappelijke naam"),
    "date": ("date", "observation_date", "datum"),
    "time": ("time", "observation_time", "tijd"),
    "count": ("number", "count", "observation_count", "aantal"),
    "latitude": ("latitude", "lat", "decimallatitude", "breedtegraad"),
    "longitude": ("longitude", "lng", "lon", "long", "decimallongitude", "lengtegraad"),
    "location": ("location", "location_name", "location name", "locatie", "gebied"),
    "rarity": ("rarity", "rarity_text", "rarity status", "zeldzaamheid"),
    "validation": ("validation status", "validation_status", "status"),
    "record_id": ("id", "observation id", "waarneming id"),
}
_RARITY_TERMS = (
    ("very rare", "Very rare"), ("zeer zeldzaam", "Very rare"),
    ("uncommon", "Uncommon"), ("vrij algemeen", "Reported"),
    ("rare", "Rare"), ("zeldzaam", "Rare"),
)


def _flatten(row: dict) -> dict[str, object]:
    """Lower-case keys and lift the nested fields of Observation.org JSON."""
    flat = {str(key).strip().casefold(): value for key, value in row.items()}
    species = flat.get("species_detail")
    if isinstance(species, dict):
        flat["species"] = species.get("name")
        flat["scientific name"] = species.get("scientific_name")
        flat["rarity"] = species.get("rarity_text")
    location = flat.get("location_detail")
    if isinstance(location, dict):
        flat["location"] = location.get("name")
    point = flat.get("point")
    if isinstance(point, dict) and len(point.get("coordinates") or []) == 2:
        flat["longitude"], flat["latitude"] = point["coordinates"]
    return flat


def _export_rows(path: Path) -> list[dict]:
    if path.suffix.casefold() == ".json":
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(payload, dict):
            payload = payload.get("results")
        if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
            raise ValueError("expected a list of observations or a 'results' list")
        return payload
    # sep=None detects comma, semicolon and tab separated exports.
    frame = pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
    return frame.fillna("").to_dict(orient="records")


def _export_record(row: dict) -> dict[str, object] | None:
    flat = _flatten(row)
    values = {}
    for field, aliases in _EXPORT_ALIASES.items():
        values[field] = next(
            (
                str(flat[alias]).strip()
                for alias in aliases
                if flat.get(alias) is not None and not isinstance(flat[alias], dict)
                and str(flat[alias]).strip()
            ),
            "",
        )
    if any(word in values["validation"].casefold() for word in ("reject", "incorrect", "afgewezen")):
        return None
    date = values["date"]
    observed = f"{date} {values['time']}".strip()
    # ISO dates are year first; other Dutch exports are day first.
    timestamp = pd.to_datetime(observed, dayfirst=not re.match(r"\d{4}-", date), errors="coerce")
    if not date or pd.isna(timestamp):
        return None
    rarity = next(
        (label for term, label in _RARITY_TERMS if term in values["rarity"].casefold()),
        "Reported",
    )
    identity = values["record_id"] or hashlib.sha1(
        "|".join(values[key] for key in sorted(values)).encode()
    ).hexdigest()
    return _record(
        common_name=values["common_name"],
        scientific_name=values["scientific_name"],
        timestamp=timestamp,
        has_time=":" in observed,
        location=values["location"],
        count=values["count"],
        latitude=values["latitude"],
        longitude=values["longitude"],
        rarity=rarity,
        source="Waarneming.nl / Observation.org export",
        record_id=identity,
    )


def load_exported_sightings(
    directory: Path = EXPORT_DIRECTORY, now: datetime | None = None
) -> tuple[pd.DataFrame, list[str]]:
    """Parse every CSV/JSON export; return the records and the files read."""
    records, files = [], []
    for path in sorted(directory.glob("*")):
        if path.suffix.casefold() not in (".csv", ".json"):
            continue
        try:
            parsed = [_export_record(row) for row in _export_rows(path)]
        except (OSError, ValueError, TypeError, pd.errors.ParserError) as error:
            LOGGER.warning("Skipped unreadable sightings export %s: %s", path.name, error)
            continue
        files.append(path.name)
        records.extend(record for record in parsed if record)
    return _frame(records, now or datetime.now(LOCAL_TIMEZONE)), files


def get_api_key() -> str:
    """EBIRD_API_KEY from the environment, Streamlit secrets or .env."""
    key = os.environ.get("EBIRD_API_KEY", "").strip()
    if key:
        return key
    try:
        import streamlit as st

        key = str(st.secrets.get("EBIRD_API_KEY", "")).strip()
    except Exception:  # No secrets file, or Streamlit is not installed.
        key = ""
    if key:
        return key
    try:
        from dotenv import dotenv_values
    except ImportError:
        return ""
    return str(dotenv_values(ROOT / ".env").get("EBIRD_API_KEY") or "").strip()


def status_path(sightings_path: Path) -> Path:
    return sightings_path.with_name("sightings_status.json")


def run_local_sightings(
    output_path: Path = SIGHTINGS_OUTPUT,
    export_directory: Path = EXPORT_DIRECTORY,
    api_key: str | None = None,
    session: object | None = None,
) -> dict[str, object]:
    """Cache patch sightings without ever failing the caller.

    Status is ``ok`` (eBird), ``fallback`` (export files), ``skipped`` (no key,
    no export) or ``failed``. The last cache is kept for the latter two.
    """
    status: dict[str, object] = {
        "status": "failed",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        frame = None
        key = get_api_key() if api_key is None else api_key
        if key:
            try:
                frame = fetch_ebird_sightings(EBirdAdapter(key, session=session))
                status.update(status="ok", source="eBird")
            except Exception as error:
                LOGGER.warning("eBird sightings request failed: %s", error)
                status["reason"] = str(error).replace(key, "***")
        else:
            status.update(status="skipped", reason="EBIRD_API_KEY is not configured.")
        if frame is None:
            exported, files = load_exported_sightings(export_directory)
            if files:
                frame = exported
                status.update(
                    status="fallback",
                    source="Waarneming.nl / Observation.org export",
                    files=files,
                )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if frame is not None:
            frame.to_csv(output_path, index=False)
            status["records"] = len(frame)
        status_path(output_path).write_text(
            json.dumps(status, indent=2) + "\n", encoding="utf-8"
        )
    except Exception as error:  # Sightings are optional to the daily run.
        LOGGER.exception("Local sightings update failed")
        return {**status, "status": "failed", "reason": type(error).__name__}
    return status


def load_sightings(
    path: Path = SIGHTINGS_OUTPUT, now: datetime | None = None
) -> pd.DataFrame | None:
    """Cached sightings still inside the lookback window, or None if unreadable.

    Adds ``last_48h`` and ``watchlist`` (the matching forecast indicator group).
    """
    now = now or datetime.now(LOCAL_TIMEZONE)
    try:
        frame = pd.read_csv(path, keep_default_na=False, na_values={"observation_count": [""]})
        if not set(SIGHTING_COLUMNS).issubset(frame.columns):
            return None
    except (OSError, ValueError, pd.errors.ParserError):
        return None
    earliest = (now - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d")
    frame = frame.loc[frame["observation_date"].astype(str).ge(earliest)].copy()
    cutoff = (now - timedelta(hours=48)).strftime("%Y-%m-%d %H:%M")
    # Date-only records count for the whole of their day.
    observed = (
        frame["observation_date"].astype(str) + " "
        + frame["observation_time"].astype(str).replace("", "23:59")
    )
    frame["last_48h"] = observed.ge(cutoff)
    frame["watchlist"] = frame["species"].map(WATCHLIST).fillna("")
    return frame


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    print(json.dumps(run_local_sightings(), indent=2))


if __name__ == "__main__":
    main()
