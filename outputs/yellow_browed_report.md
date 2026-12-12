# Bird-Predict Daily Report: Yellow-browed Warbler

Generated: 2026-12-12 20:32 UTC

Forecast dates: 2026-12-13 to 2026-12-26

## Summary

- Mean predicted daily risk: 25.4%
- Highest predicted risk: 40.3% on 2026-12-21 (Moderate)
- Model: XGBoost; target is at least 10 records.
- Experiment reference: 14-day lead PR-AUC 0.7502, ROC-AUC 0.9396.
- Weather input: Open-Meteo Forecast API (best-match forecast model; hourly forecast aggregated to local daily values at four coastal grid points approximating KNMI stations).

## Daily forecast

| Date | Probability | Risk category |
|---|---:|---|
| 2026-12-13 | 21.8% | Low |
| 2026-12-14 | 21.9% | Low |
| 2026-12-15 | 20.7% | Low |
| 2026-12-16 | 26.2% | Low |
| 2026-12-17 | 23.0% | Low |
| 2026-12-18 | 24.6% | Low |
| 2026-12-19 | 28.0% | Low |
| 2026-12-20 | 34.5% | Low |
| 2026-12-21 | 40.3% | Moderate |
| 2026-12-22 | 28.5% | Low |
| 2026-12-23 | 30.7% | Low |
| 2026-12-24 | 18.3% | Very Low |
| 2026-12-25 | 15.3% | Very Low |
| 2026-12-26 | 22.1% | Low |

## Interpretation and limitations

Weather-source caveat: the production model was trained using KNMI station observations. This run uses Open-Meteo forecast-model grid points near the four KNMI coastal stations, with hourly values aggregated to local daily values and converted to the KNMI scaling. The sources, spatial representation, and aggregation are not identical, so this is a source-mismatched input and its probabilities have not been validated or recalibrated for Open-Meteo. KNMI `RH` means daily precipitation (0.1 mm), not relative humidity; the adapter maps Open-Meteo precipitation to `RH` and does not use relative humidity as that field.

This model was selected and evaluated as a fixed 14-day-ahead classifier. Applying it to daily dates one day after each weather-valid date is a lead-time shift from that experiment; probabilities for nearer dates are not separately calibrated or validated. Yellow-browed Warbler targets represent GBIF record counts, not abundance, and may reflect observer effort and detectability. Treat categories as model scores, not certainty.

Risk plot: `yellow_browed_forecast.png`
