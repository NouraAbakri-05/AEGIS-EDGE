import pandas as pd
import numpy as np
import joblib
import json
import subprocess
import shutil

from pathlib import Path

# ==========================================
# AEGIS-EDGE - Python/C++ Model Verification
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

MODELS_DIR = BASE_DIR / "models"
EMBEDDED_DIR = MODELS_DIR / "embedded"

RESULTS_DIR = BASE_DIR / "results" / "cpp_verification"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

DATASET_PATH = (
    BASE_DIR / "data" /
    "AEGIS_EDGE_Classification_V2.csv"
)

MODEL_PATH = MODELS_DIR / "decision_tree_model.pkl"
METADATA_PATH = MODELS_DIR / "model_metadata.json"

HEADER_PATH = EMBEDDED_DIR / "decision_tree_model.h"

FEATURES = [
    "solar_power",
    "soc",
    "battery_voltage",
    "battery_current",
    "load_power"
]

# ==========================================
# 1. Load model and test dataset
# ==========================================

model = joblib.load(MODEL_PATH)

df = pd.read_csv(DATASET_PATH)

test = df[df["split"] == "test"].copy()

X_test = test[FEATURES].astype(np.float32)

python_predictions = model.predict(X_test)

print("\n========== VERIFICATION DATA ==========")

print("Test observations:", len(X_test))
print("Model depth:", model.get_depth())
print("Model nodes:", model.tree_.node_count)

assert HEADER_PATH.exists(), "C++ header not found"

# ==========================================
# 2. Generate C++ test program
# ==========================================

CPP_PATH = EMBEDDED_DIR / "test_model.cpp"

cpp_code = r'''
#include <iostream>
#include "decision_tree_model.h"

int main() {

    float solar_power;
    float soc;
    float battery_voltage;
    float battery_current;
    float load_power;

    while (
        std::cin >> solar_power
                 >> soc
                 >> battery_voltage
                 >> battery_current
                 >> load_power
    ) {

        int prediction = predictEnergyState(
            solar_power,
            soc,
            battery_voltage,
            battery_current,
            load_power
        );

        std::cout << prediction << '\n';
    }

    return 0;
}
'''

CPP_PATH.write_text(
    cpp_code,
    encoding="utf-8"
)

# ==========================================
# 3. Compile C++ program
# ==========================================

print("\n========== C++ COMPILATION ==========")

if shutil.which("g++"):

    print("Using Windows compiler")

    EXE_PATH = EMBEDDED_DIR / "test_model.exe"

    subprocess.run(
        [
            "g++",
            "-O2",
            "-std=c++11",
            str(CPP_PATH),
            "-o",
            str(EXE_PATH)
        ],
        check=True
    )

    run_command = [str(EXE_PATH)]

else:

    print("Using WSL compiler")

    # Convert Windows path into WSL path
    wsl_dir = subprocess.check_output(
        [
            "wsl",
            "--exec",
            "wslpath",
            "-a",
            EMBEDDED_DIR.as_posix()
        ],
        text=True
    ).strip()

    print("WSL directory:", wsl_dir)

    # Compile inside WSL
    subprocess.run(
        [
            "wsl",
            "--cd",
            wsl_dir,
            "--exec",
            "g++",
            "-O2",
            "-std=c++11",
            "test_model.cpp",
            "-o",
            "test_model"
        ],
        check=True
    )

    run_command = [
        "wsl",
        "--cd",
        wsl_dir,
        "--exec",
        "./test_model"
    ]

print("C++ compilation: PASSED")

# ==========================================
# 4. Prepare test inputs
# ==========================================

input_data = "\n".join(
    " ".join(
        format(float(value), ".9g")
        for value in row
    )
    for row in X_test.to_numpy()
) + "\n"

# ==========================================
# 5. Execute C++ inference
# ==========================================

print("\n========== C++ INFERENCE ==========")

process = subprocess.run(
    run_command,
    input=input_data,
    capture_output=True,
    text=True,
    check=True
)

cpp_predictions = np.array(
    [
        int(line)
        for line in process.stdout.splitlines()
        if line.strip()
    ],
    dtype=int
)

assert len(cpp_predictions) == len(
    python_predictions
), "Prediction count mismatch"

print("C++ inference: COMPLETED")

# ==========================================
# 6. Compare predictions
# ==========================================

matches = (
    python_predictions == cpp_predictions
)

total = len(matches)

correct = int(matches.sum())

mismatches = total - correct

agreement = correct / total * 100

print("\n========== EQUIVALENCE RESULTS ==========")

print("Total predictions:", total)
print("Identical predictions:", correct)
print("Different predictions:", mismatches)
print(f"Agreement: {agreement:.6f}%")

# ==========================================
# 7. Export verification results
# ==========================================

verification = test[
    ["timestamp", "sequence_id"] + FEATURES
].copy()

verification["python_prediction"] = (
    python_predictions
)

verification["cpp_prediction"] = (
    cpp_predictions
)

verification["match"] = matches

verification.to_csv(
    RESULTS_DIR / "cpp_verification_results.csv",
    index=False
)

verification[~matches].to_csv(
    RESULTS_DIR / "cpp_mismatches.csv",
    index=False
)

# ==========================================
# 8. Update metadata
# ==========================================

with open(
    METADATA_PATH,
    "r",
    encoding="utf-8"
) as f:

    metadata = json.load(f)

metadata["cpp_equivalence_verified"] = (
    mismatches == 0
)

metadata["cpp_test_samples"] = int(total)

metadata["cpp_identical_predictions"] = int(correct)

metadata["cpp_mismatches"] = int(mismatches)

metadata["cpp_agreement_percent"] = float(
    agreement
)

metadata["esp32_validation_completed"] = False

with open(
    METADATA_PATH,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        metadata,
        f,
        indent=4,
        allow_nan=False
    )

# ==========================================
# 9. Final verification
# ==========================================

print("\n========== GENERATED FILES ==========")

for file in sorted(RESULTS_DIR.iterdir()):

    if file.is_file():
        print(file.name)

print("\n========================================")

if mismatches == 0:

    print("PYTHON/C++ EQUIVALENCE: PASSED")

else:

    print("PYTHON/C++ EQUIVALENCE: FAILED")

print("========================================")

assert mismatches == 0, "C++ predictions differ"