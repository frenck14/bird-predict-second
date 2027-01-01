"""Streamlit dashboard for Dutch bird-migration forecasts."""

from __future__ import annotations

import json
from datetime import date, timedelta
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

from src.atmospheric_indices import (
    ComponentScore,
    SignalScore,
    calculate_atmospheric_indices,
)
from src.forecast_atlantic_locations import (
    ATLANTIC_LOCATION_FORECAST_FILE,
    LOCATION_MAP_FILE as ATLANTIC_LOCATION_MAP_FILE,
    cell_polygon as atlantic_cell_polygon,
)
from src.forecast_atlantic_species_locations import (
    SPECIES_LAYERS,
    species_output_paths,
)
from src.forecast_eastern_species_locations import (
    EASTERN_GUILD_LAYER,
    EASTERN_SPECIES_LAYERS,
    combine_species_forecasts,
    eastern_species_output_paths,
)
from src.birding_opportunity_index import BOI_JSON
from src.eastern_target_species import (
    EASTERN_TARGET_SPECIES_CSV,
    HORIZON_LABELS as TARGET_HORIZON_LABELS,
    stars_text,
)
from src.forecast_location import cell_polygon
from src.next_dutch_firsts import (
    COUNTRIES,
    COUNTRY_LABELS,
    FILTERS,
    Candidate,
    apply_filter,
    top_rising,
    rising_species,
    summary_counts,
    timeline_label,
    BREAKDOWN_LABELS,
    RARITY_COLORS,
    RARITY_LABELS,
    DATA_PROVENANCE,
    PLANNED_SOURCES,
    load_ranked,
    timeline,
)
from src.next_dutch_firsts_probability_dashboard import ProbabilityDashboard
from src.potential_firsts import (
    FORECAST_FILE as POTENTIAL_FIRSTS_FORECAST_FILE,
    load_forecast as load_potential_firsts_forecast,
)
from src.predict_yellow_browed import load_weather_forecast, risk_category
from src.run_daily_forecast import RUN_METADATA
from src.seabird_decision_support import (
    DECISION_SUPPORT_FILE,
    compass_label,
    confidence_label,
    event_status,
    index_score,
    recommended_coast,
)
from src.seawatch_day_rating import RATING_JSON_OUTPUT, RATING_OUTPUT
from src.validation_dashboard import show_validation_dashboard
from src.validation_insights import show_validation_insights
from src.validation_benchmarks_dashboard import show_validation_benchmarks
from src.atlantic_ship_assistance_audit import (
    TARGET_COUNTRIES,
    arrival_event_species_comparison,
    build_arrival_events,
    deduplicate_ship_assistance_events,
)
from src.seabird_guidance import DUTCH_COAST_REGIONS, build_recommendations
from src.predict_atlantic_vagrancy import risk_level as atlantic_risk_level
from src.predict_eastern_vagrancy import risk_level as eastern_risk_level
from src.predict_seabird import risk_level as seabird_risk_level
from src.rarity_index import RARITY_INDEX_JSON_OUTPUT
from src.goose_module import MODULE_JSON_OUTPUT as GOOSE_JSON_OUTPUT
from src.download_open_meteo_forecast import (
    DEFAULT_FORECAST_FILE as WEATHER_FORECAST_FILE,
    PATCH_LOCATIONS,
    STATION_COORDINATES,
    _daily_direction,
)
from src.local_patches import PATCH_OUTPUT_DIRECTORY
from src.local_sightings import load_sightings, status_path
from src.target_species import TARGET_SPECIES_OUTPUT
from src.forecast_seabird_species import (
    species_output_paths as seabird_species_output_paths,
)
from src.train_seabird_species_models import SPECIES_NAMES as SEABIRD_SPECIES_NAMES
from src.build_seabird_dataset import SEABIRD_SPECIES
from src.seabird_backtest import (
    analysis_date_bounds as seabird_backtest_date_bounds,
    build_seabird_backtest,
    load_historical_weather as load_seabird_backtest_weather,
)
from src.seabird_observation_validation import (
    OBSERVATIONS_FILE as SEABIRD_OBSERVATIONS_FILE,
    ObservationsUnavailable,
    build_validation_report as build_seabird_observation_report,
    load_observation_records as load_seabird_observation_records,
)
from src.seabird_validation import (
    DataLeakageError,
    STRICT_VALIDATION_HOLDOUT_WINDOWS,
    StrictValidationUnavailable,
    build_historical_forecast,
    evaluate_forecast,
    load_historical_weather as load_seabird_validation_weather,
    load_validation_observations,
)


ROOT = Path(__file__).resolve().parent
FORECAST_FILE = ROOT / "outputs/yellow_browed_forecast.csv"
LOCATION_FORECAST_FILE = ROOT / "outputs/yellow_browed_location_forecast.csv"
PLOT_FILE = ROOT / "outputs/yellow_browed_forecast.png"
REPORT_FILE = ROOT / "outputs/yellow_browed_report.md"
EASTERN_FORECAST_FILE = ROOT / "outputs/eastern_vagrancy_forecast.csv"
EASTERN_PLOT_FILE = ROOT / "outputs/eastern_vagrancy_forecast.png"
EASTERN_LOCATION_FORECAST_FILE = ROOT / "outputs/eastern_vagrancy_location_forecast.csv"
EASTERN_LOCATION_MAP_FILE = ROOT / "outputs/eastern_location_forecast.png"
ATLANTIC_FORECAST_FILE = ROOT / "outputs/atlantic_vagrancy_forecast.csv"
ATLANTIC_PLOT_FILE = ROOT / "outputs/atlantic_vagrancy_forecast.png"
ATLANTIC_EVENTS_FILE = ROOT / "outputs/atlantic_vagrancy_events.csv"
SHIP_ASSISTANCE_AUDIT_FILE = (
    ROOT / "outputs/atlantic_vagrancy/ship_assistance_audit.csv"
)
SHIP_ASSISTANCE_SUMMARY_FILE = (
    ROOT / "outputs/atlantic_vagrancy/ship_assistance_summary.md"
)
EASTERN_EVENTS_FILE = ROOT / "outputs/eastern_vagrancy_events.csv"
SEABIRD_FORECAST_FILE = ROOT / "outputs/seabird_forecast.csv"
SEABIRD_PLOT_FILE = ROOT / "outputs/seabird_forecast.png"
SEABIRD_LOCATION_FORECAST_FILE = ROOT / "outputs/seabird_location_forecast_detail.csv"
SEABIRD_LOCATION_MAP_FILE = ROOT / "outputs/seabird_location_forecast.png"
NEXT_DUTCH_FIRSTS_PROBABILITIES = ROOT / "outputs/next_dutch_firsts/probabilities.csv"
EASTERN_VAGRANCY_SPECIES = (
    "Yellow-browed Warbler",
    "Red-flanked Bluetail",
    "Olive-backed Pipit",
    "Pallas's Warbler",
    "Dusky Warbler",
    "Siberian Chiffchaff",
)
ATLANTIC_VAGRANCY_DESCRIPTION = (
    "Nearctic trans-Atlantic passerines recorded in the United Kingdom, "
    "Ireland, Netherlands, Belgium, and Denmark."
)
MODEL_STATUS = {
    "Forecast Model": (
        "✅",
        "Driven by weather forecasts and predictive modelling.",
    ),
    "Statistical Risk Model": (
        "📊",
        "Generated from historical records, trends and environmental predictors.",
    ),
    "Hotspot Prediction Model": (
        "📍",
        "Forecasts where rarity arrivals are most likely.",
    ),
    "Descriptive Analytics": (
        "📚",
        "Historical patterns and observations. No forecast component.",
    ),
}
MODEL_CONFIDENCE = ("High", "Medium", "Low", "Experimental")
FORECAST_HORIZONS = {
    1: "Tomorrow",
    3: "+3 days",
    7: "+7 days",
    14: "+14 days",
}
REFERENCE_TOWNS = (
    ("Alkmaar", 52.6324, 4.7534),
    ("Almere", 52.3508, 5.2647),
    ("Amersfoort", 52.1561, 5.3878),
    ("Amsterdam", 52.3676, 4.9041),
    ("Apeldoorn", 52.2112, 5.9699),
    ("Arnhem", 51.9851, 5.8987),
    ("Assen", 52.9928, 6.5642),
    ("Breda", 51.5719, 4.7683),
    ("Dordrecht", 51.8133, 4.6901),
    ("Eindhoven", 51.4416, 5.4697),
    ("Enschede", 52.2215, 6.8937),
    ("Goes", 51.5042, 3.8883),
    ("Groningen", 53.2194, 6.5665),
    ("Haarlem", 52.3874, 4.6462),
    ("The Hague", 52.0705, 4.3007),
    ("Harlingen", 53.1746, 5.4222),
    ("Heerenveen", 52.9593, 5.9185),
    ("Leeuwarden", 53.2012, 5.7999),
    ("Leiden", 52.1601, 4.4970),
    ("Lelystad", 52.5185, 5.4714),
    ("Maastricht", 50.8514, 5.6910),
    ("Middelburg", 51.4988, 3.6109),
    ("Nijmegen", 51.8126, 5.8372),
    ("Rotterdam", 51.9244, 4.4777),
    ("Roosendaal", 51.5308, 4.4653),
    ("'s-Hertogenbosch", 51.6978, 5.3037),
    ("Sneek", 53.0320, 5.6580),
    ("Terneuzen", 51.3358, 3.8276),
    ("Tilburg", 51.5555, 5.0913),
    ("Utrecht", 52.0907, 5.1214),
    ("Venlo", 51.3704, 6.1724),
    ("Vlissingen", 51.4427, 3.5736),
    ("Zwolle", 52.5168, 6.0830),
)


def nearest_location_name(latitude: float, longitude: float) -> str:
    nearest_town = ""
    nearest_distance = float("inf")
    latitude_radians = radians(latitude)
    for town, town_latitude, town_longitude in REFERENCE_TOWNS:
        latitude_delta = radians(town_latitude - latitude)
        longitude_delta = radians(town_longitude - longitude)
        haversine = (
            sin(latitude_delta / 2) ** 2
            + cos(latitude_radians)
            * cos(radians(town_latitude))
            * sin(longitude_delta / 2) ** 2
        )
        distance = 6371 * 2 * asin(sqrt(haversine))
        if distance < nearest_distance:
            nearest_town = town
            nearest_distance = distance
    return f"Near {nearest_town} ({nearest_distance:.0f} km)"


def read_last_run() -> dict[str, object] | None:
    if not RUN_METADATA.is_file():
        return None
    return json.loads(RUN_METADATA.read_text(encoding="utf-8"))


def format_index_score(probability: float) -> str:
    return format_score_100(float(probability) * 100)


def format_score_100(score: float) -> str:
    value = float(score)
    if not 0 <= value <= 100:
        raise ValueError("Index score must be between 0 and 100.")
    return f"{value:.1f}/100"


def build_location_map_data(
    frame: pd.DataFrame, value_column: str
) -> pd.DataFrame:
    map_data = frame.copy()
    map_data["location_name"] = [
        nearest_location_name(float(latitude), float(longitude))
        for latitude, longitude in zip(
            map_data["center_latitude"], map_data["center_longitude"]
        )
    ]
    if value_column == "forecast_probability":
        values = map_data[value_column].clip(0, 1)
        map_data["fill_color"] = [
            [
                int(30 + 225 * value),
                int(220 * (1 - value)),
                int(245 * (1 - value)),
                170,
            ]
            for value in values
        ]
    else:
        values = map_data[value_column]
        scale = max(float(values.abs().max()), 1e-12)
        map_data["fill_color"] = [
            (
                [
                    220,
                    int(220 * (1 - abs(value) / scale)),
                    int(220 * (1 - abs(value) / scale)),
                    175,
                ]
                if value >= 0
                else [
                    int(220 * (1 - abs(value) / scale)),
                    int(220 * (1 - abs(value) / scale)),
                    220,
                    175,
                ]
            )
            for value in values
        ]
    map_data["polygon"] = [
        cell_polygon(int(easting), int(northing))
        for easting, northing in zip(
            map_data["grid_easting"], map_data["grid_northing"]
        )
    ]
    map_data["forecast_percent"] = (
        map_data["forecast_probability"].map(lambda value: f"{value:.1%}")
    )
    map_data["expected_percent"] = (
        map_data["expected_probability"].map(lambda value: f"{value:.1%}")
    )
    map_data["anomaly_percentage_points"] = (
        map_data["anomaly_score"].map(lambda value: f"{value * 100:+.2f} pp")
    )
    return map_data


def render_location_map(
    frame: pd.DataFrame,
    title: str,
    value_column: str,
) -> None:
    map_data = build_location_map_data(frame, value_column)
    layer = pdk.Layer(
        "PolygonLayer",
        data=map_data,
        get_polygon="polygon",
        get_fill_color="fill_color",
        get_line_color=[70, 70, 70, 90],
        line_width_min_pixels=0.4,
        filled=True,
        stroked=True,
        pickable=True,
        auto_highlight=True,
    )
    deck = pdk.Deck(
        layers=[layer],
        initial_view_state=pdk.ViewState(
            latitude=52.2,
            longitude=5.3,
            zoom=6,
            pitch=0,
        ),
        tooltip={
            "html": (
                "<b>{location_name}</b><br/>"
                "Forecast probability: {forecast_percent}<br/>"
                "Baseline probability: {expected_percent}<br/>"
                "Anomaly score: {anomaly_percentage_points}"
            )
        },
    )
    st.pydeck_chart(deck, width="stretch", height=480)
    st.caption(title)


def show_location_forecasts() -> None:
    st.subheader("10 km location outlook")
    st.caption(
        "Cell scores are a transparent downscaling of the nationwide model: "
        "each cell's historical GBIF reporting rate for this time of year is "
        "adjusted by the national forecast's seasonal log-odds shift. This is "
        "not an independently trained local-weather forecast or a "
        "detection-corrected occupancy estimate. Maps and rankings include "
        "only 10 km cells with historical, dated GBIF coordinates; blank "
        "cells are unknown, not confirmed absences."
    )
    if not LOCATION_FORECAST_FILE.is_file():
        st.info(
            "No location forecast is available yet. The scheduled forecast "
            "run generates this grid-cell outlook."
        )
        return

    location_forecast = pd.read_csv(
        LOCATION_FORECAST_FILE, parse_dates=["date"]
    )
    required = {
        "date",
        "cell_id",
        "grid_easting",
        "grid_northing",
        "center_latitude",
        "center_longitude",
        "expected_probability",
        "forecast_probability",
        "anomaly_score",
        "national_forecast_probability",
    }
    missing = required.difference(location_forecast.columns)
    if missing:
        raise ValueError(
            "Location forecast file is missing columns: "
            f"{sorted(missing)}. The next scheduled forecast run will regenerate it."
        )
    dates = sorted(location_forecast["date"].dropna().dt.date.unique())
    if not dates:
        raise ValueError("Location forecast contains no valid forecast dates.")
    horizon_dates = {
        horizon: dates[0] + timedelta(days=horizon - 1)
        for horizon in FORECAST_HORIZONS
    }
    available_dates = set(dates)
    missing_horizons = {
        horizon: forecast_date
        for horizon, forecast_date in horizon_dates.items()
        if forecast_date not in available_dates
    }
    if missing_horizons:
        raise ValueError(
            "Location forecast is missing dates required for the horizon "
            f"selector: {missing_horizons}."
        )
    selected_horizon = st.radio(
        "Forecast horizon",
        options=list(FORECAST_HORIZONS),
        index=0,
        format_func=lambda horizon: (
            f"{FORECAST_HORIZONS[horizon]} · "
            f"{horizon_dates[horizon]:%b %d, %Y}"
        ),
        horizontal=True,
    )
    selected_date = horizon_dates[selected_horizon]
    selected = location_forecast.loc[
        location_forecast["date"].dt.date.eq(selected_date)
    ].copy()
    if selected.empty:
        raise ValueError(
            f"No location forecasts found for {selected_date:%Y-%m-%d}."
        )

    national_probability = float(
        selected["national_forecast_probability"].iloc[0]
    )
    best_hotspot = selected.loc[selected["forecast_probability"].idxmax()]
    strongest_anomaly = selected.loc[
        selected["anomaly_score"].abs().idxmax()
    ]
    summary = st.columns(5)
    summary[0].metric("National probability", f"{national_probability:.1%}")
    summary[1].metric(
        "National risk class", risk_category(national_probability)
    )
    summary[2].metric(
        "Best hotspot",
        nearest_location_name(
            float(best_hotspot["center_latitude"]),
            float(best_hotspot["center_longitude"]),
        ),
        f"{best_hotspot['forecast_probability']:.1%} forecast",
    )
    summary[3].metric(
        "Strongest anomaly",
        nearest_location_name(
            float(strongest_anomaly["center_latitude"]),
            float(strongest_anomaly["center_longitude"]),
        ),
        f"{strongest_anomaly['anomaly_score'] * 100:+.2f} pp",
    )
    summary[4].metric(
        "Best inland location",
        "Not available",
        help="A coastline dataset is not available to identify inland cells.",
    )

    hotspots = selected.nlargest(10, "forecast_probability")
    coldspots = selected.nsmallest(10, "forecast_probability")
    positive_anomalies = selected.loc[
        selected["anomaly_score"].gt(0)
    ].nlargest(10, "anomaly_score")

    def ranking_table(
        frame: pd.DataFrame, *, include_anomaly: bool
    ) -> pd.DataFrame:
        display = pd.DataFrame(index=frame.index)
        display["Rank"] = range(1, len(frame) + 1)
        display["Location"] = [
            nearest_location_name(float(latitude), float(longitude))
            for latitude, longitude in zip(
                frame["center_latitude"], frame["center_longitude"]
            )
        ]
        display["Forecast probability"] = frame[
            "forecast_probability"
        ].map(lambda value: f"{value:.1%}")
        if include_anomaly:
            display["Anomaly score"] = frame["anomaly_score"].map(
                lambda value: f"{value * 100:+.2f} pp"
            )
        return display

    rankings = st.columns(3)
    ranking_details = (
        (rankings[0], "**Top 10 hotspots**", hotspots, True),
        (
            rankings[1],
            "**Top 10 positive anomalies**",
            positive_anomalies,
            True,
        ),
        (rankings[2], "**Top 10 coldspots**", coldspots, False),
    )
    for column, heading, ranked, include_anomaly in ranking_details:
        with column:
            st.markdown(heading)
            if ranked.empty:
                st.info("No locations match this ranking.")
            else:
                st.dataframe(
                    ranking_table(ranked, include_anomaly=include_anomaly),
                    width="stretch",
                    hide_index=True,
                )

    map_columns = st.columns(2)
    with map_columns[0]:
        render_location_map(
            selected,
            "Forecast probability (low blue to high red).",
            "forecast_probability",
        )
    with map_columns[1]:
        render_location_map(
            selected,
            "Anomaly score (negative blue to positive red).",
            "anomaly_score",
        )


def atlantic_location_label(row: pd.Series) -> str:
    site = str(row["nearest_site"]) if pd.notna(row["nearest_site"]) else ""
    return f"{site} ({row['country']})" if site else (
        f"{row['center_latitude']:.2f}, {row['center_longitude']:.2f} "
        f"({row['country']})"
    )


GUILD_LAYER = "Atlantic passerines"


def atlantic_layer_options() -> dict[str, Path]:
    """Map selector labels to location forecast files for the guild and species."""
    options = {GUILD_LAYER: ATLANTIC_LOCATION_FORECAST_FILE}
    for species in SPECIES_LAYERS:
        options[str(species["species"])] = species_output_paths(
            str(species["slug"])
        )["location"]
    return options


def show_atlantic_location_forecasts(
    path: Path | None = None,
    product: str = "Atlantic",
    map_file: Path = ATLANTIC_LOCATION_MAP_FILE,
    color_scale: float = 0.25,
) -> None:
    uses_index_scores = product in {"Atlantic", "Eastern", "Seabird"}
    title = (
        "Seawatch Forecast hotspots"
        if product == "Seabird"
        else f"{product} Vagrant Watch hotspots"
    )
    st.subheader(title)
    key = product.lower()
    options = atlantic_layer_options()
    if path is None:
        layer = st.radio(
            "Hotspot layer",
            list(options),
            horizontal=True,
            help="Guild layer or a species-specific layer.",
            key=f"{key}_layer",
        )
        path = options[layer]
    else:
        layer = GUILD_LAYER
    st.caption(
        f"Cell {'index score' if uses_index_scores else 'probability'} = "
        f"{product} {'index score' if uses_index_scores else 'forecast probability'} "
        + ("x species suitability " if layer != GUILD_LAYER else "")
        + "x coastal suitability x regional suitability. Suitability "
        "weights are expert heuristics (islands, headlands, west-facing "
        "coast, migration traps, landfall exposure and bonuses); species "
        "occupancy and seasonality come from GBIF records. Not trained or "
        "validated. Only 10 km cells with GBIF history or a registered site "
        "are shown."
    )
    if not path.is_file():
        st.info(
            f"No {layer} hotspot forecast is available yet. It will be available "
            "after the next scheduled forecast run."
        )
        return
    frame = pd.read_csv(path, parse_dates=["date"])
    available = sorted(frame["date"].dt.date.unique())
    horizon_days = {
        horizon: available[0] + timedelta(days=horizon - 1)
        for horizon in FORECAST_HORIZONS
    }
    missing = [d for d in horizon_days.values() if d not in set(available)]
    if missing:
        raise ValueError(f"{product} hotspot forecast is missing dates: {missing}.")
    horizon = st.radio(
        f"{product} hotspot horizon",
        list(FORECAST_HORIZONS),
        format_func=lambda h: f"{FORECAST_HORIZONS[h]} · {horizon_days[h]:%b %d, %Y}",
        horizontal=True,
        key=f"{key}_horizon",
    )
    selected = frame.loc[frame["date"].dt.date.eq(horizon_days[horizon])].copy()
    if "location" not in selected.columns:
        selected["location"] = selected.apply(atlantic_location_label, axis=1)
    best = selected.loc[selected["forecast_probability"].idxmax()]
    strongest = selected.loc[selected["anomaly_score"].abs().idxmax()]
    metrics = st.columns(4)
    metrics[0].metric("Strongest hotspot", str(best["location"]))
    metrics[1].metric(
        "Index score" if uses_index_scores else "Probability",
        format_index_score(best["forecast_probability"])
        if uses_index_scores
        else f"{best['forecast_probability']:.1%}",
    )
    metrics[2].metric(
        "Strongest anomaly",
        str(strongest["location"]),
        f"{strongest['anomaly_score'] * 100:+.2f} points",
    )
    metrics[3].metric("Risk level", str(best["risk_level"]))

    def ranking(frame: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "Rank": range(1, len(frame) + 1),
                "Location": frame["location"].to_numpy(),
                "Index score" if uses_index_scores else "Probability": frame[
                    "forecast_probability"
                ].map(
                    format_index_score
                    if uses_index_scores
                    else lambda v: f"{v:.1%}"
                ).to_numpy(),
                "Anomaly": frame["anomaly_score"].map(
                    lambda v: f"{v * 100:+.2f} points"
                ).to_numpy(),
                "Risk": frame["risk_level"].to_numpy(),
            }
        )

    ranked = selected.sort_values(
        ["forecast_probability", "cell_id"], ascending=[False, True]
    )
    columns = st.columns(2)
    with columns[0]:
        hot_tab, anomaly_tab, cold_tab = st.tabs(
            ["Top 10 hotspots", "Top 20 positive anomalies", "Top 20 coldspots"]
        )
        with hot_tab:
            st.dataframe(ranking(ranked.head(10)), width="stretch", hide_index=True)
        with anomaly_tab:
            positive = selected.loc[selected["anomaly_score"].gt(0)].nlargest(
                20, "anomaly_score"
            )
            if positive.empty:
                st.info("No cell is forecast above its seasonal baseline.")
            else:
                st.dataframe(ranking(positive), width="stretch", hide_index=True)
        with cold_tab:
            st.dataframe(
                ranking(ranked.tail(20).iloc[::-1]),
                width="stretch",
                hide_index=True,
            )
    with columns[1]:
        selected["polygon"] = [
            atlantic_cell_polygon(int(e), int(n))
            for e, n in zip(selected["grid_easting"], selected["grid_northing"])
        ]
        selected["fill_color"] = [
            [int(30 + 225 * v), int(220 * (1 - v)), int(245 * (1 - v)), 170]
            for v in (selected["forecast_probability"] / color_scale).clip(0, 1)
        ]
        selected["forecast_percent"] = selected["forecast_probability"].map(
            format_index_score if uses_index_scores else lambda v: f"{v:.1%}"
        )
        st.pydeck_chart(
            pdk.Deck(
                layers=[
                    pdk.Layer(
                        "PolygonLayer",
                        data=selected,
                        get_polygon="polygon",
                        get_fill_color="fill_color",
                        pickable=True,
                        filled=True,
                    )
                ],
                initial_view_state=pdk.ViewState(
                    latitude=54.5, longitude=-2.0, zoom=4
                ),
                tooltip={
                    "html": (
                        "<b>{location}</b><br/>Index score: {forecast_percent}"
                        if uses_index_scores
                        else "<b>{location}</b><br/>{forecast_percent}"
                    )
                },
            ),
            width="stretch",
            height=480,
        )
    if layer == GUILD_LAYER and map_file.is_file():
        st.image(
            str(map_file),
            caption=f"{title}: tomorrow, +3, +7 and +14 days.",
            width="stretch",
        )


