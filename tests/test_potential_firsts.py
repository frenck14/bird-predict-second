from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.potential_firsts import (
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
            ("Common Bird", "United Kingdom", 3),
            ("Common Bird", "Belgium", 2),
            ("Outside Region", "France", 100),
        ],
        columns=["species", "country", "record_count"],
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


def test_candidate_loader_filters_records_and_rejects_bad_taxa(tmp_path: Path):
    path = tmp_path / "candidates.csv"
    _candidates().to_csv(path, index=False)
    loaded = load_candidates(path)
    assert loaded["english_name"].tolist() == ["Common Bird", "Rare Bird"]

    frame = pd.read_csv(path)
    frame.loc[1, "scientific_name"] = frame.loc[0, "scientific_name"]
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="must be unique"):
        load_candidates(path)


def test_forecast_uses_bounded_weather_and_not_game_points_or_counts():
    candidates = _candidates()
    forecast = build_forecast(
        candidates,
        _occurrences(),
        _weather(),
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


def _show_potential_firsts(path: str) -> None:
    from pathlib import Path
    from unittest.mock import patch

    import app

    with patch.object(app, "POTENTIAL_FIRSTS_FORECAST_FILE", Path(path)):
        app.show_potential_firsts()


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
