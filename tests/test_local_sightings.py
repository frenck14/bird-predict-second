from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from src import local_sightings as sightings


NOW = datetime.now(sightings.LOCAL_TIMEZONE)
TODAY = NOW.strftime("%Y-%m-%d")


def _observation(**values: object) -> dict:
    return {
        "speciesCode": "x", "comName": "Great Tit", "sciName": "Parus major",
        "obsDt": f"{TODAY} 00:01", "locName": "Bloemendaal", "lat": 52.40,
        "lng": 4.62, "subId": "S1", "obsValid": True, "obsReviewed": False,
        **values,
    }


class _Session:
    def __init__(self, status: int = 200) -> None:
        self.status = status

    def get(self, url: str, **_: object):
        notable = url.endswith("/notable")
        payload = [_observation()]
        if notable:
            payload = [
                _observation(
                    speciesCode="y", comName="Brant (Black)",
                    sciName="Branta bernicla nigricans", subId="S2", howMany=2,
                    locName="Amsterdamse Waterleidingduinen", lat=52.34,
                    lng=4.53, obsValid=False,
                ),
                _observation(subId="S3", obsValid=False, obsReviewed=True),
            ]
        response = type("Response", (), {})()
        response.status_code, response.headers = self.status, {}
        response.json = lambda: payload
        return response


def _run(tmp_path: Path, **kwargs: object):
    output = tmp_path / "sightings.csv"
    status = sightings.run_local_sightings(
        output, tmp_path / "exports", **kwargs
    )
    return status, sightings.load_sightings(output)


def test_ebird_records_are_tagged_deduplicated_and_watchlisted(tmp_path: Path) -> None:
    status, frame = _run(tmp_path, api_key="secret", session=_Session())

    assert status["status"] == "ok"
    rows = frame.set_index("species")
    assert sorted(rows.index) == ["Black Brant", "Great Tit"]
    brant = rows.loc["Black Brant"]
    assert (brant["patch"], brant["rarity_status"], brant["watchlist"]) == (
        "AW Duinen", "Notable (unconfirmed)", "Rare goose",
    )
    assert brant["observation_count"] == 2 and brant["last_48h"]
    assert rows.loc["Great Tit", "patch"] == "Kennemerland"


def test_request_error_keeps_cache_without_leaking_the_key(tmp_path: Path) -> None:
    _run(tmp_path, api_key="secret", session=_Session())

    status, frame = _run(tmp_path, api_key="secret", session=_Session(status=403))

    assert status["status"] == "failed"
    assert "HTTP 403" in status["reason"]
    assert "secret" not in json.dumps(status)
    assert len(frame) == 2


@pytest.mark.parametrize("suffix", ["csv", "json"])
def test_exports_are_the_fallback_without_a_key(tmp_path: Path, suffix: str) -> None:
    exports = tmp_path / "exports"
    exports.mkdir()
    day_first = NOW.strftime("%d-%m-%Y")
    if suffix == "csv":
        text = (
            "Soort;Wetenschappelijke naam;Datum;Aantal;Lat;Lng;Locatie;Zeldzaamheid\n"
            f"Grauwe Pijlstormvogel;Ardenna grisea;{day_first};3;52,40;4,55;Zandvoort;zeer zeldzaam\n"
            f"Koolmees;Parus major;{day_first};1;51,90;4,50;Rotterdam;algemeen\n"
        )
    else:
        text = json.dumps({"results": [{
            "id": 7, "date": TODAY, "number": 3,
            "species_detail": {
                "name": "Sooty Shearwater", "scientific_name": "Ardenna grisea",
                "rarity_text": "very rare",
            },
            "point": {"type": "Point", "coordinates": [4.55, 52.40]},
            "location_detail": {"name": "Zandvoort"},
        }]})
    (exports / f"export.{suffix}").write_text(text, encoding="utf-8")

    status, frame = _run(tmp_path, api_key="")

    assert status["status"] == "fallback"
    assert frame[["species", "observation_count", "patch", "rarity_status"]].to_dict(
        orient="records"
    ) == [{
        "species": "Sooty Shearwater", "observation_count": 3,
        "patch": "Kennemerland", "rarity_status": "Very rare",
    }]


def test_missing_key_without_exports_is_skipped(tmp_path: Path) -> None:
    status, frame = _run(tmp_path, api_key="")

    assert status["status"] == "skipped"
    assert frame is None