def eastern_hotspot_frame(selection: list[str]) -> tuple[pd.DataFrame | None, str]:
    """Load the Eastern guild or combine the selected species by maximum probability."""
    if not selection or EASTERN_GUILD_LAYER in selection:
        if not EASTERN_LOCATION_FORECAST_FILE.is_file():
            return None, EASTERN_GUILD_LAYER
        frame = pd.read_csv(EASTERN_LOCATION_FORECAST_FILE, parse_dates=["date"])
        frame["hotspot_suitability"] = (
            frame["coastal_suitability"] * frame["regional_suitability"]
        )
        frame["historical_occupancy"] = (
            frame["historical_years"] / frame["historical_years"].max()
        )
        frame["driving_species"] = EASTERN_GUILD_LAYER
        return frame, EASTERN_GUILD_LAYER
    by_name = {str(s["species"]): s for s in EASTERN_SPECIES_LAYERS}
    frames: dict[str, pd.DataFrame] = {}
    for name in selection:
        path = eastern_species_output_paths(str(by_name[name]["slug"]))["location"]
        if not path.is_file():
            return None, name
        frames[name] = pd.read_csv(path, parse_dates=["date"])
    combined = combine_species_forecasts(frames)
    combined["hotspot_suitability"] = (
        combined["coastal_suitability"]
        * combined["regional_suitability"]
        * combined["species_suitability"]
    )
    combined["historical_occupancy"] = combined["cell_occupancy"]
    return combined, ", ".join(selection)


def show_eastern_hotspots(color_scale: float = 1.0) -> None:
    st.subheader("Eastern Vagrant Watch hotspots")
    names = [str(s["species"]) for s in EASTERN_SPECIES_LAYERS]
    selection = st.multiselect(
        "Species",
        [EASTERN_GUILD_LAYER, *names],
        default=[EASTERN_GUILD_LAYER],
        help=(
            "All Eastern Species shows the guild layer. Several species are "
            "combined using the maximum species index score per cell."
        ),
        key="eastern_species",
    )
    if not selection:
        st.info("Select at least one species.")
        return
    frame, label = eastern_hotspot_frame(selection)
    if frame is None:
        st.info(
            f"No {label} hotspot forecast is available yet. It will be available "
            "after the next scheduled forecast run."
        )
        return
    st.caption(
        "Cell index score = Eastern Vagrant Watch score x species suitability "
        "x coastal suitability x regional suitability; multiple species use "
        "the maximum score per cell. Hotspot suitability is the "
        "suitability product; historical occupancy is the share of years with "
        "GBIF records in the cell. Suitability weights are expert heuristics, "
        "not trained or validated."
    )
    available = sorted(frame["date"].dt.date.unique())
    horizon_days = {
        horizon: available[0] + timedelta(days=horizon - 1)
        for horizon in FORECAST_HORIZONS
    }
    missing = [d for d in horizon_days.values() if d not in set(available)]
    if missing:
        raise ValueError(f"Eastern hotspot forecast is missing dates: {missing}.")
    horizon = st.radio(
        "Eastern hotspot horizon",
        list(FORECAST_HORIZONS),
        format_func=lambda h: f"{FORECAST_HORIZONS[h]} · {horizon_days[h]:%b %d, %Y}",
        horizontal=True,
        key="eastern_horizon",
    )
    selected = frame.loc[frame["date"].dt.date.eq(horizon_days[horizon])].copy()
    ranked = selected.sort_values(
        ["forecast_probability", "cell_id"], ascending=[False, True]
    )
    best = ranked.iloc[0]
    metrics = st.columns(4)
    metrics[0].metric("Selected species", label)
    metrics[1].metric(
        "Index score", format_index_score(best["forecast_probability"])
    )
    metrics[2].metric("Hotspot suitability", f"{best['hotspot_suitability']:.2f}")
    metrics[3].metric(
        "Historical occupancy",
        format_index_score(best["historical_occupancy"]),
    )
    st.caption(f"Strongest hotspot: {best['location']} ({best['driving_species']}).")

    def ranking(rows: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "Rank": range(1, len(rows) + 1),
                "Location": rows["location"].to_numpy(),
                "Species": rows["driving_species"].to_numpy(),
                "Index score": rows["forecast_probability"]
                .map(format_index_score)
                .to_numpy(),
                "Hotspot suitability": rows["hotspot_suitability"]
                .map(lambda v: f"{v:.2f}")
                .to_numpy(),
                "Historical occupancy": rows["historical_occupancy"]
                .map(format_index_score)
                .to_numpy(),
            }
        )

    columns = st.columns(2)
    with columns[0]:
        hot_tab, cold_tab = st.tabs(["Top 10 hotspots", "Top 20 coldspots"])
        with hot_tab:
            st.dataframe(ranking(ranked.head(10)), width="stretch", hide_index=True)
        with cold_tab:
            st.dataframe(
                ranking(ranked.tail(20).iloc[::-1]),
                width="stretch",
                hide_index=True,
            )
    with columns[1]:
        selected["polygon"] = [
            atlantic_cell_polygon(int(e), int(n))
            for e, n in zip(selected["grid_easting"], selected["grid_northing"])
        ]
        selected["fill_color"] = [
            [int(30 + 225 * v), int(220 * (1 - v)), int(245 * (1 - v)), 170]
            for v in (selected["forecast_probability"] / color_scale).clip(0, 1)
        ]
        selected["forecast_percent"] = selected["forecast_probability"].map(
            format_index_score
        )
        selected["suitability_text"] = selected["hotspot_suitability"].map(
            lambda v: f"{v:.2f}"
        )
        selected["occupancy_text"] = selected["historical_occupancy"].map(
            format_index_score
        )
        st.pydeck_chart(
            pdk.Deck(
                layers=[
                    pdk.Layer(
                        "PolygonLayer",
                        data=selected,
                        get_polygon="polygon",
                        get_fill_color="fill_color",
                        pickable=True,
                        filled=True,
                    )
                ],
                initial_view_state=pdk.ViewState(
                    latitude=54.5, longitude=-2.0, zoom=4
                ),
                tooltip={
                    "html": "<b>{location}</b><br/>{driving_species}<br/>"
                    "Index score {forecast_percent}<br/>"
                    "Suitability {suitability_text}<br/>"
                    "Occupancy {occupancy_text}"
                },
            ),
            width="stretch",
            height=480,
        )
    if label == EASTERN_GUILD_LAYER and EASTERN_LOCATION_MAP_FILE.is_file():
        st.image(
            str(EASTERN_LOCATION_MAP_FILE),
            caption="Eastern Vagrant Watch hotspots: tomorrow, +3, +7 and +14 days.",
            width="stretch",
        )


def show_eastern_target_species() -> None:
    st.subheader("🎯 Eastern Target Species")
    if not EASTERN_TARGET_SPECIES_CSV.is_file():
        st.info(
            "No Eastern target species are available yet. They will be available "
            "after the next scheduled forecast run."
        )
        return
    frame = pd.read_csv(EASTERN_TARGET_SPECIES_CSV)
    st.caption(
        "Species ranked by index score (Eastern Vagrant Watch x seasonal "
        "weight x peak cell suitability). Historical percentile is the share "
        "of historical model-output days with a lower score; stars "
        "follow the percentile bands (95+ = 5, 90-95 = 4, 75-90 = 3, "
        "50-75 = 2, below 50 = 1)."
    )
    horizons = sorted(frame["horizon_days"].unique())
    horizon = st.radio(
        "Eastern target species horizon",
        horizons,
        format_func=lambda h: (
            f"{TARGET_HORIZON_LABELS[h]} · "
            f"{frame.loc[frame['horizon_days'].eq(h), 'date'].iloc[0]}"
        ),
        horizontal=True,
        key="eastern_target_horizon",
    )
    shown = (
        frame.loc[frame["horizon_days"].eq(horizon)]
        .sort_values("rank")
        .head(10)
    )
    if "index_score" in shown:
        index_scores = shown["index_score"].map(
            lambda value: f"{float(value):.1f} / 100"
        )
    else:
        index_scores = shown["probability"].map(format_index_score)
    st.dataframe(
        pd.DataFrame(
            {
                "Rank": shown["rank"].to_numpy(),
                "Species": shown["species"].to_numpy(),
                "Index score": index_scores.to_numpy(),
                "Historical percentile": shown["historical_percentile"]
                .map(lambda v: f"{v:.1f}")
                .to_numpy(),
                "Star rating": shown["star_rating"].map(lambda v: stars_text(int(v))).to_numpy(),
            }
        ),
        width="stretch",
        hide_index=True,
    )


def show_birding_opportunity_index() -> None:
    st.header("🎯 Birding Opportunity Index")
    if not BOI_JSON.is_file():
        st.info(
            "No Birding Opportunity Index is available yet. It will be available "
            "after the next scheduled forecast run."
        )
        return
    document = json.loads(BOI_JSON.read_text(encoding="utf-8"))
    horizons = {int(h["horizon_days"]): h for h in document["horizons"]}
    horizon = st.radio(
        "BOI horizon",
        list(horizons),
        format_func=lambda h: f"{horizons[h]['label']} · {horizons[h]['date']}",
        horizontal=True,
        key="boi_horizon",
    )
    item = horizons[horizon]
    metrics = st.columns(4)
    metrics[0].metric("Score", f"{item['boi_score']:.0f} / 100", item["rating_category"], delta_color="off")
    metrics[1].metric("Historical percentile", f"{item['historical_percentile']:.0f}")
    metrics[2].metric("Main contributing module", item["main_module"])
    metrics[3].metric(
        "Modules used", str(len(item["weighted_contributions"])), delta_color="off"
    )
    st.markdown(f"**Recommendation:** {item['recommended_style']}")
    columns = st.columns(2)
    columns[0].markdown(
        "**Best hotspots**\n\n"
        + ("\n".join(f"- {h}" for h in item["best_hotspots"]) or "None available")
    )
    columns[1].markdown(
        "**Most likely target species**\n\n"
        + ("\n".join(f"- {t}" for t in item["target_species"]) or "None available")
    )
    st.caption(
        "BOI = weighted mean of module historical percentiles "
        + ", ".join(f"{k} {v:.0%}" for k, v in document["weights"].items())
        + ". Modules without a forecast (e.g. Goose out of season) are "
        "dropped and the weights renormalised. Hotspots and species come "
        "from the main contributing module."
    )
    st.dataframe(
        pd.DataFrame(
            {
                "Module": list(item["module_percentiles"]),
                "Historical percentile": [
                    "n/a" if v is None else f"{v:.1f}"
                    for v in item["module_percentiles"].values()
                ],
                "Weighted contribution": [
                    f"{item['weighted_contributions'].get(k, 0):.1f}"
                    for k in item["module_percentiles"]
                ],
            }
        ),
        width="stretch",
        hide_index=True,
    )


def trend_text(trend: dict[str, object]) -> str:
    arrows = {"up": "▲", "down": "▼", "steady": "▬"}
    if trend.get("change") is None:
        return "Trend n/a (no earlier forecast)"
    return (
        f"{arrows[str(trend['direction'])]} {float(trend['change']) * 100:+.1f} pp "
        "vs yesterday's forecast"
    )


def marker_color(value: float) -> list[int]:
    """Blue (low) through yellow to red (strongest) for a 0-1 relative score."""
    value = min(max(value, 0.0), 1.0)
    if value < 0.5:
        mix = value / 0.5
        return [int(43 + 204 * mix), int(108 + 116 * mix), int(176 - 100 * mix), 210]
    mix = (value - 0.5) / 0.5
    return [int(247 - 33 * mix), int(224 - 185 * mix), int(76 - 36 * mix), 210]


def show_seabird_decision_support() -> None:
    st.subheader("Seawatching decision support")
    species_names = [str(item["species"]) for item in SEABIRD_SPECIES]
    species = {name: name for name in species_names}
    show_species_leaderboard("Seabirds", species)

    def clear_leaderboard_selection() -> None:
        st.session_state["species_leaderboard_Seabirds"] = {"selection": {"rows": []}}

    selected_product = st.selectbox(
        "Seawatch Forecast product:",
        ["General Seabird Index", *sorted(species_names)],
        format_func=lambda name: {
            "General Seabird Index": "Seawatch Forecast",
            "European Storm-petrel": "🌀 Storm-petrels · European Storm-petrel",
            "Northern Fulmar": "🌊 Rare seabirds · Northern Fulmar",
            "Sooty Shearwater": "🐦 Shearwaters · Sooty Shearwater",
            "Manx Shearwater": "🐦 Shearwaters · Manx Shearwater",
            "Great Shearwater": "🐦 Shearwaters · Great Shearwater",
        }.get(name, name),
        key="seabird_product_selector",
        on_change=clear_leaderboard_selection,
    )
    support = read_output(DECISION_SUPPORT_FILE)
    if selected_product != "General Seabird Index":
        if selected_product not in SEABIRD_SPECIES_NAMES:
            st.info(
                f"No independent species forecast is available for {selected_product}. "
                "This species is listed in the seabird dataset configuration but has "
                "no species model. Seawatch Forecast is a pooled forecast "
                "for the configured core taxa, not a forecast for this species."
            )
        else:
            show_seabird_species_detail(selected_product, support)
        return
    if support is None:
        st.info(
            "No seawatching decision support is available yet. It will be available "
            "after the next scheduled forecast run."
        )
        return
    horizons = support["horizons"]
    st.caption(
        "Index score combines weighted seabird event scores and weather bonuses. "
        "Rating bands: Poor below 25.0/100, Fair 25.0–49.0/100, "
        "Good 50.0–69.0/100, Excellent 70.0–84.0/100, Major from 85.0/100. "
        "Confidence is a lead-time rule, not a calibrated interval. "
        "Wind is the national coastal wind driving the model and applies to "
        "every site."
    )
    tomorrow = horizons[0]
    card = st.columns(4)
    card[0].metric(
        "Seawatch forecast score",
        format_index_score(tomorrow["probability"]),
        trend_text(tomorrow["trend"]),
        delta_color="off",
    )
    card[1].metric("Event status", tomorrow["status"])
    card[2].metric("Seawatch Day Rating", format_score_100(tomorrow["score"]))
    card[3].metric("Recommended coast", tomorrow["recommended_coast"]["coast"])

    tabs = st.tabs([h["label"] for h in horizons])
    for tab, horizon in zip(tabs, horizons):
        with tab:
            st.markdown(f"**{horizon['label']} · {horizon['date']}**")
            metrics = st.columns(4)
            metrics[0].metric(
                "Seawatch Day Rating", format_score_100(horizon["score"])
            )
            metrics[1].metric(
                "Event score",
                format_index_score(horizon["probability"]),
                trend_text(horizon["trend"]),
                delta_color="off",
            )
            metrics[2].metric("Status", horizon["status"])
            metrics[3].metric("Confidence", horizon["confidence"])
            st.write(f"**Wind:** {horizon['wind']['text']}")
            coast = horizon["recommended_coast"]
            st.write(
                f"**Recommended watch coast:** {coast['coast']}"
                + (f" (best site: {coast['top_site']})" if coast["top_site"] else "")
            )
            columns = st.columns(2)
            with columns[0]:
                st.markdown("**Best seawatch locations**")
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Rank": site["rank"],
                                "Location": site["location"],
                                "Country": site["country"],
                                "Index score": format_score_100(site["score"]),
                            }
                            for site in horizon["best_locations"]
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )
                st.markdown("**Best Dutch sites**")
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Rank": site["rank"],
                                "Location": site["location"],
                                "Index score": format_score_100(site["score"]),
                            }
                            for site in horizon["best_dutch_locations"]
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )
            with columns[1]:
                sites = pd.DataFrame(horizon["map_locations"])
                top = max(float(sites["probability"].max()), 1e-9)
                sites["color"] = [marker_color(v / top) for v in sites["probability"]]
                sites["radius"] = 6000 + 14000 * (sites["probability"] / top)
                sites["rank_label"] = sites["rank"].astype(str)
                sites["score_text"] = sites["score"].map(format_score_100)
                sites["index_score_text"] = sites["probability"].map(
                    format_index_score
                )
                sites["wind_text"] = horizon["wind"]["text"]
                sites["confidence"] = horizon["confidence"]
                st.pydeck_chart(
                    pdk.Deck(
                        layers=[
                            pdk.Layer(
                                "ScatterplotLayer",
                                data=sites,
                                get_position=["longitude", "latitude"],
                                get_fill_color="color",
                                get_radius="radius",
                                pickable=True,
                            ),
                            pdk.Layer(
                                "TextLayer",
                                data=sites.head(10),
                                get_position=["longitude", "latitude"],
                                get_text="rank_label",
                                get_size=14,
                                get_color=[20, 20, 20, 255],
                            ),
                        ],
                        initial_view_state=pdk.ViewState(
                            latitude=54.5, longitude=1.0, zoom=3.6
                        ),
                        tooltip={
                            "html": (
                                "<b>#{rank_label} {location}</b><br/>"
                                "Seawatch Day Rating: {score_text}<br/>"
                                "Event score: {index_score_text}<br/>"
                                "Wind: {wind_text}<br/>"
                                "Confidence: {confidence}"
                            )
                        },
                    ),
                    width="stretch",
                    height=480,
                )
                st.caption(
                    "Marker colour: blue = low, yellow = moderate, red = "
                    "strongest of the day. Numbers mark the top 10."
                )


def show_seabird_species_detail(
    species: str, support: dict | None
) -> None:
    forecast = read_forecast(seabird_species_output_paths(species)["forecast"])
    if forecast is not None:
        ordered = forecast.sort_values("date")
        scores = st.columns(3)
        scores[0].metric(
            "First forecast day score",
            format_index_score(ordered.iloc[0]["probability"]),
        )
        scores[1].metric(
            "Change to next forecast day",
            f"{(ordered.iloc[1]['probability'] - ordered.iloc[0]['probability']) * 100:+.1f} points"
            if len(ordered) > 1 else "Unavailable",
        )
        scores[2].metric(
            "Highest forecast date",
            ordered.loc[ordered["probability"].idxmax(), "date"].strftime("%Y-%m-%d"),
        )
        locations = read_forecast(seabird_species_output_paths(species)["location"])
        if locations is not None:
            first_date = ordered.iloc[0]["date"]
            show_dutch_species_recommendations(
                species, locations.loc[locations["date"].eq(first_date)],
                "probability", "Seabirds", first_date,
            )
        else:
            st.info("Dutch location forecast is unavailable for this species.")
        st.line_chart(
            ordered.set_index("date")["probability"].mul(100).rename("Index score (/100)"),
            width="stretch",
        )
        st.caption("Change compares forecast dates, not revisions to an earlier forecast.")
    if support is None:
        st.info(
            "Seabird weather and international site support is unavailable. "
            "It will be available after the next scheduled forecast run."
        )
    else:
        show_seabird_species_product(species, support, dutch_recommendations=True)


