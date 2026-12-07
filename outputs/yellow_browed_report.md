# Bird-Predict Daily Report: Yellow-browed Warbler

Generated: 2026-12-07 15:55 UTC

Forecast dates: 2026-12-08 to 2026-12-21

## Summary

- Mean predicted daily risk: 22.3%
- Highest predicted risk: 37.1% on 2026-12-16 (Low)
- Model: XGBoost; target is at least 10 records.
- Experiment reference: 14-day lead PR-AUC 0.7502, ROC-AUC 0.9396.
- Weather input: Open-Meteo Forecast API (best-match forecast model; hourly forecast aggregated to local daily values at four coastal grid points approximating KNMI stations).

## Daily forecast

| Date | Probability | Risk category |
|---|---:|---|
| 2026-12-08 | 25.3% | Low |
| 2026-12-09 | 28.1% | Low |
| 2026-12-10 | 16.1% | Very Low |
| 2026-12-11 | 22.4% | Low |
| 2026-12-12 | 21.3% | Low |
| 2026-12-13 | 19.6% | Very Low |
| 2026-12-14 | 23.3% | Low |
| 2026-12-15 | 17.0% | Very Low |
| 2026-12-16 | 37.1% | Low |
| 2026-12-17 | 20.4% | Low |
| 2026-12-18 | 17.6% | Very Low |
| 2026-12-19 | 25.1% | Low |
| 2026-12-20 | 21.1% | Low |
| 2026-12-21 | 18.4% | Very Low |

## Interpretation and limitations

Weather-source caveat: the production model was trained using KNMI station observations. This run uses Open-Meteo forecast-model grid points near the four KNMI coastal stations, with hourly values aggregated to local daily values and converted to the KNMI scaling. The sources, spatial representation, and aggregation are not identical, so this is a source-mismatched input and its probabilities have not been validated or recalibrated for Open-Meteo. KNMI `RH` means daily precipitation (0.1 mm), not relative humidity; the adapter maps Open-Meteo precipitation to `RH` and does not use relative humidity as that field.

This model was selected and evaluated as a fixed 14-day-ahead classifier. Applying it to daily dates one day after each weather-valid date is a lead-time shift from that experiment; probabilities for nearer dates are not separately calibrated or validated. Yellow-browed Warbler targets represent GBIF record counts, not abundance, and may reflect observer effort and detectability. Treat categories as model scores, not certainty.

Risk plot: `yellow_browed_forecast.png`
