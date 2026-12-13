# Weather + Persistence seabird feature-importance audit

## Scope and method

Importance is measured on strict-cutoff annual expanding-window holdouts, not training data. Each year/species model is refit with the validation pipeline and cutoff-specific event threshold; thresholds are checked against saved predictions. Results pool 2015-01-01 through 2026-08-11 (last year partial), weighting each fold by its evaluated days.

- **Permutation importance:** held-out Brier-score increase after independently shuffling one feature (5 repeats per fold); positive values mean the feature improves the combined model's Brier score. Standard deviation is across fold/repeat perturbations.
- **SHAP:** TreeSHAP for the Random Forest positive-class event probability after the fitted median imputer; reported value is mean absolute held-out SHAP, in probability units.
- **Group permutation:** all columns in a category are shuffled together using the same row permutation. Its Brier increase is a group diagnostic; group deltas are not additive.
- **Cumulative group contribution:** sum of mean absolute SHAP within Persistence, Weather, and Calendar; cumulative share follows descending group SHAP contribution. SHAP magnitude is attribution, not causation.
- Importance is conditional on the combined model. Correlated weather features can divide or mask one another's permutation importance; results identify model reliance, not causal effects or a standalone estimate of performance improvement.

## Weather + Persistence improvement context

| Species | Weather F1 | Persistence F1 | Combined F1 | Combined F1 vs best single | Weather Brier | Persistence Brier | Combined Brier | Combined Brier gain vs best single |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Northern Fulmar | 0.370 | 0.752 | 0.742 | -0.009 | 0.197 | 0.117 | 0.112 | +0.005 |
| Manx Shearwater | 0.594 | 0.730 | 0.757 | +0.027 | 0.156 | 0.118 | 0.107 | +0.011 |
| European Storm-petrel | 0.624 | 0.623 | 0.653 | +0.029 | 0.117 | 0.122 | 0.104 | +0.013 |

## Cumulative contribution by feature group

SHAP group shares sum each feature's mean absolute attribution. Group permutation is the held-out Brier increase after joint shuffling.

| Species | Feature group | Group permutation ΔBrier (mean ± SD) | Mean absolute SHAP share | Cumulative SHAP share |
|---|---|---:|---:|---:|
| Northern Fulmar | Weather | +0.01233 ± 0.01087 | 50.0% | 50.0% |
| Northern Fulmar | Persistence | +0.06891 ± 0.06955 | 42.3% | 92.3% |
| Northern Fulmar | Calendar | +0.01004 ± 0.01249 | 7.7% | 100.0% |
| Manx Shearwater | Weather | +0.04725 ± 0.02435 | 67.3% | 67.3% |
| Manx Shearwater | Persistence | +0.04378 ± 0.04499 | 29.2% | 96.4% |
| Manx Shearwater | Calendar | +0.00404 ± 0.00364 | 3.6% | 100.0% |
| European Storm-petrel | Weather | +0.04785 ± 0.02295 | 75.6% | 75.6% |
| European Storm-petrel | Persistence | +0.01768 ± 0.01759 | 18.7% | 94.4% |
| European Storm-petrel | Calendar | +0.00501 ± 0.00363 | 5.6% | 100.0% |

## Top 20 features by permutation importance

Mean absolute SHAP is shown beside permutation importance. ΔBrier is the score increase under permutation.

### Northern Fulmar

