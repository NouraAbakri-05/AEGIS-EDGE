import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# AEGIS-EDGE - Dataset Verification
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    BASE_DIR / "data" /
    "AEGIS_EDGE_Classification_V2.csv"
)

FEATURES = [
    "solar_power",
    "soc",
    "battery_voltage",
    "battery_current",
    "load_power"
]

TARGET = "target_class"

# 1. Load dataset

df = pd.read_csv(DATASET_PATH)

df["timestamp"] = pd.to_datetime(df["timestamp"])

print("\n========== DATASET INFORMATION ==========")
print("Shape:", df.shape)
print("Columns:", df.columns.tolist())

print("\n========== FIRST OBSERVATIONS ==========")
print(df.head().to_string(index=False))

# 2. Missing values

print("\n========== MISSING VALUES ==========")
print(df.isna().sum())

# 3. Duplicate observations

duplicates = df.duplicated(
    subset=["sequence_id", "timestamp"]
).sum()

print("\nDuplicates:", duplicates)

# 4. Statistical analysis

print("\n========== FEATURE STATISTICS ==========")
print(df[FEATURES].describe().round(6))

# 5. Class distribution

print("\n========== CLASS DISTRIBUTION ==========")

distribution = df[TARGET].value_counts().sort_index()

print(distribution)

print("\nPercentages:")
print((distribution / len(df) * 100).round(2))

# 6. Dataset splits

print("\n========== DATASET SPLITS ==========")
print(df["split"].value_counts())

print("\n========== CLASSES PER SPLIT ==========")

print(pd.crosstab(
    df["split"],
    df["target_class"]
))

# 7. Temporal separation

print("\n========== TEMPORAL SEPARATION ==========")

print(df.groupby("split")["timestamp"].agg(
    ["min", "max"]
))

sequence_overlap = (
    df.groupby("sequence_id")["split"]
    .nunique()
    .gt(1)
    .sum()
)

print("Overlapping sequences:", sequence_overlap)

# 8. Physical and structural validation

checks = {
    "Required features":
        all(col in df.columns for col in FEATURES),

    "No missing values":
        df.isna().sum().sum() == 0,

    "No duplicates":
        duplicates == 0,

    "Finite feature values":
        np.isfinite(df[FEATURES].to_numpy()).all(),

    "Valid SoC":
        df["soc"].between(0, 100).all(),

    "Valid battery voltage":
        df["battery_voltage"].between(3.0, 4.2).all(),

    "Valid solar power":
        df["solar_power"].between(0, 2.0).all(),

    "Valid battery current":
        df["battery_current"].between(-0.1, 0.3).all(),

    "Valid load power":
        df["load_power"].between(0, 0.132).all(),

    "Valid target classes":
        set(df[TARGET].unique()) == {0, 1, 2},

    "No sequence leakage":
        sequence_overlap == 0,

    "Valid dataset splits":
        set(df["split"].unique()) ==
        {"train", "validation", "test"}
}

print("\n========== VALIDATION RESULTS ==========")

for name, result in checks.items():
    status = "PASS" if result else "FAIL"
    print(f"{name:<30} : {status}")

print("\n========================================")

if all(checks.values()):
    print("DATASET READY FOR TRAINING")
else:
    print("DATASET REQUIRES VERIFICATION")

print("========================================")