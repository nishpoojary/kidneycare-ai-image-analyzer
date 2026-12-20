import numpy as np
from PIL import Image

from app.services.model_service import classifier, classifier_config


def preprocess_image(image_path):
    with Image.open(image_path) as image:
        image = image.convert("RGB")
        image = image.resize((224, 224))
        image_array = np.asarray(image, dtype=np.float32)

    return np.expand_dims(image_array, axis=0)


def predict_kidney_ct(image_path):
    image = preprocess_image(image_path)
    probabilities = classifier.predict(image, verbose=0)[0]
    classes = classifier_config["class_mapping"]

    predicted_index = int(np.argmax(probabilities))
    predicted_class = next(
        name for name, index in classes.items()
        if index == predicted_index
    )

    return {
        "prediction": predicted_class,
        "confidence": round(float(probabilities[predicted_index]) * 100, 2),
        "class_probabilities": {
            name: round(float(probabilities[index]) * 100, 2)
            for name, index in classes.items()
        },
        "validation_performed": False,
        "disclaimer": "AI-generated research result; not a medical diagnosis."
    }
