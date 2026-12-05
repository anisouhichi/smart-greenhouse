# Time-Series Cross-Validation & Causal Feature Engineering

## Why Random K-Fold Fails on Greenhouse Telemetry

Microclimate sensor readings (`temperature`, `air_humidity`, `soil_humidity`) are **autocorrelated time series**: consecutive 5-minute samples are closely tied to one another by thermal inertia.

If you use standard random `KFold` cross-validation:
- Sample `t` may land in the **validation fold** while `t - 1` and `t + 1` land in the **training fold**.
- A tree-based model like `RandomForestRegressor` simply memorizes the neighborhood around `t - 1` and `t + 1` and achieves artificially low error (e.g., $R^2 = 0.99$), even though it cannot actually forecast the future.
- This is **temporal data leakage**.

## Chronological `TimeSeriesSplit`

`ml/training/train_regressor.py` enforces strict chronological evaluation via `sklearn.model_selection.TimeSeriesSplit(n_splits=5)`:
- Fold $k$ always trains exclusively on indices $[0, \dots, t_k]$ and evaluates strictly on future indices $[t_k + 1, \dots, t_{k+1}]$.
- No future samples ever enter a training fold.

## Causal Features Only

In `ml/training/features.py`, every feature at timestamp $t$ uses only observations $\le t$:
- Cyclical hour encoding: $\sin(2\pi h/24)$ and $\cos(2\pi h/24)$ so `23:55` is adjacent to `00:05`.
- Causal lags: $t-1$, $t-2$, $t-5$.
- Trailing 6-sample rolling mean and standard deviation (`[t-5 .. t]`).
- First-order rate of change: $x_t - x_{t-1}$.

## Persistence Baseline Benchmark

A forecasting model is only useful if it beats the naive **persistence baseline** ($\hat{y}_{t+h} = y_t$):
- `evaluate_against_persistence` reports MAE, RMSE, and $R^2$ alongside the persistence MAE/RMSE and asserts `beats_persistence_mae`.
- Both the benchmark metrics and explicit provenance (`trained_on`, `is_synthetic`, `sample_count`) are persisted to `ml/models/metadata.json` and exposed through `GET /api/v1/ai/predictions`.
