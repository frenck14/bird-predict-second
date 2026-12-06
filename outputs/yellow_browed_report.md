# Bird-Predict Daily Report: Yellow-browed Warbler

Generated: 2026-12-06 13:52 UTC

Forecast dates: 2026-12-07 to 2026-12-20

## Summary

- Mean predicted daily risk: 16.2%
- Highest predicted risk: 22.9% on 2026-12-16 (Low)
- Model: XGBoost; target is at least 10 records.
- Experiment reference: 14-day lead PR-AUC 0.7502, ROC-AUC 0.9396.
- Weather input: Open-Meteo Forecast API (best-match forecast model; hourly forecast aggregated to local daily values at four coastal grid points approximating KNMI stations).

## Daily forecast

| Date | Probability | Risk category |
|---|---:|---|
| 2026-12-07 | 18.6% | Very Low |
| 2026-12-08 | 21.7% | Low |
| 2026-12-09 | 19.7% | Very Low |
| 2026-12-10 | 16.0% | Very Low |
| 2026-12-11 | 21.4% | Low |
| 2026-12-12 | 20.3% | Low |
| 2026-12-13 | 11.6% | Very Low |
| 2026-12-14 | 13.8% | Very Low |
| 2026-12-15 | 20.0% | Low |
| 2026-12-16 | 22.9% | Low |
| 2026-12-17 | 6.0% | Very Low |
| 2026-12-18 | 4.2% | Very Low |
| 2026-12-19 | 16.2% | Very Low |
| 2026-12-20 | 14.7% | Very Low |

## Interpretation and limitations

Weather-source caveat: the production model was trained using KNMI station observations. This run uses Open-Meteo forecast-model grid points near the four KNMI coastal stations, with hourly values aggregated to local daily values and converted to the KNMI scaling. The sources, spatial representation, and aggregation are not identical, so this is a source-mismatched input and its probabilities have not been validated or recalibrated for Open-Meteo. KNMI `RH` means daily precipitation (0.1 mm), not relative humidity; the adapter maps Open-Meteo precipitation to `RH` and does not use relative humidity as that field.

This model was selected and evaluated as a fixed 14-day-ahead classifier. Applying it to daily dates one day after each weather-valid date is a lead-time shift from that experiment; probabilities for nearer dates are not separately calibrated or validated. Yellow-browed Warbler targets represent GBIF record counts, not abundance, and may reflect observer effort and detectability. Treat categories as model scores, not certainty.

Risk plot: `yellow_browed_forecast.png`
