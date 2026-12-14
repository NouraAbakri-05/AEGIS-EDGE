import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import joblib
import json
import time

from pathlib import Path

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)

from sklearn.tree import plot_tree, export_text

# ==========================================
# AEGIS-EDGE - Final Model Evaluation
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    BASE_DIR / "data" /
    "AEGIS_EDGE_Classification_V2.csv"
)

MODELS_DIR = BASE_DIR / "models"

MODEL_PATH = (
    MODELS_DIR / "decision_tree_model.pkl"
)

METADATA_PATH = (
    MODELS_DIR / "model_metadata.json"
)

RESULTS_DIR = BASE_DIR / "results" / "evaluation"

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

LABELS = [0, 1, 2]

BATTERY_CAPACITY_AH = 3.2

PREDICTION_MINUTES = 15

PREDICTION_HOURS = PREDICTION_MINUTES / 60

sns.set_theme(style="whitegrid")


# ==========================================
# 1. Load dataset and trained model
# ==========================================

df = pd.read_csv(DATASET_PATH)

model = joblib.load(MODEL_PATH)

with open(
    METADATA_PATH,
    "r",
    encoding="utf-8"
) as file:

    metadata = json.load(file)

assert metadata["features"] == FEATURES

assert list(model.feature_names_in_) == FEATURES

assert list(model.classes_) == LABELS

test = df[df["split"] == "test"].copy()

X_test = test[FEATURES].astype(np.float32)

y_test = test[TARGET].astype(int)

print("\n========== TEST DATA ==========")

print("Test observations:", len(test))
print("Input shape:", X_test.shape)
print("Model depth:", model.get_depth())
print("Model nodes:", model.tree_.node_count)

print("\nClass distribution:")

print(y_test.value_counts().sort_index())


# ==========================================
# 2. TinyML predictions
# ==========================================

start = time.perf_counter()

y_pred_ml = model.predict(X_test)

prediction_time = time.perf_counter() - start

average_inference_us = (
    prediction_time / len(X_test)
) * 1e6

print("\n========== TINYML INFERENCE ==========")

print(
    f"Total batch prediction time: "
    f"{prediction_time:.6f} s"
)

print(
    f"Average batch time per observation: "
    f"{average_inference_us:.4f} us"
)


# ==========================================
# 3. Convert SoC to energy class
# ==========================================

def soc_to_class(soc_values):

    return np.select(
        [
            soc_values <= 10.0,
            soc_values <= 20.0
        ],
        [
            2,
            1
        ],
        default=0
    )


# ==========================================
# 4. Persistence baseline
# ==========================================

current_soc = X_test["soc"].to_numpy()

y_pred_persistence = soc_to_class(
    current_soc
)


# ==========================================
# 5. Physical baseline
# ==========================================

battery_current = (
    X_test["battery_current"].to_numpy()
)

future_soc_physical = (
    current_soc
    +
    (
        battery_current
        * PREDICTION_HOURS
        / BATTERY_CAPACITY_AH
    ) * 100
)

future_soc_physical = np.clip(
    future_soc_physical,
    0,
    100
)

y_pred_physical = soc_to_class(
    future_soc_physical
)


# ==========================================
# 6. Evaluation function
# ==========================================

def evaluate_predictions(name, y_true, y_pred):

    return {
        "model": name,

        "accuracy": float(
            accuracy_score(y_true, y_pred)
        ),

        "balanced_accuracy": float(
            balanced_accuracy_score(
                y_true,
                y_pred
            )
        ),

        "precision_macro": float(
            precision_score(
                y_true,
                y_pred,
                labels=LABELS,
                average="macro",
                zero_division=0
            )
        ),

        "recall_macro": float(
            recall_score(
                y_true,
                y_pred,
                labels=LABELS,
                average="macro",
                zero_division=0
            )
        ),

        "f1_macro": float(
            f1_score(
                y_true,
                y_pred,
                labels=LABELS,
                average="macro",
                zero_division=0
            )
        ),

        "critical_recall": float(
            recall_score(
                y_true,
                y_pred,
                labels=[2],
                average="macro",
                zero_division=0
            )
        ),

        "errors": int(
            np.sum(
                np.asarray(y_true) != y_pred
            )
        )
    }


# ==========================================
# 7. Compare the three methods
# ==========================================

results = [

    evaluate_predictions(
        "Persistence Baseline",
        y_test,
        y_pred_persistence
    ),

    evaluate_predictions(
        "Physical Baseline",
        y_test,
        y_pred_physical
    ),

    evaluate_predictions(
        "TinyML Decision Tree",
        y_test,
        y_pred_ml
    )
]

df_results = pd.DataFrame(results)

print("\n========== MODEL COMPARISON ==========")

print(
    df_results.round(6).to_string(index=False)
)

df_results.to_csv(
    RESULTS_DIR / "evaluation_comparison.csv",
    index=False
)


