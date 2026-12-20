from pathlib import Path

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError


MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
MAX_IMAGE_DIMENSION = 8192
MIN_WIDTH = 224
MIN_HEIGHT = 224
ANALYSIS_SIZE = 512


def _result(is_valid: bool, reason: str, stage: str, code: str, **details):
    return {
        "is_valid": is_valid,
        "decision": "accept" if is_valid else "reject",
        "stage": stage,
        "code": code,
        "reason": reason,
        **details
    }


def _has_qr_finder_patterns(grayscale: np.ndarray) -> bool:
    _, binary = cv2.threshold(
        grayscale,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    contours, hierarchy = cv2.findContours(
        binary,
        cv2.RETR_TREE,
        cv2.CHAIN_APPROX_SIMPLE
    )

    if hierarchy is None:
        return False

    hierarchy = hierarchy[0]
    min_dimension = min(grayscale.shape)
    patterns = []

    for index, contour in enumerate(contours):
        x, y, outer_width, outer_height = cv2.boundingRect(contour)
        if (
            min(outer_width, outer_height) < min_dimension * 0.06
            or max(outer_width, outer_height) > min_dimension * 0.35
            or abs(outer_width - outer_height) > max(outer_width, outer_height) * 0.18
        ):
            continue

        child = int(hierarchy[index][2])
        if child < 0:
            continue

        grandchild = int(hierarchy[child][2])
        if grandchild < 0:
            continue

        outer_center = (x + outer_width / 2, y + outer_height / 2)
        valid_rings = True

        for nested_index, min_ratio, max_ratio in (
            (child, 0.55, 0.85),
            (grandchild, 0.28, 0.58)
        ):
            nested_x, nested_y, nested_width, nested_height = cv2.boundingRect(
                contours[nested_index]
            )
            size_ratio = nested_width / outer_width
            nested_center = (
                nested_x + nested_width / 2,
                nested_y + nested_height / 2
            )

            if (
                not min_ratio <= size_ratio <= max_ratio
                or abs(nested_width - nested_height) > max(nested_width, nested_height) * 0.2
                or abs(nested_center[0] - outer_center[0]) > outer_width * 0.12
                or abs(nested_center[1] - outer_center[1]) > outer_height * 0.12
            ):
                valid_rings = False
                break

        if valid_rings:
            patterns.append((outer_center[0], outer_center[1], outer_width))

    for index, first in enumerate(patterns):
        for second in patterns[index + 1:]:
            size = max(first[2], second[2])
            similar_size = min(first[2], second[2]) >= size * 0.7
            dx = abs(first[0] - second[0])
            dy = abs(first[1] - second[1])
            aligned_pair = (
                (dx >= size * 2.5 and dy <= size * 0.5)
                or (dy >= size * 2.5 and dx <= size * 0.5)
            )

            if similar_size and aligned_pair:
                return True

    return False


def _find_body_outline(grayscale: np.ndarray) -> dict:
    height, width = grayscale.shape
    blur_size = max(5, (min(height, width) // 40) | 1)
    smoothed = cv2.GaussianBlur(grayscale, (blur_size, blur_size), 0)
    structure = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (max(9, blur_size * 2 + 1), max(9, blur_size * 2 + 1))
    )
    best_candidate = None

    for bright_body in (True, False):
        if bright_body:
            threshold = max(10, int(np.percentile(smoothed, 10)))
            mask = (smoothed > threshold).astype(np.uint8)
        else:
            threshold = min(245, int(np.percentile(smoothed, 90)))
            mask = (smoothed < threshold).astype(np.uint8)

        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, structure)
        count, _, stats, centroids = cv2.connectedComponentsWithStats(
            mask,
            connectivity=8
        )

        for label in range(1, count):
            x, y, box_width, box_height, area = stats[label]
            area_fraction = area / float(width * height)
            aspect_ratio = box_width / max(box_height, 1)
            center_x, center_y = centroids[label]
            center_offset = max(
                abs(center_x - width / 2) / width,
                abs(center_y - height / 2) / height
            )
            box_fraction = (box_width * box_height) / float(width * height)
            fill_ratio = area / max(box_width * box_height, 1)

            candidate = {
                "area_fraction": float(round(area_fraction, 4)),
                "bounding_box_fraction": float(round(box_fraction, 4)),
                "aspect_ratio": float(round(aspect_ratio, 4)),
                "center_offset": float(round(center_offset, 4)),
                "fill_ratio": float(round(fill_ratio, 4)),
                "polarity": "bright" if bright_body else "dark"
            }

            plausible_outline = (
                0.12 <= area_fraction <= 0.82
                and 0.35 <= box_width / width <= 1.0
                and 0.35 <= box_height / height <= 1.0
                and box_fraction <= 0.9
                and 0.68 <= aspect_ratio <= 1.48
                and center_offset <= 0.16
                and fill_ratio >= 0.58
            )

            if plausible_outline and (
                best_candidate is None
                or area_fraction > best_candidate["area_fraction"]
            ):
                best_candidate = candidate

    return best_candidate or {"status": "not_detected"}


def _image_metrics(grayscale: np.ndarray, rgb: np.ndarray) -> dict:
    channel_values = rgb.astype(np.int16)
    color_difference = float(np.mean(
        np.abs(channel_values[:, :, 0] - channel_values[:, :, 1])
        + np.abs(channel_values[:, :, 1] - channel_values[:, :, 2])
        + np.abs(channel_values[:, :, 0] - channel_values[:, :, 2])
    ))

    percentiles = np.percentile(grayscale, [1, 5, 50, 95, 99])
    histogram = np.histogram(grayscale, bins=32, range=(0, 256))[0]
    probabilities = histogram[histogram > 0] / histogram.sum()
    entropy = float(-np.sum(probabilities * np.log2(probabilities)))
    smoothed = cv2.GaussianBlur(grayscale, (3, 3), 0)
    noise = float(np.std(grayscale.astype(np.float32) - smoothed))
    edge_density = float(
        np.count_nonzero(cv2.Canny(grayscale, 50, 150)) / grayscale.size
    )

    return {
        "color_difference": round(color_difference, 3),
        "brightness_percentiles": {
            "p1": round(float(percentiles[0]), 2),
            "p5": round(float(percentiles[1]), 2),
            "p50": round(float(percentiles[2]), 2),
            "p95": round(float(percentiles[3]), 2),
            "p99": round(float(percentiles[4]), 2)
        },
        "robust_contrast": round(float(percentiles[4] - percentiles[0]), 2),
        "histogram_entropy_bits": round(entropy, 3),
        "high_frequency_noise": round(noise, 3),
        "edge_density": round(edge_density, 4)
    }


def _camera_metadata_fields(image: Image.Image) -> list[str]:
    camera_tags = {
        271: "Make",
        272: "Model",
        33434: "ExposureTime",
        33437: "FNumber",
        34855: "ISOSpeedRatings",
        36867: "DateTimeOriginal",
        42036: "LensModel"
    }
    exif = image.getexif()
    fields = [
        name
        for tag_id, name in camera_tags.items()
        if exif.get(tag_id)
    ]

    try:
        nested_exif = exif.get_ifd(34665)
    except (AttributeError, KeyError, TypeError, ValueError):
        nested_exif = {}

    fields.extend(
        name
        for tag_id, name in camera_tags.items()
        if nested_exif.get(tag_id) and name not in fields
    )
    return fields


def validate_kidney_ct(image_path: str) -> dict:
    path = Path(image_path)

    if not path.is_file():
        return _result(
            False,
            "The uploaded image file could not be found.",
            "file",
            "missing_file"
        )

    file_size = path.stat().st_size
    if file_size == 0:
        return _result(False, "The uploaded image is empty.", "file", "empty_file")

    if file_size > MAX_FILE_SIZE:
        return _result(
            False,
            "The uploaded image is larger than 10 MB.",
            "file",
            "file_too_large",
            file_size=file_size
        )

    extension = path.suffix.lower()
    with path.open("rb") as file:
        signature = file.read(16)

    is_jpeg = signature.startswith(b"\xff\xd8\xff")
    is_png = signature.startswith(b"\x89PNG\r\n\x1a\n")
    if not ((extension in {".jpg", ".jpeg"} and is_jpeg) or (extension == ".png" and is_png)):
        return _result(
            False,
            "File extension and content signature must match a valid JPG, JPEG or PNG image.",
            "file",
            "invalid_signature"
        )

    try:
        with Image.open(path) as image:
            image_format = image.format
            width, height = image.size
            frame_count = getattr(image, "n_frames", 1)

            if image_format not in {"JPEG", "PNG"}:
                return _result(
                    False,
                    "Only single-frame JPG, JPEG or PNG images are supported.",
                    "file",
                    "unsupported_image_format",
                    detected_format=image_format
                )

            if frame_count != 1:
                return _result(
                    False,
                    "Animated or multi-frame images are not supported.",
                    "file",
                    "multiple_frames",
                    frame_count=frame_count
                )

            if width < MIN_WIDTH or height < MIN_HEIGHT:
                return _result(
                    False,
                    "Image resolution must be at least 224 by 224 pixels.",
                    "image_quality",
                    "resolution_too_small",
                    width=width,
                    height=height
                )

            if max(width, height) > MAX_IMAGE_DIMENSION or width * height > MAX_IMAGE_PIXELS:
                return _result(
                    False,
                    "Image dimensions exceed the safe processing limit.",
                    "file",
                    "image_dimensions_too_large",
                    width=width,
                    height=height,
                    pixel_count=width * height
                )

            image.verify()

        with Image.open(path) as image:
            camera_fields = _camera_metadata_fields(image)
            if camera_fields:
                return _result(
                    False,
                    "Camera-capture metadata was found; direct photographs are not accepted as CT images.",
                    "image_characteristics",
                    "camera_photo_metadata",
                    width=width,
                    height=height,
                    detected_fields=camera_fields
                )

            grayscale_image = image.convert("L")
            rgb_image = image.convert("RGB")
            grayscale_image.thumbnail(
                (ANALYSIS_SIZE, ANALYSIS_SIZE),
                Image.Resampling.LANCZOS
            )
            rgb_image.thumbnail(
                (ANALYSIS_SIZE, ANALYSIS_SIZE),
                Image.Resampling.LANCZOS
            )
            grayscale = np.asarray(grayscale_image, dtype=np.uint8)
            rgb = np.asarray(rgb_image, dtype=np.uint8)

        metrics = _image_metrics(grayscale, rgb)

        if metrics["color_difference"] > 8:
            return _result(
                False,
                "Image contains significant color content; grayscale CT-like images are expected.",
                "image_characteristics",
                "excessive_color",
                width=width,
                height=height,
                metrics=metrics
            )



        brightness = metrics["brightness_percentiles"]
        if brightness["p99"] < 18:
            return _result(
                False,
                "Image is severely underexposed based on its intensity distribution.",
                "image_quality",
                "underexposed",
                width=width,
                height=height,
                metrics=metrics
            )

        if _has_qr_finder_patterns(grayscale):
            return _result(
                False,
                "The image contains QR-code-like finder patterns, not a CT image.",
                "anatomical_suitability",
                "qr_code_detected",
                width=width,
                height=height,
                metrics=metrics
            )

        if (
            metrics["histogram_entropy_bits"] < 1.5
            and metrics["edge_density"] > 0.01
            and metrics["robust_contrast"] > 100
        ):
            return _result(
                False,
                "The image contains a high-contrast binary pattern with little CT-like tonal detail.",
                "anatomical_suitability",
                "binary_pattern_detected",
                width=width,
                height=height,
                metrics=metrics
            )

        if brightness["p1"] > 238:
            return _result(
                False,
                "Image is severely overexposed based on its intensity distribution.",
                "image_quality",
                "overexposed",
                width=width,
                height=height,
                metrics=metrics
            )

        if metrics["robust_contrast"] < 20 or metrics["histogram_entropy_bits"] < 1.5:
            return _result(
                False,
                "Image has insufficient tonal variation or detail.",
                "image_quality",
                "insufficient_tonal_detail",
                width=width,
                height=height,
                metrics=metrics
            )

        if metrics["high_frequency_noise"] > 35:
            return _result(
                False,
                "Image appears severely noisy or degraded.",
                "image_quality",
                "excessive_noise",
                width=width,
                height=height,
                metrics=metrics
            )

        body_outline = _find_body_outline(grayscale)
        if body_outline.get("status") == "not_detected":
            return _result(
                False,
                "No plausible centered body outline was detected; the image is rejected as unsuitable for CT classification.",
                "anatomical_suitability",
                "body_outline_not_detected",
                width=width,
                height=height,
                metrics=metrics,
                anatomical_suitability=body_outline
            )

        return _result(
            True,
            "Image passed technical checks and has a plausible body outline. Kidney anatomy is not verified.",
            "complete",
            "screened_with_limits",
            width=width,
            height=height,
            metrics=metrics,
            anatomical_suitability={
                **body_outline,
                "status": "plausible_body_outline",
                "kidney_anatomy_verified": False
            }
        )

    except (
        Image.DecompressionBombError,
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
        cv2.error
    ):
        return _result(
            False,
            "The uploaded file is corrupted or could not be decoded as an image.",
            "file",
            "decode_failed"
        )
