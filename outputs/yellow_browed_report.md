# Bird-Predict Daily Report: Yellow-browed Warbler

Generated: 2026-12-29 13:26 UTC

Forecast dates: 2026-12-30 to 2027-01-12

## Summary

- Mean predicted daily risk: 12.3%
- Highest predicted risk: 28.6% on 2027-01-02 (Low)
- Model: XGBoost; target is at least 10 records.
- Experiment reference: 14-day lead PR-AUC 0.7502, ROC-AUC 0.9396.
- Weather input: Open-Meteo Forecast API (best-match forecast model; hourly forecast aggregated to local daily values at four coastal grid points approximating KNMI stations).

## Daily forecast

| Date | Probability | Risk category |
|---|---:|---|
| 2026-12-30 | 17.3% | Very Low |
| 2026-12-31 | 16.0% | Very Low |
| 2027-01-01 | 22.1% | Low |
| 2027-01-02 | 28.6% | Low |
| 2027-01-03 | 23.1% | Low |
| 2027-01-04 | 22.5% | Low |
| 2027-01-05 | 8.9% | Very Low |
| 2027-01-06 | 4.7% | Very Low |
| 2027-01-07 | 6.2% | Very Low |
| 2027-01-08 | 3.9% | Very Low |
| 2027-01-09 | 3.6% | Very Low |
| 2027-01-10 | 4.3% | Very Low |
| 2027-01-11 | 5.8% | Very Low |
| 2027-01-12 | 4.8% | Very Low |

## Interpretation and limitations

Weather-source caveat: the production model was trained using KNMI station observations. This run uses Open-Meteo forecast-model grid points near the four KNMI coastal stations, with hourly values aggregated to local daily values and converted to the KNMI scaling. The sources, spatial representation, and aggregation are not identical, so this is a source-mismatched input and its probabilities have not been validated or recalibrated for Open-Meteo. KNMI `RH` means daily precipitation (0.1 mm), not relative humidity; the adapter maps Open-Meteo precipitation to `RH` and does not use relative humidity as that field.

This model was selected and evaluated as a fixed 14-day-ahead classifier. Applying it to daily dates one day after each weather-valid date is a lead-time shift from that experiment; probabilities for nearer dates are not separately calibrated or validated. Yellow-browed Warbler targets represent GBIF record counts, not abundance, and may reflect observer effort and detectability. Treat categories as model scores, not certainty.

Risk plot: `yellow_browed_forecast.png`
