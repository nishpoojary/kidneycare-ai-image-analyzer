import json
from pathlib import Path
import tensorflow as tf

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = ROOT / "trained_models" / "classifier"

MODEL_PATH = MODEL_DIR / "kidney_efficientnetb0_final.keras"
MAPPING_PATH = MODEL_DIR / "class_mapping.json"

if not MODEL_PATH.exists():
    raise FileNotFoundError(f"Classifier model not found: {MODEL_PATH}")

if not MAPPING_PATH.exists():
    raise FileNotFoundError(f"Class mapping not found: {MAPPING_PATH}")

with open(MAPPING_PATH, "r", encoding="utf-8") as file:
    class_mapping = json.load(file)

classifier = tf.keras.models.load_model(
    str(MODEL_PATH),
    compile=False
)

classifier_config = {"class_mapping": class_mapping}

print("KidneyCare AI classifier loaded successfully.")
print(f"Model: {MODEL_PATH.name}")
print(f"Classes: {class_mapping}")
