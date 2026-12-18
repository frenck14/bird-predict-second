"""Conservative, non-probabilistic outlook for potential Dutch first records."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from .next_dutch_firsts_weather import PRODUCTS
else:
    from next_dutch_firsts_weather import PRODUCTS

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES_FILE = ROOT / "inputs/next_dutch_firsts/potential_firsts_candidates.csv"
FORECAST_FILE = ROOT / "outputs/potential_firsts_forecast.csv"
OCCURRENCES_FILE = ROOT / "inputs/next_dutch_firsts/western_europe_occurrences.csv"

WEATHER_THRESHOLDS = {
    "Atlantic": PRODUCTS["atlantic"][3],
    "Eastern": PRODUCTS["eastern"][3],
}
MAX_WEATHER_BONUS = 5.0
NEIGHBOR_COUNTRIES = {"United Kingdom", "Ireland", "Belgium", "Germany", "Denmark"}
CANDIDATE_COLUMNS = {
    "dutch_name",
    "english_name",
    "scientific_name",
    "pathway",
    "origin_region",
    "accepted_record_status",
    "status_evidence",
    "game_points",
    "game_prediction_count",
}
FORECAST_COLUMNS = {
    "dutch_name",
    "english_name",
    "scientific_name",
    "pathway",
    "prediction_score",
    "prediction_date",
    "baseline_index",
    "weather_index",
    "weather_adjustment",
    "evidence_quality",
    "forecast_status",
    "main_factors",
    "accepted_record_status",
    "status_evidence",
    "game_points",
    "game_prediction_count",
}


def load_candidates(path: Path = CANDIDATES_FILE) -> pd.DataFrame:
    candidates = pd.read_csv(path)
    _validate_candidates(candidates)
    eligible = candidates.loc[
        candidates["accepted_record_status"].eq("no_accepted_record_found")
    ].copy()
    if eligible.empty:
        raise ValueError("No potential-first candidates passed the accepted-record screen.")
    return eligible


def _validate_candidates(candidates: pd.DataFrame) -> None:
    missing = CANDIDATE_COLUMNS - set(candidates.columns)
    if missing:
        raise ValueError(
            f"Potential-first candidate file is missing columns: {sorted(missing)}"
        )
    names = ["dutch_name", "english_name", "scientific_name", "pathway", "origin_region"]
    if candidates[names].isna().any().any():
        raise ValueError("Potential-first candidates must have names and a pathway.")
    if candidates["scientific_name"].duplicated().any():
        raise ValueError("Potential-first candidate scientific names must be unique.")
    if not candidates["pathway"].isin(WEATHER_THRESHOLDS).all():
        raise ValueError("Potential-first candidate pathways must be Atlantic or Eastern.")


def load_forecast(path: Path = FORECAST_FILE) -> pd.DataFrame:
    frame = pd.read_csv(path)
    missing = FORECAST_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"Potential-first forecast is missing columns: {sorted(missing)}")
    if frame[["dutch_name", "english_name", "scientific_name"]].isna().any().any():
        raise ValueError("Potential-first forecast species names cannot be empty.")
    if frame["accepted_record_status"].ne("no_accepted_record_found").any():
        raise ValueError("Potential-first forecast includes a species with an unverified status.")
    if frame.duplicated(["scientific_name", "prediction_date"]).any():
        raise ValueError("Potential-first forecast contains duplicate species/date rows.")
    if not frame["forecast_status"].isin({"available", "unavailable"}).all():
        raise ValueError("Potential-first forecast status must be available or unavailable.")
    scores = pd.to_numeric(frame["prediction_score"], errors="raise")
    available = frame["forecast_status"].eq("available")
    if (
        scores[available].isna().any()
        or not np.isfinite(scores[available]).all()
        or not scores[available].between(0, 100).all()
    ):
        raise ValueError("Available potential-first scores must be finite and between 0 and 100.")
    if scores[~available].notna().any():
        raise ValueError("Unavailable potential-first forecasts cannot have a score.")
    return frame


def _validate_weather(frame: pd.DataFrame, pathway: str) -> pd.DataFrame:
    if not {"date", "probability"}.issubset(frame.columns):
        raise ValueError(f"{pathway} forecast requires date and probability columns.")
    validated = frame[["date", "probability"]].copy()
    validated["date"] = pd.to_datetime(validated["date"], errors="raise").dt.date
    validated["probability"] = pd.to_numeric(validated["probability"], errors="raise")
    if validated["date"].duplicated().any():
        raise ValueError(f"{pathway} forecast dates must be unique.")
    if (
        validated["probability"].isna().any()
        or not np.isfinite(validated["probability"]).all()
        or not validated["probability"].between(0, 1).all()
    ):
        raise ValueError(f"{pathway} forecast values must be finite and between 0 and 1.")
    return validated.sort_values("date")


def _regional_evidence(
    species: str,
    occurrences: pd.DataFrame,
) -> tuple[int, int]:
    required = {"species", "country", "record_count"}
    if not required.issubset(occurrences.columns):
        raise ValueError(
            f"Western European occurrence data is missing columns: {sorted(required - set(occurrences.columns))}"
        )
    rows = occurrences.loc[
        occurrences["species"].eq(species)
        & occurrences["country"].isin(NEIGHBOR_COUNTRIES)
    ].copy()
    counts = pd.to_numeric(rows["record_count"], errors="raise")
    if counts.isna().any() or not np.isfinite(counts).all() or counts.lt(0).any():
        raise ValueError(f"Invalid neighboring-country occurrence counts for {species}.")
    positive = rows.loc[counts.gt(0)]
    return int(positive["country"].nunique()), int(counts.sum())


def build_forecast(
    candidates: pd.DataFrame,
    occurrences: pd.DataFrame,
    pathway_forecasts: dict[str, pd.DataFrame],
    *,
    generated_at: datetime | None = None,
) -> pd.DataFrame:
    """Rank candidates using regional occurrence evidence and capped guild weather support.

    The Dutch Birding game points and prediction counts are intentionally not
    model inputs. The output score is a ranking index, not an occurrence probability.
    """
    _validate_candidates(candidates)
    eligible = candidates.loc[
        candidates["accepted_record_status"].eq("no_accepted_record_found")
    ]
    if eligible.empty:
        raise ValueError("No potential-first candidates passed the accepted-record screen.")

    generated_at = generated_at or datetime.now(timezone.utc)
    if generated_at.tzinfo is None:
        raise ValueError("Forecast generation time must include a timezone.")
    generated_at = generated_at.astimezone(timezone.utc)

    weather_by_pathway = {
        pathway: _validate_weather(frame, pathway)
        for pathway, frame in pathway_forecasts.items()
        if pathway in WEATHER_THRESHOLDS
    }

    rows: list[dict[str, object]] = []
    for _, candidate in eligible.iterrows():
        pathway = str(candidate["pathway"])
        threshold = WEATHER_THRESHOLDS[pathway]
        weather = weather_by_pathway.get(pathway)
        neighbor_country_count, neighbor_record_count = _regional_evidence(
            str(candidate["english_name"]), occurrences
        )
        baseline_score = min(
            40.0,
            4.0 * neighbor_country_count + 2.0 * np.log1p(neighbor_record_count),
        )
        has_regional_evidence = neighbor_record_count > 0

        if weather is None or weather.empty:
            rows.append(
                _forecast_row(
                    candidate,
                    generated_at,
                    None,
                    None,
                    None,
                    neighbor_country_count,
                    neighbor_record_count,
                    "unavailable",
                    baseline_score=baseline_score,
                    has_regional_evidence=has_regional_evidence,
                )
            )
            continue

        for forecast in weather.itertuples(index=False):
            weather_index = min(
                100.0, 100.0 * float(forecast.probability) / threshold
            )
            weather_bonus = min(MAX_WEATHER_BONUS, weather_index / 100.0 * MAX_WEATHER_BONUS)
            score = min(100.0, baseline_score + weather_bonus)
            rows.append(
                _forecast_row(
                    candidate,
                    generated_at,
                    forecast.date.isoformat(),
                    score,
                    weather_index,
                    neighbor_country_count,
                    neighbor_record_count,
                    "available",
                    baseline_score=baseline_score,
                    weather_bonus=weather_bonus,
                    has_regional_evidence=has_regional_evidence,
                )
            )

    result = pd.DataFrame(rows)
    result = result.sort_values(
        ["prediction_score", "baseline_index", "dutch_name"],
        ascending=[False, False, True],
        na_position="last",
        kind="stable",
    ).reset_index(drop=True)
    return result


def _forecast_row(
    candidate: pd.Series,
    generated_at: datetime,
    prediction_date: str | None,
    prediction_score: float | None,
    weather_index: float | None,
    neighbor_country_count: int,
    neighbor_record_count: int,
    forecast_status: str,
    *,
    baseline_score: float | None = None,
    weather_bonus: float | None = None,
    has_regional_evidence: bool = False,
) -> dict[str, object]:
    baseline = baseline_score if baseline_score is not None else 0.0
    if forecast_status != "available":
        quality = "Insufficient"
        factors = (
            "Current pathway forecast is unavailable; no near-term arrival "
            "signal can be estimated."
        )
    else:
        quality = "Low" if has_regional_evidence else "Insufficient"
        regional = (
            f"{neighbor_record_count} GBIF records across "
            f"{neighbor_country_count} neighboring countries"
            if has_regional_evidence
            else "no neighboring-country records in the available GBIF snapshot"
        )
        factors = (
            f"{regional}; {candidate['pathway']} guild weather index "
            f"{weather_index:.0f}/100 on {prediction_date} "
            "(pathway-level, not species-specific)."
        )

    return {
        "dutch_name": candidate["dutch_name"],
        "english_name": candidate["english_name"],
        "scientific_name": candidate["scientific_name"],
        "pathway": candidate["pathway"],
        "origin_region": candidate["origin_region"],
        "prediction_score": (
            round(float(prediction_score)) if prediction_score is not None else None
        ),
        "prediction_date": prediction_date,
        "baseline_index": round(baseline),
        "weather_index": (
            round(float(weather_index)) if weather_index is not None else None
        ),
        "weather_adjustment": (
            round(float(weather_bonus)) if weather_bonus is not None else None
        ),
        "neighbor_country_count": neighbor_country_count,
        "neighbor_record_count": neighbor_record_count,
        "evidence_quality": quality,
        "forecast_status": forecast_status,
        "main_factors": factors,
        "accepted_record_status": candidate["accepted_record_status"],
        "status_evidence": candidate["status_evidence"],
        "game_points": candidate["game_points"],
        "game_prediction_count": candidate["game_prediction_count"],
        "generated_at": generated_at.isoformat(),
    }


def save_forecast(frame: pd.DataFrame, path: Path = FORECAST_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
