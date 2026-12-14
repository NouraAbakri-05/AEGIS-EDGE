import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import joblib
import time
import json
import sklearn

from pathlib import Path
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    recall_score
)

# ==========================================
# AEGIS-EDGE - Decision Tree Training
# Version 2.1 - Corrected JSON serialization
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    BASE_DIR / "data" /
    "AEGIS_EDGE_Classification_V2.csv"
)

MODELS_DIR = BASE_DIR / "models"
RESULTS_DIR = BASE_DIR / "results" / "training"

MODELS_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "solar_power",
    "soc",
    "battery_voltage",
    "battery_current",
    "load_power"
]

TARGET = "target_class"

CLASS_NAMES = [
    "NORMAL",
    "LOW",
    "CRITICAL"
]

DEPTHS = [2, 3, 4, 5, 6]

RANDOM_STATE = 42
MIN_SAMPLES_LEAF = 50
F1_TOLERANCE = 0.001


# ==========================================
# 1. JSON serialization helper
# ==========================================

def json_converter(obj):

    if isinstance(obj, np.integer):
        return int(obj)

    if isinstance(obj, np.floating):
        return float(obj)

    if isinstance(obj, np.bool_):
        return bool(obj)

    if isinstance(obj, np.ndarray):
        return obj.tolist()

    if isinstance(obj, Path):
        return str(obj)

    raise TypeError(
        f"Object of type {type(obj).__name__} "
        "is not JSON serializable"
    )


# ==========================================
# 2. Load dataset
# ==========================================

print("\n========== AEGIS-EDGE TINYML ==========")

if not DATASET_PATH.exists():

    raise FileNotFoundError(
        f"Dataset not found: {DATASET_PATH}"
    )

df = pd.read_csv(DATASET_PATH)

required_columns = FEATURES + [
    TARGET,
    "split"
]

for column in required_columns:

    if column not in df.columns:

        raise ValueError(
            f"Missing column: {column}"
        )

print("Dataset loaded:", DATASET_PATH.name)
print("Dataset shape:", df.shape)
print("Scikit-learn version:", sklearn.__version__)


# ==========================================
# 3. Prepare training and validation data
# ==========================================

train = df[df["split"] == "train"].copy()

val = df[df["split"] == "validation"].copy()

X_train = train[FEATURES].astype(np.float32)
y_train = train[TARGET].astype(int)

X_val = val[FEATURES].astype(np.float32)
y_val = val[TARGET].astype(int)

assert len(train) > 0
assert len(val) > 0

assert np.isfinite(X_train.to_numpy()).all()
assert np.isfinite(X_val.to_numpy()).all()

assert set(y_train.unique()) == {0, 1, 2}
assert set(y_val.unique()) == {0, 1, 2}

print("\n========== TRAINING DATA ==========")

print("X_train:", X_train.shape)
print("y_train:", y_train.shape)

print("X_val:", X_val.shape)
print("y_val:", y_val.shape)

print("\nFeatures:")

for i, feature in enumerate(FEATURES, start=1):

    print(f"{i}. {feature}")


# ==========================================
# 4. Train different Decision Trees
# ==========================================

results = []
models = {}

for depth in DEPTHS:

    print(
        f"\nTraining Decision Tree depth={depth}"
    )

    model = DecisionTreeClassifier(
        criterion="gini",
        max_depth=depth,
        min_samples_leaf=MIN_SAMPLES_LEAF,
        class_weight="balanced",
        random_state=RANDOM_STATE
    )

    # Measure training time

    start = time.perf_counter()

    model.fit(X_train, y_train)

    training_time = (
        time.perf_counter() - start
    )

    # Predictions

    train_pred = model.predict(X_train)
    val_pred = model.predict(X_val)

    # Macro F1 scores

    train_f1 = f1_score(
        y_train,
        train_pred,
        average="macro",
        zero_division=0
    )

    val_f1 = f1_score(
        y_val,
        val_pred,
        average="macro",
        zero_division=0
    )

    # CRITICAL class recall

    critical_recall = recall_score(
        y_val,
        val_pred,
        labels=[2],
        average="macro",
        zero_division=0
    )

    # Store model results

    result = {
        "max_depth": int(depth),

        "actual_depth":
            int(model.get_depth()),

        "nodes":
            int(model.tree_.node_count),

        "leaves":
            int(model.get_n_leaves()),

        "training_time_s":
            float(training_time),

        "train_accuracy":
            float(
                accuracy_score(
                    y_train,
                    train_pred
                )
            ),

        "validation_accuracy":
            float(
                accuracy_score(
                    y_val,
                    val_pred
                )
            ),

        "validation_balanced_accuracy":
            float(
                balanced_accuracy_score(
                    y_val,
                    val_pred
                )
            ),

        "train_f1_macro":
            float(train_f1),

        "validation_f1_macro":
            float(val_f1),

        "critical_recall":
            float(critical_recall),

        "generalization_gap":
            float(train_f1 - val_f1)
    }

    results.append(result)

    models[depth] = model

    print(f"Nodes: {result['nodes']}")

    print(
        f"Leaves: {result['leaves']}"
    )

    print(
        f"Training time: {training_time:.4f} s"
    )

    print(
        f"Train F1: {train_f1:.6f}"
    )

    print(
        f"Validation F1: {val_f1:.6f}"
    )

    print(
        f"Critical recall: {critical_recall:.6f}"
    )


