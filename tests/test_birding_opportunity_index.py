import pandas as pd
import pytest

from src.birding_opportunity_index import _csv_species
from src.eastern_target_species import save_eastern_target_species


def test_csv_species_reads_eastern_export_index_score(tmp_path) -> None:
    frame = pd.DataFrame(
        [
            {
                "date": "2026-12-16",
                "horizon_days": 1,
                "rank": 1,
                "species": "Test bird",
                "probability": 0.127,
                "historical_percentile": 55.0,
                "historical_label": "Typical",
                "star_rating": 2,
            }
        ]
    )
    csv_path = tmp_path / "eastern_target_species.csv"
    save_eastern_target_species(frame, csv_path, tmp_path / "targets.json")

    assert _csv_species(
        csv_path, 1, pd.Timestamp("2026-12-16"), as_index_score=True
    ) == ["Test bird (12.7 / 100)"]


def test_csv_species_reports_missing_score_column(tmp_path) -> None:
    csv_path = tmp_path / "eastern_target_species.csv"
    csv_path.write_text(
        "date,horizon_days,rank,species\n2026-12-16,1,1,Test bird\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match=r"missing required columns: index_score"):
        _csv_species(
            csv_path, 1, pd.Timestamp("2026-12-16"), as_index_score=True
        )


def test_csv_species_keeps_probability_format_for_seabird_export(tmp_path) -> None:
    csv_path = tmp_path / "target_species.csv"
    csv_path.write_text(
        "date,horizon_days,rank,species,probability\n"
        "2026-12-16,1,1,Test bird,0.127\n",
        encoding="utf-8",
    )

    assert _csv_species(csv_path, 1, pd.Timestamp("2026-12-16")) == [
        "Test bird (13%)"
    ]