def show_seabird_species_product(
    species: str, general_support: dict[str, object], *, dutch_recommendations: bool = False
) -> None:
    paths = seabird_species_output_paths(species)
    forecast_path = paths["forecast"]
    location_path = paths["location"]
    if not forecast_path.is_file() or not location_path.is_file():
        st.info(
            f"No forecast is available yet for {species}. It will be available "
            "after the next scheduled forecast run."
        )
        return
    forecast = pd.read_csv(forecast_path, parse_dates=["date"])
    locations = pd.read_csv(location_path, parse_dates=["date"])
    required_forecast = {"date", "probability", "risk_level"}
    required_locations = {
        "date", "location", "country", "latitude", "longitude",
        "probability", "rank",
    }
    if not required_forecast.issubset(forecast.columns):
        raise ValueError(f"Invalid species forecast schema: {forecast_path}")
    if not required_locations.issubset(locations.columns):
        raise ValueError(f"Invalid species location schema: {location_path}")
    evaluation_path = ROOT / "outputs/seabird_species_evaluation.csv"
    if evaluation_path.is_file():
        evaluation = pd.read_csv(evaluation_path)
        product = f"{species} Seabird Model"
        row = evaluation.loc[evaluation["product"].eq(product)]
        if not row.empty:
            report = row.iloc[0]
            st.caption(
                f"Training P90 threshold: {report['threshold_count']:g} records/day · "
                f"positive days: {int(report['full_period_positive_days']):,} "
                f"({report['full_period_prevalence']:.1%}) · "
                f"forward-chain ROC-AUC: {report['roc_auc']:.3f} · "
                f"PR-AUC: {report['pr_auc']:.3f}."
            )
            if not bool(report["data_sufficient_for_meaningful_prediction"]):
                st.warning(
                    f"Limited data for {species}: the current history does not meet "
                    f"the model's sufficiency rule ({report['sufficiency_rule']}). "
                    "Treat its forecast as exploratory."
                )
    forecast["date"] = forecast["date"].dt.normalize()
    locations["date"] = locations["date"].dt.normalize()
    first_date = forecast["date"].min()
    horizon_dates = {
        horizon: first_date + pd.Timedelta(days=horizon - 1)
        for horizon in FORECAST_HORIZONS
    }
    available_dates = set(forecast["date"])
    if set(horizon_dates.values()) - available_dates:
        raise ValueError(f"{species} forecast does not cover all four horizons.")
    tabs = st.tabs([FORECAST_HORIZONS[h] for h in FORECAST_HORIZONS])
    support_by_horizon = {
        int(item["horizon_days"]): item for item in general_support["horizons"]
    }
    for tab, (horizon, label) in zip(tabs, FORECAST_HORIZONS.items()):
        with tab:
            target_date = horizon_dates[horizon]
            national = forecast.loc[forecast["date"].eq(target_date)]
            day = locations.loc[locations["date"].eq(target_date)].copy()
            if national.empty or day.empty:
                raise ValueError(
                    f"{species} forecast is missing location data for "
                    f"{target_date.date()}."
                )
            probability = float(national.iloc[0]["probability"])
            ordered = day.sort_values(["rank", "location"])
            top10 = ordered.head(10)
            score = index_score(probability)
            metrics = st.columns(4)
            metrics[0].metric(f"{species} probability", f"{probability:.1%}")
            metrics[1].metric("Event status", event_status(probability))
            metrics[2].metric("Index score", f"{score}/100")
            metrics[3].metric("Confidence", confidence_label(horizon))
            if dutch_recommendations and horizon != 1:
                show_dutch_species_recommendations(
                    species, day, "probability", "Seabirds", target_date
                )
            st.write(f"**{label} · {target_date:%b %d, %Y}**")
            st.write(f"**Wind:** {support_by_horizon[horizon]['wind']['text']}")

            coast_input = day.rename(
                columns={"probability": "forecast_probability"}
            )
            coast = recommended_coast(coast_input)
            st.write(
                f"**Recommended watch coast:** {coast['coast']}"
                + (f" (best site: {coast['top_site']})" if coast["top_site"] else "")
            )
            columns = st.columns(2)
            with columns[0]:
                st.markdown("**Top 10 hotspots**")
                display = top10[
                    ["rank", "location", "country", "probability", "anomaly_score"]
                ].copy()
                display["score"] = display["probability"].map(index_score)
                display["probability"] = display["probability"].map(
                    lambda value: f"{value:.1%}"
                )
                display["anomaly_score"] = display["anomaly_score"].map(
                    lambda value: f"{value * 100:+.2f} pp"
                )
                st.dataframe(display, width="stretch", hide_index=True)
            with columns[1]:
                map_data = ordered.head(40).copy()
                max_probability = max(float(map_data["probability"].max()), 1e-9)
                map_data["color"] = [
                    marker_color(float(value) / max_probability)
                    for value in map_data["probability"]
                ]
                map_data["radius"] = [
                    6000 + 14000 * float(value) / max_probability
                    for value in map_data["probability"]
                ]
                map_data["rank_label"] = map_data["rank"].astype(str)
                map_data["score_text"] = map_data["probability"].map(
                    lambda value: f"{index_score(float(value))}/100"
                )
                map_data["probability_text"] = map_data["probability"].map(
                    lambda value: f"{value:.1%}"
                )
                map_data["wind_text"] = support_by_horizon[horizon]["wind"]["text"]
                map_data["confidence"] = confidence_label(horizon)
                st.pydeck_chart(
                    pdk.Deck(
                        layers=[
                            pdk.Layer(
                                "ScatterplotLayer",
                                data=map_data,
                                get_position=["longitude", "latitude"],
                                get_fill_color="color",
                                get_radius="radius",
                                pickable=True,
                            ),
                            pdk.Layer(
                                "TextLayer",
                                data=map_data.head(10),
                                get_position=["longitude", "latitude"],
                                get_text="rank_label",
                                get_size=14,
                                get_color=[20, 20, 20, 255],
                            ),
                        ],
                        initial_view_state=pdk.ViewState(
                            latitude=54.5, longitude=1.0, zoom=3.6
                        ),
                        tooltip={
                            "html": (
                                "<b>#{rank_label} {location}</b><br/>"
                                "Score: {score_text} ({probability_text})<br/>"
                                "Wind: {wind_text}<br/>Confidence: {confidence}"
                            )
                        },
                    ),
                    width="stretch",
                    height=480,
                )


def _driver_lines(drivers: list[dict[str, object]]) -> str:
    return "\n".join(
        f"- {driver['label']} ({float(driver['points']):+.1f}): {driver['detail']}"
        for driver in drivers
    ) or "- None"


def show_score_drivers(horizon: dict[str, object]) -> None:
    if "positive_drivers" not in horizon:
        return
    positive, negative = st.columns(2)
    positive.markdown("**Positive drivers**\n" + _driver_lines(horizon["positive_drivers"]))
    negative.markdown(
        "**Negative drivers** (points forgone)\n"
        + _driver_lines(horizon["negative_drivers"])
    )


def show_coast_ranking_rows(ranking: list[dict[str, object]]) -> None:
    if ranking:
        st.markdown("**Dutch coast ranking**")
        st.dataframe(
            pd.DataFrame(ranking)[["rank", "coast", "score"]],
            width="stretch",
            hide_index=True,
        )


def show_recommendation_banner() -> None:
    if not RATING_JSON_OUTPUT.is_file() or not RARITY_INDEX_JSON_OUTPUT.is_file():
        return
    items = build_recommendations(
        json.loads(RATING_JSON_OUTPUT.read_text(encoding="utf-8")),
        json.loads(RARITY_INDEX_JSON_OUTPUT.read_text(encoding="utf-8")),
    )
    tabs = st.tabs([item["label"] for item in items])
    for tab, item in zip(tabs, items):
        with tab:
            message = (
                f"{item['icon']} **{item['decision']}**\n\n"
                f"Seawatch Day Rating: "
                f"{format_score_100(item['seawatch_day_rating'])}  \n"
                f"Rarity Index: {item['rarity_index']:.0f}\n\n"
                f"Best coast: {item['best_coast']}  \n"
                f"Best site: {item['best_site']}"
            )
            {"GO": st.success, "MAYBE": st.warning, "STAY HOME": st.error}[
                item["decision"]
            ](message)


def show_percentile_context(item: dict[str, object]) -> None:
    if "historical_rank_text" in item:
        st.markdown(
            f"**{item['historical_label']}**  \n{item['historical_rank_text']}"
        )


def show_seawatch_day_rating() -> None:
    st.subheader("🔥 Seawatch Day Rating")
    if not RATING_JSON_OUTPUT.is_file():
        show_prediction_status("Forecast Model", "Experimental")
        st.info(
            "No Seawatch Day Rating is available yet. It will be available "
            "after the next scheduled forecast run."
        )
        return
    document = json.loads(RATING_JSON_OUTPUT.read_text(encoding="utf-8"))
    horizons = document.get("horizons", [])
    if not horizons:
        raise ValueError("Seawatch Day Rating data contains no forecast horizons.")
    tomorrow = horizons[0]
    show_prediction_status(
        "Forecast Model", str(tomorrow.get("confidence", "Experimental"))
    )
    metrics = st.columns(4)
    metrics[0].metric("Score", format_score_100(tomorrow["score"]))
    metrics[1].metric("Rating", tomorrow["rating"])
    metrics[2].metric("Confidence", tomorrow["confidence"])
    metrics[3].metric("Best Coast", tomorrow["best_coast"]["coast"])
    show_percentile_context(tomorrow)
    dutch = tomorrow.get("top3_dutch_sites", [])
    if dutch:
        st.markdown(
            "**Top 3 Dutch Sites:** "
            + " · ".join(
                f"{site['location']} ({format_score_100(site['score'])})"
                for site in dutch
            )
        )
    st.markdown(
        "**Drivers:** "
        + (
            " · ".join(
                f"{driver['name'].replace('_', ' ').title()} "
                f"{float(driver['points']):+.1f}"
                for driver in tomorrow["drivers"]
            )
            if tomorrow["drivers"]
            else "No additional weather bonuses."
        )
    )
    tabs = st.tabs([horizon["label"] for horizon in horizons])
    for tab, horizon in zip(tabs, horizons):
        with tab:
            st.markdown(f"**{horizon['date']}**")
            horizon_metrics = st.columns(4)
            horizon_metrics[0].metric("Score", format_score_100(horizon["score"]))
            horizon_metrics[1].metric("Rating", horizon["rating"])
            horizon_metrics[2].metric("Confidence", horizon["confidence"])
            horizon_metrics[3].metric(
                "Best Coast", horizon["best_coast"]["coast"]
            )
            show_percentile_context(horizon)
            st.markdown(
                "**Top 3 Dutch Sites:** "
                + (
                    " · ".join(
                        f"{site['location']} ({format_score_100(site['score'])})"
                        for site in horizon.get("top3_dutch_sites", [])
                    )
                    or "No site data"
                )
            )
            st.markdown(
                "**Drivers:** "
                + (
                    " · ".join(
                        f"{driver['name'].replace('_', ' ').title()} "
                        f"{float(driver['points']):+.1f}"
                        for driver in horizon["drivers"]
                    )
                    if horizon["drivers"]
                    else "No additional weather bonuses."
                )
            )
            show_score_drivers(horizon)
            show_coast_ranking_rows(horizon.get("coast_ranking", []))
            hotspot_table = pd.DataFrame(horizon["top10_hotspots"])
            st.dataframe(
                hotspot_table[
                    ["rank", "location", "country", "score", "rating"]
                ],
                width="stretch",
                hide_index=True,
            )


def show_rarity_index() -> None:
    st.subheader("🦅 Rarity Index")
    st.caption(
        "Weighted potential for unusually rare seabird records, scaled against "
        "historical species-model output. Separate from overall seawatching quality."
    )
    if not RARITY_INDEX_JSON_OUTPUT.is_file():
        st.info(
            "No Rarity Index forecast is available yet. It will be available "
            "after the next scheduled forecast run."
        )
        return
    document = json.loads(
        RARITY_INDEX_JSON_OUTPUT.read_text(encoding="utf-8")
    )
    insufficient = [
        species
        for species, sufficient in document.get(
            "model_data_sufficiency", {}
        ).items()
        if not sufficient
    ]
    if insufficient:
        st.warning(
            "Limited training data for "
            + ", ".join(insufficient)
            + "; rarity contributions from these species are exploratory."
        )
    horizons = document.get("horizons", [])
    if not horizons:
        raise ValueError("Rarity Index JSON contains no forecast horizons.")
    first = horizons[0]
    st.metric(
        "Tomorrow's Rarity Index",
        f"{first['rarity_index']:.1f}/100",
        f"Leading species: {first['leading_rarity_species']}",
        delta_color="off",
    )
    show_percentile_context(first)
    scaling = document["scaling"]
    st.caption(
        f"Historical raw-score P{scaling['lower_percentile']}: "
        f"{scaling['historical_raw_p5']:.3f}; P{scaling['upper_percentile']}: "
        f"{scaling['historical_raw_p95']:.3f}. Values outside this range are clipped."
    )
    tabs = st.tabs([horizon["label"] for horizon in horizons])
    for tab, horizon in zip(tabs, horizons):
        with tab:
            st.markdown(f"**{horizon['date']}**")
            st.metric(
                "Rarity Index",
                f"{horizon['rarity_index']:.1f}/100",
                f"Leading species: {horizon['leading_rarity_species']}",
                delta_color="off",
            )
            show_percentile_context(horizon)
            contributions = pd.DataFrame(
                [
                    {
                        "Species": species,
                        "Index score": format_index_score(
                            horizon["species_probabilities"][species]
                        ),
                        "Rarity weight": document["rarity_weights"][species],
                        "Weighted rarity potential": (
                            horizon["rarity_contributions"][species]
                        ),
                    }
                    for species in document["rarity_weights"]
                ]
            ).sort_values("Weighted rarity potential", ascending=False)
            st.dataframe(contributions, width="stretch", hide_index=True)


def goose_hotspot_color(score: float) -> list[int]:
    ratio = min(max(float(score) / 100.0, 0.0), 1.0)
    return [int(40 + 190 * ratio), int(110 + 60 * (1 - ratio)), int(200 * (1 - ratio) + 30), 200]


def show_goose_hotspot_map(hotspots: list[dict[str, object]]) -> None:
    if not hotspots:
        st.info("No goose hotspots available.")
        return
    data = pd.DataFrame(hotspots)
    data["fill_color"] = data["score"].map(goose_hotspot_color)
    data["radius"] = 3000 + data["score"].astype(float) * 150
    layer = pdk.Layer(
        "ScatterplotLayer", data=data, get_position="[longitude, latitude]",
        get_fill_color="fill_color", get_radius="radius", pickable=True,
    )
    st.pydeck_chart(
        pdk.Deck(
            layers=[layer],
            initial_view_state=pdk.ViewState(latitude=52.7, longitude=5.4, zoom=6),
            tooltip={"html": "<b>{location}</b><br/>{region}<br/>Score: {score}/100 ({rating})"},
        ),
        width="stretch",
        height=420,
    )


def show_goose_horizon(horizon: dict[str, object], document: dict[str, object]) -> None:
    rating = horizon["goose_day_rating"]
    activity = horizon["goose_activity"]
    rare = horizon["rare_goose_potential"]
    decision = horizon["recommendation"]
    st.markdown(f"**{horizon['date']}**")
    if horizon.get("off_season"):
        st.caption("Outside the Oct-Mar goose season; models were trained on winter days only.")
    {"GO": st.success, "MAYBE": st.warning, "STAY HOME": st.error}[decision["decision"]](
        f"{decision['emoji']} **{decision['decision']}** — {decision['reason']}"
    )

    st.markdown("#### 1. Goose Day Rating")
    st.metric("Goose Day Rating", f"{rating['score']}/100", rating["rating"], delta_color="off")
    st.caption("70% Goose Activity Index + 30% Rare Goose Potential")

    st.markdown("#### 2. Goose Activity Index")
    st.metric("Goose Activity Index", f"{activity['score']}", activity["category"], delta_color="off")
    st.caption(f"Probability of above-normal goose concentrations: {activity['probability']:.1%}")

    st.markdown("#### 3. Rare Goose Potential")
    st.metric("Rare Goose Potential", f"{rare['score']}", rare["category"], delta_color="off")

    st.markdown("#### 4. 🎯 Target Geese")
    st.dataframe(
        pd.DataFrame(
            [
                {"Rank": item["rank"], "Species": item["species"],
                 "Index score": format_index_score(item["probability"]),
                 "Rarity weight": item["rarity_weight"],
                 "Target score": round(item["target_score"], 3)}
                for item in horizon["target_geese"]
            ]
        ),
        width="stretch", hide_index=True,
    )

    st.markdown("#### 5. Best Goose Regions")
    st.dataframe(
        pd.DataFrame(horizon["best_regions"])[["rank", "region", "score", "top_site"]],
        width="stretch", hide_index=True,
    )

    st.markdown("#### 6. Hotspot Map")
    show_goose_hotspot_map(horizon["top10_hotspots"])
    st.dataframe(
        pd.DataFrame(horizon["top10_hotspots"])[["rank", "location", "region", "score", "rating"]],
        width="stretch", hide_index=True,
    )

    st.markdown("#### 7. Historical Context")
    for title, item in (
        ("Goose Day Rating", {**rating, "value": rating["score"]}),
        ("Goose Activity Index", {**activity, "value": activity["score"]}),
        ("Rare Goose Potential", {**rare, "value": rare["score"]}),
    ):
        st.markdown(
            f"**{title}** {item['value']}  \n{item['historical_rank_text']} · "
            f"**{item['historical_label']}**"
        )

    st.markdown("#### European Goose Influx")
    european = horizon["european_goose_influx"]
    influx_metrics = st.columns(3)
    influx_metrics[0].metric(
        "Rare Goose Europe Index",
        f"{european['score']:.1f}/100",
        f"{european['historical_percentile']:.0f}% of historical forecasts",
        delta_color="off",
    )
    influx_metrics[1].metric(
        "7-day change from Tomorrow",
        f"{european['change_7d_points']:+.1f} points",
        delta_color="off",
    )
    influx_metrics[2].metric(
        "14-day change from Tomorrow",
        f"{european['change_14d_points']:+.1f} points",
        delta_color="off",
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Species": item["species"],
                    "European activity score": format_index_score(
                        item["probability"]
                    ),
                    "Activity score": item["activity_score"],
                    "European percentile": item["european_percentile"],
                    "Historical context": item["historical_label"],
                }
                for item in european["species_activity"]
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    conditions = horizon.get("conditions", {})
    if conditions:
        st.caption(
            f"Weather: {conditions.get('temperature_c')} °C · "
            f"frost days in a row: {conditions.get('consecutive_frost_days', 0):.0f} · "
            f"cold outbreak: {'yes' if conditions.get('cold_outbreak') else 'no'} · "
            f"rapid temperature drop: {'yes' if conditions.get('rapid_temp_drop') else 'no'}"
        )


def show_goose_forecast(path: Path | None = None) -> None:
    st.header("🪿 Goose Forecast")
    show_prediction_status("Forecast Model", "Experimental")
    path = path or GOOSE_JSON_OUTPUT
    if not path.is_file():
        st.info(
            "No Goose Forecast is available yet. Train the goose models and run the "
            "daily forecast."
        )
        return
    document = json.loads(path.read_text(encoding="utf-8"))
    horizons = document.get("horizons", [])
    if not horizons:
        raise ValueError("Goose module JSON contains no forecast horizons.")
    weak = [
        row["model"] for row in document.get("model_evaluation", [])
        if row.get("status") == "Experimental"
    ]
    if weak:
        st.warning(
            "Experimental models (limited data or weak validation): " + ", ".join(weak)
            + ". Treat their contribution as exploratory."
        )
    tabs = st.tabs([horizon["label"] for horizon in horizons])
    for tab, horizon in zip(tabs, horizons):
        with tab:
            show_goose_horizon(horizon, document)
    evaluation = document.get("model_evaluation", [])
    if evaluation:
        with st.expander("Model validation"):
            st.dataframe(pd.DataFrame(evaluation), width="stretch", hide_index=True)


FIRSTS_TOP_COLOR = "#1f6f5c"
FIRSTS_REST_COLOR = "#a9c4bd"
FIRSTS_BADGE_COLORS = {
    "corvo": "#2a7f9e",
    "ireland": "#3a9a5b",
    "uk": "#b5483a",
    "france": "#5b6fb5",
    "spain": "#d49a1f",
    "portugal": "#8a5a9e",
}


def firsts_badges(candidate: Candidate) -> str:
    return " ".join(
        f'<span style="background:{FIRSTS_BADGE_COLORS[c]};color:#fff;'
        f'padding:2px 8px;border-radius:10px;font-size:0.8rem;">'
        f"{COUNTRY_LABELS[c]} {candidate.records(c)}</span>"
        for c in COUNTRIES
        if candidate.records(c) > 0
    )


def firsts_timeline_html(candidate: Candidate) -> str:
    steps = []
    for region, year, years_ago in timeline(candidate):
        color = FIRSTS_TOP_COLOR if year else FIRSTS_REST_COLOR
        detail = "never" if not year else f"{year}<br>{years_ago}y ago"
        steps.append(
            f'<div style="text-align:center;min-width:100px;">'
            f'<div style="background:{color};color:#fff;border-radius:12px;padding:8px 6px;'
            f'font-weight:600;line-height:1.3;">{detail}</div>'
            f'<div style="font-size:0.85rem;margin-top:4px;">{region}</div></div>'
        )
    return (
        '<div style="display:flex;align-items:center;gap:8px;">'
        + '<span style="font-size:1.4rem;">→</span>'.join(steps)
        + "</div>"
    )


def firsts_rarity_html(candidate: Candidate) -> str:
    chips = []
    for label, color in zip(RARITY_LABELS, RARITY_COLORS):
        active = label == candidate.dutch_status
        text = "#fff" if RARITY_COLORS.index(color) < 3 else "#14463a"
        style = (
            f"background:{color};color:{text};padding:3px 10px;border-radius:10px;"
            f"font-size:0.8rem;"
            + ("outline:3px solid #f2a900;font-weight:700;" if active else "opacity:0.55;")
        )
        chips.append(f'<span style="{style}">{label}</span>')
    return " ".join(chips)


def show_score_breakdown(candidate: Candidate) -> None:
    st.markdown(f"**Prediction Score: {candidate.prediction_score:.0f}**")
    lines = [
        f"- {BREAKDOWN_LABELS[key]}: +{points}"
        for key, points in candidate.score_breakdown.items()
    ]
    st.markdown("Breakdown:\n" + "\n".join(lines))


