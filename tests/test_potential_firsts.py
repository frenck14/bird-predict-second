from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.potential_firsts import (
    SPECIES_MASTER_FILE,
    build_forecast,
    load_candidates,
    load_forecast,
    save_forecast,
)


def _candidates() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "dutch_name": "Common Bird",
                "english_name": "Common Bird",
                "scientific_name": "Birdus commonus",
                "name_source": "Test taxonomy source",
                "pathway": "Atlantic",
                "origin_region": "North America",
                "accepted_record_status": "no_accepted_record_found",
                "status_evidence": "Screened against checklist",
                "game_points": 124,
                "game_prediction_count": 9,
            },
            {
                "dutch_name": "Rare Bird",
                "english_name": "Rare Bird",
                "scientific_name": "Birdus rarus",
                "name_source": "Test taxonomy source",
                "pathway": "Atlantic",
                "origin_region": "North America",
                "accepted_record_status": "no_accepted_record_found",
                "status_evidence": "Screened against checklist",
                "game_points": 1,
                "game_prediction_count": 99,
            },
            {
                "dutch_name": "Recorded Bird",
                "english_name": "Recorded Bird",
                "scientific_name": "Birdus recordedus",
                "name_source": "Test taxonomy source",
                "pathway": "Atlantic",
                "origin_region": "North America",
                "accepted_record_status": "accepted_record_found",
                "status_evidence": "Accepted record",
                "game_points": 0,
                "game_prediction_count": 1,
            },
        ]
    )


def _occurrences() -> pd.DataFrame:
    return pd.DataFrame(
        [
            ("Common Bird", "Birdus commonus", "United Kingdom", 3, "GBIF"),
            ("Common Bird", "Birdus commonus", "Belgium", 2, "GBIF"),
            ("Common Bird", "Birdus commonus", "Ireland", 0, "GBIF"),
            ("Common Bird", "Birdus commonus", "Germany", 0, "GBIF"),
            ("Common Bird", "Birdus commonus", "Denmark", 0, "GBIF"),
            ("Rare Bird", "Birdus rarus", "United Kingdom", float("nan"), "manual_review_required"),
            ("Rare Bird", "Birdus rarus", "Ireland", float("nan"), "manual_review_required"),
            ("Rare Bird", "Birdus rarus", "Belgium", float("nan"), "manual_review_required"),
            ("Rare Bird", "Birdus rarus", "Germany", float("nan"), "manual_review_required"),
            ("Rare Bird", "Birdus rarus", "Denmark", float("nan"), "manual_review_required"),
            ("Outside Region", "Birdus outside", "France", 100, "GBIF"),
        ],
        columns=["species", "scientific_name", "country", "record_count", "source"],
    )


def _weather() -> dict[str, pd.DataFrame]:
    return {
        "Atlantic": pd.DataFrame(
            [
                {"date": "2026-12-18", "probability": 0.20},
                {"date": "2026-12-19", "probability": 0.00},
            ]
        )
    }


def _location_forecasts() -> dict[str, pd.DataFrame]:
    return {
        "Atlantic": pd.DataFrame(
            [
                {
                    "date": "2026-12-18",
                    "country": "NL",
                    "location": "Coastal cell A",
                    "nearest_site": "Wadden Islands",
                    "forecast_probability": 0.60,
                    "historical_records": 31,
                    "historical_years": 9,
                    "coastal_suitability": 0.8,
                    "regional_suitability": 1.2,
                    "anomaly_score": 0.125,
                },
                {
                    "date": "2026-12-18",
                    "country": "NL",
                    "location": "Coastal cell B",
                    "nearest_site": "Zeeland",
                    "forecast_probability": 0.40,
                    "historical_records": 12,
                    "historical_years": 4,
                    "coastal_suitability": 0.6,
                    "regional_suitability": 0.9,
                    "anomaly_score": 0.05,
                },
                {
                    "date": "2026-12-19",
                    "country": "NL",
                    "location": "Coastal cell C",
                    "nearest_site": "Texel",
                    "forecast_probability": 0.90,
                    "historical_records": 50,
                    "historical_years": 12,
                    "coastal_suitability": 0.9,
                    "regional_suitability": 1.3,
                    "anomaly_score": 0.2,
                },
            ]
        )
    }