# ==========================================
# 8. Detailed classification report
# ==========================================

print("\n========== CLASSIFICATION REPORT ==========")

report = classification_report(
    y_test,
    y_pred_ml,
    labels=LABELS,
    target_names=CLASS_NAMES,
    digits=6,
    zero_division=0
)

print(report)

with open(
    RESULTS_DIR / "classification_report.txt",
    "w",
    encoding="utf-8"
) as file:

    file.write(report)

report_dict = classification_report(
    y_test,
    y_pred_ml,
    labels=LABELS,
    target_names=CLASS_NAMES,
    output_dict=True,
    zero_division=0
)

pd.DataFrame(report_dict).transpose().to_csv(
    RESULTS_DIR / "classification_report.csv"
)


# ==========================================
# 9. Confusion matrices
# ==========================================

predictions = {
    "Persistence Baseline": y_pred_persistence,
    "Physical Baseline": y_pred_physical,
    "TinyML Decision Tree": y_pred_ml
}

for index, (name, prediction) in enumerate(
    predictions.items(),
    start=1
):

    cm = confusion_matrix(
        y_test,
        prediction,
        labels=LABELS
    )

    print(f"\n========== {name} ==========")

    print(cm)

    plt.figure(figsize=(8, 6))

    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=CLASS_NAMES,
        yticklabels=CLASS_NAMES,
        linewidths=0.5
    )

    plt.xlabel("Predicted class")
    plt.ylabel("True class")

    plt.title(
        f"AEGIS-EDGE - {name}",
        fontweight="bold"
    )

    plt.tight_layout()

    plt.savefig(
        RESULTS_DIR /
        f"0{index}_confusion_matrix.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()


# ==========================================
# 10. Normalized TinyML confusion matrix
# ==========================================

cm_normalized = confusion_matrix(
    y_test,
    y_pred_ml,
    labels=LABELS,
    normalize="true"
)

plt.figure(figsize=(8, 6))

sns.heatmap(
    cm_normalized,
    annot=True,
    fmt=".2%",
    cmap="Blues",
    vmin=0,
    vmax=1,
    xticklabels=CLASS_NAMES,
    yticklabels=CLASS_NAMES
)

plt.xlabel("Predicted class")
plt.ylabel("True class")

plt.title(
    "AEGIS-EDGE - Normalized Confusion Matrix",
    fontweight="bold"
)

plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "04_normalized_confusion_matrix.png",
    dpi=300
)

plt.close()


# ==========================================
# 11. Performance comparison graph
# ==========================================

metrics = [
    "accuracy",
    "balanced_accuracy",
    "f1_macro",
    "critical_recall"
]

plot_data = df_results.set_index(
    "model"
)[metrics] * 100

ax = plot_data.plot(
    kind="bar",
    figsize=(13, 7),
    color=[
        "#2563EB",
        "#0D9488",
        "#16A34A",
        "#DC2626"
    ]
)

plt.ylabel("Score (%)")

plt.title(
    "AEGIS-EDGE - Prediction Method Comparison",
    fontweight="bold"
)

plt.xticks(rotation=0)

plt.ylim(0, 105)

plt.legend(loc="lower right")

plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "05_model_comparison.png",
    dpi=300
)

plt.close()


# ==========================================
# 12. Feature importance
# ==========================================

importance = pd.DataFrame({
    "feature": FEATURES,
    "importance": model.feature_importances_
})

importance = importance.sort_values(
    "importance",
    ascending=False
)

print("\n========== FEATURE IMPORTANCE ==========")

print(
    importance.to_string(index=False)
)

importance.to_csv(
    RESULTS_DIR / "feature_importance.csv",
    index=False
)

plot_importance = importance.sort_values(
    "importance"
)

plt.figure(figsize=(10, 6))

plt.barh(
    plot_importance["feature"],
    plot_importance["importance"] * 100,
    color="#2563EB"
)

plt.xlabel("Feature importance (%)")

plt.title(
    "AEGIS-EDGE - Decision Tree Feature Importance",
    fontweight="bold"
)

plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "06_feature_importance.png",
    dpi=300
)

plt.close()


# ==========================================
# 13. Decision Tree visualization
# ==========================================

plt.figure(figsize=(32, 18))

plot_tree(
    model,
    feature_names=FEATURES,
    class_names=CLASS_NAMES,
    filled=True,
    rounded=True,
    fontsize=9,
    precision=4
)

plt.title(
    "AEGIS-EDGE - Embedded Decision Tree",
    fontsize=22,
    fontweight="bold"
)

plt.savefig(
    RESULTS_DIR / "07_decision_tree.png",
    dpi=200,
    bbox_inches="tight"
)

plt.close()


# ==========================================
# 14. Export decision rules
# ==========================================

tree_rules = export_text(
    model,
    feature_names=FEATURES,
    decimals=6
)

