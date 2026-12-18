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
DUTCH_RECORDS_FILE = ROOT / "inputs/next_dutch_firsts/dutch_avifauna_records.csv"
SPECIES_MASTER_FILE = ROOT / "inputs/next_dutch_firsts/species_master.csv"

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
    "name_source",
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
    "name_source",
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
    "arrival_region",
    "arrival_region_index",
    "region_historical_records",
    "region_historical_years",
    "region_coastal_suitability",
    "region_suitability",
    "region_vagrancy_anomaly",
    "evidence_class",
}
OPTIONAL_FORECAST_COLUMNS = {
    "name_source",
    "arrival_region",
    "arrival_region_index",
    "region_historical_records",
    "region_historical_years",
    "region_coastal_suitability",
    "region_suitability",
    "region_vagrancy_anomaly",
    "evidence_class",
}


def load_candidates(
    path: Path = CANDIDATES_FILE,
    *,
    dutch_records_path: Path = DUTCH_RECORDS_FILE,
    species_master_path: Path = SPECIES_MASTER_FILE,
) -> pd.DataFrame:
    candidates = pd.read_csv(path)
    _validate_candidates(candidates)
    _validate_dutch_record_status(
        candidates,
        pd.read_csv(dutch_records_path),
        pd.read_csv(species_master_path),
    )
    eligible = candidates.loc[
        candidates["accepted_record_status"].eq("no_accepted_record_found")
    ].copy()
    if eligible.empty:
        raise ValueError("No potential-first candidates passed the accepted-record screen.")
    return eligible


def _validate_dutch_record_status(
    candidates: pd.DataFrame,
    dutch_records: pd.DataFrame,
    species_master: pd.DataFrame,
) -> None:
    record_columns = {"species", "scientific_name", "record_count"}
    master_columns = {"species", "scientific_name", "dutch_status"}
    if not record_columns.issubset(dutch_records.columns):
        raise ValueError(
            "Dutch avifauna records are missing columns: "
            f"{sorted(record_columns - set(dutch_records.columns))}"
        )
    if not master_columns.issubset(species_master.columns):
        raise ValueError(
            "Species master is missing columns: "
            f"{sorted(master_columns - set(species_master.columns))}"
        )
    if dutch_records["scientific_name"].duplicated().any():
        raise ValueError("Dutch avifauna records must have unique scientific names.")
    if species_master["scientific_name"].duplicated().any():
        raise ValueError("Species master must have unique scientific names.")

    record_index = dutch_records.set_index("scientific_name")
    master_index = species_master.set_index("scientific_name")
    for candidate in candidates.itertuples(index=False):
        scientific_name = candidate.scientific_name
        if scientific_name not in record_index.index or scientific_name not in master_index.index:
            raise ValueError(
                f"No Dutch-record and species-master evidence for {scientific_name}."
            )
        record = record_index.loc[scientific_name]
        master = master_index.loc[scientific_name]
        if record["species"] != candidate.english_name or master["species"] != candidate.english_name:
            raise ValueError(
                f"Dutch-record sources disagree on the name for {scientific_name}."
            )

        record_count = pd.to_numeric(
            pd.Series([record["record_count"]]), errors="raise"
        ).iloc[0]
        if pd.isna(record_count):
            source = record.get("source")
            if not (
                isinstance(source, str)
                and source.startswith("Dutch Avifauna official list: absent")
            ):
                raise ValueError(
                    "Dutch record count is missing without explicit absence evidence "
                    f"for {scientific_name}."
                )
            source_has_record = False
        else:
            if not np.isfinite(record_count) or record_count < 0:
                raise ValueError(f"Invalid Dutch record count for {scientific_name}.")
            source_has_record = record_count > 0
        master_has_record = master["dutch_status"] != "no_dutch_record"
        candidate_has_record = (
            candidate.accepted_record_status == "accepted_record_found"
        )
        if source_has_record != master_has_record or candidate_has_record != master_has_record:
            raise ValueError(
                f"Dutch-record status sources disagree for {scientific_name}."
            )

    candidate_no_record_taxa = set(
        candidates.loc[
            candidates["accepted_record_status"].eq("no_accepted_record_found"),
            "scientific_name",
        ]
    )
    master_no_record_taxa = set(
        species_master.loc[
            species_master["dutch_status"].eq("no_dutch_record"), "scientific_name"
        ]
    )
    if candidate_no_record_taxa != master_no_record_taxa:
        missing = sorted(master_no_record_taxa - candidate_no_record_taxa)
        extra = sorted(candidate_no_record_taxa - master_no_record_taxa)
        raise ValueError(
            "Candidate catalog must include the complete curated no-record set; "
            f"missing={missing}, extra={extra}."
        )