def load_next_dutch_firsts_probabilities(path: Path) -> pd.DataFrame:
    """Load probability forecasts and apply the shared weather freshness checks."""
    if not path.is_file():
        raise FileNotFoundError(f"Probability forecast not found: {path}")
    dashboard = ProbabilityDashboard(str(path))
    frame = dashboard.df
    required = {
        "species", "probability_1yr", "probability_5yr", "probability_10yr",
        "baseline_total_score", "weather_support", "near_term_opportunity_score",
        "weather_status", "weather_generated_at", "weather_forecast_date",
    }
    if frame is None or frame.empty:
        raise ValueError("Probability forecast contains no species.")
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Probability forecast is missing columns: {', '.join(sorted(missing))}.")
    if frame["species"].isna().any() or frame["species"].astype(str).str.strip().eq("").any() or frame["species"].duplicated().any():
        raise ValueError("Probability forecast has missing or duplicate species.")
    for column in ("probability_1yr", "probability_5yr", "probability_10yr"):
        if frame[column].isna().any() or not frame[column].between(0, 1).all():
            raise ValueError(f"{column} must contain probabilities between 0 and 1.")
    if not frame["weather_status"].isin(["available", "neutral", "unavailable"]).all():
        raise ValueError("Probability forecast contains invalid weather statuses.")
    for column in ("baseline_total_score", "weather_support", "near_term_opportunity_score"):
        values = pd.to_numeric(frame[column], errors="raise")
        if not values.dropna().between(0, 100).all():
            raise ValueError(f"{column} must contain scores between 0 and 100.")
        if column == "baseline_total_score" and values.isna().any():
            raise ValueError("Baseline scores must not be missing.")
        if column != "baseline_total_score" and values[frame["weather_status"].isin(["available", "neutral"])].isna().any():
            raise ValueError(f"{column} is missing for an available or neutral forecast.")
    result = dashboard.get_opportunity_table()
    result.loc[result["weather_status"].eq("unavailable"), ["weather_support", "near_term_opportunity_score"]] = float("nan")
    return result


def show_next_dutch_firsts_probabilities() -> None:
    """Show the probability-engine candidates independently of demo filters."""
    st.subheader("Probability-engine forecasts")
    st.caption(
        "Near-term opportunity is an experimental score, not a probability. "
        "Weather Support is a pooled pathway signal; long-term estimates use "
        "the separate probability model."
    )
    try:
        frame = load_next_dutch_firsts_probabilities(NEXT_DUTCH_FIRSTS_PROBABILITIES)
    except (OSError, ValueError, KeyError, pd.errors.ParserError) as exc:
        st.error(f"Next Dutch Firsts probability forecasts are unavailable: {exc}")
        return

    sort = st.radio(
        "Sort probability forecasts",
        ("Near-Term Opportunity", "Long-Term Probability"),
        horizontal=True,
        key="firsts_probability_sort",
    )
    sort_column = "near_term_opportunity_score"
    if sort == "Long-Term Probability":
        horizon = st.selectbox(
            "Long-term probability horizon",
            ("1 year", "5 years", "10 years"),
            index=1,
            key="firsts_probability_horizon",
        )
        sort_column = {
            "1 year": "probability_1yr",
            "5 years": "probability_5yr",
            "10 years": "probability_10yr",
        }[horizon]
    frame = frame.sort_values(sort_column, ascending=False, na_position="last", kind="stable")
    unavailable = int(frame["weather_status"].eq("unavailable").sum())
    if unavailable:
        st.warning(
            f"Weather Support and near-term scores are unavailable for {unavailable} species. "
            "Generate a fresh forecast and refresh the probability output."
        )
    columns = [
        "species", "probability_1yr", "probability_5yr", "probability_10yr",
        "baseline_total_score", "weather_support", "near_term_opportunity_score", "weather_status",
    ]
    st.dataframe(
        frame[columns],
        column_config={
            "probability_1yr": st.column_config.NumberColumn("probability_1yr", format="percent"),
            "probability_5yr": st.column_config.NumberColumn("probability_5yr", format="percent"),
            "probability_10yr": st.column_config.NumberColumn("probability_10yr", format="percent"),
            "baseline_total_score": st.column_config.NumberColumn("baseline_total_score", format="%.2f"),
            "weather_support": st.column_config.NumberColumn("weather_support", format="%.2f"),
            "near_term_opportunity_score": st.column_config.NumberColumn("near_term_opportunity_score", format="%.2f"),
        },
        width="stretch",
        hide_index=True,
    )


def _load_ranked_potential_firsts(
    unavailable_message: str,
) -> pd.DataFrame | None:
    try:
        frame = load_potential_firsts_forecast(POTENTIAL_FIRSTS_FORECAST_FILE)
    except (OSError, ValueError, KeyError, pd.errors.ParserError) as exc:
        st.error(f"{unavailable_message}: {exc}")
        return None
    ranked = (
        frame.sort_values(
            ["prediction_score", "prediction_date"],
            ascending=[False, True],
            na_position="last",
            kind="stable",
        )
        .drop_duplicates("scientific_name")
        .sort_values(
            ["prediction_score", "dutch_name"],
            ascending=[False, True],
            na_position="last",
            kind="stable",
        )
    )
    if ranked["prediction_score"].isna().all():
        st.warning("No current pathway forecast is available for these candidates.")
    return ranked


def show_potential_firsts() -> None:
    st.subheader("Potential Firsts for the Netherlands")
    show_prediction_status("Forecast Model", "Experimental")
    st.caption(
        "BirdCast index scores are ranking signals, not calibrated probabilities. "
        "They combine neighboring-country record evidence with an existing Atlantic "
        "or Eastern guild forecast; pathway weather can add at most 5 index points."
    )
    st.warning(
        "The guild forecast is not species-specific. Candidate seasonality, exact "
        "source-to-Netherlands distance, and first-arrival calibration are not "
        "available, so evidence quality is Low or Insufficient. Dutch-record status "
        "was screened against the 2025 checklist/update and needs a current CDNA recheck."
    )
    ranked = _load_ranked_potential_firsts("Potential-first forecasts are unavailable")
    if ranked is None:
        return
    display_columns = [
        "dutch_name",
        "english_name",
        "scientific_name",
        "prediction_score",
        "prediction_date",
        "main_factors",
        "evidence_quality",
    ]
    st.dataframe(
        ranked[display_columns].head(10),
        column_config={
            "dutch_name": st.column_config.TextColumn("Dutch name"),
            "english_name": st.column_config.TextColumn("English name"),
            "scientific_name": st.column_config.TextColumn("Scientific name"),
            "prediction_score": st.column_config.NumberColumn(
                "BirdCast index (/100; not probability)", format="%.0f"
            ),
            "prediction_date": st.column_config.TextColumn("Strongest forecast date"),
            "main_factors": st.column_config.TextColumn("Main factors"),
            "evidence_quality": st.column_config.TextColumn("Evidence quality"),
        },
        width="stretch",
        hide_index=True,
    )
    with st.expander("Full candidate list and Dutch Birding reference data"):
        st.caption(
            "Dutch Birding points and prediction counts are historical game "
            "reference fields only; they are not occurrence probabilities and "
            "do not contribute to BirdCast scores."
        )
        st.dataframe(
            ranked[
                display_columns
                + ["pathway", "game_points", "game_prediction_count", "status_evidence"]
            ],
            width="stretch",
            hide_index=True,
        )


def show_new_species() -> None:
    st.title("🆕 New Species")
    show_prediction_status("Forecast Model", "Experimental")
    st.caption(
        "The BirdCast score is an uncalibrated ranking index, not an arrival "
        "probability. It reuses existing Atlantic/Eastern guild weather and "
        "neighboring-country occurrence evidence. No calibrated arrival "
        "probability is available, so none is reported."
    )
    st.warning(
        "Candidate eligibility was checked against the Dutch Avifauna official "
        "species list, accessed 2026-12-18, and cross-checked with repository "
        "records. Regional forecasts and site-history details are guild-level "
        "context, not species-specific predictions."
    )
    ranked = _load_ranked_potential_firsts("New Species forecasts are unavailable")
    if ranked is None:
        return
    columns = [
        "dutch_name",
        "english_name",
        "scientific_name",
        "prediction_score",
        "prediction_date",
        "arrival_region",
        "evidence_class",
    ]
    st.dataframe(
        ranked[columns].head(10),
        column_config={
            "dutch_name": st.column_config.TextColumn("Dutch name"),
            "english_name": st.column_config.TextColumn("Species"),
            "scientific_name": st.column_config.TextColumn("Scientific name"),
            "prediction_score": st.column_config.NumberColumn(
                "BirdCast index (/100; not probability)", format="%.0f"
            ),
            "prediction_date": st.column_config.TextColumn("Strongest forecast date"),
            "arrival_region": st.column_config.TextColumn(
                "Most likely arrival region (guild proxy)"
            ),
            "evidence_class": st.column_config.TextColumn("Evidence classification"),
        },
        width="stretch",
        hide_index=True,
    )
    if len(ranked) > 10:
        with st.expander("Full candidate list and supporting context"):
            st.dataframe(
                ranked[
                    columns
                    + [
                        "pathway",
                        "neighbor_country_count",
                        "neighbor_record_count",
                        "main_factors",
                        "status_evidence",
                        "name_source",
                        "arrival_region_index",
                        "region_historical_records",
                        "region_historical_years",
                        "region_coastal_suitability",
                        "region_suitability",
                        "region_vagrancy_anomaly",
                    ]
                ],
                width="stretch",
                hide_index=True,
            )


def show_next_dutch_firsts() -> None:
    st.subheader("⭐ Next Dutch Firsts")
    show_prediction_status("Statistical Risk Model", "Experimental")
    show_next_dutch_firsts_probabilities()
    st.subheader("Illustrative demo ranking")
    st.caption(
        "Trend-based candidates for a Dutch first or an exceptionally rare "
        "record, ranked using historical rarity and recent western-European records."
    )
    st.markdown(
        '<span style="background:#d9822b;color:#fff;padding:4px 12px;border-radius:12px;'
        'font-weight:700;letter-spacing:0.05em;">DEMO DATA</span>',
        unsafe_allow_html=True,
    )
    st.warning(DATA_PROVENANCE)
    st.info(
        "Many North American vagrants first appear on Corvo (Azores), then Ireland, "
        "then the UK before reaching northwestern mainland Europe."
    )
    st.caption(
        "This is a historical rarity and momentum ranking, not a calibrated "
        "multi-year probability forecast. The bundled candidate records are "
        "illustrative demo data."
    )
    with st.expander("How the score works and what the filters mean"):
        st.markdown(
            "Score = 30% Corvo, 20% UK, 10% Ireland, 10% France/Iberia, 10% Dutch "
            "rarity (fewer Dutch records = higher), 10% recency, 10% momentum "
            "(0-20 pts: Corvo +8, Ireland +5, UK +5 if seen in the last 2 years, +2 "
            "recent surge).\n\n"
            "- Corvo Pipeline: Corvo records and <10 Dutch records\n"
            "- Long Overdue: last Dutch record 10+ years ago and an Atlantic record in the last 3 years\n"
            "- Rising Fast: momentum 13+/20"
        )
    with st.expander("Data sources (planned live integrations)"):
        for name, status, purpose in PLANNED_SOURCES:
            st.markdown(f"- `{status}` **{name}**: {purpose}")
    ranked = load_ranked()
    counts = summary_counts(ranked)
    for column, (name, count) in zip(st.columns(len(counts)), counts.items()):
        column.metric(name.replace(" (<10 Dutch records)", ""), count)
    rising = top_rising(ranked)
    with st.container(border=True):
        st.markdown("**🚀 Top Rising Species**")
        if not rising:
            st.caption("No species currently have momentum of 13 or more.")
        for i, c in enumerate(rising, 1):
            st.markdown(f"{i}. {c.common_name} · {c.momentum_score}/20 · {c.momentum_label}")
    chosen_filter = st.radio("Filter", FILTERS, horizontal=True, key="avw_filter")
    shown = apply_filter(ranked, chosen_filter)
    if not shown:
        st.info("No species match this filter.")
        return
    order = [c.common_name for c in shown]
    frame = pd.DataFrame(
        {
            "Species": order,
            "Score": [c.prediction_score for c in shown],
            "Label": [
                f"{c.prediction_score:.0f}%" + (" 🌊" if c.corvo_records else "")
                for c in shown
            ],
            "Tier": ["Top 10" if i < 10 else "Watchlist" for i in range(len(shown))],
        }
    )
    select = alt.selection_point(fields=["Species"], name="species")
    bars = (
        alt.Chart(frame)
        .mark_bar()
        .encode(
            y=alt.Y("Species:N", sort=order, title=None),
            x=alt.X("Score:Q", title="Prediction score (%)", scale=alt.Scale(domain=[0, 100])),
            color=alt.Color(
                "Tier:N",
                scale=alt.Scale(domain=["Top 10", "Watchlist"], range=[FIRSTS_TOP_COLOR, FIRSTS_REST_COLOR]),
                legend=alt.Legend(orient="bottom", title=None),
            ),
            tooltip=["Species", "Label"],
        )
        .add_params(select)
    )
    labels = bars.mark_text(align="left", dx=3).encode(text="Label:N")
    event = st.altair_chart(
        (bars + labels).properties(height=26 * len(frame)),
        on_select="rerun",
        selection_mode="species",
        key="next_dutch_firsts_chart",
        width="stretch",
    )
    st.caption("🌊 = Corvo Factor (species recorded on Corvo)")
    clicked = event.selection.get("species", []) if event and event.selection else []
    default = order.index(clicked[0]["Species"]) if clicked and clicked[0].get("Species") in order else 0
    chosen = st.selectbox("Species detail (or click a bar)", order, index=default)
    candidate = next(c for c in shown if c.common_name == chosen)
    rank = order.index(chosen) + 1

    with st.container(border=True):
        st.subheader(f"#{rank} {candidate.common_name}")
        st.markdown(f"*{candidate.scientific_name}* · {candidate.momentum_label}")
        if candidate.corvo_records:
            st.markdown(
                f'<span style="background:{FIRSTS_BADGE_COLORS["corvo"]};color:#fff;'
                'padding:3px 10px;border-radius:12px;font-weight:600;">'
                f"🌊 Corvo Factor · {candidate.corvo_records} records</span>",
                unsafe_allow_html=True,
            )
        score_col, status_col, count_col = st.columns(3)
        score_col.metric("Prediction score", f"{candidate.prediction_score:.0f}")
        status_col.metric("Dutch rarity", candidate.dutch_status)
        count_col.metric("Dutch records", candidate.dutch_record_count)
        st.markdown(firsts_rarity_html(candidate), unsafe_allow_html=True)
        st.metric("Momentum score", f"{candidate.momentum_score}/20")
        last_col, since_col = st.columns(2)
        since = candidate.years_since_last_dutch_record()
        last_col.metric("Last Dutch record", candidate.dutch_latest_year or "—")
        since_col.metric("Years since last record", since if since is not None else "—")
        if candidate.is_long_overdue():
            st.markdown("🚨 **Long Overdue**: no Dutch record for 10+ years, but still arriving on the Atlantic coast.")
        show_score_breakdown(candidate)
        st.markdown("**Atlantic timeline (latest record year)**")
        st.markdown(firsts_timeline_html(candidate), unsafe_allow_html=True)
        st.markdown("**Occurrence by country**")
        st.markdown(firsts_badges(candidate) or "No Atlantic records", unsafe_allow_html=True)
        st.bar_chart(
            pd.DataFrame(
                {"Records": [candidate.records(c) for c in COUNTRIES]},
                index=[COUNTRY_LABELS[c] for c in COUNTRIES],
            ),
            color=FIRSTS_TOP_COLOR,
        )
        st.markdown(f"**Rationale:** {candidate.rationale}")


def read_output(path: Path) -> dict | None:
    """Read an optional generated JSON product without masking invalid files."""
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def first_horizon(path: Path) -> dict | None:
    document = read_output(path)
    if document is None:
        return None
    horizons = document.get("horizons", [])
    if not horizons:
        raise ValueError(f"No forecast horizons in {path}.")
    return horizons[0]


