# Bird-Predict Daily Report: Yellow-browed Warbler

Generated: 2026-12-25 14:52 UTC

Forecast dates: 2026-12-26 to 2027-01-08

## Summary

- Mean predicted daily risk: 20.8%
- Highest predicted risk: 35.0% on 2027-01-07 (Low)
- Model: XGBoost; target is at least 10 records.
- Experiment reference: 14-day lead PR-AUC 0.7502, ROC-AUC 0.9396.
- Weather input: Open-Meteo Forecast API (best-match forecast model; hourly forecast aggregated to local daily values at four coastal grid points approximating KNMI stations).

## Daily forecast

| Date | Probability | Risk category |
|---|---:|---|
| 2026-12-26 | 14.9% | Very Low |
| 2026-12-27 | 16.5% | Very Low |
| 2026-12-28 | 15.2% | Very Low |
| 2026-12-29 | 16.0% | Very Low |
| 2026-12-30 | 16.0% | Very Low |
| 2026-12-31 | 16.8% | Very Low |
| 2027-01-01 | 21.3% | Low |
| 2027-01-02 | 26.4% | Low |
| 2027-01-03 | 32.0% | Low |
| 2027-01-04 | 34.9% | Low |
| 2027-01-05 | 17.6% | Very Low |
| 2027-01-06 | 17.6% | Very Low |
| 2027-01-07 | 35.0% | Low |
| 2027-01-08 | 10.3% | Very Low |

## Interpretation and limitations

Weather-source caveat: the production model was trained using KNMI station observations. This run uses Open-Meteo forecast-model grid points near the four KNMI coastal stations, with hourly values aggregated to local daily values and converted to the KNMI scaling. The sources, spatial representation, and aggregation are not identical, so this is a source-mismatched input and its probabilities have not been validated or recalibrated for Open-Meteo. KNMI `RH` means daily precipitation (0.1 mm), not relative humidity; the adapter maps Open-Meteo precipitation to `RH` and does not use relative humidity as that field.

This model was selected and evaluated as a fixed 14-day-ahead classifier. Applying it to daily dates one day after each weather-valid date is a lead-time shift from that experiment; probabilities for nearer dates are not separately calibrated or validated. Yellow-browed Warbler targets represent GBIF record counts, not abundance, and may reflect observer effort and detectability. Treat categories as model scores, not certainty.

Risk plot: `yellow_browed_forecast.png`
