import uuid
from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image, ImageFilter

from app.services.model_service import classifier, classifier_config


ROOT = Path(__file__).resolve().parents[3]
OUTPUT_DIR = ROOT / "generated_reports" / "gradcam"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

IMAGE_SIZE = (224, 224)
OVERLAY_ALPHA = 0.55

augmentation = classifier.get_layer("data_augmentation")
efficientnet = classifier.get_layer("efficientnetb0")
target_layer = efficientnet.get_layer("block5c_add")

feature_extractor = tf.keras.Model(
    inputs=efficientnet.input,
    outputs=[target_layer.output, efficientnet.output]
)


def preprocess_image(image_path):
    with Image.open(image_path) as image:
        original = image.convert("RGB")
        resized = original.resize(IMAGE_SIZE)
        image_array = np.asarray(resized, dtype=np.float32)

    return original, np.expand_dims(image_array, axis=0)


def apply_classifier_head(features):
    output = features

    for layer in classifier.layers[3:]:
        output = layer(output, training=False)

    return output


def create_heatmap(image_tensor, class_index=None):
    with tf.GradientTape() as tape:
        augmented = augmentation(image_tensor, training=False)

        conv_outputs, features = feature_extractor(
            augmented,
            training=False
        )

        predictions = apply_classifier_head(features)

        selected_index = (
            int(tf.argmax(predictions[0]).numpy())
            if class_index is None
            else class_index
        )

        class_score = predictions[:, selected_index]

    gradients = tape.gradient(class_score, conv_outputs)

    if gradients is None:
        raise RuntimeError("Grad-CAM gradients could not be calculated.")

    weights = tf.reduce_mean(gradients, axis=(1, 2))

    heatmap = tf.reduce_sum(
        conv_outputs * weights[:, tf.newaxis, tf.newaxis, :],
        axis=-1
    )

    heatmap = tf.nn.relu(heatmap[0])
    maximum = tf.reduce_max(heatmap)

    heatmap = tf.where(
        maximum > 0,
        heatmap / tf.maximum(maximum, 1e-8),
        tf.zeros_like(heatmap)
    )

    return heatmap.numpy(), predictions.numpy()[0]


def colorize_heatmap(heatmap):
    values = np.clip(heatmap, 0, 1)

    red = np.clip(1.5 - np.abs(4 * values - 3), 0, 1)
    green = np.clip(1.5 - np.abs(4 * values - 2), 0, 1)
    blue = np.clip(1.5 - np.abs(4 * values - 1), 0, 1)

    colored = np.stack([red, green, blue], axis=-1)

    return (colored * 255).astype(np.uint8)


def generate_gradcam(image_path, class_index=None):
    original, image_tensor = preprocess_image(image_path)

    heatmap, probabilities = create_heatmap(
        image_tensor,
        class_index
    )

    predicted_index = int(np.argmax(probabilities))
    classes = classifier_config["class_mapping"]

    predicted_class = next(
        name for name, index in classes.items()
        if index == predicted_index
    )

    heatmap_image = Image.fromarray(
        np.uint8(np.clip(heatmap, 0, 1) * 255)
    ).resize(original.size, Image.Resampling.BILINEAR)

    heatmap_array = np.asarray(
        heatmap_image,
        dtype=np.float32
    ) / 255.0

    colored_heatmap = Image.fromarray(
        colorize_heatmap(heatmap_array)
    )

    overlay = Image.blend(
        original,
        colored_heatmap,
        OVERLAY_ALPHA
    )

    positive_values = heatmap_array[heatmap_array > 0]

    if positive_values.size:
        threshold = max(
            0.45,
            float(np.percentile(positive_values, 75))
        )
    else:
        threshold = 1.0

    binary_mask = (
        (heatmap_array >= threshold).astype(np.uint8) * 255
    )

    mask_image = Image.fromarray(binary_mask)

    dilated = np.asarray(
        mask_image.filter(ImageFilter.MaxFilter(9))
    ) > 0

    eroded = np.asarray(
        mask_image.filter(ImageFilter.MinFilter(9))
    ) > 0

    boundary = dilated & ~eroded

    overlay_array = np.asarray(overlay).copy()
    overlay_array[boundary] = [255, 255, 0]

    outlined_overlay = Image.fromarray(overlay_array)

    filename = uuid.uuid4().hex

    overlay_path = OUTPUT_DIR / f"{filename}_gradcam.png"
    heatmap_path = OUTPUT_DIR / f"{filename}_heatmap.png"
    mask_path = OUTPUT_DIR / f"{filename}_region.png"

    outlined_overlay.save(overlay_path)
    colored_heatmap.save(heatmap_path)
    mask_image.save(mask_path)

    return {
        "prediction": predicted_class,
        "confidence": round(
            float(probabilities[predicted_index]) * 100, 2
        ),
        "class_probabilities": {
            name: round(float(probabilities[index]) * 100, 2)
            for name, index in classes.items()
        },
        "gradcam_layer": target_layer.name,
        "overlay_path": str(overlay_path),
        "heatmap_path": str(heatmap_path),
        "highlighted_region_path": str(mask_path)
    }