def _write_eligibility_sources(tmp_path: Path, candidates: pd.DataFrame) -> tuple[Path, Path]:
    records_path = tmp_path / "dutch_avifauna_records.csv"
    master_path = tmp_path / "species_master.csv"
    recorded_status = candidates["accepted_record_status"].eq("accepted_record_found")
    pd.DataFrame(
        {
            "species": candidates["english_name"],
            "scientific_name": candidates["scientific_name"],
            "record_count": recorded_status.map(
                {True: 1, False: pd.NA}
            ).astype("Int64"),
            "source": recorded_status.map(
                {
                    True: "CDNA accepted record evidence",
                    False: "Dutch Avifauna official list: absent",
                }
            ),
        }
    ).to_csv(records_path, index=False)
    pd.DataFrame(
        {
            "species": candidates["english_name"],
            "scientific_name": candidates["scientific_name"],
            "dutch_status": recorded_status.map(
                {
                    True: "rare_dutch_vagrant",
                    False: "no_dutch_record",
                }
            ),
        }
    ).to_csv(master_path, index=False)
    return records_path, master_path


def test_candidate_loader_filters_records_and_rejects_bad_taxa(tmp_path: Path):
    candidates = _candidates()
    path = tmp_path / "candidates.csv"
    candidates.to_csv(path, index=False)
    records_path, master_path = _write_eligibility_sources(tmp_path, candidates)
    loaded = load_candidates(
        path,
        dutch_records_path=records_path,
        species_master_path=master_path,
    )
    assert loaded["english_name"].tolist() == ["Common Bird", "Rare Bird"]

    frame = pd.read_csv(path)
    frame.loc[1, "scientific_name"] = frame.loc[0, "scientific_name"]
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="must be unique"):
        load_candidates(
            path,
            dutch_records_path=records_path,
            species_master_path=master_path,
        )


def test_repository_candidates_match_no_record_sources():
    loaded = load_candidates()
    master = pd.read_csv(SPECIES_MASTER_FILE)
    expected_taxa = set(
        master.loc[master["dutch_status"].eq("no_dutch_record"), "scientific_name"]
    )
    assert len(loaded) == 25
    assert set(loaded["scientific_name"]) == expected_taxa
    assert loaded["accepted_record_status"].eq("no_accepted_record_found").all()
    names = loaded.set_index("scientific_name")["dutch_name"]
    assert names["Passerina ciris"] == "Purpergors"
    assert names["Leiothlypis ruficapilla"] == "Nashvillezanger"


def test_missing_dutch_record_count_requires_explicit_absence_evidence(
    tmp_path: Path,
):
    candidates = _candidates().iloc[:2].copy()
    candidate_path = tmp_path / "candidates.csv"
    candidates.to_csv(candidate_path, index=False)
    records_path, master_path = _write_eligibility_sources(tmp_path, candidates)
    records = pd.read_csv(records_path)
    records.loc[0, "source"] = "Source unavailable"
    records.to_csv(records_path, index=False)

    with pytest.raises(ValueError, match="missing without explicit absence evidence"):
        load_candidates(
            candidate_path,
            dutch_records_path=records_path,
            species_master_path=master_path,
        )


def test_candidate_loader_rejects_conflicting_dutch_record_sources(tmp_path: Path):
    candidates = _candidates()
    path = tmp_path / "candidates.csv"
    candidates.to_csv(path, index=False)
    records_path, master_path = _write_eligibility_sources(tmp_path, candidates)
    records = pd.read_csv(records_path)
    records.loc[0, "record_count"] = 1
    records.to_csv(records_path, index=False)

    with pytest.raises(ValueError, match="sources disagree"):
        load_candidates(
            path,
            dutch_records_path=records_path,
            species_master_path=master_path,
        )


