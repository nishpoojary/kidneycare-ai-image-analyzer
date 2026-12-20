import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.image_validation.validator import MAX_FILE_SIZE, validate_kidney_ct


def create_axial_ct(size=300, noise=12):
    y, x = np.ogrid[:size, :size]
    body = (
        ((x - size / 2) / (size * 0.39)) ** 2
        + ((y - size / 2) / (size * 0.43)) ** 2
        <= 1
    )
    image = np.zeros((size, size), dtype=np.uint8)
    rng = np.random.default_rng(42)
    texture = np.clip(
        rng.normal(100, noise, (size, size)),
        0,
        220
    ).astype(np.uint8)
    image[body] = texture[body]
    return image


def create_coronal_ct(size=300, noise=12):
    y, x = np.ogrid[:size, :size]
    body = (
        ((x - size / 2) / (size * 0.35)) ** 2
        + ((y - size / 2) / (size * 0.57)) ** 2
        <= 1
    )
    image = np.zeros((size, size), dtype=np.uint8)
    rng = np.random.default_rng(24)
    texture = np.clip(
        rng.normal(100, noise, (size, size)),
        0,
        220
    ).astype(np.uint8)
    image[body] = texture[body]
    return image


def create_cropped_axial_ct(size=300, noise=12):
    y, x = np.ogrid[:size, :size]
    body = (
        ((x - size / 2) / (size * 0.55)) ** 2
        + ((y - size / 2) / (size * 0.39)) ** 2
        <= 1
    )
    image = np.zeros((size, size), dtype=np.uint8)
    rng = np.random.default_rng(16)
    texture = np.clip(
        rng.normal(100, noise, (size, size)),
        0,
        220
    ).astype(np.uint8)
    image[body] = texture[body]
    return image


def save_image(path, image):
    Image.fromarray(image).save(path)
    return path


def test_accepts_plausible_axial_ct_and_returns_report(tmp_path):
    path = save_image(tmp_path / "axial.png", create_axial_ct())

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is True
    assert result["decision"] == "accept"
    assert result["stage"] == "complete"
    assert result["anatomical_suitability"]["status"] == "plausible_body_outline"
    assert result["anatomical_suitability"]["kidney_anatomy_verified"] is False
    assert "metrics" in result


def test_accepts_coronal_ct_body_outline_touching_image_edges(tmp_path):
    path = save_image(tmp_path / "coronal.png", create_coronal_ct())

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is True
    assert result["decision"] == "accept"
    assert result["anatomical_suitability"]["status"] == "plausible_body_outline"


def test_accepts_axial_ct_outline_cropped_at_horizontal_edges(tmp_path):
    path = save_image(tmp_path / "cropped-axial.png", create_cropped_axial_ct())

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is True
    assert result["decision"] == "accept"
    assert result["anatomical_suitability"]["status"] == "plausible_body_outline"


def test_rejects_body_outline_filling_entire_frame(tmp_path):
    size = 300
    y, x = np.ogrid[:size, :size]
    body = (
        ((x - size / 2) / (size * 0.53)) ** 2
        + ((y - size / 2) / (size * 0.53)) ** 2
        <= 1
    )
    image = np.zeros((size, size), dtype=np.uint8)
    rng = np.random.default_rng(39)
    texture = np.clip(
        rng.normal(100, 12, (size, size)),
        0,
        220
    ).astype(np.uint8)
    image[body] = texture[body]
    path = save_image(tmp_path / "full-frame.png", image)

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["stage"] == "anatomical_suitability"
    assert result["code"] == "body_outline_not_detected"


def test_rejects_colored_application_screenshot(tmp_path):
    image = Image.new("RGB", (882, 669), (28, 28, 28))
    draw = ImageDraw.Draw(image)
    for y in range(30, 620, 36):
        draw.rectangle((25, y, 790, y + 11), fill=(90, 130, 195))
        draw.rectangle((45, y + 16, 720, y + 20), fill=(72, 112, 165))
    path = tmp_path / "colored-ui.png"
    image.save(path)

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["stage"] == "image_characteristics"
    assert result["code"] == "excessive_color"


