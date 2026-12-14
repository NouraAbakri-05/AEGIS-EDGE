import joblib
import numpy as np
import json

from pathlib import Path
from sklearn.tree import _tree

# ==========================================
# AEGIS-EDGE - TinyML C++ Export
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

MODELS_DIR = BASE_DIR / "models"

MODEL_PATH = MODELS_DIR / "decision_tree_model.pkl"
METADATA_PATH = MODELS_DIR / "model_metadata.json"

EXPORT_DIR = MODELS_DIR / "embedded"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

HEADER_PATH = EXPORT_DIR / "decision_tree_model.h"

FEATURES = [
    "solar_power",
    "soc",
    "battery_voltage",
    "battery_current",
    "load_power"
]

# ==========================================
# 1. Load trained model
# ==========================================

model = joblib.load(MODEL_PATH)

with open(METADATA_PATH, "r", encoding="utf-8") as f:
    metadata = json.load(f)

assert list(model.feature_names_in_) == FEATURES
assert list(model.classes_) == [0, 1, 2]

tree = model.tree_

print("\n========== MODEL INFORMATION ==========")

print("Depth:", model.get_depth())
print("Nodes:", tree.node_count)
print("Leaves:", model.get_n_leaves())
print("Features:", FEATURES)

# ==========================================
# 2. Generate C++ header
# ==========================================

lines = [
    "// AEGIS-EDGE - Embedded TinyML Model",
    "// Automatically generated from scikit-learn",
    "// Decision Tree Classifier",
    "// Prediction horizon: 15 minutes",
    "// Training data: simulated solar energy data",
    "",
    "#ifndef DECISION_TREE_MODEL_H",
    "#define DECISION_TREE_MODEL_H",
    "",
    "#include <math.h>",
    "",
    "enum EnergyState {",
    "    ENERGY_INVALID = -1,",
    "    ENERGY_NORMAL = 0,",
    "    ENERGY_LOW = 1,",
    "    ENERGY_CRITICAL = 2",
    "};",
    "",
    "inline int predictEnergyState(",
    "    float solar_power,",
    "    float soc,",
    "    float battery_voltage,",
    "    float battery_current,",
    "    float load_power",
    ") {",
    "",
    "    // Input validation",
    "    if (!isfinite(solar_power) ||",
    "        !isfinite(soc) ||",
    "        !isfinite(battery_voltage) ||",
    "        !isfinite(battery_current) ||",
    "        !isfinite(load_power)) {",
    "        return ENERGY_INVALID;",
    "    }",
    "",
    "    if (soc < 0.0f || soc > 100.0f ||",
    "        solar_power < 0.0f ||",
    "        battery_voltage <= 0.0f ||",
    "        load_power < 0.0f) {",
    "        return ENERGY_INVALID;",
    "    }",
    "",
    "    // Decision Tree inference"
]

# ==========================================
# 3. Convert tree nodes to if/else
# ==========================================

def export_node(node, depth):

    indent = "    " * depth

    if tree.feature[node] != _tree.TREE_UNDEFINED:

        feature = FEATURES[tree.feature[node]]

        threshold = float(tree.threshold[node])

        lines.append(
            f"{indent}if ({feature} <= "
            f"{threshold:.17e}) {{"
        )

        export_node(
            tree.children_left[node],
            depth + 1
        )

        lines.append(
            f"{indent}}} else {{"
        )

        export_node(
            tree.children_right[node],
            depth + 1
        )

        lines.append(f"{indent}}}")

    else:

        class_index = np.argmax(
            tree.value[node][0]
        )

        predicted_class = int(
            model.classes_[class_index]
        )

        class_constants = {
            0: "ENERGY_NORMAL",
            1: "ENERGY_LOW",
            2: "ENERGY_CRITICAL"
        }

        lines.append(
            f"{indent}return "
            f"{class_constants[predicted_class]};"
        )


export_node(0, 1)

lines.extend([
    "}",
    "",
    "inline const char* energyStateName(int state) {",
    "    switch (state) {",
    '        case ENERGY_NORMAL: return "NORMAL";',
    '        case ENERGY_LOW: return "LOW";',
    '        case ENERGY_CRITICAL: return "CRITICAL";',
    '        default: return "INVALID";',
    "    }",
    "}",
    "",
    "#endif",
    ""
])

# ==========================================
# 4. Save C++ model
# ==========================================

cpp_code = "\n".join(lines)

HEADER_PATH.write_text(
    cpp_code,
    encoding="utf-8"
)

header_size = HEADER_PATH.stat().st_size

# ==========================================
# 5. Update metadata
# ==========================================

metadata["cpp_export_completed"] = True

metadata["cpp_header"] = HEADER_PATH.name

metadata["cpp_header_size_bytes"] = int(
    header_size
)

metadata["cpp_header_lines"] = len(lines)

metadata["cpp_equivalence_verified"] = False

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
# 6. Final results
# ==========================================

print("\n========== C++ EXPORT ==========")

print("File:", HEADER_PATH)

print(f"Header size: {header_size} bytes")

print(f"Header size: {header_size / 1024:.2f} KB")

print("Lines:", len(lines))

print("\n========== GENERATED C++ CODE ==========")

print(cpp_code)

print("\n========================================")
print("TINYML C++ EXPORT COMPLETED")
print("========================================")