def read_forecast(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    frame = pd.read_csv(path, parse_dates=["date"])
    if frame.empty:
        raise ValueError(f"Forecast contains no rows: {path}")
    return frame


def forecast_panel(
    title: str, path: Path, plot: Path, *, as_index_score: bool = False
) -> None:
    st.subheader(title)
    forecast = read_forecast(path)
    if forecast is None:
        st.info(
            "Forecast unavailable. It will be available after the next scheduled "
            "forecast run."
        )
        return
    latest = forecast.iloc[0]
    display_value = (
        format_index_score(latest["probability"])
        if as_index_score
        else f"{latest['probability']:.1%}"
    )
    value_label = "Index score" if as_index_score else "Next-day probability"
    st.metric(
        value_label,
        display_value,
        str(latest["risk_level"]),
        delta_color="off",
    )
    st.caption(f"First forecast date: {latest['date']:%Y-%m-%d}")
    chart = forecast.set_index("date")[["probability"]].mul(100)
    chart_label = (
        "Index score (/100)"
        if as_index_score
        else "Predicted probability (%)"
    )
    chart.columns = [chart_label]
    st.line_chart(chart, y=chart_label, width="stretch")
    if plot.is_file():
        st.image(str(plot), width="stretch")
    with st.expander("Daily predictions"):
        display = forecast.copy()
        display["date"] = display["date"].dt.strftime("%Y-%m-%d")
        if as_index_score:
            display["Index score"] = display.pop("probability").map(
                format_index_score
            )
        else:
            display["probability"] = display["probability"].map(
                lambda p: f"{p:.1%}"
            )
        st.dataframe(display, width="stretch", hide_index=True)


def show_atmospheric_index(family: str) -> None:
    if family == "Eastern":
        score_column = "eastern_drift_index"
        component_column = "eastern_components"
        title = "Eastern Vagrant Watch"
    elif family == "Atlantic":
        score_column = "atlantic_index"
        component_column = "atlantic_components"
        title = "Atlantic Vagrant Watch"
    else:
        raise ValueError(f"Unknown atmospheric index family: {family}.")

    missing_paths = [
        path
        for path in (
            WEATHER_FORECAST_FILE,
            EASTERN_EVENTS_FILE,
            ATLANTIC_EVENTS_FILE,
        )
        if not path.is_file()
    ]
    if missing_paths:
        st.info(
            "Atmospheric index inputs are unavailable: "
            + ", ".join(str(path) for path in missing_paths)
            + ". They will be available after the next scheduled forecast run."
        )
        return

    weather, _ = load_weather_forecast(WEATHER_FORECAST_FILE)
    eastern_events = pd.read_csv(EASTERN_EVENTS_FILE, parse_dates=["date"])
    atlantic_events = pd.read_csv(ATLANTIC_EVENTS_FILE, parse_dates=["date"])
    forecasts = calculate_atmospheric_indices(
        weather, eastern_events, atlantic_events
    )

    st.caption(
        "Exploratory 0–100 heuristic from four Dutch coastal weather stations "
        "and the preceding 10 complete years of GB, IE, NL, BE and DK event "
        "summaries. Components are equally weighted. Regional pathways, "
        "blocking, Azores arrivals and hurricane remnants are proxies, not "
        "directly observed signals."
    )
    with st.expander("How these scores are calculated"):
        st.markdown(
            "- Wind direction alignment is the positive cosine toward the "
            "target bearing (90° easterly, 270° westerly); directional "
            "transport also scales by wind speed, capped at 15 m/s.\n"
            "- Persistence and continuation use trailing and forward three-day "
            "means. Connectivity measures the share of stations aligned with "
            "the target direction, scaled by wind strength.\n"
            "- Cyclone support averages a coastal low-pressure proxy (daily "
            "maximum pressure scaled from 1020 to 980 hPa), wind speed and "
            "four-station pressure gradient (scaled to 20 hPa).\n"
            "- Historical activity scores are log-scaled monthly counts from "
            "the 10 complete years before the forecast year, relative to the "
            "busiest month. They are historical seasonality, not live arrivals.\n"
            "- Sub-signals are equally weighted within each component. "
            "Eastern Vagrant Watch equally weights its three components; "
            "Atlantic Vagrant Watch equally weights its four. Contribution = "
            "component score × component weight."
        )
    selected_date = st.selectbox(
        "Forecast date",
        [forecast["date"] for forecast in forecasts],
        format_func=lambda date: pd.Timestamp(date).strftime("%a, %d %b %Y"),
        key=f"{family.lower()}_atmospheric_index_date",
    )
    forecast = next(
        item for item in forecasts if item["date"] == pd.Timestamp(selected_date)
    )
    score = float(forecast[score_column])
    st.metric(f"{title} · {selected_date:%d %b}", format_score_100(score))
    st.progress(score / 100.0, text=f"Composite score: {format_score_100(score)}")
    trend = pd.DataFrame(
        {
            "Eastern Vagrant Watch": [item["eastern_drift_index"] for item in forecasts],
            "Atlantic Vagrant Watch": [item["atlantic_index"] for item in forecasts],
        },
        index=pd.DatetimeIndex([item["date"] for item in forecasts], name="Date"),
    )
    st.line_chart(trend[[title]], y=title, width="stretch")
    components = forecast[component_column]
    if not isinstance(components, tuple):
        raise TypeError(f"{title} components have an unexpected type.")
    component_columns = st.columns(len(components))
    for column, component in zip(component_columns, components):
        if not isinstance(component, ComponentScore):
            raise TypeError(f"{title} contains an invalid component.")
        with column.container(border=True):
            st.subheader(component.name)
            st.metric("Component score", format_score_100(component.score))
            st.progress(component.score / 100.0)
            st.metric(
                "Contribution to index",
                f"{component.contribution:.1f} points",
                f"{component.weight * 100:.1f}/100 weight",
            )
            st.caption(component.explanation)
            signal_rows = [
                {
                    "Driver": signal.name,
                    "Score": format_score_100(signal.score),
                    "Explanation": signal.explanation,
                }
                for signal in component.signals
                if isinstance(signal, SignalScore)
            ]
            if len(signal_rows) != len(component.signals):
                raise TypeError(f"{component.name} contains an invalid signal.")
            st.dataframe(
                pd.DataFrame(signal_rows),
                width="stretch",
                hide_index=True,
            )


def show_prediction_status(model: str, confidence: str) -> None:
    if model not in MODEL_STATUS:
        raise ValueError(f"Unknown prediction model category: {model}.")
    if confidence not in MODEL_CONFIDENCE:
        raise ValueError(f"Unknown model confidence level: {confidence}.")
    icon, description = MODEL_STATUS[model]
    st.markdown(
        f'<div role="status" style="border:1px solid #d0d7de;border-radius:8px;'
        f'padding:0.65rem 0.85rem;margin:-0.35rem 0 0.75rem 0;">'
        f'<span style="font-weight:700;">{icon} {model}</span>'
        f'<span style="margin-left:1rem;font-weight:600;">'
        f'Confidence: {confidence}</span><br/>'
        f'<span style="font-size:0.9rem;">{description}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )


def show_rare_hotspot_sites(path: Path, sites: tuple[str, ...]) -> None:
    st.markdown("**Requested site outlook**")
    if not path.is_file():
        st.info(
            "Site-level forecasts are unavailable. They will be available after "
            "the next scheduled forecast run."
        )
        return
    frame = pd.read_csv(path, parse_dates=["date"])
    required = {"date", "location", "forecast_probability"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(
            f"Hotspot forecast is missing required columns: {sorted(missing)}."
        )
    if frame.empty or frame["date"].isna().any():
        raise ValueError(f"Hotspot forecast contains no valid dates: {path}.")
    available_dates = set(frame["date"].dt.date)
    first_date = frame["date"].min().date()
    horizon_dates = {
        horizon: first_date + timedelta(days=horizon - 1)
        for horizon in FORECAST_HORIZONS
    }
    missing_dates = [
        date for date in horizon_dates.values() if date not in available_dates
    ]
    if missing_dates:
        raise ValueError(
            f"Hotspot forecast is missing requested horizon dates: {missing_dates}."
        )
    rows = []
    for site in sites:
        row: dict[str, str] = {"Site": site}
        site_rows = frame.loc[frame["location"].eq(site)]
        for horizon, label in FORECAST_HORIZONS.items():
            date = horizon_dates[horizon]
            values = site_rows.loc[
                site_rows["date"].dt.date.eq(date), "forecast_probability"
            ]
            row[f"{label} · {date:%b %d}"] = (
                format_index_score(values.max())
                if not values.empty
                else "Unavailable"
            )
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    st.caption(
        "Unavailable means the current forecast has no exact matching site; "
        "available index scores use heuristic site suitability."
    )


def forecast_ready() -> bool:
    if read_last_run() is None:
        st.info(
            "No Open-Meteo-backed forecast run has completed. Existing output "
            "files may be synthetic examples and are not shown as live forecasts. "
            "The scheduled forecast workflow publishes updated outputs daily."
        )
        return False
    return True


def dashboard_species_leader(
    metadata: dict, family: str, forecast_date: pd.Timestamp
) -> tuple[str, float, str | None] | None:
    if family == "Atlantic":
        layers = metadata.get("atlantic_vagrancy", {}).get("species_layers", [])
        configured = {
            str(item["slug"]) for item in SPECIES_LAYERS
            if not item.get("profile", {}).get("eastern", False)
        }
        paths = species_output_paths
    else:
        layers = metadata.get("eastern_hotspots", {}).get("species_layers", [])
        configured = {str(item["slug"]) for item in EASTERN_SPECIES_LAYERS}
        paths = eastern_species_output_paths
    candidates = []
    for layer in layers:
        slug = str(layer["slug"])
        if layer["status"] != "OK" or slug not in configured:
            continue
        path = paths(slug)["location"]
        frame = _leaderboard_data(path, ("date", "forecast_probability"))
        if frame is None:
            continue
        daily = frame.groupby("date")["forecast_probability"].max()
        if forecast_date not in daily.index or pd.isna(daily.loc[forecast_date]):
            continue
        value = float(daily.loc[forecast_date])
        previous = daily.get(forecast_date - pd.Timedelta(days=1))
        trend = (
            f"{(value - float(previous)) * 100:+.1f} points vs previous forecast day"
            if previous is not None and pd.notna(previous) else None
        )
        candidates.append((str(layer["species"]), value, trend))
    return min(candidates, key=lambda item: (-item[1], item[0])) if candidates else None


def dashboard_previous_day(
    frame: pd.DataFrame | None, date: pd.Timestamp, column: str, scale: float = 1.0,
    unit: str = "points",
) -> str | None:
    if frame is None:
        return None
    current = frame.loc[frame["date"].eq(date), column]
    previous = frame.loc[frame["date"].eq(date - pd.Timedelta(days=1)), column]
    if current.empty or previous.empty or pd.isna(current.iloc[0]) or pd.isna(previous.iloc[0]):
        return None
    return f"{(float(current.iloc[0]) - float(previous.iloc[0])) * scale:+.1f} {unit} vs previous forecast day"


def dashboard_forecast_date(
    frame: pd.DataFrame | None, expected: pd.Timestamp | None
) -> pd.Timestamp | None:
    if frame is None:
        return None
    dates = frame["date"].dropna().sort_values().unique()
    if not len(dates):
        return None
    first_date = pd.Timestamp(dates[0]).normalize()
    if expected is None:
        return first_date
    expected = pd.Timestamp(expected).normalize()
    if frame["date"].eq(expected).any():
        return expected
    return first_date if first_date > expected else None


def dashboard_product_horizon(
    path: Path, metadata: dict, product: str | None = None
) -> dict | None:
    document = read_output(path)
    if document is None:
        return None
    horizons = document.get("horizons", [])
    if not horizons:
        raise ValueError(f"No forecast horizons in {path}.")
    horizon = horizons[0]
    product_metadata = metadata.get(product, {}) if product else {}
    start = metadata.get("forecast_start")
    document_generated_at = document.get("generated_at")
    run_generated_at = metadata.get("generated_at")
    if document_generated_at and run_generated_at:
        newer_than_run = pd.to_datetime(
            document_generated_at, utc=True
        ) > pd.to_datetime(run_generated_at, utc=True)
    else:
        newer_than_run = bool(
            start
            and pd.Timestamp(horizon["date"]).normalize()
            > pd.Timestamp(start).normalize()
        )
    if not newer_than_run:
        if product_metadata.get("status") == "skipped":
            return None
        generated_at = product_metadata.get("generated_at")
        if generated_at and document_generated_at != generated_at:
            return None
    if start and horizon["date"] != start:
        horizon_date = pd.Timestamp(horizon["date"]).normalize()
        if not newer_than_run or horizon_date <= pd.Timestamp(start).normalize():
            return None
    return horizon


ALL_NETHERLANDS = "All Netherlands"
LOCAL_PATCH_OPTIONS = (ALL_NETHERLANDS, *(name for name, _, _ in PATCH_LOCATIONS.values()))


def briefing_rows(
    path: Path, date: pd.Timestamp | None, patch_id: str | None
) -> pd.DataFrame:
    """Rows of an optional briefing CSV for one date and, if given, one patch."""
    frame = read_forecast(path) if date is not None else None
    if frame is None:
        return pd.DataFrame()
    selected = frame["date"].eq(date)
    if patch_id is not None:
        selected &= frame["patch_id"].eq(patch_id)
    return frame.loc[selected]


def local_sightings() -> pd.DataFrame | None:
    return load_sightings(PATCH_OUTPUT_DIRECTORY / "sightings.csv")


def reported_note(sightings: pd.DataFrame | None, species: object) -> str:
    """Flag a forecast species reported anywhere in the region within 48 hours."""
    if sightings is None:
        return ""
    recent = sightings.loc[sightings["last_48h"] & sightings["species"].eq(species)]
    if recent.empty:
        return ""
    return f" · ✅ Reported nearby in last 48 h ({', '.join(sorted(set(recent['patch'])))})"


def show_local_sightings(patch: str) -> None:
    st.subheader("Recent Local Patch Sightings")
    path = PATCH_OUTPUT_DIRECTORY / "sightings.csv"
    status = read_output(status_path(path)) or {}
    sightings = local_sightings()
    if status.get("status") == "skipped":
        st.info("Live eBird sightings are off: EBIRD_API_KEY is not configured.")
    elif status.get("status") == "failed":
        st.warning("Sightings could not be refreshed; any rows shown are from an earlier run.")
    if sightings is None:
        st.caption("Sightings unavailable")
        return

    if patch != ALL_NETHERLANDS:
        sightings = sightings.loc[sightings["patch"].eq(patch)]
    area = "Kennemerland and AW Duinen" if patch == ALL_NETHERLANDS else patch
    details = [f"{area} · last 7 days"]
    if status.get("source"):
        details.append(f"Source: {status['source']}")
    if status.get("fetched_at"):
        fetched = pd.Timestamp(status["fetched_at"]).tz_convert("Europe/Amsterdam")
        details.append(f"Last attempt: {fetched:%Y-%m-%d %H:%M}")
    st.caption(" · ".join(details))
    if sightings.empty:
        st.caption("No sightings available for this selection.")
        return

    flagged = sightings.loc[sightings["last_48h"] & sightings["watchlist"].ne("")]
    if not flagged.empty:
        st.success(
            "Forecast species reported in the last 48 hours: "
            + ", ".join(sorted(set(flagged["species"])))
        )
    table = pd.DataFrame({
        "Species": sightings["species"],
        "Count": sightings["observation_count"].map(
            lambda value: "Not reported" if pd.isna(value) else str(int(value))
        ),
        "Date": (sightings["observation_date"] + " " + sightings["observation_time"]).str.strip(),
        "Location": sightings["location"],
        "Patch": sightings["patch"],
        "Rarity status": sightings["rarity_status"],
        "Forecast match": [
            f"{group} · ✅ last 48 h" if group and recent else group
            for group, recent in zip(sightings["watchlist"], sightings["last_48h"])
        ],
    })
    if patch != ALL_NETHERLANDS:
        table = table.drop(columns="Patch")
    st.dataframe(table, width="stretch", hide_index=True)
    st.caption(
        "Species reported by observers, not a complete census. eBird lists the latest "
        "report per species plus all notable reports. Data: eBird.org or the named export."
    )


def show_local_patch_briefing(
    metadata: dict | None,
    patch: str,
    regional_date: pd.Timestamp | None,
    goose: dict | None = None,
) -> None:
    st.subheader("Local Patch Briefing")
    patch_id = next(
        (key for key, (name, _, _) in PATCH_LOCATIONS.items() if name == patch), None
    )
    date = regional_date
    weather_path = WEATHER_FORECAST_FILE
    seabird_path = TARGET_SPECIES_OUTPUT
    eastern_path = EASTERN_TARGET_SPECIES_CSV
    if patch_id is not None:
        # Files left behind by an earlier successful run are not current.
        current = (
            metadata is not None
            and metadata.get("local_patches", {}).get("status") == "ok"
            and metadata.get("forecast_start")
        )
        date = pd.Timestamp(metadata["forecast_start"]) if current else None
        weather_path = PATCH_OUTPUT_DIRECTORY / "weather.csv"
        seabird_path = PATCH_OUTPUT_DIRECTORY / "target_species.csv"
        eastern_path = PATCH_OUTPUT_DIRECTORY / "eastern_target_species.csv"
    if metadata is None:
        date = None

    weather = briefing_rows(weather_path, date, patch_id)
    # A regional average is only meaningful when every station is present.
    if patch_id is None and not weather.empty:
        if set(weather["station_id"]) != set(STATION_COORDINATES):
            weather = pd.DataFrame()
    targets = []
    for path in (seabird_path, eastern_path):
        rows = briefing_rows(path, date, patch_id)
        if not rows.empty:
            rows = rows.loc[rows["horizon_days"].eq(1) & rows["rank"].eq(1)]
        targets.append(None if rows.empty else rows.iloc[0])
    seabird, eastern = targets

    temperature = wind = None
    temperature_note = "Weather forecast unavailable"
    wind_note = "Wind forecast unavailable"
    if not weather.empty:
        # Stored in KNMI units: tenths of °C, mm, hPa and m/s.
        values = weather[["TG", "TN", "TX", "RH", "PX", "FG", "FHX"]]
        mean, low, high = values.mean() / 10, values.min() / 10, values.max() / 10
        if pd.notna(mean["TG"]):
            temperature = f"{mean['TG']:.1f} °C"
            details = []
            if pd.notna(low["TN"]) and pd.notna(high["TX"]):
                details.append(f"Range {low['TN']:.1f} to {high['TX']:.1f} °C")
            if pd.notna(mean["RH"]):
                details.append(f"Precipitation {mean['RH']:.1f} mm")
            if pd.notna(mean["PX"]):
                details.append(f"Max pressure {mean['PX']:.0f} hPa")
            temperature_note = " · ".join(details) or "Daily mean temperature"
        direction = _daily_direction(weather["DDVEC"], weather["FG"])
        if pd.notna(direction) and pd.notna(mean["FG"]):
            wind = f"{compass_label(direction)} {mean['FG']:.1f} m/s"
            wind_note = (
                f"Peak hourly wind {high['FHX']:.1f} m/s"
                if pd.notna(high["FHX"]) else "Peak hourly wind unavailable"
            )

    scope = (
        "Regional summary: average of four coastal stations"
        if patch_id is None else patch
    )
    st.caption(
        f"{scope} · Forecast date: {date:%Y-%m-%d}"
        if date is not None else f"{scope} · Forecast unavailable"
    )
    source_note = (
        "National model output."
        if patch_id is None
        else "Patch weather replaces the IJmuiden inputs of the national models; "
        "not a validated site-level forecast."
    )
    seabird_note = (
        "Seabird target unavailable" if seabird is None
        else f"Probability: {seabird['probability']:.1%}"
    )
    seabird_help = f"Ranked by probability × rarity weight. {source_note}"
    if patch_id is not None:
        if seabird is not None and pd.notna(seabird.get("patch_score")):
            seabird_note += (
                f" · Patch score: {seabird['patch_score']:.3f}"
                f" (onshore wind {seabird['onshore_wind_ms']:.1f} m/s,"
                f" ×{seabird['coastal_wind_factor']:.2f})"
            )
        seabird_help += (
            " Patch score scales probability × rarity weight from ×0.5 with no "
            "onshore wind to ×1.0 at 10 m/s from WNW."
        )
    # Two per row so wind values and species names are not truncated.
    cards = [*st.columns(2), *st.columns(2)]
    briefing = [
        (cards[0], "🌡️ Weather", temperature, temperature_note,
         "Open-Meteo forecast daily mean temperature."),
        (cards[1], "🌬️ Wind", wind, wind_note,
         "Daily mean 10 m wind; direction is where the wind comes from."),
        (cards[2], "🌊 Top seabird target",
         None if seabird is None else seabird["species"],
         seabird_note, seabird_help),
        (cards[3],
         "🌏 Top eastern target" if patch_id is None
         else "🌳 Top dune/woodland target",
         None if eastern is None else eastern["species"],
         "Eastern target unavailable" if eastern is None
         else f"Index score: {format_score_100(eastern['index_score'])}",
         f"Highest Eastern Vagrant Watch species index score. {source_note}"),
    ]
    if patch_id is not None:
        geese = []
        if goose and date is not None and pd.Timestamp(goose["date"]) == date:
            geese = goose.get("target_geese", [])
        leader = max(geese, key=lambda item: item["target_score"]) if geese else None
        note = "Wetland target unavailable"
        if leader:
            note = f"Probability: {leader['probability']:.1%} · National goose forecast"
            if goose.get("off_season"):
                note += " · Outside the winter season"
        briefing.append((
            st.columns(2)[0], "🪿 Top wetland target",
            leader["species"] if leader else None, note,
            "Leading rare goose. Not adjusted for patch weather or wind.",
        ))
    sightings = local_sightings()
    for column, label, value, note, help_text in briefing:
        # Weather and wind values never match a species name.
        if value is not None:
            note += reported_note(sightings, value)
        with column.container(border=True):
            st.metric(label, "Unavailable" if value is None else value, help=help_text)
            st.caption(note)


def show_dashboard() -> None:
    st.title("Dutch BirdCast")
    st.caption("A forecast briefing for birders across the Netherlands and North Sea.")
    metadata = read_last_run()
    ready = metadata is not None
    eastern = read_forecast(EASTERN_FORECAST_FILE) if ready else None
    atlantic = read_forecast(ATLANTIC_FORECAST_FILE) if ready else None
    expected = pd.Timestamp(metadata["forecast_start"]) if metadata is not None and metadata.get("forecast_start") else None
    eastern_date = dashboard_forecast_date(eastern, expected)
    atlantic_date = dashboard_forecast_date(atlantic, expected)
    if eastern_date is None:
        eastern = None
    if atlantic_date is None:
        atlantic = None
    rating = dashboard_product_horizon(RATING_JSON_OUTPUT, metadata, "seawatch_day_rating") if metadata is not None else None
    goose = dashboard_product_horizon(GOOSE_JSON_OUTPUT, metadata, "goose_module") if metadata is not None else None
    support = dashboard_product_horizon(DECISION_SUPPORT_FILE, metadata) if metadata is not None else None
    opportunity = dashboard_product_horizon(BOI_JSON, metadata) if metadata is not None else None
    eastern_leader = dashboard_species_leader(metadata, "Eastern", eastern_date) if metadata is not None and eastern_date is not None else None
    atlantic_leader = dashboard_species_leader(metadata, "Atlantic", atlantic_date) if metadata is not None and atlantic_date is not None else None

    st.subheader("Flagship indicators")
    cards = st.columns(4)
    with cards[0].container(border=True):
        st.metric(
            "🌏 Eastern Vagrant Watch",
            format_index_score(
                eastern.loc[
                    eastern["date"].eq(eastern_date), "probability"
                ].iloc[0]
            ) if eastern is not None else "Unavailable",
            dashboard_previous_day(eastern, eastern_date, "probability", 100, "pp") if eastern_date is not None else None,
            delta_color="off",
            help="Index score based on pooled eastern-vagrant records.",
        )
        st.caption(
            f"Eastern Vagrant Watch · Forecast date: {eastern_date:%Y-%m-%d} · "
            f"Risk: {eastern.loc[eastern['date'].eq(eastern_date), 'risk_level'].iloc[0]}"
            if eastern is not None else "Forecast unavailable"
        )
        st.caption(f"Leading species layer: {eastern_leader[0]}" if eastern_leader else "Leading species layer: unavailable")
        if eastern_date is not None and dashboard_previous_day(eastern, eastern_date, "probability", 100, "pp") is None:
            st.caption("Previous forecast day: unavailable")
    with cards[1].container(border=True):
        st.metric(
            "🔥 Atlantic Vagrant Watch",
            format_index_score(atlantic_leader[1]) if atlantic_leader else "Unavailable",
            atlantic_leader[2] if atlantic_leader else None,
            delta_color="off",
            help="Index score for the leading Atlantic species layer.",
        )
        st.caption(
            f"Highest species-layer index score · Forecast date: {atlantic_date:%Y-%m-%d}"
            if atlantic_leader and atlantic_date is not None
            else f"Species forecast unavailable · Index date: {atlantic_date:%Y-%m-%d}"
            if atlantic_date is not None else "Species forecast unavailable"
        )
        st.caption(f"Leading species: {atlantic_leader[0]}" if atlantic_leader else "Leading species: unavailable")
        if atlantic_leader and not atlantic_leader[2]:
            st.caption("Previous forecast day: unavailable")
    with cards[2].container(border=True):
        rating_date = pd.Timestamp(rating["date"]) if rating else None
        rating_frame = read_forecast(RATING_OUTPUT) if rating else None
        if rating_frame is not None and rating_date is not None:
            current_rating = rating_frame.loc[rating_frame["date"].eq(rating_date), "score"]
            if current_rating.empty or float(current_rating.iloc[0]) != float(rating["score"]):
                rating_frame = None
        rating_trend = dashboard_previous_day(rating_frame, rating_date, "score") if rating_date is not None else None
        component_points = rating.get("component_points", {}) if rating else {}
        species_points = {name: points for name, points in component_points.items() if name in SEABIRD_SPECIES_NAMES}
        seabird_leader = max(species_points, key=species_points.get) if species_points else None
        st.metric(
            "🌊 Seawatch Day Rating",
            format_score_100(rating["score"]) if rating else "Unavailable",
            rating_trend,
            delta_color="off",
            help="Seawatch day score on a 0–100 scale.",
        )
        st.caption(f"Forecast date: {rating['date']}" if rating else "No forecast")
        st.caption(f"Rating: {rating['rating']} · Leading species contribution: {seabird_leader or 'unavailable'}" if rating else "Leading species contribution: unavailable")
        if rating and not rating_trend:
            st.caption("Previous forecast day: unavailable")
    with cards[3].container(border=True):
        goose_targets = goose.get("target_geese", []) if goose else []
        goose_leader = max(goose_targets, key=lambda item: item["target_score"])["species"] if goose_targets else None
        goose_trend = None
        if goose:
            goose_document = read_output(GOOSE_JSON_OUTPUT)
            goose_days = pd.DataFrame([
                {"date": pd.Timestamp(item["date"]), "score": item["goose_day_rating"]["score"]}
                for item in goose_document["horizons"]
            ])
            goose_trend = dashboard_previous_day(goose_days, pd.Timestamp(goose["date"]), "score")
        st.metric(
            "🪿 Goose Forecast",
            f"{goose['goose_day_rating']['score']}/100" if goose else "Unavailable",
            goose_trend,
            delta_color="off",
        )
        st.caption(
            ("Outside the winter season · " if goose and goose.get("off_season") else "")
            + (f"Forecast date: {goose['date']}" if goose else "No forecast")
        )
        st.caption(f"Rating: {goose['goose_day_rating']['rating']} · Leading rare-goose target: {goose_leader or 'unavailable'}" if goose else "Leading rare-goose target: unavailable")
        if goose and not goose_trend:
            st.caption("Previous forecast day: unavailable")

    show_local_patch_briefing(
        metadata,
        st.session_state.get("local_patch", ALL_NETHERLANDS),
        eastern_date or expected,
        goose,
    )
    show_local_sightings(st.session_state.get("local_patch", ALL_NETHERLANDS))

    st.subheader("Birding outlook")
    with st.container(border=True):
        parts = []
        if eastern is not None:
            row = eastern.loc[eastern["date"].eq(eastern_date)].iloc[0]
            parts.append(
                f"Eastern Vagrant Watch is {format_index_score(row['probability'])} "
                f"for {row['date']:%d %b %Y} ({row['risk_level']})."
            )
        if rating:
            parts.append(
                f"Seawatch Day Rating is {format_score_100(rating['score'])} "
                f"({rating['rating']}) for {rating['date']}; "
                f"the leading coast is {rating['best_coast']['coast']}."
            )
        if goose:
            parts.append(
                f"The goose day rating is {goose['goose_day_rating']['rating']} "
                f"for {goose['date']}."
                + (" This is outside the winter training season." if goose.get("off_season") else "")
            )
        st.write(
            " ".join(parts)
            if parts
            else "Forecast data is unavailable until the next scheduled run."
        )
        st.caption("Scores describe modelled record events, not confirmed bird abundance.")

    st.subheader("Top opportunities")
    cols = st.columns(4)
    hotspots = opportunity.get("best_hotspots", []) if opportunity else []
    targets = opportunity.get("target_species", []) if opportunity else []
    for column, label, value, note in (
        (cols[0], "⭐ Best rarity hotspot", hotspots[0] if hotspots else "Unavailable",
         "Birding Opportunity Index · may be outside the Netherlands"),
        (cols[1], "🌊 Best seawatch location",
         support["best_dutch_locations"][0]["location"]
         if support and support.get("best_dutch_locations") else "Unavailable",
         "Best Dutch site · next forecast day"),
        (cols[2], "🎯 Most promising target", targets[0] if targets else "Unavailable",
         "Birding Opportunity Index · leading module"),
    ):
        with column.container(border=True):
            st.metric(label, value)
            st.caption(note)
    changes = []
    for label, frame, column, scale, first_date in (
        ("Eastern Vagrant Watch", eastern, "probability", 100, eastern_date),
        ("Atlantic Vagrant Watch", atlantic, "probability", 100, atlantic_date),
        ("Seawatch Forecast", rating_frame, "score", 1, rating_date),
    ):
        if frame is None or first_date is None:
            continue
        if not frame["date"].eq(first_date).any():
            continue
        start = frame.loc[frame["date"].eq(first_date), column]
        later = frame.loc[
            frame["date"].eq(first_date + pd.Timedelta(days=6)), column
        ]
        if not start.empty and not later.empty:
            changes.append((label, float(later.iloc[0] - start.iloc[0]) * scale))
    with cols[3].container(border=True):
        best = max(changes, key=lambda item: item[1]) if changes else None
        st.metric(
            "📈 Largest improving index",
            best[0] if best and best[1] > 0 else "None" if best else "Unavailable",
            f"{best[1]:+.1f} points" if best and best[1] > 0 else None,
            delta_color="off",
        )
        st.caption("Change from first forecast day to +7 days, not a forecast revision")
    if opportunity:
        st.caption(f"Opportunity recommendations are for {opportunity['date']}.")
    if ready:
        with st.expander("Birding Opportunity Index details"):
            show_birding_opportunity_index()


def show_rare_birds() -> None:
    st.title("🌍 Rare Birds")
    section = st.radio(
        "Explore rare birds", ["Atmospheric Indices", "Forecasts", "Hotspots"],
        horizontal=True, key="rare_section",
    )
    if section == "Forecasts":
        view = st.segmented_control(
            "Forecasts",
            [
                "🌊 Atlantic Vagrant Watch",
                "🌏 Eastern Vagrant Watch",
                "⭐ Next Dutch Firsts",
                "🧭 Potential Firsts for the Netherlands",
            ],
            default="🌊 Atlantic Vagrant Watch",
            key="rare_forecast_view",
        )
        if view == "🌊 Atlantic Vagrant Watch":
            st.subheader("🌊 Atlantic Vagrant Watch")
            show_prediction_status("Forecast Model", "Medium")
            st.caption(
                "North American vagrants and their short-term rarity outlook. "
                "Corvo (Azores), Ireland and UK tracking is shown separately in "
                "Next Dutch Firsts; Corvo demo records are not live forecast inputs."
            )
            st.caption(
                "The atmospheric view shows the weather and historical-record "
                "component scores behind this index-score outlook."
            )
            if forecast_ready():
                forecast_panel(
                    "Atlantic Vagrant Watch · 1–14 days",
                    ATLANTIC_FORECAST_FILE,
                    ATLANTIC_PLOT_FILE,
                    as_index_score=True,
                )
                st.caption(ATLANTIC_VAGRANCY_DESCRIPTION)
                species = {
                    str(item["species"]): str(item["slug"])
                    for item in SPECIES_LAYERS
                    if not item.get("profile", {}).get("eastern", False)
                }
                show_species_leaderboard("Atlantic vagrants", species)
        elif view == "🌏 Eastern Vagrant Watch":
            st.subheader("🌏 Eastern Vagrant Watch")
            show_prediction_status("Forecast Model", "Medium")
            st.caption(
                "Siberian and East Asian vagrants, with the short-term Eastern "
                "Vagrant Watch score and species ranking. Easterly drift and "
                "Scandinavian blocking proxies are shown in the atmospheric view."
            )
            st.info(
                "This forecast's occurrence training set covers Great Britain, "
                "Ireland, the Netherlands, Belgium and Denmark. Finland, Sweden, "
                "Norway and Germany source observations are not currently included."
            )
            if forecast_ready():
                forecast_panel(
                    "Eastern Vagrant Watch · 1–14 days",
                    EASTERN_FORECAST_FILE,
                    EASTERN_PLOT_FILE,
                    as_index_score=True,
                )
                show_eastern_target_species()
        elif view == "⭐ Next Dutch Firsts":
            show_next_dutch_firsts()
        else:
            show_potential_firsts()
        return

    if section == "Atmospheric Indices":
        view = st.segmented_control(
            "Atmospheric indices",
            ["🌊 Atlantic Vagrant Watch", "🌏 Eastern Vagrant Watch", "🧭 Blocking Index"],
            default="🌊 Atlantic Vagrant Watch",
            key="rare_atmospheric_view",
        )
        if view == "🌊 Atlantic Vagrant Watch":
            st.subheader("🌊 Atlantic Vagrant Watch")
            show_prediction_status("Forecast Model", "Experimental")
            st.caption(
                "Atlantic Vagrant Watch index score; this is a weather-informed "
                "bird-record forecast, not a direct airflow measurement."
            )
            if forecast_ready():
                show_atmospheric_index("Atlantic")
                with st.expander("Learned Atlantic Vagrant Watch forecast"):
                    forecast_panel(
                        "Atlantic Vagrant Watch · 1–14 days",
                        ATLANTIC_FORECAST_FILE,
                        ATLANTIC_PLOT_FILE,
                        as_index_score=True,
                    )
        elif view == "🌏 Eastern Vagrant Watch":
            st.subheader("🌏 Eastern Vagrant Watch")
            show_prediction_status("Forecast Model", "Experimental")
            st.caption(
                "Eastern Vagrant Watch index score; it is not a direct easterly "
                "airflow or Siberian drift measurement."
            )
            if forecast_ready():
                show_atmospheric_index("Eastern")
                with st.expander("Learned Eastern Vagrant Watch forecast"):
                    forecast_panel(
                        "Eastern Vagrant Watch · 1–14 days",
                        EASTERN_FORECAST_FILE,
                        EASTERN_PLOT_FILE,
                        as_index_score=True,
                    )
        else:
            st.subheader("🧭 Blocking Index")
            show_prediction_status("Forecast Model", "Experimental")
            st.info(
                "The current weather feed covers four Dutch coastal stations, "
                "not the Scandinavian pressure field needed to calculate a "
                "standalone blocking index. Eastern Vagrant Watch displays "
                "its explicitly labelled local easterly-persistence proxy."
            )
            st.caption(
                "A Scandinavian blocking strength, persistence forecast and "
                "independent rarity-impact score cannot be derived from the "
                "available inputs."
            )
        return

    view = st.segmented_control(
        "Hotspots",
        ["🌊 Atlantic Hotspots", "🌏 Eastern Hotspots"],
        default="🌊 Atlantic Hotspots",
        key="rare_hotspot_view",
    )
    if view == "🌊 Atlantic Hotspots":
        st.subheader("🌊 Atlantic Hotspots")
        show_prediction_status("Hotspot Prediction Model", "Low")
        st.caption(
            "Priority Dutch Atlantic sites: Texel, Maasvlakte, IJmuiden, "
            "Schiermonnikoog and Eemshaven."
        )
        if forecast_ready():
            show_rare_hotspot_sites(
                ATLANTIC_LOCATION_FORECAST_FILE,
                ("Texel", "Maasvlakte", "IJmuiden", "Schiermonnikoog", "Eemshaven"),
            )
            with st.container(border=True):
                show_atlantic_location_forecasts()
    else:
        st.subheader("🌏 Eastern Hotspots")
        show_prediction_status("Hotspot Prediction Model", "Low")
        st.caption("Priority sites: Texel and Schiermonnikoog.")
        if forecast_ready():
            show_rare_hotspot_sites(
                EASTERN_LOCATION_FORECAST_FILE, ("Texel", "Schiermonnikoog")
            )
            with st.container(border=True):
                show_eastern_hotspots()


def show_seabird_observation_validation(result: dict[str, object]) -> None:
    st.markdown("### Forecast evaluation vs observations")
    try:
        records = load_seabird_observation_records()
    except ObservationsUnavailable as error:
        st.warning(str(error))
        return
    st.caption(f"Loaded {len(records)} records from `{SEABIRD_OBSERVATIONS_FILE}`.")
    validation = build_seabird_observation_report(result, records)
    target_dates = pd.to_datetime(result["target_dates"])
    st.markdown(
        f"Holdout window {target_dates[0]:%Y-%m-%d} to {target_dates[-1]:%Y-%m-%d}: "
        f"**{validation['observation_count']}** observations available"
    )
    if validation["observation_count"] == 0:
        st.warning("No observations in the holdout window; metrics are not meaningful.")
    metrics = validation["metrics"]
    columns = st.columns(4)
    columns[0].metric("Hit Rate", f"{metrics['hit_rate']:.0%}")
    columns[1].metric("Precision", f"{metrics['precision']:.2f}")
    columns[2].metric("Recall", f"{metrics['recall']:.2f}")
    columns[3].metric("F1 Score", f"{metrics['f1']:.2f}")
    matches = validation["matches"]
    left, right = st.columns(2)
    with left:
        st.markdown("**Predicted Species**")
        for row in matches.loc[matches["predicted"]].itertuples():
            st.write(f"{row.outcome[:1]} {row.species} ({row.max_probability:.0%})")
    with right:
        st.markdown("**Observed Species**")
        for row in matches.loc[matches["observed"]].itertuples():
            st.write(f"{row.outcome[:1]} {row.species} ({row.observation_days} days)")
    st.dataframe(matches, width="stretch", hide_index=True)
    st.caption(
        "Predicted = peak daily probability >= 0.20. Hit Rate = share of days "
        "with a prediction where a predicted species was observed that day."
    )
    st.caption(f"Report written to `{validation['report_path']}`.")


def with_forecast_day(hotspots: pd.DataFrame, analysis_date: date) -> pd.DataFrame:
    """Return hotspots with an integer ``forecast_day`` lead-time column."""
    frame = hotspots.copy()
    if "forecast_day" in frame:
        return frame
    if "horizon_days" in frame:
        frame["forecast_day"] = frame["horizon_days"].astype(int)
    elif "horizon" in frame and frame["horizon"].isin(FORECAST_HORIZONS.values()).all():
        by_label = {label: days for days, label in FORECAST_HORIZONS.items()}
        frame["forecast_day"] = frame["horizon"].map(by_label).astype(int)
    else:
        frame["forecast_day"] = (
            pd.to_datetime(frame["date"]) - pd.Timestamp(analysis_date)
        ).dt.days.astype(int)
    return frame


def show_seabird_backtest() -> None:
    st.subheader("🧪 Backtest")
    st.info("Strict Cutoff Hindcast")
    st.warning(
        "This backtest trains point-in-time models using only weather and "
        "occurrence records dated on or before the selected analysis date. "
        "Post-date weather, occurrence, and hotspot records are excluded from "
        "forecast inputs. The 14-day window uses only the same-day weather "
        "snapshot; no archived forecast issuances are available for replay."
    )
    weather = load_seabird_backtest_weather()
    earliest, latest = seabird_backtest_date_bounds(weather)
    default_date = min(max(date.today() - timedelta(days=14), earliest), latest)
    with st.form("seabird_backtest_form"):
        analysis_date = st.date_input(
            "Historical Date",
            value=default_date,
            min_value=earliest,
            max_value=latest,
            key="seabird_backtest_analysis_date",
        )
        run_backtest = st.form_submit_button("Run Backtest")
    if run_backtest:
        try:
            with st.spinner("Training cutoff-safe historical seabird forecasts..."):
                result = build_seabird_backtest(analysis_date, weather)
        except (DataLeakageError, StrictValidationUnavailable) as error:
            st.error(str(error))
            return
        st.session_state["seabird_backtest_result"] = result

    result = st.session_state.get("seabird_backtest_result")
    if result is None:
        return
    if result["analysis_date"] != analysis_date:
        st.info("Select Run Backtest to generate results for the selected date.")
        return

    st.markdown(f"**Strict Cutoff Hindcast · Analysis date {analysis_date:%Y-%m-%d}**")
    rating = result["rating"]
    tomorrow = rating.loc[rating["forecast_day"].eq(1)].iloc[0]
    metrics = st.columns(4)
    metrics[0].metric(
        "Seawatch Day Rating", format_score_100(tomorrow["score"])
    )
    metrics[1].metric("Rating", tomorrow["rating"])
    metrics[2].metric("Best coast", tomorrow["best_coast"])
    metrics[3].metric(
        "Forecast date",
        pd.Timestamp(tomorrow["date"]).strftime("%Y-%m-%d"),
    )
    st.dataframe(
        rating[["date", "forecast_day", "score", "rating", "best_coast"]],
        width="stretch",
        hide_index=True,
    )

    show_seabird_observation_validation(result)

    st.markdown("**Forecast species**")
    species = result["species"]
    st.dataframe(
        species[["species", "date", "probability", "risk_level"]].sort_values(
            ["date", "species"]
        ),
        width="stretch",
        hide_index=True,
    )

    st.markdown("**Forecast hotspots**")
    all_hotspots = with_forecast_day(result["hotspots"], analysis_date)
    hotspot_dates = {
        int(day): pd.Timestamp(frame["date"].iloc[0])
        for day, frame in all_hotspots.groupby("forecast_day")
    }
    horizon = st.selectbox(
        "Hotspot forecast horizon",
        options=sorted(hotspot_dates),
        format_func=lambda days: (
            f"{FORECAST_HORIZONS[days]} · {hotspot_dates[days]:%b %d, %Y}"
        ),
        key="seabird_backtest_hotspot_horizon",
    )
    hotspots = all_hotspots.loc[all_hotspots["forecast_day"].eq(horizon)]
    st.dataframe(
        hotspots[["rank", "location", "country", "score", "rating"]],
        width="stretch",
        hide_index=True,
    )


def show_seabird_strict_validation() -> None:
    st.subheader("🧪 Strict Cutoff Validation")
    st.info("Strict Cutoff Validation")
    st.warning(
        "Models, weather features, occurrence history, and hotspot suitability "
        "use only records dated on or before the selected analysis date. "
        "Historical observed weather through that date is the available-weather "
        "proxy because archived forecast issuances are unavailable; realized "
        "weather after the analysis date is never used. Later occurrence records "
        "are isolated to the evaluation outcome."
    )
    weather = load_seabird_validation_weather()
    dates = pd.to_datetime(weather["date"]).dt.date
    earliest = dates.min() + timedelta(days=5 * 365)
    latest = dates.max()
    if earliest > latest:
        raise ValueError("Historical weather does not span a strict validation window.")
    default_date = min(max(date.today() - timedelta(days=14), earliest), latest)
    with st.form("seabird_strict_validation_form"):
        holdout_days = st.selectbox(
            "Holdout window",
            options=STRICT_VALIDATION_HOLDOUT_WINDOWS,
            format_func=lambda days: f"{days} day" + ("" if days == 1 else "s"),
            key="seabird_validation_holdout_days",
        )
        analysis_date = st.date_input(
            "Historical analysis date / data cutoff",
            value=default_date,
            min_value=earliest,
            max_value=latest,
            key="seabird_validation_analysis_date",
        )
        run_validation = st.form_submit_button("Run Strict Cutoff Validation")
    if run_validation:
        try:
            with st.spinner("Training point-in-time models and evaluating the holdout..."):
                result = build_historical_forecast(
                    analysis_date,
                    data_cutoff_date=analysis_date,
                    holdout_days=holdout_days,
                )
                observations = load_validation_observations(
                    result["target_dates"]
                )
                metrics = evaluate_forecast(
                    result,
                    observations,
                    data_cutoff_date=analysis_date,
                )
        except DataLeakageError as error:
            st.error(str(error))
            return
        except StrictValidationUnavailable as error:
            st.error(str(error))
            return
        st.session_state["seabird_strict_validation_result"] = {
            "analysis_date": analysis_date,
            "holdout_days": holdout_days,
            "result": result,
            "observations": observations,
            "metrics": metrics,
        }

    validation = st.session_state.get("seabird_strict_validation_result")
    if validation is None:
        return
    if (
        validation["analysis_date"] != analysis_date
        or validation.get("holdout_days", 1) != holdout_days
    ):
        st.info("Select Run Strict Cutoff Validation to generate results for this selection.")
        return
    result = validation["result"]
    rating = result["rating"]
    issue_date = result["analysis_date"]
    target_date = result["target_date"]
    st.markdown(
        f"**Validation mode:** Strict Cutoff Validation  \n"
        f"**Analysis date / data cutoff:** {issue_date:%Y-%m-%d}  \n"
        f"**Evaluation window:** {target_date:%Y-%m-%d} through "
        f"{result['target_dates'][-1]:%Y-%m-%d} ({holdout_days} days)"
    )
    st.markdown("**Forecast day ratings**")
    st.dataframe(
        rating[["date", "forecast_day", "score", "rating", "best_coast"]],
        width="stretch",
        hide_index=True,
    )
    st.markdown("**Forecast species**")
    forecast_rows = [
        {
            "Species": product,
            "Forecast date": row.date,
            "Probability": float(row.probability),
            "Risk": row.risk_level,
        }
        for product, frame in result["forecasts"].items()
        if product != "General Seabird Index"
        for row in frame.itertuples(index=False)
    ]
    st.dataframe(pd.DataFrame(forecast_rows), width="stretch", hide_index=True)

    st.markdown("**Forecast hotspots**")
    st.dataframe(
        result["hotspots"][
            ["date", "horizon", "rank", "location", "country", "score", "rating"]
        ],
        width="stretch",
        hide_index=True,
    )

    st.markdown("**Holdout evaluation**")
    st.dataframe(validation["metrics"], width="stretch", hide_index=True)
    st.caption(
        "Each forecast lead is trained using only examples whose targets and "
        "weather inputs were available by the analysis date. The selected "
        "post-date occurrence window is used only for scoring. Changing the "
        "cutoff or window creates a separate point-in-time run."
    )


def show_seawatching() -> None:
    st.title("🌊 Seawatching")
    section = st.radio(
        "Explore seawatching",
        [
            "Day rating",
            "Species & sites",
            "Hotspot map",
            "Environmental drivers",
            "🧪 Strict Cutoff Validation",
            "🧪 Backtest",
        ],
        horizontal=True, key="seawatch_section",
    )
    if section == "🧪 Strict Cutoff Validation":
        show_seabird_strict_validation()
        return
    if section == "🧪 Backtest":
        show_seabird_backtest()
        return
    if not forecast_ready():
        return
    if section == "Day rating":
        with st.container(border=True):
            show_seawatch_day_rating()
        with st.expander("Seawatch recommendation"):
            show_recommendation_banner()
        with st.expander("Seawatch Forecast and daily predictions"):
            forecast_panel(
                "Seawatch Forecast",
                SEABIRD_FORECAST_FILE,
                SEABIRD_PLOT_FILE,
                as_index_score=True,
            )
        with st.expander("Rare seabird potential"):
            show_rarity_index()
    elif section == "Species & sites":
        st.caption(
            "Browse seabird species and select the general index or a species model. "
            "Species without independent forecasts are marked unavailable."
        )
        with st.container(border=True):
            show_seabird_decision_support()
    elif section == "Hotspot map":
        with st.container(border=True):
            if SEABIRD_LOCATION_FORECAST_FILE.is_file():
                show_atlantic_location_forecasts(
                    SEABIRD_LOCATION_FORECAST_FILE, product="Seabird",
                    map_file=SEABIRD_LOCATION_MAP_FILE, color_scale=0.35,
                )
            else:
                st.info(
                    "No seabird hotspot forecast is available yet. It will be "
                    "available after the next scheduled forecast run."
                )
    else:
        st.subheader("Environmental drivers")
        document = read_output(RATING_JSON_OUTPUT)
        support = read_output(DECISION_SUPPORT_FILE)
        if document is None or support is None:
            st.info(
                "Environmental support data is unavailable. It will be "
                "available after the next scheduled forecast run."
            )
            return
        weather_by_date = {h["date"]: h for h in support["horizons"]}
        for horizon in document["horizons"]:
            with st.expander(f"{horizon['label']} · {horizon['date']}", expanded=horizon == document["horizons"][0]):
                matching = weather_by_date.get(horizon["date"])
                if matching:
                    st.write(f"**Wind:** {matching['wind']['text']}")
                else:
                    st.info("Wind data is unavailable for this forecast date.")
                weather = horizon.get("weather", {})
                pressure = weather.get("minimum_pressure_hpa")
                st.write(
                    f"**Minimum coastal pressure:** {pressure:.1f} hPa"
                    if pressure is not None
                    else "**Minimum coastal pressure:** unavailable"
                )
                show_score_drivers(horizon)
                st.write("**Fetch and visibility:** no dedicated forecast is available.")
                st.caption("Driver contributions are model inputs, not evidence of causation.")


def show_migration() -> None:
    st.title("🪿 Migration")
    show_prediction_status("Forecast Model", "Experimental")
    if not forecast_ready():
        return
    section = st.radio(
        "Explore migration", ["Goose Forecast", "Migration pulse & influx", "Waterfowl"],
        horizontal=True, key="migration_section",
    )
    if section == "Goose Forecast":
        with st.container(border=True):
            show_goose_forecast()
    elif section == "Migration pulse & influx":
        st.subheader("Migration pulse & influx monitors")
        document = read_output(GOOSE_JSON_OUTPUT)
        if document is None:
            st.info("No goose movement or influx forecast is available yet.")
            return
        st.caption("Existing goose activity and European influx indicators; these are not a general migration radar.")
        rows = []
        for item in document["horizons"]:
            conditions = item.get("conditions", {})
            rows.append({
                "Date": item["date"],
                "Horizon": item["label"],
                "Goose activity": item["goose_activity"]["score"],
                "European rare goose influx": item["european_goose_influx"]["score"],
                "Cold outbreak": "Yes" if conditions.get("cold_outbreak") else "No" if conditions else "Unavailable",
                "Rapid temperature drop": "Yes" if conditions.get("rapid_temp_drop") else "No" if conditions else "Unavailable",
                "Season": "Outside winter training season" if item.get("off_season") else "Winter",
            })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        st.caption("Detailed site rankings, weather and species contributions are in Goose Forecast.")
    else:
        st.subheader("Waterfowl movements")
        st.write("🪿 Geese: the Goose Forecast provides activity, rare species and regional rankings.")
        st.info("🦆 Ducks and 🦢 swans: independent movement forecasts are not currently available.")


@st.cache_data(show_spinner=False)
def _read_leaderboard_columns(
    path: Path, modified_ns: int, size: int, columns: tuple[str, ...]
) -> pd.DataFrame:
    frame = pd.read_csv(path, usecols=list(columns), parse_dates=["date"])
    if frame.empty or frame["date"].isna().any():
        raise ValueError(f"Forecast contains no rows or invalid dates: {path}")
    return frame


def _leaderboard_data(path: Path, columns: tuple[str, ...]) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    stat = path.stat()
    return _read_leaderboard_columns(path, stat.st_mtime_ns, stat.st_size, columns)


def species_leaderboard(group: str, species: dict[str, str]) -> pd.DataFrame:
    rows = []
    for name, slug in species.items():
        seabird = group == "Seabirds"
        paths = (
            seabird_species_output_paths(slug)
            if seabird and slug in SEABIRD_SPECIES_NAMES
            else None
            if seabird
            else eastern_species_output_paths(slug)
            if group == "Eastern vagrants"
            else species_output_paths(slug)
        )
        location_column = "probability" if seabird else "forecast_probability"
        locations = _leaderboard_data(
            paths["location"], ("date", "location", location_column)
        ) if paths is not None else None
        forecast = (
            _leaderboard_data(paths["forecast"], ("date", "probability"))
            if seabird and paths is not None else locations
        )
        row = {
            "Species": name,
            "Forecast score": None,
            "Trend": "⚪ Unavailable",
            "Best date": None,
            "Best region": "Unavailable",
        }
        if forecast is not None:
            score_column = "probability" if seabird else "forecast_probability"
            daily = forecast.groupby("date")[score_column].max().sort_index()
            if daily.isna().any():
                raise ValueError(f"Forecast contains missing scores: {paths['forecast'] if seabird else paths['location']}")
            first_date = daily.index[0]
            row["Forecast score"] = float(daily.iloc[0]) * 100
            row["Best date"] = daily.idxmax().date()
            if len(daily) > 1:
                change = float(daily.iloc[1] - daily.iloc[0]) * 100
                if abs(change) < 0.05:
                    row["Trend"] = "🟡 Stable"
                elif change > 0:
                    row["Trend"] = f"🟢 Improving ({change:+.1f} pp)"
                else:
                    row["Trend"] = f"🔴 Declining ({change:+.1f} pp)"
            if locations is not None:
                current = locations.loc[locations["date"].eq(first_date)]
                if not current.empty and current[location_column].notna().any():
                    row["Best region"] = str(
                        current.loc[current[location_column].idxmax(), "location"]
                    )
        rows.append(row)
    result = pd.DataFrame(
        rows, columns=["Species", "Forecast score", "Trend", "Best date", "Best region"]
    )
    result = result.sort_values(
        ["Forecast score", "Species"], ascending=[False, True], na_position="last"
    ).reset_index(drop=True)
    result.insert(0, "Rank", pd.array(
        [i + 1 if pd.notna(score) else None for i, score in enumerate(result["Forecast score"])],
        dtype="Int64",
    ))
    return result


def show_species_leaderboard(group: str, species: dict[str, str]) -> None:
    leaderboard = species_leaderboard(group, species)
    st.subheader("Species leaderboard")
    if group == "Seabirds":
        st.caption(
            "Score: first forecast day's national species-model probability. "
            "Best region is the highest-scoring site on that day."
        )
    else:
        st.caption(
            "Index score: first forecast day's highest species-layer cell score; "
            "best region is that cell. These are heuristic location-layer scores."
        )
    st.caption(
        "Best date is the peak across the forecast period. Trend compares the next "
        "forecast day with the first, not an earlier forecast run: 🟢 improving, "
        "🟡 stable (change under 0.05 score points), 🔴 declining. "
        "Select a row to open its species forecast; click column headers to sort."
    )
    key = f"species_leaderboard_{group}"
    names = leaderboard["Species"].tolist()

    def select_species() -> None:
        selected = st.session_state[key]["selection"]["rows"]
        if selected:
            target = "seabird_product_selector" if group == "Seabirds" else f"explorer_species_{group}"
            st.session_state[target] = names[selected[0]]

    st.dataframe(
        leaderboard,
        hide_index=True,
        width="stretch",
        height=300,
        key=key,
        on_select=select_species,
        selection_mode="single-row",
        column_config={
            "Forecast score": st.column_config.NumberColumn(
                "Index score" if group != "Seabirds" else "Forecast score",
                format="%.1f / 100" if group != "Seabirds" else "%.2f%%",
            ),
            "Best date": st.column_config.DateColumn("Best date", format="YYYY-MM-DD"),
        },
    )


def dutch_species_locations(
    day: pd.DataFrame, probability_column: str, family: str
) -> pd.DataFrame:
    dutch = day.loc[day["country"].eq("NL")].copy()
    if dutch.empty:
        return dutch
    if dutch[probability_column].isna().any():
        raise ValueError("Dutch species forecast contains missing probabilities.")
    dutch = dutch.sort_values(
        [probability_column, "location"], ascending=[False, True], kind="stable"
    ).drop_duplicates("location").reset_index(drop=True)
    dutch["site"] = dutch["location"].str.split(" (", n=1, regex=False).str[0]
    dutch["rank_nl"] = range(1, len(dutch) + 1)
    risk_functions = {
        "Eastern vagrants": eastern_risk_level,
        "Atlantic vagrants": atlantic_risk_level,
        "Seabirds": seabird_risk_level,
    }
    dutch["rating_nl"] = dutch[probability_column].map(risk_functions[family])
    return dutch


def dutch_species_coasts(
    dutch: pd.DataFrame, probability_column: str
) -> pd.DataFrame:
    site_scores = dutch.groupby("site")[probability_column].max()
    rows = []
    for coast, sites in DUTCH_COAST_REGIONS.items():
        names = list(sites)
        if coast == "Wadden Islands":
            names.append("Vlieland and Terschelling")
        scores = site_scores.loc[site_scores.index.isin(names)]
        rows.append({
            "Coast": coast,
            "Score": float(scores.mean()) * 100 if not scores.empty else None,
            "Sites represented": len(scores),
        })
    result = pd.DataFrame(rows).sort_values(
        ["Score", "Coast"], ascending=[False, True], na_position="last"
    ).reset_index(drop=True)
    result.insert(0, "Rank", pd.array(
        [i + 1 if pd.notna(score) else None for i, score in enumerate(result["Score"])],
        dtype="Int64",
    ))
    return result


def show_dutch_species_recommendations(
    species: str,
    day: pd.DataFrame,
    probability_column: str,
    family: str,
    date: pd.Timestamp,
    *,
    show_recommendation: bool = True,
) -> None:
    with st.container(border=True):
        st.subheader("🇳🇱 Dutch Birding Recommendations")
        st.caption(
            f"Forecast for {date:%Y-%m-%d}. Rankings are relative to the available "
            "Dutch location cells, not confirmed bird presence."
        )
        dutch = dutch_species_locations(day, probability_column, family)
        if dutch.empty:
            st.info("No Dutch location forecast is available for this species and date.")
            return

        if show_recommendation:
            recommendations = dutch.drop_duplicates("site").head(2)["site"].tolist()
            names = " and ".join(recommendations)
            st.markdown(
                f"**Today's recommendation:** For {species}, the highest-scoring available "
                f"Dutch locations for {date:%Y-%m-%d} are {names}."
            )
        st.caption(
            "Coast index scores average each represented named site's best cell. "
            "Coordinate-labelled cells remain in the site table and map but are not "
            "assigned to a coast. Missing coast scores mean no named sites were forecast."
        )
        left, right = st.columns(2)
        with left:
            st.markdown("**Dutch Coast Ranking**")
            st.dataframe(
                dutch_species_coasts(dutch, probability_column),
                column_config={
                    "Score": st.column_config.NumberColumn(
                        "Mean index score" if family != "Seabirds" else "Mean probability",
                        format="%.1f / 100" if family != "Seabirds" else "%.3f%%",
                    )
                },
                width="stretch", hide_index=True,
            )
            st.markdown("**Best Dutch Sites**")
            site_table = pd.DataFrame({
                "Rank": dutch["rank_nl"],
                "Location": dutch["location"],
                "Score": dutch[probability_column] * 100,
                "Rating": dutch["rating_nl"],
            })
            st.dataframe(
                site_table,
                column_config={
                    "Score": st.column_config.NumberColumn(
                        "Index score" if family != "Seabirds" else "Probability",
                        format="%.1f / 100" if family != "Seabirds" else "%.3f%%",
                    )
                },
                width="stretch", hide_index=True,
            )
        with right:
            st.markdown("**Dutch Forecast Map**")
            latitude, longitude = (
                ("latitude", "longitude") if family == "Seabirds"
                else ("center_latitude", "center_longitude")
            )
            if latitude not in dutch or longitude not in dutch:
                st.info("Map coordinates are unavailable for this forecast.")
            else:
                cells = day.loc[day["country"].eq("NL")].copy()
                mapped = cells.dropna(subset=[latitude, longitude]).copy()
                missing = len(cells) - len(mapped)
                if missing:
                    st.caption(f"{missing} cells without coordinates are omitted from the map.")
                if mapped.empty:
                    st.info("Map coordinates are unavailable for this forecast.")
                else:
                    maximum = float(mapped[probability_column].max())
                    relative = mapped[probability_column] / maximum if maximum > 0 else mapped[probability_column] * 0
                    mapped["color"] = [marker_color(float(value)) for value in relative]
                    mapped["radius"] = 4000 + 10000 * relative
                    mapped["score_text"] = mapped[probability_column].map(
                        format_index_score
                        if family != "Seabirds"
                        else lambda value: f"{value:.3%}"
                    )
                    highlights = dutch.loc[dutch["rank_nl"].le(3)].dropna(subset=[latitude, longitude]).copy()
                    highlights["rank_label"] = highlights["rank_nl"].astype(str)
                    st.pydeck_chart(
                        pdk.Deck(
                            layers=[
                                pdk.Layer(
                                    "ScatterplotLayer", data=mapped,
                                    get_position=[longitude, latitude], get_fill_color="color",
                                    get_radius="radius", pickable=True,
                                ),
                                pdk.Layer(
                                    "TextLayer", data=highlights,
                                    get_position=[longitude, latitude], get_text="rank_label",
                                    get_size=16, get_color=[20, 20, 20, 255],
                                ),
                            ],
                            initial_view_state=pdk.ViewState(latitude=52.6, longitude=5.0, zoom=6),
                            tooltip={
                                "html": (
                                    "<b>{location}</b><br/>Index score: {score_text}"
                                    if family != "Seabirds"
                                    else "<b>{location}</b><br/>Probability: {score_text}"
                                )
                            },
                        ),
                        width="stretch", height=480,
                    )
                    st.caption("Larger, warmer markers indicate higher relative scores; labels mark the top three mapped locations.")
        st.caption(
            "Scores are existing location-layer outputs. Ratings use the forecast "
            "family's existing risk bands; location suitability is heuristic."
        )


CORE_DUTCH_SPECIES_SITES = ("Texel", "Schiermonnikoog", "Vlieland", "Maasvlakte", "IJmuiden")


def core_dutch_species_ranking(day: pd.DataFrame, family: str) -> pd.DataFrame:
    dutch = dutch_species_locations(day, "forecast_probability", family)
    if dutch.empty:
        scores = pd.Series(dtype=float)
    else:
        scores = dutch.groupby("site")["forecast_probability"].max()
    rating = eastern_risk_level if family == "Eastern vagrants" else atlantic_risk_level
    rows = []
    for site in CORE_DUTCH_SPECIES_SITES:
        score = float(scores.loc[site]) if site in scores.index else None
        rows.append({
            "Site": site,
            "Forecast score": score * 100 if score is not None else None,
            "Rating": rating(score) if score is not None else "Unavailable",
        })
    ranking = pd.DataFrame(rows).sort_values(
        ["Forecast score", "Site"], ascending=[False, True], na_position="last"
    ).reset_index(drop=True)
    ranking.insert(0, "Rank", pd.array(
        [i + 1 if pd.notna(score) else None for i, score in enumerate(ranking["Forecast score"])],
        dtype="Int64",
    ))
    return ranking


def show_core_dutch_species_ranking(
    species: str, day: pd.DataFrame, family: str, date: pd.Timestamp
) -> None:
    st.subheader("🇳🇱 Best Dutch Locations")
    ranking = core_dutch_species_ranking(day, family)
    st.dataframe(
        ranking, hide_index=True, width="stretch",
        column_config={
            "Forecast score": st.column_config.NumberColumn(
                "Index score", format="%.1f / 100"
            ),
        },
    )
    available = ranking.loc[ranking["Forecast score"].notna()]
    if available.empty:
        st.info(f"No core Dutch location forecast is available for {species} on {date:%Y-%m-%d}.")
    else:
        names = " and ".join(available["Site"].head(2))
        st.markdown(
            f"**Dutch recommendation:** For {species}, the highest-scoring available "
            f"core Dutch {'locations are' if len(available) > 1 else 'location is'} "
            f"{names} for {date:%Y-%m-%d}."
        )
    st.caption(
        "Each score is the highest forecast cell labelled for that site. "
        "Vlieland and Terschelling combined cells are not a separate Vlieland forecast; "
        "missing sites are shown as unavailable. Scores are heuristic, not confirmed sightings."
    )


def show_family_dutch_recommendations(group: str) -> None:
    st.subheader("🇳🇱 Dutch Birding Recommendations")
    st.markdown("**Top 5 Dutch Locations**")
    path = (
        EASTERN_LOCATION_FORECAST_FILE
        if group == "Eastern vagrants" else ATLANTIC_LOCATION_FORECAST_FILE
    )
    frame = read_forecast(path)
    if frame is None:
        st.info(
            "The family-level Dutch location forecast is unavailable. It will be "
            "available after the next scheduled forecast run."
        )
        return
    metadata = read_last_run()
    date = (
        pd.Timestamp(metadata["forecast_start"])
        if metadata and metadata.get("forecast_start") else frame["date"].min()
    )
    day = frame.loc[frame["date"].eq(date)]
    if day.empty:
        st.info(f"No family-level location forecast is available for {date:%Y-%m-%d}.")
        return
    ranking = core_dutch_species_ranking(day, group)
    st.dataframe(
        ranking, hide_index=True, width="stretch",
        column_config={
            "Forecast score": st.column_config.NumberColumn(
                "Index score", format="%.1f / 100"
            ),
        },
    )
    available = ranking.loc[ranking["Forecast score"].notna()]
    st.markdown("**Recommendation Summary**")
    if available.empty:
        st.info(f"No core Dutch location forecast is available for {date:%Y-%m-%d}.")
    else:
        names = " and ".join(available["Site"].head(2))
        st.write(
            f"For {group}, the highest-scoring available core Dutch "
            f"{'locations are' if len(available) > 1 else 'location is'} "
            f"{names} for {date:%Y-%m-%d}."
        )
    st.caption(
        "Family-level guild forecast, before species selection. Scores are the highest "
        "explicitly labelled cell per site and use the family's risk bands; they are "
        "heuristic and not confirmed sightings. Combined Vlieland and Terschelling "
        "cells are not Vlieland-specific; missing sites are unavailable."
    )


def show_species_explorer() -> None:
    st.title("🎯 Species Explorer")
    show_prediction_status("Descriptive Analytics", "Low")
    st.caption(
        "Historical summaries are descriptive and affected by observer effort. "
        "Species forecast layers below are separate model outputs."
    )
    if not forecast_ready():
        return
    eastern = {str(item["species"]): str(item["slug"]) for item in EASTERN_SPECIES_LAYERS}
    atlantic = {str(item["species"]): str(item["slug"]) for item in SPECIES_LAYERS}
    groups = {
        "Eastern vagrants": eastern,
        "Atlantic vagrants": atlantic,
    }
    group = st.radio("Forecast family", list(groups), horizontal=True, key="species_family")
    show_family_dutch_recommendations(group)
    show_species_leaderboard(group, groups[group])

    def clear_leaderboard_selection() -> None:
        st.session_state[f"species_leaderboard_{group}"] = {"selection": {"rows": []}}

    species = st.selectbox(
        "Search species", sorted(groups[group]), key=f"explorer_species_{group}",
        on_change=clear_leaderboard_selection,
    )
    path = (
        eastern_species_output_paths(eastern[species])["location"]
        if group == "Eastern vagrants"
        else species_output_paths(atlantic[species])["location"]
    )
    frame = read_forecast(path)
    if frame is None:
        st.info(
            f"No location forecast is available for {species}. It will be available "
            "after the next scheduled forecast run."
        )
        return
    dates = sorted(frame["date"].dropna().unique())
    if not dates:
        raise ValueError(f"No valid forecast dates in {path}.")
    date = st.selectbox("Forecast date", dates, format_func=lambda d: pd.Timestamp(d).strftime("%Y-%m-%d"))
    selected = frame.loc[frame["date"].eq(date)].sort_values("forecast_probability", ascending=False)
    best = selected.iloc[0]
    daily = frame.groupby("date")["forecast_probability"].max().sort_index()
    previous_dates = daily.loc[daily.index < pd.Timestamp(date)]
    change = float(best["forecast_probability"] - previous_dates.iloc[-1]) if not previous_dates.empty else None
    with st.container(border=True):
        st.subheader(species)
        cards = st.columns(4)
        cards[0].metric(
            "Best cell index score",
            format_index_score(best["forecast_probability"]),
        )
        cards[1].metric(
            "Change from previous forecast day",
            f"{change * 100:+.1f} points" if change is not None else "Unavailable",
        )
        cards[2].metric("Best region", str(best["location"]))
        cards[3].metric("Best forecast date", daily.idxmax().strftime("%Y-%m-%d"))
        show_core_dutch_species_ranking(species, selected, group, pd.Timestamp(date))
        st.subheader("🌍 International Hotspots")
        international = selected.loc[selected["country"].notna() & selected["country"].ne("NL")]
        if international.empty:
            st.info("No international location forecast is available for this species and date.")
        else:
            display = international[
                ["location", "country", "forecast_probability", "anomaly_score"]
            ].copy()
            display.insert(0, "Rank", range(1, len(display) + 1))
            display["Index score"] = display.pop("forecast_probability").map(
                format_index_score
            )
            display["anomaly_score"] *= 100
            st.dataframe(
                display, width="stretch", hide_index=True,
                column_config={
                    "anomaly_score": st.column_config.NumberColumn("Anomaly", format="%+.3f pp"),
                },
            )
        st.subheader("Time-series forecast")
        st.caption(
            "Best-cell index scores are location-model outputs, not independent "
            "national species forecasts. The highest-scoring cell can change by date."
        )
        st.line_chart(daily.mul(100).rename("Index score (/100)"), width="stretch")
        with st.expander("Dutch map and additional site and coast rankings"):
            show_dutch_species_recommendations(
                species, selected, "forecast_probability", group, pd.Timestamp(date),
                show_recommendation=False,
            )
        with st.expander("Top 10 locations across all countries"):
            top_locations = selected.head(10)[
                ["location", "country", "forecast_probability", "anomaly_score"]
            ].copy()
            top_locations["Index score"] = top_locations.pop(
                "forecast_probability"
            ).map(format_index_score)
            st.dataframe(
                top_locations,
                width="stretch", hide_index=True,
            )
        st.write(
            "**Forecast explanation:** the guild forecast is combined with species "
            "seasonality and historical occupancy, coastal and regional suitability. "
            "Suitability weights are heuristic, not independently validated."
        )
        st.caption(
            "The species layer does not attribute its score to individual "
            "weather drivers. The Atlantic and Eastern atmospheric-index pages "
            "show separate, explicitly labelled weather and historical-record proxies."
        )
    if species == "Yellow-browed Warbler":
        with st.expander("Yellow-browed Warbler national forecast and 10 km outlook"):
            national = read_forecast(FORECAST_FILE)
            if national is None:
                st.info("No national Yellow-browed Warbler forecast is available.")
            else:
                first = national.iloc[0]
                st.metric(
                    str(first.get("risk_category", "Forecast")),
                    f"{first['probability']:.1%}",
                    help=f"National forecast for {first['date']:%Y-%m-%d}.",
                )
            show_location_forecasts()


SHIP_ASSISTANCE_REGIONS = {
    "Netherlands": {"NL"},
    "Netherlands + Belgium": {"NL", "BE"},
    "Belgium": {"BE"},
    "Atlantic (all records)": None,
    "UK": {"GB"},
    "Ireland": {"IE"},
    "Iceland": {"IS"},
}
OBSERVATION_CLUSTERS = "Observation Clusters"
ARRIVAL_EVENTS = "Arrival Events"


def _ship_assistance_events(
    observations: pd.DataFrame,
    country_codes: set[str] | None = None,
    event_type: str = OBSERVATION_CLUSTERS,
) -> pd.DataFrame:
    records = observations.copy()
    if country_codes is not None:
        records = records.loc[records["countryCode"].isin(country_codes)].copy()
    events = deduplicate_ship_assistance_events(records)
    country_codes = events["countryCode"].astype("string")
    countries = country_codes.map(TARGET_COUNTRIES).fillna(country_codes)
    events["country"] = (
        events["country"].fillna(countries) if "country" in events else countries
    )
    if event_type == ARRIVAL_EVENTS:
        return build_arrival_events(events)
    if event_type != OBSERVATION_CLUSTERS:
        raise ValueError(f"Unsupported ship-assistance event type: {event_type}")
    return events


def _ship_assistance_region_comparison(
    observations: pd.DataFrame,
    event_type: str = OBSERVATION_CLUSTERS,
) -> pd.DataFrame:
    rows = []
    for region, country_codes in SHIP_ASSISTANCE_REGIONS.items():
        events = _ship_assistance_events(
            observations, country_codes, event_type
        )
        interpretations = events["preliminary_interpretation"]
        rows.append(
            {
                "Region": region,
                "Observations": int(events["observation_count"].sum()),
                "Events": len(events),
                "Species": int(events["species"].nunique()),
                "Weather Supported %": (
                    interpretations.eq("weather_supported").mean() * 100
                    if not events.empty
                    else float("nan")
                ),
                "Possible Ship Assistance %": (
                    interpretations.eq("possible_ship_assisted").mean() * 100
                    if not events.empty
                    else float("nan")
                ),
                "Mean Natural Arrival Index": events[
                    "weather_support_score"
                ].mean(),
                "Mean Ship Assistance Index": events[
                    "possible_ship_assistance_score"
                ].mean(),
            }
        )
    return pd.DataFrame(rows).sort_values(
        "Possible Ship Assistance %",
        ascending=False,
        na_position="last",
        kind="stable",
    ).reset_index(drop=True)


def _ship_assistance_map(events: pd.DataFrame) -> pdk.Deck:
    if "arrival_event_id" in events:
        events = events.copy()
        events["event_id"] = events["arrival_event_id"]
        events["date"] = events["first_date"]
    else:
        events = deduplicate_ship_assistance_events(events)
    country_codes = events.get(
        "countryCode", pd.Series("Unknown", index=events.index)
    ).astype("string")
    countries = country_codes.map(TARGET_COUNTRIES).fillna(country_codes)
    events["country"] = (
        events["country"].fillna(countries)
        if "country" in events
        else countries
    )
    events["locality"] = (
        events["location"].fillna("")
        if "location" in events
        else pd.Series(
            events.apply(
                lambda row: (
                    f"{row['decimalLatitude']:.2f}, "
                    f"{row['decimalLongitude']:.2f}"
                ),
                axis=1,
            ),
            index=events.index,
        )
    )
    colors = {
        "weather_supported": [38, 166, 91, 220],
        "ambiguous": [242, 193, 24, 220],
        "possible_ship_assisted": [220, 53, 69, 220],
        "weather unavailable": [128, 128, 128, 220],
    }
    unknown_interpretations = set(events["preliminary_interpretation"]) - set(colors)
    if unknown_interpretations:
        raise ValueError(
            "Ship-assistance map has unsupported interpretations: "
            + ", ".join(sorted(str(value) for value in unknown_interpretations))
        )
    map_data = [
        {
            "event_id": row.event_id,
            "decimalLatitude": float(row.decimalLatitude),
            "decimalLongitude": float(row.decimalLongitude),
            "species": str(row.species),
            "date": pd.Timestamp(row.date).strftime("%Y-%m-%d"),
            "last_date": pd.Timestamp(
                getattr(row, "last_date", row.date)
            ).strftime("%Y-%m-%d"),
            "duration_days": int(getattr(row, "duration_days", 1)),
            "record_count": int(getattr(row, "record_count", 1)),
            "country": str(row.country),
            "locality": str(row.locality),
            "observation_count": int(row.observation_count),
            "weather_support_score": float(row.weather_support_score),
            "possible_ship_assistance_score": float(
                row.possible_ship_assistance_score
            ),
            "interpretation": row.preliminary_interpretation,
            "marker_color": colors[row.preliminary_interpretation],
        }
        for row in events.itertuples(index=False)
    ]
    if not map_data:
        raise ValueError("The ship-assistance map requires at least one event.")
    center_latitude = float(events["decimalLatitude"].mean())
    center_longitude = float(events["decimalLongitude"].mean())
    layer = pdk.Layer(
        "ScatterplotLayer",
        data=map_data,
        get_position="[decimalLongitude, decimalLatitude]",
        get_fill_color="marker_color",
        get_radius=8,
        radius_units="pixels",
        radius_min_pixels=4,
        radius_max_pixels=10,
        stroked=True,
        get_line_color=[255, 255, 255, 220],
        line_width_min_pixels=1,
        pickable=True,
        auto_highlight=True,
    )
    return pdk.Deck(
        layers=[layer],
        initial_view_state=pdk.ViewState(
            latitude=center_latitude,
            longitude=center_longitude,
            zoom=6 if len(map_data) < 100 else 4,
            pitch=0,
        ),
        tooltip={
            "html": (
                "<b>{species}</b><br/>Date: {date}<br/>"
                "Last seen: {last_date}<br/>Duration: {duration_days} day(s)<br/>"
                "Observation clusters: {record_count}<br/>"
                "Country: {country}<br/>Locality: {locality}<br/>"
                "Observation count: {observation_count}<br/>"
                "Weather support score: {weather_support_score}<br/>"
                "Possible ship assistance score: "
                "{possible_ship_assistance_score}"
            ),
            "style": {"backgroundColor": "#1f2937", "color": "white"},
        },
    )


def _show_ship_assistance_dashboard() -> None:
    st.title("🛳 Ship Assistance Audit")
    region = st.selectbox("Region", list(SHIP_ASSISTANCE_REGIONS), index=0)
    event_type = st.radio(
        "Event Type",
        [OBSERVATION_CLUSTERS, ARRIVAL_EVENTS],
        horizontal=True,
    )
    st.caption(
        "Netherlands + Belgium is the primary Low Countries view, reflecting "
        "their shared North Sea flyway and shipping corridor, comparable "
        "weather and observer effort, and connected Atlantic vagrant arrivals."
    )
    st.write(
        "Explore whether Atlantic vagrants are more consistent with "
        "weather-supported natural arrivals or potential ship-assisted arrivals."
    )
    st.info(
        "Observation Clusters represent unique species-date-location combinations. "
        "Arrival Events further group clusters for the same species and country "
        "within 10 km and 3 days. Observation counts preserve observer reports."
    )
    if not SHIP_ASSISTANCE_AUDIT_FILE.is_file():
        st.info(
            "No ship-assistance audit data is available at "
            f"`{SHIP_ASSISTANCE_AUDIT_FILE}`."
        )
        return

    observations = pd.read_csv(SHIP_ASSISTANCE_AUDIT_FILE)
    required_columns = {
        "species",
        "date",
        "countryCode",
        "location",
        "decimalLatitude",
        "decimalLongitude",
        "weather_support_score",
        "possible_ship_assistance_score",
        "preliminary_interpretation",
    }
    missing_columns = sorted(required_columns - set(observations.columns))
    if missing_columns:
        st.error(
            "The ship-assistance audit is missing expected columns: "
            + ", ".join(missing_columns)
        )
        return
    observation_clusters = _ship_assistance_events(
        observations,
        SHIP_ASSISTANCE_REGIONS[region],
        OBSERVATION_CLUSTERS,
    )
    arrival_events = build_arrival_events(observation_clusters)
    events = (
        observation_clusters
        if event_type == OBSERVATION_CLUSTERS
        else arrival_events
    )

    cards = st.columns(5)
    cards[0].metric("Region", region)
    cards[1].metric("Observations", f"{int(events['observation_count'].sum()):,}")
    cards[2].metric("Observation Clusters", f"{len(observation_clusters):,}")
    cards[3].metric("Species", events["species"].nunique())
    cards[4].metric("Arrival Events", f"{len(arrival_events):,}")
    if events.empty:
        st.info("No matching events are available in the saved audit.")
        return

    (
        ranking_tab,
        recent_tab,
        candidates_tab,
        profile_tab,
        map_tab,
        comparison_tab,
    ) = st.tabs(
        [
            "Species Ranking",
            "Recent Atlantic Events",
            "Top Ship Assistance Candidates",
            "Species Profile",
            "Map",
            "🌍 Ship Assistance by Region",
        ]
    )
    with ranking_tab:
        ranking = (
            events.groupby("species", as_index=False)
            .agg(
                **{
                    "Event Count": ("event_id", "size"),
                    "Observation Count": ("observation_count", "sum"),
                    "Natural Arrival Index": ("weather_support_score", "mean"),
                    "Ship Assistance Index": (
                        "possible_ship_assistance_score",
                        "mean",
                    ),
                    "Weather Supported %": (
                        "preliminary_interpretation",
                        lambda labels: labels.eq("weather_supported").mean() * 100,
                    ),
                    "Possible Ship Assistance %": (
                        "preliminary_interpretation",
                        lambda labels: labels.eq("possible_ship_assisted").mean()
                        * 100,
                    ),
                }
            )
            .rename(columns={"species": "Species"})
        )
        sort_column = st.selectbox(
            "Sort column",
            [
                "Ship Assistance Index",
                "Natural Arrival Index",
                "Event Count",
                "Weather Supported %",
                "Possible Ship Assistance %",
                "Species",
            ],
            key="ship_assistance_sort",
        )
        minimum_events = st.number_input(
            "Minimum events",
            min_value=1,
            max_value=max(10, int(ranking["Event Count"].max())),
            value=10,
            step=1,
            key="ship_assistance_min_events",
        )
        species_search = st.text_input(
            "Species search", key="ship_assistance_species_search"
        )
        ranking = ranking.loc[ranking["Event Count"] >= minimum_events]
        if species_search:
            ranking = ranking.loc[
                ranking["Species"].str.contains(
                    species_search, case=False, na=False, regex=False
                )
            ]
        ranking = ranking.sort_values(
            sort_column, ascending=False, na_position="last", kind="stable"
        ).reset_index(drop=True)
        ranking.insert(0, "Rank", range(1, len(ranking) + 1))
        st.dataframe(
            ranking,
            width="stretch",
            hide_index=True,
            column_config={
                "Natural Arrival Index": st.column_config.NumberColumn(format="%.3f"),
                "Ship Assistance Index": st.column_config.NumberColumn(format="%.3f"),
                "Weather Supported %": st.column_config.NumberColumn(format="%.2f%%"),
                "Possible Ship Assistance %": st.column_config.NumberColumn(
                    format="%.2f%%"
                ),
            },
        )

    with recent_tab:
        if event_type == ARRIVAL_EVENTS:
            latest = (
                events.sort_values("last_date", ascending=False, kind="stable")
                .head(100)
                .loc[
                    :,
                    [
                        "first_date",
                        "last_date",
                        "duration_days",
                        "species",
                        "country",
                        "location",
                        "record_count",
                        "observation_count",
                        "weather_support_score",
                        "ship_assistance_score",
                        "classification_label",
                    ],
                ]
                .rename(
                    columns={
                        "first_date": "first seen",
                        "last_date": "last seen",
                        "duration_days": "duration days",
                        "location": "locality",
                        "record_count": "observation clusters",
                        "weather_support_score": "weather support score",
                        "ship_assistance_score": "ship assistance score",
                        "classification_label": "classification",
                    }
                )
                .reset_index(drop=True)
            )
        else:
            latest = (
                events.sort_values("date", ascending=False, kind="stable")
                .head(100)
                .loc[
                    :,
                    [
                        "date",
                        "species",
                        "country",
                        "location",
                        "observation_count",
                        "weather_support_score",
                        "possible_ship_assistance_score",
                        "classification",
                    ],
                ]
                .rename(
                    columns={
                        "location": "locality",
                        "weather_support_score": "weather support score",
                        "possible_ship_assistance_score": "ship assistance score",
                    }
                )
                .reset_index(drop=True)
            )
        st.dataframe(
            latest,
            width="stretch",
            hide_index=True,
            column_config={
                "date": st.column_config.DateColumn(format="YYYY-MM-DD"),
                "first seen": st.column_config.DateColumn(format="YYYY-MM-DD"),
                "last seen": st.column_config.DateColumn(format="YYYY-MM-DD"),
                "weather support score": st.column_config.NumberColumn(format="%.3f"),
                "ship assistance score": st.column_config.NumberColumn(format="%.3f"),
            },
        )

    with candidates_tab:
        assistance_column = (
            "ship_assistance_score"
            if event_type == ARRIVAL_EVENTS
            else "possible_ship_assistance_score"
        )
        candidates = events.sort_values(
            assistance_column, ascending=False, kind="stable"
        ).head(100)
        candidate_columns = [
            "species",
            "date" if event_type == OBSERVATION_CLUSTERS else "first_date",
            "country",
            "location",
            assistance_column,
            "weather_support_score",
            "observation_count",
            "classification_label"
            if event_type == ARRIVAL_EVENTS
            else "classification",
        ]
        if event_type == ARRIVAL_EVENTS:
            candidate_columns[1:2] = [
                "first_date",
                "last_date",
                "duration_days",
                "record_count",
            ]
        candidates = candidates.loc[
            :,
            candidate_columns,
        ].rename(
            columns={
                "location": "locality",
                "possible_ship_assistance_score": "ship assistance score",
                "ship_assistance_score": "ship assistance score",
                "weather_support_score": "weather support score",
                "first_date": "first seen",
                "last_date": "last seen",
                "duration_days": "duration days",
                "record_count": "observation clusters",
                "classification_label": "classification",
            }
        )
        candidates.insert(0, "Rank", range(1, len(candidates) + 1))
        st.dataframe(
            candidates,
            width="stretch",
            hide_index=True,
            column_config={
                "date": st.column_config.DateColumn(format="YYYY-MM-DD"),
                "first seen": st.column_config.DateColumn(format="YYYY-MM-DD"),
                "last seen": st.column_config.DateColumn(format="YYYY-MM-DD"),
                "ship assistance score": st.column_config.NumberColumn(
                    format="%.3f"
                ),
                "weather support score": st.column_config.NumberColumn(format="%.3f"),
            },
        )

    with profile_tab:
        species = st.selectbox(
            "Species",
            sorted(events["species"].unique()),
            key="ship_assistance_profile",
        )
        profile = events.loc[events["species"].eq(species)].copy()
        profile_cards = st.columns(2)
        profile_cards[0].metric("Event count", len(profile))
        profile_cards[1].metric(
            "Observation count", int(profile["observation_count"].sum())
        )
        bin_edges = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
        bin_labels = ["0.0–0.2", "0.2–0.4", "0.4–0.6", "0.6–0.8", "0.8–1.0"]
        distributions = pd.DataFrame(
            {
                "Weather Support": pd.cut(
                    profile["weather_support_score"],
                    bins=bin_edges,
                    labels=bin_labels,
                    include_lowest=True,
                )
                .value_counts(sort=False)
                .reindex(bin_labels, fill_value=0),
                "Ship Assistance": pd.cut(
                    profile["possible_ship_assistance_score"],
                    bins=bin_edges,
                    labels=bin_labels,
                    include_lowest=True,
                )
                .value_counts(sort=False)
                .reindex(bin_labels, fill_value=0),
            }
        )
        st.subheader(f"{event_type} score distributions")
        st.bar_chart(distributions)
        st.subheader(f"{event_type} interpretations")
        classification_column = (
            "classification_label"
            if event_type == ARRIVAL_EVENTS
            else "classification"
        )
        interpretation_counts = (
            profile[classification_column]
            .value_counts()
            .rename_axis("Interpretation")
            .rename("Events")
            .reset_index()
        )
        st.dataframe(interpretation_counts, width="stretch", hide_index=True)

    with map_tab:
        st.markdown(
            ":green[●] Weather-supported · :orange[●] Ambiguous · "
            ":red[●] Possible ship-assisted · :gray[●] weather unavailable"
        )
        st.pydeck_chart(_ship_assistance_map(events), width="stretch")

    with comparison_tab:
        comparison = _ship_assistance_region_comparison(
            observations, event_type
        )
        st.caption(f"Regional metrics below use {event_type.lower()}.")
        st.dataframe(
            comparison,
            width="stretch",
            hide_index=True,
            column_config={
                "Weather Supported %": st.column_config.NumberColumn(format="%.2f%%"),
                "Possible Ship Assistance %": st.column_config.NumberColumn(
                    format="%.2f%%"
                ),
                "Mean Natural Arrival Index": st.column_config.NumberColumn(
                    format="%.3f"
                ),
                "Mean Ship Assistance Index": st.column_config.NumberColumn(
                    format="%.3f"
                ),
            },
        )
        selected_stats = comparison.loc[comparison["Region"].eq(region)].iloc[0]
        atlantic_stats = comparison.loc[
            comparison["Region"].eq("Atlantic (all records)")
        ].iloc[0]
        st.markdown(
            f"**{region}** contains {int(selected_stats['Species'])} Atlantic "
            f"vagrant species and {int(selected_stats['Events']):,} events. "
            "Possible Ship Assistance was identified in "
            f"{selected_stats['Possible Ship Assistance %']:.1f}% of events, "
            "compared with "
            f"{atlantic_stats['Possible Ship Assistance %']:.1f}% across the "
            "full Atlantic dataset."
        )
        st.subheader("Arrival Event Reduction by Species")
        species_comparison = arrival_event_species_comparison(
            observation_clusters, arrival_events
        ).rename(
            columns={
                "species": "Species",
                "observation_cluster_count": "Observation Clusters",
                "arrival_event_count": "Arrival Events",
                "reduction_pct": "Reduction %",
            }
        )
        st.dataframe(
            species_comparison,
            width="stretch",
            hide_index=True,
            column_config={
                "Reduction %": st.column_config.NumberColumn(format="%.2f%%"),
            },
        )
        st.caption(
            "These indices and interpretations are screening indicators, not "
            "causal classifications."
        )


def show_ship_assistance_audit() -> None:
    _show_ship_assistance_dashboard()


def show_methods() -> None:
    st.title("🔬 Methods")
    forecasting_tab, validation_tab, data_sources_tab = st.tabs(
        ["Forecasting", "Validation", "Data Sources"]
    )
    with forecasting_tab:
        with st.container(border=True):
            st.subheader("🧪 About the Models")
            st.write(
                "Forecasts estimate events in reported GBIF records, not abundance. "
                "Eastern and Atlantic guild models and seabird models use weather and "
                "seasonal features. Location layers combine forecasts with historical "
                "occurrence and heuristic suitability; they are not independently validated."
            )
            st.warning(
                "Open-Meteo grid forecasts are a source-mismatched proxy for the KNMI "
                "station observations used in training. Daily next-day probabilities "
                "are not separately calibrated; observer effort affects records."
            )
            st.write(
                "Atlantic Vagrant Watch uses illustrative demo records, not verified "
                "live observations."
            )
        with st.container(border=True):
            st.subheader("📊 Model Performance")
            evaluation_files = {
                "Eastern Vagrant Watch": "eastern_vagrancy_evaluation.csv",
                "Atlantic Vagrant Watch": "atlantic_vagrancy_evaluation.csv",
                "Seawatch Forecast": "seabird_evaluation.csv",
                "Seabird species": "seabird_species_evaluation.csv",
                "Goose": "goose_model_evaluation.csv",
            }
            name = st.selectbox(
                "Evaluation", list(evaluation_files), key="methods_evaluation"
            )
            path = ROOT / "outputs" / evaluation_files[name]
            if path.is_file():
                evaluation = pd.read_csv(path)
                labels = {
                    "Eastern Vagrant Watch": "Eastern Vagrant Watch",
                    "Eastern Drift Index": "Eastern Vagrant Watch",
                    "Eastern Vagrancy Index": "Eastern Vagrant Watch",
                    "Eastern Influx Index": "Eastern Vagrant Watch",
                    "Atlantic Vagrancy Index": "Atlantic Vagrant Watch",
                    "Seabird Index": "Seawatch Forecast",
                }
                string_columns = [
                    column
                    for column in evaluation.columns
                    if pd.api.types.is_string_dtype(evaluation[column].dtype)
                ]
                for column in string_columns:
                    for old, new in labels.items():
                        evaluation[column] = evaluation[column].str.replace(
                            old, new, regex=False
                        )
                st.dataframe(evaluation, width="stretch", hide_index=True)
            else:
                st.info(f"No {name} evaluation is available.")
        with st.container(border=True):
            st.subheader("🌦 Atmospheric Predictors")
            st.write(
                "The shared weather inputs include coastal wind direction and speed, "
                "gusts, temperature, precipitation and pressure, with derived and lagged "
                "features. The seawatch rating shows its available weather drivers."
            )
            st.subheader("🗂 Training Approach")
            st.write(
                "Models use dated bird-record counts and KNMI coastal station observations; "
                "training windows, targets and evaluation vary by product. Goose models "
                "are trained on winter days. Historical reporting is not detection-corrected."
            )
            st.subheader("🔄 Daily Forecasting Workflow")
            st.write(
                "The daily workflow downloads the current Open-Meteo forecast, loads "
                "the deployed model artifacts, generates national and location forecasts, "
                "then refreshes charts, reports, indices, recommendations and metadata. "
                "Model training is a separate offline process."
            )
            st.subheader("🧭 Model Explanations")
            st.write(
                "Guild forecasts estimate weather-linked event risk. Species layers "
                "combine those forecasts with historical occupancy and seasonality. "
                "Hotspot scores add heuristic coastal, regional and site suitability."
            )
        if REPORT_FILE.is_file() and read_last_run() is not None:
            with st.expander("Daily Yellow-browed Warbler report"):
                st.markdown(REPORT_FILE.read_text(encoding="utf-8"))
    with validation_tab:
        overview_tab, insights_tab, benchmarks_tab = st.tabs(
            ["Overview", "Insights", "Benchmarks"]
        )
        with overview_tab:
            show_validation_dashboard()
        with insights_tab:
            show_validation_insights()
        with benchmarks_tab:
            show_validation_benchmarks()
    with data_sources_tab:
        st.subheader("📚 Data Sources")
        st.write(
            "GBIF provides occurrence records, KNMI provides historical station "
            "weather and Open-Meteo provides forecast weather. eBird and "
            "Waarneming.nl are planned sources for the demo Atlantic watchlist; "
            "ERA5 is not an operational source for these displayed forecasts."
        )
        for name, status, purpose in PLANNED_SOURCES:
            st.markdown(f"- `{status}` **{name}**: {purpose}")


def main() -> None:
    st.set_page_config(
        page_title="Dutch BirdCast",
        page_icon="🦆",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.sidebar.title("🦆 Dutch BirdCast")
    pages = {
        "🏠 Dashboard": show_dashboard,
        "🌍 Rare Birds": show_rare_birds,
        "🌊 Seawatching": show_seawatching,
        "🦆 Migration": show_migration,
        "🎯 Species Explorer": show_species_explorer,
        "🆕 New Species": show_new_species,
        "🛳 Ship Assistance Audit": show_ship_assistance_audit,
        "🔬 Methods": show_methods,
    }
    selected = st.sidebar.radio("Navigation", list(pages))
    st.sidebar.selectbox(
        "Local Patch",
        LOCAL_PATCH_OPTIONS,
        key="local_patch",
        help="Sets the area for the Dashboard's Local Patch Briefing and sightings.",
    )
    st.sidebar.divider()
    st.sidebar.caption(
        "Forecasts and occurrence-derived indicators are refreshed daily by "
        "the scheduled workflow."
    )
    metadata = read_last_run()
    if metadata:
        reference_forecast = read_forecast(EASTERN_FORECAST_FILE)
        if reference_forecast is not None:
            first_date = reference_forecast["date"].min().date()
            metadata_start = (
                pd.Timestamp(metadata["forecast_start"]).date()
                if metadata.get("forecast_start") else None
            )
            if metadata_start is not None and first_date > metadata_start:
                st.sidebar.caption(
                    f"Run metadata last updated: {metadata['generated_at']} · "
                    f"Source: {metadata.get('weather_source', 'unknown')}"
                )
                st.sidebar.warning(
                    f"Published forecasts start {first_date}; run metadata is older. "
                    "The dashboard is using the published forecast files."
                )
            else:
                st.sidebar.caption(
                    f"Last run: {metadata['generated_at']} · "
                    f"Source: {metadata.get('weather_source', 'unknown')}"
                )
            today = pd.Timestamp.now(tz="Europe/Amsterdam").date()
            if first_date < today:
                st.sidebar.warning(
                    f"The first forecast date is {first_date}; these outputs may be stale. "
                    "The scheduled workflow will refresh them."
                )
        else:
            st.sidebar.caption(
                f"Last run: {metadata['generated_at']} · "
                f"Source: {metadata.get('weather_source', 'unknown')}"
            )
    else:
        st.sidebar.info("No operational forecast run recorded.")
    pages[selected]()



if __name__ == "__main__":
    main()