def _validate_candidates(candidates: pd.DataFrame) -> None:
    missing = CANDIDATE_COLUMNS - set(candidates.columns)
    if missing:
        raise ValueError(
            f"Potential-first candidate file is missing columns: {sorted(missing)}"
        )
    names = [
        "dutch_name",
        "english_name",
        "scientific_name",
        "name_source",
        "pathway",
        "origin_region",
    ]
    if candidates[names].isna().any().any():
        raise ValueError("Potential-first candidates must have names and a pathway.")
    if not candidates["accepted_record_status"].isin(
        {"no_accepted_record_found", "accepted_record_found"}
    ).all():
        raise ValueError("Potential-first candidates have an unknown Dutch-record status.")
    if candidates["scientific_name"].duplicated().any():
        raise ValueError("Potential-first candidate scientific names must be unique.")
    if not candidates["pathway"].isin(WEATHER_THRESHOLDS).all():
        raise ValueError("Potential-first candidate pathways must be Atlantic or Eastern.")


def load_forecast(path: Path = FORECAST_FILE) -> pd.DataFrame:
    frame = pd.read_csv(path)
    missing = (FORECAST_COLUMNS - OPTIONAL_FORECAST_COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"Potential-first forecast is missing columns: {sorted(missing)}")
    for column in OPTIONAL_FORECAST_COLUMNS - set(frame.columns):
        frame[column] = (
            "Unavailable"
            if column in {"arrival_region", "name_source"}
            else np.nan
        )
    frame["arrival_region"] = frame["arrival_region"].fillna("Unavailable")
    if "neighbor_record_count" in frame:
        has_regional_evidence = (
            pd.to_numeric(frame["neighbor_record_count"], errors="coerce")
            .fillna(0)
            .gt(0)
        )
    else:
        has_regional_evidence = frame["evidence_quality"].eq("Low")
    derived_evidence = pd.Series(
        np.where(
            has_regional_evidence,
            "Regional evidence (low confidence)",
            "Speculative (insufficient regional evidence)",
        ),
        index=frame.index,
    )
    frame["evidence_class"] = frame["evidence_class"].fillna(derived_evidence)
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
    region_scores = pd.to_numeric(frame["arrival_region_index"], errors="raise")
    if (
        region_scores.notna().any()
        and (
            not np.isfinite(region_scores.dropna()).all()
            or not region_scores.dropna().between(0, 100).all()
        )
    ):
        raise ValueError("Arrival-region indices must be finite and between 0 and 100.")
    return frame


def _validate_location_forecast(frame: pd.DataFrame, pathway: str) -> pd.DataFrame:
    required = {"date", "country", "forecast_probability"}
    if not required.issubset(frame.columns) or not (
        {"nearest_site", "location"} & set(frame.columns)
    ):
        raise ValueError(
            f"{pathway} location forecast requires date, country, location, "
            "and forecast_probability columns."
        )
    validated = frame.copy()
    validated["date"] = pd.to_datetime(validated["date"], errors="raise").dt.date
    validated["forecast_probability"] = pd.to_numeric(
        validated["forecast_probability"], errors="raise"
    )
    if (
        validated["forecast_probability"].isna().any()
        or not np.isfinite(validated["forecast_probability"]).all()
        or not validated["forecast_probability"].between(0, 1).all()
    ):
        raise ValueError(
            f"{pathway} location forecast values must be finite and between 0 and 1."
        )
    validated = validated.loc[validated["country"].astype(str).str.upper().eq("NL")].copy()
    location = (
        validated["location"]
        if "location" in validated
        else pd.Series(pd.NA, index=validated.index, dtype="string")
    )
    validated["arrival_region"] = (
        validated["nearest_site"].fillna(location)
        if "nearest_site" in validated
        else location
    )
    validated["arrival_region"] = validated["arrival_region"].astype("string").str.strip()
    validated = validated.loc[
        validated["arrival_region"].notna() & validated["arrival_region"].ne("")
    ]
    return validated


