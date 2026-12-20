import json
import random
from pathlib import Path

import numpy as np
import tensorflow as tf
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM
from PIL import Image

SEED = 42
IMAGE_SIZE = (224, 224)

DATASET = Path(
    r"C:\Users\LENOVO\CT-KIDNEY-DATASET-Normal-Cyst-Tumor-Stone"
)

OUTPUT = Path(
    r"D:\KidneyCareAI\backend\app\image_validation\artifacts"
)

OUTPUT.mkdir(parents=True, exist_ok=True)

random.seed(SEED)
np.random.seed(SEED)
tf.random.set_seed(SEED)

CLASSES = ["Normal", "Cyst", "Stone", "Tumor"]

print("\n===== STEP 1: COLLECTING IMAGES =====")

image_paths = []
labels = []

for class_name in CLASSES:
    folder = DATASET / class_name

    files = sorted(
        list(folder.glob("*.jpg")) +
        list(folder.glob("*.jpeg")) +
        list(folder.glob("*.png"))
    )

    print(f"{class_name}: {len(files)} images")

    for path in files:
        image_paths.append(str(path))
        labels.append(class_name)

if not image_paths:
    raise RuntimeError("No images found. Check the dataset path.")

print("Total images:", len(image_paths))

print("\n===== STEP 2: SPLITTING DATA =====")

train_paths, calibration_paths = train_test_split(
    image_paths,
    test_size=0.20,
    random_state=SEED,
    stratify=labels
)

print("Training images:", len(train_paths))
print("Calibration images:", len(calibration_paths))

print("\n===== STEP 3: LOADING FEATURE EXTRACTOR =====")

base_model = tf.keras.applications.EfficientNetB0(
    weights="imagenet",
    include_top=False,
    pooling="avg",
    input_shape=(224, 224, 3)
)

base_model.trainable = False

feature_model = tf.keras.Model(
    inputs=base_model.input,
    outputs=base_model.output
)

def extract_features(paths):
    features = []

    for index, path in enumerate(paths):
        try:
            with Image.open(path) as image:
                image = image.convert("RGB")
                image = image.resize(IMAGE_SIZE)

                array = np.asarray(
                    image,
                    dtype=np.float32
                )

            batch = np.expand_dims(array, axis=0)

            feature = feature_model(
                batch,
                training=False
            ).numpy()[0]

            features.append(feature)

        except Exception as error:
            print(f"Skipping {path}: {error}")

        if (index + 1) % 100 == 0:
            print(
                f"Processed {index + 1}/{len(paths)} images"
            )

    return np.asarray(features, dtype=np.float32)

print("\n===== STEP 4: EXTRACTING TRAINING FEATURES =====")

train_features = extract_features(train_paths)

print("Training feature shape:", train_features.shape)

print("\n===== STEP 5: EXTRACTING CALIBRATION FEATURES =====")

calibration_features = extract_features(calibration_paths)

print("Calibration feature shape:", calibration_features.shape)

if len(train_features) < 100:
    raise RuntimeError("Insufficient training features.")

if len(calibration_features) < 20:
    raise RuntimeError("Insufficient calibration features.")

print("\n===== STEP 6: SCALING FEATURES =====")

scaler = StandardScaler()

train_scaled = scaler.fit_transform(train_features)
calibration_scaled = scaler.transform(calibration_features)

print("\n===== STEP 7: TRAINING ONE-CLASS SVM =====")

detector = OneClassSVM(
    kernel="rbf",
    gamma="scale",
    nu=0.05
)

detector.fit(train_scaled)

calibration_scores = detector.decision_function(
    calibration_scaled
).reshape(-1)

threshold = float(
    np.percentile(calibration_scores, 5)
)

accepted = calibration_scores >= threshold

print("\n===== CALIBRATION RESULTS =====")
print("Threshold:", threshold)
print("Calibration acceptance rate:",
      round(float(accepted.mean()) * 100, 2), "%")

print("\n===== STEP 8: SAVING ARTIFACTS =====")

import joblib

joblib.dump(
    scaler,
    OUTPUT / "feature_scaler.joblib"
)

joblib.dump(
    detector,
    OUTPUT / "kidney_anomaly_detector.joblib"
)

np.save(
    OUTPUT / "calibration_scores.npy",
    calibration_scores
)

config = {
    "image_size": list(IMAGE_SIZE),
    "feature_model": "EfficientNetB0",
    "detector": "OneClassSVM",
    "nu": 0.05,
    "threshold": threshold,
    "classes": CLASSES,
    "training_images": len(train_features),
    "calibration_images": len(calibration_features),
    "calibration_acceptance_rate": round(
        float(accepted.mean()), 4
    ),
    "external_negative_validation": False
}

with open(
    OUTPUT / "validator_config.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(config, file, indent=4)

print("\nTraining completed.")
print("Saved artifacts to:", OUTPUT)
print("\nIMPORTANT: This is an experimental anomaly detector.")
print("It has not yet been validated against non-kidney CT images.")