def test_forecast_uses_bounded_weather_and_not_game_points_or_counts():
    candidates = _candidates()
    forecast = build_forecast(
        candidates,
        _occurrences(),
        _weather(),
        pathway_location_forecasts=_location_forecasts(),
        generated_at=datetime(2026, 12, 17, tzinfo=timezone.utc),
    )
    assert set(forecast["english_name"]) == {"Common Bird", "Rare Bird"}
    assert forecast.groupby("scientific_name").size().to_dict() == {
        "Birdus commonus": 2,
        "Birdus rarus": 2,
    }
    common = forecast.loc[forecast["scientific_name"].eq("Birdus commonus")]
    rare = forecast.loc[forecast["scientific_name"].eq("Birdus rarus")]
    assert common["prediction_score"].max() <= common["baseline_index"].max() + 5
    assert rare["prediction_score"].max() == 5
    assert common["evidence_quality"].eq("Low").all()
    assert rare["evidence_quality"].eq("Insufficient").all()
    assert common["weather_adjustment"].max() == 5
    assert "not species-specific" in common.iloc[0]["main_factors"]
    assert "probability" not in " ".join(forecast["main_factors"]).lower()
    assert common.loc[
        common["prediction_date"].eq("2026-12-18"), "arrival_region"
    ].item() == "Wadden Islands"
    assert common.loc[
        common["prediction_date"].eq("2026-12-18"), "arrival_region_index"
    ].item() == 60
    assert common.loc[
        common["prediction_date"].eq("2026-12-18"), "region_coastal_suitability"
    ].item() == 0.8
    assert common.loc[
        common["prediction_date"].eq("2026-12-18"), "region_suitability"
    ].item() == 1.2
    assert "31 records across 9 years" in common.iloc[0]["main_factors"]
    assert "Guild vagrancy anomaly index" in common.iloc[0]["main_factors"]
    assert "not a score input" in common.iloc[0]["main_factors"]
    assert rare["evidence_class"].eq(
        "Speculative (neighboring-country data incomplete)"
    ).all()
    assert "counts are incomplete" in rare.iloc[0]["main_factors"]
    assert "arrival_probability" not in forecast.columns

    changed_game_data = candidates.copy()
    changed_game_data["game_points"] = 0
    changed_game_data["game_prediction_count"] = 10000
    changed = build_forecast(changed_game_data, _occurrences(), _weather())
    assert changed["prediction_score"].tolist() == forecast["prediction_score"].tolist()


def test_invalid_weather_and_forecast_schema_fail_explicitly():
    invalid = _weather()
    invalid["Atlantic"].loc[0, "probability"] = 1.1
    with pytest.raises(ValueError, match="between 0 and 1"):
        build_forecast(_candidates(), _occurrences(), invalid)

    with pytest.raises(ValueError, match="requires date and probability"):
        build_forecast(
            _candidates(),
            _occurrences(),
            {"Atlantic": pd.DataFrame({"date": ["2026-12-18"]})},
        )

    bad_locations = _location_forecasts()
    bad_locations["Atlantic"].loc[0, "forecast_probability"] = 1.1
    with pytest.raises(ValueError, match="between 0 and 1"):
        build_forecast(
            _candidates(),
            _occurrences(),
            _weather(),
            pathway_location_forecasts=bad_locations,
        )


def test_missing_occurrence_coverage_is_not_treated_as_zero_records():
    occurrences = _occurrences().loc[
        lambda frame: frame["species"].ne("Rare Bird")
    ]
    forecast = build_forecast(_candidates(), occurrences, _weather())
    rare = forecast.loc[forecast["english_name"].eq("Rare Bird")].iloc[0]
    assert rare["evidence_class"] == "Speculative (neighboring-country data incomplete)"
    assert "counts are incomplete" in rare["main_factors"]
    assert pd.isna(rare["neighbor_record_count"])
    assert pd.isna(rare["neighbor_country_count"])


def test_partial_zero_occurrence_counts_remain_unknown():
    occurrences = _occurrences()
    rare_rows = occurrences["species"].eq("Rare Bird")
    first_rare_row = occurrences.index[rare_rows][0]
    occurrences.loc[first_rare_row, "record_count"] = 0
    occurrences.loc[first_rare_row, "source"] = "GBIF"
    forecast = build_forecast(_candidates(), occurrences, _weather())
    rare = forecast.loc[forecast["english_name"].eq("Rare Bird")].iloc[0]
    assert pd.isna(rare["neighbor_record_count"])
    assert pd.isna(rare["neighbor_country_count"])
    assert "counts are incomplete" in rare["main_factors"]


def test_occurrence_evidence_matches_scientific_name_not_common_name():
    occurrences = _occurrences()
    occurrences.loc[
        occurrences["species"].eq("Common Bird"), "scientific_name"
    ] = "Birdus differentus"
    forecast = build_forecast(_candidates(), occurrences, _weather())
    common = forecast.loc[forecast["english_name"].eq("Common Bird")].iloc[0]
    assert pd.isna(common["neighbor_record_count"])
    assert common["baseline_index"] == 0
    assert "counts are incomplete" in common["main_factors"]


def test_forecast_output_round_trips_and_rejects_accepted_record(tmp_path: Path):
    forecast = build_forecast(_candidates(), _occurrences(), _weather())
    path = tmp_path / "forecast.csv"
    save_forecast(forecast, path)
    loaded = load_forecast(path)
    assert len(loaded) == 4
    loaded.loc[0, "accepted_record_status"] = "accepted_record_found"
    loaded.to_csv(path, index=False)
    with pytest.raises(ValueError, match="unverified status"):
        load_forecast(path)