| Rank | Feature | Category | Permutation ΔBrier (mean ± SD) | SHAP rank | Mean absolute SHAP |
|---:|---|---|---:|---:|---:|
| 1 | `event_count_7d` | Persistence | +0.02192 ± 0.02186 | 1 | 0.050922 |
| 2 | `event_count_3d` | Persistence | +0.01070 ± 0.00959 | 2 | 0.035451 |
| 3 | `event_yesterday` | Persistence | +0.00972 ± 0.00937 | 3 | 0.032069 |
| 4 | `day_of_year_cos` | Calendar | +0.00573 ± 0.00622 | 4 | 0.011543 |
| 5 | `day_of_year` | Calendar | +0.00153 ± 0.00275 | 5 | 0.004343 |
| 6 | `month` | Calendar | +0.00063 ± 0.00126 | 15 | 0.002404 |
| 7 | `TX_310` | Weather | +0.00035 ± 0.00049 | 16 | 0.002326 |
| 8 | `day_of_year_sin` | Calendar | +0.00035 ± 0.00113 | 7 | 0.003390 |
| 9 | `temperature_rolling_mean_7d` | Weather | +0.00033 ± 0.00065 | 6 | 0.003826 |
| 10 | `TX_242` | Weather | +0.00021 ± 0.00077 | 17 | 0.002295 |
| 11 | `coast_TX_max` | Weather | +0.00020 ± 0.00045 | 25 | 0.001948 |
| 12 | `TN_310` | Weather | +0.00016 ± 0.00052 | 23 | 0.002048 |
| 13 | `temperature_lag_72h` | Weather | +0.00012 ± 0.00046 | 12 | 0.002622 |
| 14 | `coast_TX_mean` | Weather | +0.00011 ± 0.00070 | 33 | 0.001635 |
| 15 | `TG_242` | Weather | +0.00010 ± 0.00057 | 19 | 0.002100 |
| 16 | `temperature_rolling_mean_3d` | Weather | +0.00010 ± 0.00089 | 11 | 0.003082 |
| 17 | `temp_change_48h` | Weather | +0.00009 ± 0.00033 | 34 | 0.001590 |
| 18 | `temperature_rolling_anomaly_3d` | Weather | +0.00007 ± 0.00032 | 22 | 0.002052 |
| 19 | `temperature_lag_48h` | Weather | +0.00007 ± 0.00075 | 8 | 0.003346 |
| 20 | `temp_change_24h` | Weather | +0.00007 ± 0.00033 | 20 | 0.002097 |

### Manx Shearwater

| Rank | Feature | Category | Permutation ΔBrier (mean ± SD) | SHAP rank | Mean absolute SHAP |
|---:|---|---|---:|---:|---:|
| 1 | `event_count_7d` | Persistence | +0.01337 ± 0.01437 | 1 | 0.032925 |
| 2 | `event_yesterday` | Persistence | +0.00869 ± 0.00820 | 2 | 0.026196 |
| 3 | `event_count_3d` | Persistence | +0.00854 ± 0.00766 | 3 | 0.024415 |
| 4 | `temperature_rolling_mean_7d` | Weather | +0.00354 ± 0.00266 | 4 | 0.013287 |
| 5 | `temperature_lag_72h` | Weather | +0.00231 ± 0.00207 | 5 | 0.011229 |
| 6 | `temperature_lag_48h` | Weather | +0.00195 ± 0.00134 | 6 | 0.010412 |
| 7 | `temperature_lag_24h` | Weather | +0.00178 ± 0.00169 | 8 | 0.008058 |
| 8 | `temperature_rolling_mean_3d` | Weather | +0.00163 ± 0.00136 | 7 | 0.008181 |
| 9 | `TN_310` | Weather | +0.00123 ± 0.00137 | 9 | 0.007377 |
| 10 | `coast_TG_mean` | Weather | +0.00114 ± 0.00106 | 10 | 0.007259 |
| 11 | `TG_242` | Weather | +0.00111 ± 0.00153 | 11 | 0.005343 |
| 12 | `TX_242` | Weather | +0.00106 ± 0.00128 | 12 | 0.005228 |
| 13 | `day_of_year_cos` | Calendar | +0.00103 ± 0.00111 | 14 | 0.004468 |
| 14 | `day_of_year` | Calendar | +0.00100 ± 0.00107 | 23 | 0.001984 |
| 15 | `TN_242` | Weather | +0.00084 ± 0.00088 | 13 | 0.004492 |
| 16 | `TG_235` | Weather | +0.00076 ± 0.00082 | 16 | 0.003947 |
| 17 | `TX_235` | Weather | +0.00075 ± 0.00081 | 18 | 0.003779 |
| 18 | `coast_TX_mean` | Weather | +0.00073 ± 0.00068 | 15 | 0.003957 |
| 19 | `TX_310` | Weather | +0.00072 ± 0.00054 | 19 | 0.003745 |
| 20 | `TG_310` | Weather | +0.00068 ± 0.00079 | 17 | 0.003882 |

