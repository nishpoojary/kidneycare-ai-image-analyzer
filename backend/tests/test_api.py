import io
import pytest
import numpy as np
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.main import app
import app.api.prediction as prediction_api
import app.api.ocr as ocr_api
from app.api.auth import create_access_token
from app.database.connection import Base, get_db
from app.database.models import User


client = TestClient(app)
TEST_USER_ID = 1
AUTH_HEADERS = {
    "Authorization": f"Bearer {create_access_token(TEST_USER_ID)}"
}


def create_axial_ct_image():
    size = 300
    y, x = np.ogrid[:size, :size]
    body = (
        ((x - size / 2) / (size * 0.39)) ** 2
        + ((y - size / 2) / (size * 0.43)) ** 2
        <= 1
    )
    image = np.zeros((size, size), dtype=np.uint8)
    rng = np.random.default_rng(42)
    texture = np.clip(
        rng.normal(100, 12, (size, size)),
        25,
        180
    ).astype(np.uint8)
    image[body] = texture[body]
    output = io.BytesIO()
    Image.fromarray(image).save(output, format="PNG")
    return output.getvalue()


@pytest.fixture(scope="module", autouse=True)
def configure_test_database():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)

    with Session(engine) as db:
        db.add(User(
            id=TEST_USER_ID,
            full_name="Test User",
            email="test@example.com",
            hashed_password="not-used-in-api-tests",
            is_active=True
        ))
        db.commit()

    def override_get_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "success"


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_prediction_rejects_unsupported_file():
    response = client.post(
        "/api/predict",
        files={"file": ("document.pdf", b"test", "application/pdf")},
        headers=AUTH_HEADERS
    )

    assert response.status_code == 400
    assert "Only JPG, JPEG and PNG" in response.json()["detail"]


def test_prediction_rejects_corrupt_image(monkeypatch, tmp_path):
    monkeypatch.setattr(prediction_api, "UPLOAD_DIR", tmp_path)

    response = client.post(
        "/api/predict",
        files={"file": ("scan.jpg", b"not-an-image", "image/jpeg")},
        headers=AUTH_HEADERS
    )

    assert response.status_code == 422
    assert response.json()["detail"]["validation"]["stage"] == "file"
    assert response.json()["detail"]["validation"]["code"] == "invalid_signature"


def test_prediction_success_with_mocked_services(monkeypatch, tmp_path):

    monkeypatch.setattr(
        prediction_api,
        "UPLOAD_DIR",
        tmp_path
    )

    monkeypatch.setattr(
        prediction_api,
        "predict_kidney_ct",
        lambda path: {
            "prediction": "normal",
            "confidence": 95.0,
            "class_probabilities": {
                "normal": 95.0,
                "cyst": 2.0,
                "stone": 2.0,
                "tumor": 1.0
            }
        }
    )

    monkeypatch.setattr(
        prediction_api,
        "generate_gradcam",
        lambda path: {
            "gradcam_layer": "top_conv",
            "overlay_path": str(tmp_path / "overlay.png"),
            "heatmap_path": str(tmp_path / "heatmap.png"),
            "highlighted_region_path": str(tmp_path / "highlighted.png")
        }
    )

    class FakeRAG:
        def generate_context(self, prediction, confidence, top_k):
            return {
                "information_available": True,
                "medical_information": [
                    {"content": "Test kidney information"}
                ],
                "sources": [
                    {"title": "Test source"}
                ],
                "retrieved_passage_count": 1
            }

    monkeypatch.setattr(
        prediction_api,
        "get_rag_service",
        lambda: FakeRAG()
    )

    response = client.post(
        "/api/predict",
        files={"file": ("kidney.png", create_axial_ct_image(), "image/png")},
        headers=AUTH_HEADERS
    )

    assert response.status_code == 200

    data = response.json()

    assert data["prediction"] == "normal"
    assert data["confidence"] == 95.0
    assert data["rag_information"]["information_available"] is True
    assert data["rag_information"]["retrieved_passage_count"] == 1
    assert data["original_image_url"].startswith("/uploads/")
    assert data["gradcam_overlay_url"].startswith("/gradcam/")
    assert data["input_validation"]["decision"] == "accept"
    assert data["input_validation"]["anatomical_suitability"][
        "kidney_anatomy_verified"
    ] is False


def test_ocr_rejects_unsupported_file():
    response = client.post(
        "/api/ocr/extract",
        files={"file": ("document.docx", b"test", "application/octet-stream")},
        headers=AUTH_HEADERS
    )

    assert response.status_code == 400
    assert "Only PDF, JPG, JPEG and PNG" in response.json()["detail"]


def test_ocr_rejects_empty_file():
    response = client.post(
        "/api/ocr/extract",
        files={"file": ("empty.pdf", b"", "application/pdf")},
        headers=AUTH_HEADERS
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded file is empty."


def test_ocr_success_with_mocked_extraction(monkeypatch):

    monkeypatch.setattr(
        ocr_api,
        "extract_document_text",
        lambda file_bytes, extension: {
            "total_pages": 1,
            "extraction_method": "PDF_TEXT",
            "pages": [
                {
                    "page_number": 1,
                    "method": "PDF_TEXT",
                    "text": "Test kidney report"
                }
            ],
            "extracted_text": "Test kidney report"
        }
    )

    response = client.post(
        "/api/ocr/extract",
        files={"file": ("report.pdf", b"fake-pdf-data", "application/pdf")},
        headers=AUTH_HEADERS
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["filename"] == "report.pdf"
    assert data["file_type"] == "PDF"
    assert data["extracted_text"] == "Test kidney report"


def test_report_rejects_missing_original_image():
    response = client.post(
        "/api/report",
        json={},
        headers=AUTH_HEADERS
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Scan record ID is required."