with open(
    RESULTS_DIR / "decision_rules.txt",
    "w",
    encoding="utf-8"
) as file:

    file.write(tree_rules)

print("\n========== DECISION RULES ==========")

print(tree_rules)


# ==========================================
# 15. Save test predictions
# ==========================================

test_results = test.copy()

test_results["physical_future_soc"] = (
    future_soc_physical
)

test_results["prediction_persistence"] = (
    y_pred_persistence
)

test_results["prediction_physical"] = (
    y_pred_physical
)

test_results["prediction_tinyml"] = (
    y_pred_ml
)

test_results["prediction_correct"] = (
    y_test.to_numpy() == y_pred_ml
)

test_results.to_csv(
    RESULTS_DIR / "test_predictions.csv",
    index=False
)


# ==========================================
# 16. Analyze misclassified observations
# ==========================================

errors = test_results[
    ~test_results["prediction_correct"]
].copy()

errors.to_csv(
    RESULTS_DIR / "misclassified_samples.csv",
    index=False
)

critical_errors = test_results[
    (test_results[TARGET] == 2)
    &
    (test_results["prediction_tinyml"] != 2)
]

critical_errors.to_csv(
    RESULTS_DIR / "missed_critical_samples.csv",
    index=False
)

print("\n========== ERROR ANALYSIS ==========")

print("Total errors:", len(errors))

print(
    "Missed CRITICAL observations:",
    len(critical_errors)
)

print(
    "CRITICAL predicted as NORMAL:",
    int(
        (
            (test_results[TARGET] == 2)
            &
            (test_results["prediction_tinyml"] == 0)
        ).sum()
    )
)


# ==========================================
# 17. Evaluate prediction near thresholds
# ==========================================

# Observations within 2 percentage points
# of either energy threshold.

near_threshold = (
    (np.abs(current_soc - 10) <= 2)
    |
    (np.abs(current_soc - 20) <= 2)
)

if near_threshold.any():

    threshold_results = []

    for name, prediction in predictions.items():

        threshold_results.append(
            evaluate_predictions(
                name,
                y_test.to_numpy()[near_threshold],
                prediction[near_threshold]
            )
        )

    df_threshold = pd.DataFrame(
        threshold_results
    )

    print("\n========== NEAR-THRESHOLD EVALUATION ==========")

    print(
        "Observations:",
        int(near_threshold.sum())
    )

    print(
        df_threshold.round(6).to_string(
            index=False
        )
    )

    df_threshold.to_csv(
        RESULTS_DIR /
        "threshold_evaluation.csv",
        index=False
    )


# ==========================================
# 18. Scientific comparison
# ==========================================

ml_f1 = results[2]["f1_macro"]

persistence_f1 = results[0]["f1_macro"]

physical_f1 = results[1]["f1_macro"]

print("\n========== SCIENTIFIC CONCLUSION ==========")

print(
    "TinyML vs Persistence F1 difference:",
    round(
        (ml_f1 - persistence_f1) * 100,
        6
    ),
    "percentage points"
)

print(
    "TinyML vs Physical F1 difference:",
    round(
        (ml_f1 - physical_f1) * 100,
        6
    ),
    "percentage points"
)

if ml_f1 > max(persistence_f1, physical_f1):

    print(
        "TinyML outperforms both baselines "
        "on the simulated test dataset."
    )

elif ml_f1 > persistence_f1:

    print(
        "TinyML improves over persistence "
        "but does not outperform "
        "the physical baseline."
    )

else:

    print(
        "TinyML does not improve "
        "over the persistence baseline."
    )


# ==========================================
# 19. Update model metadata
# ==========================================

metadata["test_evaluation_completed"] = True

metadata["test_samples"] = int(len(X_test))

metadata["test_accuracy"] = results[2]["accuracy"]

metadata["test_balanced_accuracy"] = (
    results[2]["balanced_accuracy"]
)

metadata["test_f1_macro"] = ml_f1

metadata["test_critical_recall"] = (
    results[2]["critical_recall"]
)

metadata["test_errors"] = int(len(errors))

metadata["missed_critical_samples"] = int(
    len(critical_errors)
)

metadata["persistence_baseline_f1"] = (
    persistence_f1
)

metadata["physical_baseline_f1"] = physical_f1

metadata["pc_batch_prediction_time_s"] = float(
    prediction_time
)

metadata["pc_average_batch_time_per_sample_us"] = float(
    average_inference_us
)

metadata["physical_validation_completed"] = False

with open(
    METADATA_PATH,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        metadata,
        file,
        indent=4,
        allow_nan=False
    )

print("\n========== GENERATED FILES ==========")

for file in sorted(RESULTS_DIR.iterdir()):

    if file.is_file():

        print(file.name)

print("\n========================================")
print("FINAL MODEL EVALUATION COMPLETED")
print("========================================")