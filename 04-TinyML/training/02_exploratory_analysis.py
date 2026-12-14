import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

# ==========================================
# AEGIS-EDGE - Exploratory Data Analysis
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    BASE_DIR / "data" /
    "AEGIS_EDGE_Classification_V2.csv"
)

RESULTS_DIR = BASE_DIR / "results" / "eda"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "solar_power",
    "soc",
    "battery_voltage",
    "battery_current",
    "load_power"
]

CLASS_NAMES = ["NORMAL", "LOW", "CRITICAL"]

COLORS = {
    "NORMAL": "#16A34A",
    "LOW": "#F59E0B",
    "CRITICAL": "#DC2626"
}

sns.set_theme(style="whitegrid")

# Load dataset
df = pd.read_csv(DATASET_PATH)
df["timestamp"] = pd.to_datetime(df["timestamp"])

# Explore training data only
train = df[df["split"] == "train"].copy()

print("Training observations:", len(train))

# ==========================================
# 1. Class distribution
# ==========================================

counts = (
    train["class_name"]
    .value_counts()
    .reindex(CLASS_NAMES)
)

fig, ax = plt.subplots(figsize=(9, 6))

bars = ax.bar(
    counts.index,
    counts.values,
    color=[COLORS[c] for c in counts.index]
)

for bar, count in zip(bars, counts.values):

    percentage = count / len(train) * 100

    ax.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height(),
        f"{count:,}\n({percentage:.2f}%)",
        ha="center",
        va="bottom"
    )

ax.set_title(
    "AEGIS-EDGE - Training Class Distribution",
    fontweight="bold"
)

ax.set_ylabel("Number of observations")
ax.set_ylim(0, counts.max() * 1.18)

plt.tight_layout()
plt.savefig(
    RESULTS_DIR / "01_class_distribution.png",
    dpi=300
)
plt.close()

# ==========================================
# 2. Feature distributions
# ==========================================

units = {
    "solar_power": "Solar power (W)",
    "soc": "State of charge (%)",
    "battery_voltage": "Battery voltage (V)",
    "battery_current": "Battery current (A)",
    "load_power": "Load power (W)"
}

fig, axes = plt.subplots(
    3, 2,
    figsize=(14, 12)
)

axes = axes.flatten()

for i, feature in enumerate(FEATURES):

    sns.histplot(
        data=train,
        x=feature,
        bins=40,
        color="#2563EB",
        ax=axes[i]
    )

    axes[i].set_title(units[feature])
    axes[i].set_xlabel(units[feature])

axes[5].axis("off")

fig.suptitle(
    "AEGIS-EDGE - Feature Distributions",
    fontsize=17,
    fontweight="bold"
)

plt.tight_layout()
plt.savefig(
    RESULTS_DIR / "02_feature_distributions.png",
    dpi=300
)
plt.close()

# ==========================================
# 3. Correlation matrix
# ==========================================

correlation = train[FEATURES].corr()

plt.figure(figsize=(10, 8))

sns.heatmap(
    correlation,
    annot=True,
    fmt=".3f",
    cmap="coolwarm",
    center=0,
    vmin=-1,
    vmax=1,
    square=True
)

plt.title(
    "AEGIS-EDGE - Feature Correlation Matrix",
    fontweight="bold"
)

plt.tight_layout()
plt.savefig(
    RESULTS_DIR / "03_correlation_matrix.png",
    dpi=300
)
plt.close()

# ==========================================
# 4. Features by target class
# ==========================================

fig, axes = plt.subplots(
    3, 2,
    figsize=(14, 12)
)

axes = axes.flatten()

for i, feature in enumerate(FEATURES):

    sns.boxplot(
        data=train,
        x="class_name",
        y=feature,
        hue="class_name",
        order=CLASS_NAMES,
        hue_order=CLASS_NAMES,
        palette=COLORS,
        legend=False,
        showfliers=False,
        ax=axes[i]
    )

    axes[i].set_title(units[feature])
    axes[i].set_xlabel("Future energy state")
    axes[i].set_ylabel(units[feature])

axes[5].axis("off")

fig.suptitle(
    "AEGIS-EDGE - Features by Energy Class",
    fontsize=17,
    fontweight="bold"
)

plt.tight_layout()
plt.savefig(
    RESULTS_DIR / "04_features_by_class.png",
    dpi=300
)
plt.close()

# ==========================================
# 5. Battery voltage vs SoC
# ==========================================

sample = train.sample(
    n=min(15000, len(train)),
    random_state=42
)

plt.figure(figsize=(11, 7))

sns.scatterplot(
    data=sample,
    x="soc",
    y="battery_voltage",
    hue="class_name",
    hue_order=CLASS_NAMES,
    palette=COLORS,
    alpha=0.35,
    s=15
)

plt.axvline(
    10,
    color="#DC2626",
    linestyle="--"
)

plt.axvline(
    20,
    color="#F59E0B",
    linestyle="--"
)

plt.xlabel("Current SoC (%)")
plt.ylabel("Battery voltage (V)")

plt.title(
    "AEGIS-EDGE - Battery Voltage vs SoC",
    fontweight="bold"
)

plt.tight_layout()
plt.savefig(
    RESULTS_DIR / "05_voltage_vs_soc.png",
    dpi=300
)
plt.close()

# ==========================================
# 6. Energy consumption distribution
# ==========================================

load_states = np.select(
    [
        np.isclose(train["load_power"], 0),
        np.isclose(
            train["load_power"], 0.068182,
            atol=1e-6
        ),
        np.isclose(
            train["load_power"], 0.131818,
            atol=1e-6
        )
    ],
    [
        "Both OFF",
        "LED1 ON",
        "Both ON"
    ],
    default="Other"
)

load_counts = pd.Series(load_states).value_counts()

plt.figure(figsize=(8, 8))

plt.pie(
    load_counts.values,
    labels=load_counts.index,
    autopct="%1.2f%%",
    startangle=90
)

plt.title(
    "AEGIS-EDGE - Load Operating States",
    fontweight="bold"
)

plt.tight_layout()
plt.savefig(
    RESULTS_DIR / "06_load_distribution.png",
    dpi=300
)
plt.close()

# ==========================================
# 7. Export statistical results
# ==========================================

train[FEATURES].describe().to_csv(
    RESULTS_DIR / "feature_statistics.csv"
)

correlation.to_csv(
    RESULTS_DIR / "correlation_matrix.csv"
)

train.groupby("class_name")[FEATURES].mean().to_csv(
    RESULTS_DIR / "class_statistics.csv"
)

print("\n========== CORRELATION MATRIX ==========")
print(correlation.round(4))

print("\n========== STATISTICS BY CLASS ==========")
print(
    train.groupby("class_name")[FEATURES]
    .mean()
    .round(5)
    .to_string()
)

print("\n========== GENERATED FILES ==========")

for file in sorted(RESULTS_DIR.iterdir()):
    print(file.name)

print("\n========================================")
print("EXPLORATORY DATA ANALYSIS COMPLETED")
print("========================================")