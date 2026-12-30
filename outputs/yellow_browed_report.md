# Bird-Predict Daily Report: Yellow-browed Warbler

Generated: 2026-12-30 12:53 UTC

Forecast dates: 2026-12-31 to 2027-01-13

## Summary

- Mean predicted daily risk: 17.8%
- Highest predicted risk: 35.7% on 2027-01-05 (Low)
- Model: XGBoost; target is at least 10 records.
- Experiment reference: 14-day lead PR-AUC 0.7502, ROC-AUC 0.9396.
- Weather input: Open-Meteo Forecast API (best-match forecast model; hourly forecast aggregated to local daily values at four coastal grid points approximating KNMI stations).

## Daily forecast

| Date | Probability | Risk category |
|---|---:|---|
| 2026-12-31 | 16.7% | Very Low |
| 2027-01-01 | 25.9% | Low |
| 2027-01-02 | 22.6% | Low |
| 2027-01-03 | 25.2% | Low |
| 2027-01-04 | 33.6% | Low |
| 2027-01-05 | 35.7% | Low |
| 2027-01-06 | 22.4% | Low |
| 2027-01-07 | 24.6% | Low |
| 2027-01-08 | 11.0% | Very Low |
| 2027-01-09 | 6.2% | Very Low |
| 2027-01-10 | 6.5% | Very Low |
| 2027-01-11 | 4.6% | Very Low |
| 2027-01-12 | 6.3% | Very Low |
| 2027-01-13 | 8.8% | Very Low |

## Interpretation and limitations

Weather-source caveat: the production model was trained using KNMI station observations. This run uses Open-Meteo forecast-model grid points near the four KNMI coastal stations, with hourly values aggregated to local daily values and converted to the KNMI scaling. The sources, spatial representation, and aggregation are not identical, so this is a source-mismatched input and its probabilities have not been validated or recalibrated for Open-Meteo. KNMI `RH` means daily precipitation (0.1 mm), not relative humidity; the adapter maps Open-Meteo precipitation to `RH` and does not use relative humidity as that field.

This model was selected and evaluated as a fixed 14-day-ahead classifier. Applying it to daily dates one day after each weather-valid date is a lead-time shift from that experiment; probabilities for nearer dates are not separately calibrated or validated. Yellow-browed Warbler targets represent GBIF record counts, not abundance, and may reflect observer effort and detectability. Treat categories as model scores, not certainty.

Risk plot: `yellow_browed_forecast.png`