def _best_arrival_regions(
    pathway_location_forecasts: dict[str, pd.DataFrame] | None,
) -> dict[str, dict[object, dict[str, object]]]:
    result: dict[str, dict[object, dict[str, object]]] = {}
    for pathway, frame in (pathway_location_forecasts or {}).items():
        if pathway not in WEATHER_THRESHOLDS:
            continue
        validated = _validate_location_forecast(frame, pathway)
        if validated.empty:
            result[pathway] = {}
            continue
        validated = validated.sort_values(
            ["date", "forecast_probability", "arrival_region"],
            ascending=[True, False, True],
            kind="stable",
        ).drop_duplicates("date")
        records: dict[object, dict[str, object]] = {}
        for row in validated.to_dict(orient="records"):
            records[row["date"]] = {
                "arrival_region": str(row["arrival_region"]),
                "arrival_region_index": round(float(row["forecast_probability"]) * 100),
                "region_historical_records": _optional_float(row.get("historical_records")),
                "region_historical_years": _optional_float(row.get("historical_years")),
                "region_coastal_suitability": _optional_float(row.get("coastal_suitability")),
                "region_suitability": _optional_float(row.get("regional_suitability")),
                "region_vagrancy_anomaly": _optional_float(row.get("anomaly_score")),
            }
        result[pathway] = records
    return result


def _optional_float(value: object) -> float | None:
    if value is None or pd.isna(value):
        return None
    number = float(value)
    if not np.isfinite(number):
        raise ValueError("Regional forecast evidence values must be finite.")
    return number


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
    scientific_name: str,
    occurrences: pd.DataFrame,
) -> tuple[int | None, int | None, bool]:
    required = {
        "species",
        "scientific_name",
        "country",
        "record_count",
        "source",
    }
    if not required.issubset(occurrences.columns):
        raise ValueError(
            f"Western European occurrence data is missing columns: {sorted(required - set(occurrences.columns))}"
        )
    rows = occurrences.loc[
        occurrences["scientific_name"].eq(scientific_name)
        & occurrences["country"].isin(NEIGHBOR_COUNTRIES)
    ].copy()
    counts = pd.to_numeric(rows["record_count"], errors="raise")
    missing_counts = counts.isna()
    if (
        (missing_counts & rows["source"].ne("manual_review_required")).any()
        or not np.isfinite(counts.dropna()).all()
        or counts.dropna().lt(0).any()
    ):
        raise ValueError(
            f"Invalid neighboring-country occurrence counts for {scientific_name}."
        )
    positive = rows.loc[counts.fillna(0).gt(0)]
    data_complete = (
        NEIGHBOR_COUNTRIES.issubset(set(rows["country"]))
        and not missing_counts.any()
    )
    neighbor_country_count = int(positive["country"].nunique())
    neighbor_record_count = (
        int(counts.sum(min_count=1)) if counts.notna().any() else None
    )
    if not data_complete:
        if neighbor_country_count == 0:
            neighbor_country_count = None
        if neighbor_record_count == 0:
            neighbor_record_count = None
    return (
        neighbor_country_count,
        neighbor_record_count,
        data_complete,
    )


