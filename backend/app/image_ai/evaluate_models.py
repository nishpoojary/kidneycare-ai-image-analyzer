import os
import json
import gc
import numpy as np
import pandas as pd
import tensorflow as tf

from PIL import Image
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

MODEL_DIR = r"D:\KidneyCareAI\trained_models\classifier"
OLD_DIR = r"C:\Users\LENOVO\KidneyCareAI"
TEST_CSV = os.path.join(OLD_DIR, "splits", "test.csv")

OUTPUT_DIR = r"D:\KidneyCareAI\documentation\model_evaluation"
os.makedirs(OUTPUT_DIR, exist_ok=True)

BATCH_SIZE = 16
IMAGE_SIZE = (224, 224)

MODEL_NAMES = [
    "kidney_efficientnetb0_best.keras",
    "kidney_efficientnetb0_final.keras",
    "kidney_efficientnetb0_stage2_best.keras"
]

with open(os.path.join(MODEL_DIR, "class_mapping.json"), "r") as f:
    class_mapping = json.load(f)

class_names = list(class_mapping.keys())
class_ids = [class_mapping[name] for name in class_names]

test_df = pd.read_csv(TEST_CSV)

X_paths = test_df["filepath"].tolist()
y_true = np.array([class_mapping[label] for label in test_df["label"]])

print("Test images:", len(X_paths))
print("Classes:", class_mapping)
print("Batch size:", BATCH_SIZE)

def load_batch(paths):
    images = []

    for path in paths:
        with Image.open(path) as img:
            img = img.convert("RGB")
            img = img.resize(IMAGE_SIZE)
            images.append(np.asarray(img, dtype=np.float32))

    return np.stack(images)

def evaluate_model(model_name):
    model_path = os.path.join(MODEL_DIR, model_name)

    print("\n" + "=" * 65)
    print("Evaluating:", model_name)

    model = tf.keras.models.load_model(
        model_path,
        compile=False
    )

    print("Model loaded:", model.input_shape, model.output_shape)

    predictions = []

    for start in range(0, len(X_paths), BATCH_SIZE):
        batch_paths = X_paths[start:start + BATCH_SIZE]
        batch = load_batch(batch_paths)

        output = model.predict(batch, verbose=0)
        predictions.extend(output)

        completed = min(start + len(batch_paths), len(X_paths))

        if completed % 160 == 0 or completed == len(X_paths):
            print(f"Processed: {completed}/{len(X_paths)}")

    probabilities = np.asarray(predictions)
    y_pred = np.argmax(probabilities, axis=1)
    confidence = np.max(probabilities, axis=1)

    accuracy = accuracy_score(y_true, y_pred)

    report = classification_report(
        y_true,
        y_pred,
        labels=class_ids,
        target_names=class_names,
        output_dict=True,
        zero_division=0
    )

    matrix = confusion_matrix(
        y_true,
        y_pred,
        labels=class_ids
    )

    safe_name = model_name.replace(".keras", "")

    pd.DataFrame(
        matrix,
        index=class_names,
        columns=class_names
    ).to_csv(
        os.path.join(OUTPUT_DIR, f"{safe_name}_confusion_matrix.csv")
    )

    with open(
        os.path.join(OUTPUT_DIR, f"{safe_name}_report.json"),
        "w"
    ) as f:
        json.dump(report, f, indent=4)

    prediction_df = test_df.copy()
    prediction_df["actual_class"] = [
        class_names[class_ids.index(x)] for x in y_true
    ]
    prediction_df["predicted_class"] = [
        class_names[class_ids.index(x)] for x in y_pred
    ]
    prediction_df["confidence"] = confidence

    prediction_df.to_csv(
        os.path.join(OUTPUT_DIR, f"{safe_name}_predictions.csv"),
        index=False
    )

    result = {
        "model": model_name,
        "accuracy": float(accuracy),
        "correct": int(np.sum(y_true == y_pred)),
        "incorrect": int(np.sum(y_true != y_pred)),
        "precision_macro": float(report["macro avg"]["precision"]),
        "recall_macro": float(report["macro avg"]["recall"]),
        "f1_macro": float(report["macro avg"]["f1-score"]),
        "f1_weighted": float(report["weighted avg"]["f1-score"])
    }

    print("\nRESULTS")
    print(json.dumps(result, indent=4))

    del model, predictions, probabilities, prediction_df
    gc.collect()

    return result

results = []

for model_name in MODEL_NAMES:
    try:
        results.append(evaluate_model(model_name))
    except Exception as e:
        print("\nFAILED:", model_name)
        print("Error:", repr(e))

if results:
    summary = pd.DataFrame(results)
    summary = summary.sort_values(
        by="f1_macro",
        ascending=False
    )

    summary.to_csv(
        os.path.join(OUTPUT_DIR, "model_comparison.csv"),
        index=False
    )

    print("\n" + "=" * 65)
    print("FINAL MODEL COMPARISON")
    print(summary.to_string(index=False))

    print("\nEvaluation files saved to:")
    print(OUTPUT_DIR)
else:
    print("No model was evaluated successfully.")

print("\nEvaluation completed.")