# ==========================================
# 5. Compare all models
# ==========================================

df_results = pd.DataFrame(results)

print("\n========== MODEL COMPARISON ==========")

print(
    df_results.round(6).to_string(index=False)
)

TRAINING_RESULTS_PATH = (
    RESULTS_DIR / "training_results.csv"
)

df_results.to_csv(
    TRAINING_RESULTS_PATH,
    index=False
)


# ==========================================
# 6. Select the best embedded model
# ==========================================

best_f1 = float(
    df_results["validation_f1_macro"].max()
)

# Select models close to the best F1 score

candidates = df_results[
    df_results["validation_f1_macro"]
    >= best_f1 - F1_TOLERANCE
]

# Prefer fewer nodes, then higher F1

best_row = candidates.sort_values(
    ["nodes", "validation_f1_macro"],
    ascending=[True, False]
).iloc[0]

best_depth = int(best_row["max_depth"])

best_model = models[best_depth]

print("\n========== SELECTED MODEL ==========")

print(
    "Maximum depth:",
    best_depth
)

print(
    "Actual depth:",
    int(best_model.get_depth())
)

print(
    "Nodes:",
    int(best_model.tree_.node_count)
)

print(
    "Leaves:",
    int(best_model.get_n_leaves())
)

print(
    "Validation accuracy:",
    round(
        float(best_row["validation_accuracy"]),
        6
    )
)

print(
    "Validation balanced accuracy:",
    round(
        float(
            best_row[
                "validation_balanced_accuracy"
            ]
        ),
        6
    )
)

print(
    "Validation F1:",
    round(
        float(best_row["validation_f1_macro"]),
        6
    )
)

print(
    "Critical recall:",
    round(
        float(best_row["critical_recall"]),
        6
    )
)


# ==========================================
# 7. Save selected model
# ==========================================

MODEL_PATH = (
    MODELS_DIR / "decision_tree_model.pkl"
)

joblib.dump(
    best_model,
    MODEL_PATH
)

model_size = MODEL_PATH.stat().st_size

print("\nSaved model:", MODEL_PATH)

print(
    f"Python model size: "
    f"{model_size / 1024:.2f} KB"
)


# ==========================================
# 8. Save model metadata
# ==========================================

metadata = {

    "project": "AEGIS-EDGE",

    "model_version": "2.1",

    "model": "DecisionTreeClassifier",

    "framework": "scikit-learn",

    "framework_version":
        str(sklearn.__version__),

    "dataset":
        "AEGIS_EDGE_Classification_V2.csv",

    "data_source":
        "SIMULATED_FROM_SOLAR_DATA",

    "prediction_horizon_minutes": 15,

    "dataset_interval_seconds": 60,

    "inference_interval_seconds": 10,

    "features": FEATURES,

    "feature_count":
        int(len(FEATURES)),

    "feature_units": {
        "solar_power": "W",
        "soc": "%",
        "battery_voltage": "V",
        "battery_current": "A",
        "load_power": "W"
    },

    "classes": {
        "0": "NORMAL",
        "1": "LOW",
        "2": "CRITICAL"
    },

    "class_definitions": {
        "NORMAL": "Future SoC > 20%",
        "LOW": "10% < Future SoC <= 20%",
        "CRITICAL": "Future SoC <= 10%"
    },

    "training_samples":
        int(len(X_train)),

    "validation_samples":
        int(len(X_val)),

    "criterion": "gini",

    "class_weight": "balanced",

    "random_state":
        int(RANDOM_STATE),

    "min_samples_leaf":
        int(MIN_SAMPLES_LEAF),

    "max_depth":
        int(best_depth),

    "actual_depth":
        int(best_model.get_depth()),

    "nodes":
        int(best_model.tree_.node_count),

    "leaves":
        int(best_model.get_n_leaves()),

    "validation_accuracy":
        float(best_row["validation_accuracy"]),

    "validation_balanced_accuracy":
        float(
            best_row[
                "validation_balanced_accuracy"
            ]
        ),

    "validation_f1_macro":
        float(best_row["validation_f1_macro"]),

    "train_f1_macro":
        float(best_row["train_f1_macro"]),

    "critical_recall":
        float(best_row["critical_recall"]),

    "generalization_gap":
        float(best_row["generalization_gap"]),

    "training_time_s":
        float(best_row["training_time_s"]),

    "model_size_bytes":
        int(model_size),

    "model_size_kb":
        float(model_size / 1024),

    "f1_selection_tolerance":
        float(F1_TOLERANCE),

    "normalization_required": False,

    "deployment_target": "ESP32 Node2",

    "deployment_language": "C++",

    "test_evaluation_completed": False,

    "physical_validation_completed": False
}

