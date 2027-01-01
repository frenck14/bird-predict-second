"""Daily forecasts and species indicators for local birding patches.

There are no patch-specific models: each patch's Open-Meteo weather replaces
the IJmuiden inputs of the national models, while the other three coastal
stations stay unchanged. National outputs are never written here.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from .build_dataset_v2 import WEATHER_VARIABLES
    from .seabird_features import ONSHORE_DIRECTION
    from .download_open_meteo_forecast import (
        PATCH_LOCATIONS,
        PATCH_REFERENCE_STATION,
        download_patch_forecast,
    )
    from .eastern_target_species import (
        build_eastern_target_species,
        historical_national_probabilities,
    )
    from .forecast_seabird_species import predict_species_forecasts
    from .predict_atlantic_vagrancy import make_predictions as predict_atlantic
    from .predict_eastern_vagrancy import make_predictions as predict_eastern
    from .predict_seabird import make_predictions as predict_seabird
    from .predict_yellow_browed import make_predictions as predict_yellow_browed
    from .rarity_index import (
        build_rarity_document,
        historical_rarity_raw,
        rarity_index_frame,
    )
    from .target_species import build_target_species
    from .train_seabird_model import WEATHER_FILE as SEABIRD_WEATHER_FILE
else:
    from build_dataset_v2 import WEATHER_VARIABLES
    from seabird_features import ONSHORE_DIRECTION
    from download_open_meteo_forecast import (
        PATCH_LOCATIONS,
        PATCH_REFERENCE_STATION,
        download_patch_forecast,
    )
    from eastern_target_species import (
        build_eastern_target_species,
        historical_national_probabilities,
    )
    from forecast_seabird_species import predict_species_forecasts
    from predict_atlantic_vagrancy import make_predictions as predict_atlantic
    from predict_eastern_vagrancy import make_predictions as predict_eastern
    from predict_seabird import make_predictions as predict_seabird
    from predict_yellow_browed import make_predictions as predict_yellow_browed
    from rarity_index import (
        build_rarity_document,
        historical_rarity_raw,
        rarity_index_frame,
    )
    from target_species import build_target_species
    from train_seabird_model import WEATHER_FILE as SEABIRD_WEATHER_FILE


ROOT = Path(__file__).resolve().parents[1]
PATCH_OUTPUT_DIRECTORY = ROOT / "outputs/local_patches"
LOGGER = logging.getLogger(__name__)
FULL_WEIGHT_ONSHORE_MS = 10.0


def patch_model_weather(
    national_weather: pd.DataFrame,
    patch_weather: pd.DataFrame,
    predictor_dates: pd.DatetimeIndex,
) -> pd.DataFrame:
    """Copy the national model inputs with one patch in the reference station."""
    patch = patch_weather.set_index("date")
    missing = predictor_dates.difference(patch.index)
    if len(missing):
        raise ValueError(
            "Patch weather is missing forecast dates: "
            f"{missing.strftime('%Y-%m-%d').tolist()}"
        )
    weather = national_weather.set_index("date")
    for variable in WEATHER_VARIABLES:
        column = f"{variable}_{PATCH_REFERENCE_STATION}"
        weather[column] = weather[column].astype(float)
        weather.loc[predictor_dates, column] = patch.loc[
            predictor_dates, variable
        ].astype(float)
    return weather.reset_index()


def add_coastal_wind_weighting(
    targets: pd.DataFrame, patch_weather: pd.DataFrame
) -> pd.DataFrame:
    """Add a patch score to seabird targets from same-day onshore wind.

    patch_score = target_score x factor, where the factor rises linearly from
    0.5 (no onshore wind) to 1.0 (10 m/s or more from WNW). ``target_score`` and
    ``rank`` are unchanged. Dates without patch wind get no patch score.
    """
    weather = patch_weather.set_index("date")
    direction = weather["DDVEC"].astype(float)
    speed = weather["FG"].astype(float) / 10.0
    onshore = (speed * np.cos(np.deg2rad(direction - ONSHORE_DIRECTION))).clip(
        lower=0.0
    )
    # DDVEC 0 marks calm or variable wind, not northerly.
    onshore = onshore.mask(direction.eq(0) & speed.notna(), 0.0)

    result = targets.copy()
    result["onshore_wind_ms"] = pd.to_datetime(result["date"]).map(onshore)
    result["coastal_wind_factor"] = 0.5 + 0.5 * (
        result["onshore_wind_ms"] / FULL_WEIGHT_ONSHORE_MS
    ).clip(upper=1.0)
    result["patch_score"] = result["target_score"] * result["coastal_wind_factor"]
    return result


def build_patch_products(
    national_weather: pd.DataFrame,
    predictor_dates: pd.DatetimeIndex,
    patch_weather: pd.DataFrame,
    artifacts: dict[str, dict[str, object]],
) -> dict[str, pd.DataFrame]:
    """Calculate every patch table in memory, keyed by output file stem.

    ``artifacts`` holds the ``yellow_browed``, ``atlantic``, ``eastern`` and
    ``seabird`` model artifacts.
    """
    rarity_history = historical_rarity_raw(
        pd.read_csv(SEABIRD_WEATHER_FILE, parse_dates=["date"])
    )
    eastern_history = historical_national_probabilities(artifacts["eastern"])
    tables: dict[str, list[pd.DataFrame]] = {
        "daily_forecast": [],
        "rarity_index": [],
        "target_species": [],
        "eastern_target_species": [],
    }
    for patch_id, (name, _, _) in PATCH_LOCATIONS.items():
        local_weather = patch_weather.loc[patch_weather["patch_id"].eq(patch_id)]
        weather = patch_model_weather(
            national_weather, local_weather, predictor_dates
        )
        inputs = (weather, predictor_dates)
        eastern = predict_eastern(*inputs, artifacts["eastern"])
        species = predict_species_forecasts(*inputs)
        indicators = {
            "Yellow-browed Warbler": predict_yellow_browed(
                *inputs, artifacts["yellow_browed"]
            ).rename(columns={"risk_category": "risk_level"}),
            "Atlantic Vagrancy Index": predict_atlantic(
                *inputs, artifacts["atlantic"]
            ),
            "Eastern Vagrancy Index": eastern,
            "Seabird Index": predict_seabird(*inputs, artifacts["seabird"]),
            **species,
        }
        daily = pd.concat(
            [
                frame.reindex(columns=["date", "probability", "risk_level"]).assign(
                    indicator=indicator
                )
                for indicator, frame in indicators.items()
            ],
            ignore_index=True,
        )
        rarity, scale = rarity_index_frame(species, rarity_history)
        eastern_targets = build_eastern_target_species(
            eastern, historical_probabilities=eastern_history
        ).rename(columns={"probability": "index_score"})
        eastern_targets["index_score"] *= 100
        patch_tables = {
            "daily_forecast": daily[
                ["date", "indicator", "probability", "risk_level"]
            ],
            "rarity_index": rarity[
                ["date", "rarity_raw", "rarity_index", "leading_rarity_species"]
            ],
            "target_species": add_coastal_wind_weighting(
                build_target_species(build_rarity_document(rarity, scale)),
                local_weather,
            ),
            "eastern_target_species": eastern_targets,
        }
        for stem, frame in patch_tables.items():
            frame = frame.copy()
            frame.insert(0, "patch_id", patch_id)
            frame.insert(1, "patch", name)
            tables[stem].append(frame)
    return {
        stem: pd.concat(frames, ignore_index=True) for stem, frames in tables.items()
    }


def run_local_patches(
    national_weather: pd.DataFrame,
    predictor_dates: pd.DatetimeIndex,
    artifacts: dict[str, dict[str, object]],
    output_directory: Path = PATCH_OUTPUT_DIRECTORY,
) -> dict[str, object]:
    """Fetch, calculate and store patch products without failing the national run.

    On failure the files from the last successful run are left in place and the
    returned status is ``failed``.
    """
    try:
        patch_weather = download_patch_forecast()
        products = {
            "weather": patch_weather,
            **build_patch_products(
                national_weather, predictor_dates, patch_weather, artifacts
            ),
        }
        output_directory.mkdir(parents=True, exist_ok=True)
        files = {}
        for stem, frame in products.items():
            path = output_directory / f"{stem}.csv"
            frame.to_csv(path, index=False, date_format="%Y-%m-%d")
            files[stem] = str(
                path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
            )
    except Exception as error:  # Patches are optional extras to the national run.
        LOGGER.exception("Local patch forecasts failed")
        return {"status": "failed", "reason": f"{type(error).__name__}: {error}"}
    return {
        "status": "ok",
        "method": (
            f"Patch weather replaces station {PATCH_REFERENCE_STATION} inputs "
            "of the national models. Seabird targets also get a patch_score "
            "weighted by same-day onshore wind."
        ),
        "locations": {
            patch_id: {"name": name, "latitude": latitude, "longitude": longitude}
            for patch_id, (name, latitude, longitude) in PATCH_LOCATIONS.items()
        },
        "files": files,
    }