def test_rejects_qr_code_as_anatomically_unsuitable(tmp_path):
    qr = cv2.QRCodeEncoder_create().encode("Not a kidney CT")
    qr = cv2.resize(qr, (348, 348), interpolation=cv2.INTER_NEAREST)
    path = save_image(
        tmp_path / "qr.png",
        np.pad(qr, 24, constant_values=255)
    )

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["stage"] == "anatomical_suitability"
    assert result["code"] in {"qr_code_detected", "binary_pattern_detected"}


def test_rejects_blank_image_for_insufficient_tonal_detail(tmp_path):
    path = save_image(
        tmp_path / "blank.png",
        np.full((300, 300), 128, dtype=np.uint8)
    )

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["code"] == "insufficient_tonal_detail"


def test_rejects_dark_text_screenshot_without_body_outline(tmp_path):
    image = Image.new("L", (882, 669), 24)
    draw = ImageDraw.Draw(image)
    draw.rectangle((8, 8, 873, 84), fill=38)
    draw.rectangle((18, 110, 620, 123), fill=95)
    draw.rectangle((18, 145, 790, 158), fill=72)
    draw.rectangle((55, 205, 710, 218), fill=84)
    draw.rectangle((55, 244, 820, 257), fill=110)
    draw.rectangle((55, 290, 760, 303), fill=90)
    draw.rectangle((20, 380, 860, 580), fill=34)
    path = tmp_path / "dark-text-screen.png"
    image.save(path)

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["decision"] == "reject"
    assert result["stage"] == "anatomical_suitability"
    assert result["code"] == "body_outline_not_detected"


def test_rejects_significant_color_content(tmp_path):
    gradient = np.tile(np.arange(300, dtype=np.uint8), (300, 1))
    rgb = np.stack((gradient, np.flip(gradient, axis=1), np.zeros_like(gradient)), axis=-1)
    path = save_image(tmp_path / "color.png", rgb)

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["code"] == "excessive_color"


def test_rejects_camera_photo_metadata(tmp_path):
    image = Image.new("RGB", (300, 300), (80, 110, 140))
    exif = Image.Exif()
    exif[271] = "Example Camera"
    exif[272] = "Example Model"
    path = tmp_path / "camera-photo.jpg"
    image.save(path, exif=exif)

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["stage"] == "image_characteristics"
    assert result["code"] == "camera_photo_metadata"
    assert set(result["detected_fields"]) == {"Make", "Model"}


@pytest.mark.parametrize(
    ("level", "expected_code"),
    [(8, "underexposed"), (255, "overexposed")]
)
def test_rejects_extreme_brightness(tmp_path, level, expected_code):
    if level == 8:
        image = np.zeros((300, 300), dtype=np.uint8)
        body = create_axial_ct(noise=0) > 0
        image[body] = level
    else:
        image = np.full((300, 300), level, dtype=np.uint8)

    path = save_image(tmp_path / f"brightness-{level}.png", image)

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["code"] == expected_code


def test_rejects_severely_noisy_image(tmp_path):
    path = save_image(
        tmp_path / "noisy.png",
        create_axial_ct(noise=80)
    )

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["code"] == "excessive_noise"


def test_rejects_extension_signature_mismatch(tmp_path):
    path = save_image(tmp_path / "image.png", create_axial_ct())
    mismatched_path = tmp_path / "image.jpg"
    mismatched_path.write_bytes(path.read_bytes())

    result = validate_kidney_ct(str(mismatched_path))

    assert result["is_valid"] is False
    assert result["code"] == "invalid_signature"


def test_rejects_small_image(tmp_path):
    path = save_image(
        tmp_path / "small.png",
        np.full((180, 180), 80, dtype=np.uint8)
    )

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["code"] == "resolution_too_small"


def test_rejects_file_over_size_limit(tmp_path):
    path = tmp_path / "oversized.jpg"
    with path.open("wb") as file:
        file.truncate(MAX_FILE_SIZE + 1)

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["code"] == "file_too_large"


def test_rejects_corrupted_image(tmp_path):
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"\xff\xd8\xff" + b"broken")

    result = validate_kidney_ct(str(path))

    assert result["is_valid"] is False
    assert result["code"] == "decode_failed"