def test_legacy_forecast_schema_remains_readable_without_regional_context(
    tmp_path: Path,
):
    forecast = build_forecast(_candidates(), _occurrences(), _weather())
    legacy = forecast.drop(
        columns=[
            "arrival_region",
            "arrival_region_index",
            "region_historical_records",
            "region_historical_years",
            "region_coastal_suitability",
            "region_suitability",
            "region_vagrancy_anomaly",
            "evidence_class",
        ]
    )
    path = tmp_path / "legacy_forecast.csv"
    legacy.to_csv(path, index=False)
    loaded = load_forecast(path)
    assert loaded["arrival_region"].eq("Unavailable").all()
    assert loaded["evidence_class"].str.startswith(
        ("Regional evidence", "Speculative")
    ).all()


def _show_potential_firsts(path: str) -> None:
    from pathlib import Path
    from unittest.mock import patch

    import app

    with patch.object(app, "POTENTIAL_FIRSTS_FORECAST_FILE", Path(path)):
        app.show_potential_firsts()


def _show_new_species(path: str) -> None:
    from pathlib import Path
    from unittest.mock import patch

    import app

    with patch.object(app, "POTENTIAL_FIRSTS_FORECAST_FILE", Path(path)):
        app.show_new_species()


def _candidate_pool(count: int) -> pd.DataFrame:
    template = _candidates().iloc[0].to_dict()
    return pd.DataFrame(
        [
            {
                **template,
                "dutch_name": f"Candidate {index:02}",
                "english_name": f"Candidate {index:02}",
                "scientific_name": f"Birdus candidate{index:02}",
            }
            for index in range(count)
        ]
    )


def test_streamlit_potential_firsts_shows_ranked_species_and_full_list(tmp_path: Path):
    forecast = build_forecast(_candidates(), _occurrences(), _weather())
    path = tmp_path / "forecast.csv"
    save_forecast(forecast, path)
    at = AppTest.from_function(
        _show_potential_firsts,
        args=(str(path),),
        default_timeout=30,
    ).run()

    assert not at.exception
    assert any("Potential Firsts for the Netherlands" in item.value for item in at.subheader)
    assert any("not calibrated probabilities" in item.value for item in at.caption)
    assert at.dataframe[0].value["english_name"].tolist() == [
        "Common Bird",
        "Rare Bird",
    ]
    full_list = at.dataframe[1].value
    assert set(full_list["english_name"]) == {"Common Bird", "Rare Bird"}
    assert {"game_points", "game_prediction_count"}.issubset(full_list.columns)


def test_new_species_page_uses_existing_ranked_forecast(tmp_path: Path):
    forecast = build_forecast(
        _candidates(),
        _occurrences(),
        _weather(),
        pathway_location_forecasts=_location_forecasts(),
    )
    path = tmp_path / "forecast.csv"
    save_forecast(forecast, path)
    at = AppTest.from_function(
        _show_new_species,
        args=(str(path),),
        default_timeout=30,
    ).run()

    assert not at.exception
    assert any(item.value == "🆕 New Species" for item in at.title)
    assert at.dataframe[0].value["arrival_region"].tolist() == [
        "Wadden Islands",
        "Wadden Islands",
    ]
    assert len(at.dataframe) == 1


def test_new_species_page_hides_full_list_at_ten_candidates(tmp_path: Path):
    forecast = build_forecast(_candidate_pool(10), _occurrences(), _weather())
    path = tmp_path / "forecast.csv"
    save_forecast(forecast, path)
    at = AppTest.from_function(
        _show_new_species,
        args=(str(path),),
        default_timeout=30,
    ).run()

    assert not at.exception
    assert len(at.dataframe) == 1
    assert len(at.dataframe[0].value) == 10


def test_new_species_page_limits_main_table_and_shows_all_candidates(tmp_path: Path):
    candidates = _candidate_pool(11)
    forecast = build_forecast(candidates, _occurrences(), _weather())
    path = tmp_path / "forecast.csv"
    save_forecast(forecast, path)
    at = AppTest.from_function(
        _show_new_species,
        args=(str(path),),
        default_timeout=30,
    ).run()

    assert not at.exception
    assert len(at.dataframe) == 2
    assert len(at.dataframe[0].value) == 10
    assert len(at.dataframe[1].value) == 11
    assert set(at.dataframe[1].value["scientific_name"]) == set(
        candidates["scientific_name"]
    )
    assert {
        "main_factors",
        "neighbor_record_count",
        "status_evidence",
        "name_source",
    }.issubset(at.dataframe[1].value.columns)