METADATA_PATH = (
    MODELS_DIR / "model_metadata.json"
)

with open(
    METADATA_PATH,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        metadata,
        file,
        indent=4,
        default=json_converter,
        allow_nan=False
    )

# Verify saved JSON

with open(
    METADATA_PATH,
    "r",
    encoding="utf-8"
) as file:

    saved_metadata = json.load(file)

assert saved_metadata["nodes"] == int(
    best_model.tree_.node_count
)

print("\nMetadata saved:", METADATA_PATH)
print("JSON verification: PASSED")


# ==========================================
# 9. Training performance visualization
# ==========================================

plt.figure(figsize=(11, 6))

plt.plot(
    df_results["max_depth"],
    df_results["train_f1_macro"],
    marker="o",
    linewidth=2,
    markersize=7,
    label="Training F1",
    color="#2563EB"
)

plt.plot(
    df_results["max_depth"],
    df_results["validation_f1_macro"],
    marker="s",
    linewidth=2,
    markersize=7,
    label="Validation F1",
    color="#16A34A"
)

plt.axvline(
    best_depth,
    linestyle="--",
    color="#DC2626",
    label=f"Selected depth = {best_depth}"
)

plt.xlabel("Maximum tree depth")
plt.ylabel("Macro F1-score")

plt.title(
    "AEGIS-EDGE - Decision Tree Performance",
    fontweight="bold"
)

plt.xticks(DEPTHS)
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "01_training_performance.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()


# ==========================================
# 10. Model complexity visualization
# ==========================================

plt.figure(figsize=(10, 6))

bars = plt.bar(
    df_results["max_depth"],
    df_results["nodes"],
    color=[
        "#16A34A" if d == best_depth
        else "#2563EB"
        for d in DEPTHS
    ]
)

for bar, nodes in zip(
    bars,
    df_results["nodes"]
):

    plt.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height() + 1,
        str(nodes),
        ha="center",
        va="bottom"
    )

plt.xlabel("Maximum tree depth")
plt.ylabel("Number of nodes")

plt.title(
    "AEGIS-EDGE - Model Complexity",
    fontweight="bold"
)

plt.xticks(DEPTHS)

plt.ylim(
    0,
    df_results["nodes"].max() * 1.15
)

plt.grid(axis="y", alpha=0.2)
plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "02_model_complexity.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()


# ==========================================
# 11. CRITICAL recall visualization
# ==========================================

plt.figure(figsize=(10, 6))

plt.plot(
    df_results["max_depth"],
    df_results["critical_recall"] * 100,
    marker="o",
    linewidth=2,
    color="#DC2626"
)

plt.axvline(
    best_depth,
    linestyle="--",
    color="#16A34A",
    label=f"Selected depth = {best_depth}"
)

plt.xlabel("Maximum tree depth")
plt.ylabel("CRITICAL recall (%)")

plt.title(
    "AEGIS-EDGE - Critical State Detection",
    fontweight="bold"
)

plt.xticks(DEPTHS)
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "03_critical_recall.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()


# ==========================================
# 12. Verify saved model
# ==========================================

loaded_model = joblib.load(MODEL_PATH)

original_predictions = best_model.predict(
    X_val
)

loaded_predictions = loaded_model.predict(
    X_val
)

assert np.array_equal(
    original_predictions,
    loaded_predictions
)

print("\nSaved model verification: PASSED")


# ==========================================
# 13. Final generated files
# ==========================================

print("\n========== GENERATED MODELS ==========")

for file in sorted(MODELS_DIR.iterdir()):

    if file.is_file():
        print(file.name)

print("\n========== GENERATED RESULTS ==========")

for file in sorted(RESULTS_DIR.iterdir()):

    if file.is_file():
        print(file.name)

print("\n========================================")
print("DECISION TREE TRAINING COMPLETED")
print("========================================")