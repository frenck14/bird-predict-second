# Bird-Predict Daily Report: Yellow-browed Warbler

Generated: 2026-12-20 11:02 UTC

Forecast dates: 2026-12-21 to 2027-01-03

## Summary

- Mean predicted daily risk: 17.4%
- Highest predicted risk: 23.8% on 2027-01-01 (Low)
- Model: XGBoost; target is at least 10 records.
- Experiment reference: 14-day lead PR-AUC 0.7502, ROC-AUC 0.9396.
- Weather input: Open-Meteo Forecast API (best-match forecast model; hourly forecast aggregated to local daily values at four coastal grid points approximating KNMI stations).

## Daily forecast

| Date | Probability | Risk category |
|---|---:|---|
| 2026-12-21 | 19.3% | Very Low |
| 2026-12-22 | 18.8% | Very Low |
| 2026-12-23 | 16.7% | Very Low |
| 2026-12-24 | 13.9% | Very Low |
| 2026-12-25 | 13.6% | Very Low |
| 2026-12-26 | 21.0% | Low |
| 2026-12-27 | 14.8% | Very Low |
| 2026-12-28 | 15.1% | Very Low |
| 2026-12-29 | 15.6% | Very Low |
| 2026-12-30 | 19.3% | Very Low |
| 2026-12-31 | 18.5% | Very Low |
| 2027-01-01 | 23.8% | Low |
| 2027-01-02 | 21.9% | Low |
| 2027-01-03 | 12.0% | Very Low |

## Interpretation and limitations

Weather-source caveat: the production model was trained using KNMI station observations. This run uses Open-Meteo forecast-model grid points near the four KNMI coastal stations, with hourly values aggregated to local daily values and converted to the KNMI scaling. The sources, spatial representation, and aggregation are not identical, so this is a source-mismatched input and its probabilities have not been validated or recalibrated for Open-Meteo. KNMI `RH` means daily precipitation (0.1 mm), not relative humidity; the adapter maps Open-Meteo precipitation to `RH` and does not use relative humidity as that field.

This model was selected and evaluated as a fixed 14-day-ahead classifier. Applying it to daily dates one day after each weather-valid date is a lead-time shift from that experiment; probabilities for nearer dates are not separately calibrated or validated. Yellow-browed Warbler targets represent GBIF record counts, not abundance, and may reflect observer effort and detectability. Treat categories as model scores, not certainty.

Risk plot: `yellow_browed_forecast.png`
