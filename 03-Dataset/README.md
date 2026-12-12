# Dataset — v1.0

## Provenance

Historical solar and meteorological inputs were transformed to a nominal 6 V / 2 W PV profile, then combined with a simplified battery, converters, LEDs and relay-state simulator. Solar data were resampled/interpolated to 10-second resolution. The battery voltage, current, state of charge, loads and relay states are **simulated**, not measured by INA226 on the prototype.

## Dataset archive

**Expected file:** `AEGIS_EDGE_TinyML_Dataset.zip` (about 150 MiB compressed).

**[Download the published ZIP](https://github.com/NouraAbakri-05/AEGIS-EDGE/releases/download/dataset-v1.0/AEGIS_EDGE_TinyML_Dataset.zip)**.

SHA-256: `5351a7c032ce97b1820fb06a61b88a983e6ceced438d34acf1c1c50fc4d40b3c` (reported by GitHub).

Once downloaded, extract the archive and find:

```text
AEGIS_EDGE_TinyML_Dataset/
├── train.csv
├── validation.csv
├── test.csv
├── tinyml_arrays.npz
├── scaler.joblib
├── normalization_parameters.csv
├── baseline_results.csv
├── split_summary.csv
├── metadata.json
└── README.md
```

**Split:** Train 1,686,587 · Validation 371,719 · Test 355,333 (2,413,639 total); 79 sequences, grouped by chronology.

**Data semantics:** `battery_current > 0` means charging; `battery_current < 0` means discharging. Forecast target is `target_energy_15min_wh`. All CSV features are unscaled; NPZ features are already standardized with training-only statistics. Do **not** scale NPZ features twice.

**Important limitations:** two training features (`load_voltage` and `led1_state`) are constant. Critical battery conditions are inadequately represented in the main training set and need separate scenario testing. Do not describe the generated points as 2.4 million separate physical measurements.

