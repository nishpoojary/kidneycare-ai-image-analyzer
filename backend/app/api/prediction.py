
from pathlib import Path
import uuid

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Body,
    Depends
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.database.connection import get_db
from app.database.models import User, ScanRecord

from app.services.report_service import generate_pdf_report
from app.services.prediction_service import predict_kidney_ct
from app.image_ai.gradcam_service import generate_gradcam
from app.image_validation.validator import MAX_FILE_SIZE, validate_kidney_ct
from app.rag.rag_service import KidneyRAGService


router = APIRouter(prefix="/api", tags=["Kidney CT Analysis"])

UPLOAD_DIR = Path("D:/KidneyCareAI/uploads/images")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}

_rag_service = None


def get_rag_service():
    global _rag_service

    if _rag_service is None:
        _rag_service = KidneyRAGService()

    return _rag_service


@router.post("/predict")
async def predict(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG and PNG images are supported."
        )

    image_path = UPLOAD_DIR / f"{uuid.uuid4().hex}{extension}"

    try:
        with image_path.open("wb") as buffer:
            total_size = 0
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break

                total_size += len(chunk)
                if total_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="The uploaded image is larger than 10 MB."
                    )

                buffer.write(chunk)

        validation = validate_kidney_ct(str(image_path))

        if not validation["is_valid"]:
            image_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "The image could not be validated as a kidney CT scan.",
                    "reason": validation["reason"],
                    "validation": validation
                }
            )

        prediction_result = predict_kidney_ct(str(image_path))
        prediction_result["validation_performed"] = True
        prediction_result["validation_scope"] = (
            "File, image-quality, QR-pattern and axial-body-outline screening. "
            "Kidney anatomy is not independently verified."
        )

        gradcam_result = generate_gradcam(str(image_path))

        try:
            rag_result = get_rag_service().generate_context(
                prediction=prediction_result["prediction"],
                confidence=float(prediction_result["confidence"]) / 100.0,
                top_k=3
            )

        except Exception:
            rag_result = {
                "information_available": False,
                "medical_information": [],
                "sources": [],
                "retrieved_passage_count": 0,
                "message": (
                    "Medical information retrieval is temporarily "
                    "unavailable. The image prediction is still available."
                )
            }

        overlay_path = Path(gradcam_result["overlay_path"])
        heatmap_path = Path(gradcam_result["heatmap_path"])
        region_path = Path(gradcam_result["highlighted_region_path"])

        explanation = (
            "AI Attention Map (Grad-CAM). Highlights image regions "
            "that influenced the model prediction; it is not "
            "a medical segmentation."
        )

        record = ScanRecord(
            user_id=current_user.id,
            original_filename=Path(file.filename or "scan").name,
            original_image_path=str(image_path),
            prediction=prediction_result["prediction"],
            confidence=prediction_result["confidence"],
            class_probabilities=prediction_result["class_probabilities"],
            gradcam_layer=gradcam_result["gradcam_layer"],
            gradcam_overlay_path=str(overlay_path),
            heatmap_path=str(heatmap_path),
            highlighted_region_path=str(region_path),
            explanation=explanation,
            rag_information=rag_result
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return {
            **prediction_result,
            "input_validation": validation,
            "scan_id": record.id,
            "original_image_url": f"/uploads/{image_path.name}",
            "gradcam_layer": gradcam_result["gradcam_layer"],
            "gradcam_overlay_url": f"/gradcam/{overlay_path.name}",
            "heatmap_url": f"/gradcam/{heatmap_path.name}",
            "highlighted_region_url": f"/gradcam/{region_path.name}",
            "explanation": explanation,
            "rag_information": rag_result
        }

    except HTTPException:
        db.rollback()
        image_path.unlink(missing_ok=True)
        raise

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"CT analysis failed: {str(error)}"
        )

    finally:
        await file.close()


@router.post("/report")
async def download_report(
    data: dict = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        scan_id = data.get("scan_id")

        if scan_id is None:
            raise HTTPException(
                status_code=400,
                detail="Scan record ID is required."
            )

        record = db.query(ScanRecord).filter(
            ScanRecord.id == scan_id,
            ScanRecord.user_id == current_user.id
        ).first()

        if record is None:
            raise HTTPException(
                status_code=404,
                detail="Scan record not found."
            )

        required_paths = [
            record.original_image_path,
            record.gradcam_overlay_path,
            record.heatmap_path,
            record.highlighted_region_path
        ]

        for stored_path in required_paths:
            if not Path(stored_path).is_file():
                raise HTTPException(
                    status_code=404,
                    detail="One or more scan files could not be found."
                )

        report_data = {
            "prediction": record.prediction,
            "confidence": record.confidence,
            "class_probabilities": record.class_probabilities,
            "gradcam_layer": record.gradcam_layer,
            "explanation": record.explanation,
            "rag_information": record.rag_information,
            "original_image_path": record.original_image_path,
            "gradcam_overlay_path": record.gradcam_overlay_path,
            "heatmap_path": record.heatmap_path,
            "highlighted_region_path": record.highlighted_region_path
        }

        pdf_path = Path(generate_pdf_report(report_data))

        if not pdf_path.is_file():
            raise HTTPException(
                status_code=500,
                detail="PDF report could not be generated."
            )

        record.report_path = str(pdf_path)
        db.commit()

        return FileResponse(
            path=str(pdf_path),
            media_type="application/pdf",
            filename=pdf_path.name
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"PDF generation failed: {str(error)}"
        )