def build_forecast(
    candidates: pd.DataFrame,
    occurrences: pd.DataFrame,
    pathway_forecasts: dict[str, pd.DataFrame],
    *,
    pathway_location_forecasts: dict[str, pd.DataFrame] | None = None,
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
    regions_by_pathway = _best_arrival_regions(pathway_location_forecasts)

    rows: list[dict[str, object]] = []
    for _, candidate in eligible.iterrows():
        pathway = str(candidate["pathway"])
        threshold = WEATHER_THRESHOLDS[pathway]
        weather = weather_by_pathway.get(pathway)
        (
            neighbor_country_count,
            neighbor_record_count,
            regional_data_complete,
        ) = _regional_evidence(str(candidate["scientific_name"]), occurrences)
        known_neighbor_country_count = neighbor_country_count or 0
        known_neighbor_record_count = neighbor_record_count or 0
        baseline_score = min(
            40.0,
            4.0 * known_neighbor_country_count
            + 2.0 * np.log1p(known_neighbor_record_count),
        )
        has_regional_evidence = known_neighbor_record_count > 0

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
                    regional_data_complete=regional_data_complete,
                    regional_outlook=None,
                )
            )
            continue

        for forecast in weather.itertuples(index=False):
            weather_index = min(
                100.0, 100.0 * float(forecast.probability) / threshold
            )
            weather_bonus = min(MAX_WEATHER_BONUS, weather_index / 100.0 * MAX_WEATHER_BONUS)
            score = min(100.0, baseline_score + weather_bonus)
            regional_outlook = regions_by_pathway.get(pathway, {}).get(forecast.date)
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
                    regional_data_complete=regional_data_complete,
                    regional_outlook=regional_outlook,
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
    neighbor_country_count: int | None,
    neighbor_record_count: int | None,
    forecast_status: str,
    *,
    baseline_score: float | None = None,
    weather_bonus: float | None = None,
    has_regional_evidence: bool = False,
    regional_data_complete: bool = True,
    regional_outlook: dict[str, object] | None = None,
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
        if has_regional_evidence and regional_data_complete:
            regional = (
                f"{neighbor_record_count} GBIF records across "
                f"{neighbor_country_count} neighboring countries"
            )
        elif has_regional_evidence:
            regional = (
                f"at least {neighbor_record_count} GBIF records across "
                f"{neighbor_country_count} neighboring countries; other "
                "neighboring-country counts require manual review"
            )
        elif not regional_data_complete:
            regional = "neighboring-country GBIF counts are incomplete and require manual review"
        else:
            regional = "no neighboring-country records in the available GBIF snapshot"
        factors = (
            f"Score inputs: {regional}; {candidate['pathway']} guild weather index "
            f"{weather_index:.0f}/100 on {prediction_date} "
            "(pathway-level, not species-specific)."
        )
        if regional_outlook is not None:
            factors += (
                f" Supporting regional context (not a score input): Dutch arrival-region "
                f"proxy {regional_outlook['arrival_region']} "
                f"(guild index {regional_outlook['arrival_region_index']}/100; "
                "not species-specific or calibrated)."
            )
            history = regional_outlook.get("region_historical_records")
            years = regional_outlook.get("region_historical_years")
            if history is not None and years is not None:
                factors += f" Existing site history: {history:g} records across {years:g} years."
            anomaly = regional_outlook.get("region_vagrancy_anomaly")
            if anomaly is not None:
                factors += f" Guild vagrancy anomaly index: {anomaly:.3f}."

    if has_regional_evidence:
        evidence_class = (
            "Regional evidence (low confidence)"
            if regional_data_complete
            else "Regional evidence (low confidence; incomplete GBIF coverage)"
        )
    elif not regional_data_complete:
        evidence_class = "Speculative (neighboring-country data incomplete)"
    else:
        evidence_class = "Speculative (insufficient regional evidence)"
    return {
        "dutch_name": candidate["dutch_name"],
        "english_name": candidate["english_name"],
        "scientific_name": candidate["scientific_name"],
        "name_source": candidate["name_source"],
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
        "arrival_region": (
            str(regional_outlook["arrival_region"])
            if regional_outlook is not None
            else "Unavailable"
        ),
        "arrival_region_index": (
            regional_outlook["arrival_region_index"]
            if regional_outlook is not None
            else None
        ),
        "region_historical_records": (
            regional_outlook.get("region_historical_records")
            if regional_outlook is not None
            else None
        ),
        "region_historical_years": (
            regional_outlook.get("region_historical_years")
            if regional_outlook is not None
            else None
        ),
        "region_coastal_suitability": (
            regional_outlook.get("region_coastal_suitability")
            if regional_outlook is not None
            else None
        ),
        "region_suitability": (
            regional_outlook.get("region_suitability")
            if regional_outlook is not None
            else None
        ),
        "region_vagrancy_anomaly": (
            regional_outlook.get("region_vagrancy_anomaly")
            if regional_outlook is not None
            else None
        ),
        "evidence_class": evidence_class,
        "accepted_record_status": candidate["accepted_record_status"],
        "status_evidence": candidate["status_evidence"],
        "game_points": candidate["game_points"],
        "game_prediction_count": candidate["game_prediction_count"],
        "generated_at": generated_at.isoformat(),
    }


def save_forecast(frame: pd.DataFrame, path: Path = FORECAST_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
