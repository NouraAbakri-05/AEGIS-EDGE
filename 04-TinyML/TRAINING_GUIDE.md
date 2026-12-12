# TinyML — Training & Handoff Guide

**Contributor task:** predict **usable battery energy (Wh) 15 minutes ahead** using a compact neural network to deploy on ESP32 Node2.

## Start here

1. [Download AEGIS_EDGE_TinyML_Dataset.zip](https://github.com/NouraAbakri-05/AEGIS-EDGE/releases/download/dataset-v1.0/AEGIS_EDGE_TinyML_Dataset.zip).
2. Unzip and read `README.md`, `metadata.json`, `split_summary.csv`.
3. Load `tinyml_arrays.npz`: `X_train`, `X_val`, `X_test`, `y_train`, `y_val`, `y_test`. Inputs in NPZ are **already normalized**; targets are in Wh.
4. Train with train only; use validation for early stopping and model selection; test once for final reporting.

## Recommended starting model

```python
import numpy as np
import tensorflow as tf

data = np.load("tinyml_arrays.npz")
X_train, y_train = data["X_train"], data["y_train"]
X_val, y_val = data["X_val"], data["y_val"]

model = tf.keras.Sequential([
    tf.keras.layers.Input(shape=(14,)),
    tf.keras.layers.Dense(32, activation="relu"),
    tf.keras.layers.Dense(16, activation="relu"),
    tf.keras.layers.Dense(1)
])
model.compile(optimizer=tf.keras.optimizers.Adam(1e-3), loss="mse", metrics=["mae"])
history = model.fit(
    X_train, y_train,
    validation_data=(X_val, y_val),
    epochs=100,
    batch_size=512,
    callbacks=[tf.keras.callbacks.EarlyStopping(
        monitor="val_loss", patience=10, restore_best_weights=True
    )],
)
```

Export a floating-point TFLite model first. Benchmark memory and latency on the actual ESP32 and evaluate full-int8 quantization if required. A `.tflite` file must be checked for TensorFlow Lite **Micro** operator compatibility; conversion alone does not guarantee deployability.

## Exact feature order (must match Node2)

1. `battery_voltage` (V)
2. `battery_current` (A; positive = charging)
3. `battery_power` (W)
4. `soc` (%)
5. `usable_energy_wh` (Wh)
6. `load_voltage` (V)
7. `load_current` (A)
8. `load_power` (W)
9. `led1_state` (0/1)
10. `led2_state` (0/1)
11. `battery_current_mean_5min` (A)
12. `battery_power_mean_5min` (W)
13. `load_power_mean_5min` (W)
14. `soc_delta_5min` (percentage points)

Apply `x_scaled[i] = (x_raw[i] - mean[i]) / scale[i]` using **exact values from `metadata.json` or `normalization_parameters.csv`**. Use a 30-sample rolling window for the 5-minute means as defined by the dataset generator, and `soc_delta_5min = soc[t] - soc[t-30]` at 10-second sampling. Check off-by-one behavior in deployment against notebook output.

**Startup:** wait until the full history window is valid; use deterministic safety rules if inference is not available.

## Mandatory evaluation

Report MAE, RMSE, R², max absolute error; test against:
- **Persistence baseline:** Test MAE 0.060760 Wh.
- **Physical-model baseline:** Test MAE 0.004349 Wh (RMSE 0.011412 Wh, R² 0.999973).

The physical baseline is unusually strong because it uses a similar energy equation to the data generator; do not claim a new model has improved real-world accuracy based solely on this dataset. Inspect performance on low-SoC and relay-switching stress scenarios separately.

## Deliverables

- Reproducible notebook with dependency versions and training seed
- Training/validation learning curves
- Validation and test metrics, errors and baseline comparison
- Saved training model and `.tflite` output
- `model_data.h` C/C++ byte array when ESP32 runtime is chosen
- Normalization constants with exact feature order
- ESP32 model load/inference smoke test, measured RAM/flash/latency
- Notes on known weaknesses and any missing scenario coverage

**Safety:** the neural forecast is advisory; Node2's protection thresholds and manual-mode restrictions always have priority.