### European Storm-petrel

| Rank | Feature | Category | Permutation ΔBrier (mean ± SD) | SHAP rank | Mean absolute SHAP |
|---:|---|---|---:|---:|---:|
| 1 | `event_count_7d` | Persistence | +0.00630 ± 0.00652 | 1 | 0.023621 |
| 2 | `temperature_rolling_mean_7d` | Weather | +0.00405 ± 0.00304 | 2 | 0.017730 |
| 3 | `event_count_3d` | Persistence | +0.00372 ± 0.00377 | 3 | 0.015738 |
| 4 | `event_yesterday` | Persistence | +0.00284 ± 0.00304 | 4 | 0.014388 |
| 5 | `temperature_lag_72h` | Weather | +0.00177 ± 0.00132 | 5 | 0.011576 |
| 6 | `day_of_year_cos` | Calendar | +0.00152 ± 0.00135 | 11 | 0.007390 |
| 7 | `temperature_lag_24h` | Weather | +0.00149 ± 0.00141 | 8 | 0.009414 |
| 8 | `temperature_rolling_mean_3d` | Weather | +0.00146 ± 0.00132 | 7 | 0.010272 |
| 9 | `temperature_lag_48h` | Weather | +0.00144 ± 0.00102 | 6 | 0.010664 |
| 10 | `day_of_year` | Calendar | +0.00115 ± 0.00094 | 22 | 0.003428 |
| 11 | `coast_TG_mean` | Weather | +0.00115 ± 0.00091 | 9 | 0.008827 |
| 12 | `TX_242` | Weather | +0.00108 ± 0.00128 | 15 | 0.005825 |
| 13 | `TG_242` | Weather | +0.00107 ± 0.00160 | 12 | 0.006891 |
| 14 | `day_of_year_sin` | Calendar | +0.00085 ± 0.00081 | 21 | 0.003451 |
| 15 | `TN_310` | Weather | +0.00054 ± 0.00068 | 10 | 0.008305 |
| 16 | `coast_TX_mean` | Weather | +0.00053 ± 0.00064 | 18 | 0.004379 |
| 17 | `TG_310` | Weather | +0.00051 ± 0.00066 | 13 | 0.006222 |
| 18 | `TN_242` | Weather | +0.00045 ± 0.00064 | 14 | 0.005910 |
| 19 | `TG_235` | Weather | +0.00045 ± 0.00068 | 16 | 0.005402 |
| 20 | `month` | Calendar | +0.00044 ± 0.00040 | 24 | 0.001959 |

## Interpretation

- **Northern Fulmar:** persistence features are the three strongest individual inputs, and jointly shuffling persistence produces a larger Brier increase (+0.06891) than weather (+0.01233). The combined model improves Brier by 0.005 over persistence but lowers F1 by 0.009, so the added weather inputs help probability scoring, not the fixed-cutoff classification result.
- **Manx Shearwater:** the top three individual inputs are persistence features; recent temperature weather features rank next. Joint group permutation effects are similar for weather (+0.04725) and persistence (+0.04378), while weather accounts for 67.3% of mean absolute SHAP. Together they accompany a +0.027 F1 and +0.011 Brier gain over the best single model.
- **European Storm-petrel:** weather is the strongest group by SHAP (75.6%) and grouped permutation (+0.04785 vs persistence +0.01768); recent temperature history is prominent. Persistence still supplies two of the top four individual features. Combined improves F1 by 0.029 and Brier by 0.013 over weather alone.

A positive feature or group permutation delta indicates useful predictive information for the combined fit. SHAP describes how the fitted model allocates predictions; neither measure alone identifies the cause of the improvement over single-input models.

The CSV contains 375 rows: all 125 model features per species, ranked independently by permutation importance and SHAP.
