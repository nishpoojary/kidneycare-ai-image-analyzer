
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.database.connection import get_db
from app.database.models import User, ScanRecord, OCRRecord


router = APIRouter(
    prefix="/api/history",
    tags=["User History"]
)


@router.get("/scans")
def get_scan_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    records = (
        db.query(ScanRecord)
        .filter(ScanRecord.user_id == current_user.id)
        .order_by(ScanRecord.created_at.desc())
        .all()
    )

    return {
        "total": len(records),
        "records": [
            {
                "scan_id": record.id,
                "filename": record.original_filename,
                "prediction": record.prediction,
                "confidence": record.confidence,
                "created_at": record.created_at.isoformat(),
                "report_available": bool(
                    record.report_path
                    and Path(record.report_path).is_file()
                )
            }
            for record in records
        ]
    }


@router.get("/ocr")
def get_ocr_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    records = (
        db.query(OCRRecord)
        .filter(OCRRecord.user_id == current_user.id)
        .order_by(OCRRecord.created_at.desc())
        .all()
    )

    return {
        "total": len(records),
        "records": [
            {
                "ocr_record_id": record.id,
                "filename": record.original_filename,
                "file_type": record.file_type,
                "total_pages": record.total_pages,
                "extraction_method": record.extraction_method,
                "created_at": record.created_at.isoformat()
            }
            for record in records
        ]
    }


@router.get("/scans/{scan_id}")
def get_scan_details(
    scan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    record = (
        db.query(ScanRecord)
        .filter(
            ScanRecord.id == scan_id,
            ScanRecord.user_id == current_user.id
        )
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="Scan record not found."
        )

    return {
        "scan_id": record.id,
        "filename": record.original_filename,
        "prediction": record.prediction,
        "confidence": record.confidence,
        "class_probabilities": record.class_probabilities,
        "gradcam_layer": record.gradcam_layer,
        "explanation": record.explanation,
        "rag_information": record.rag_information,
        "created_at": record.created_at.isoformat(),
        "report_available": bool(
            record.report_path
            and Path(record.report_path).is_file()
        )
    }


@router.get("/scans/{scan_id}/report")
def download_saved_report(
    scan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    record = (
        db.query(ScanRecord)
        .filter(
            ScanRecord.id == scan_id,
            ScanRecord.user_id == current_user.id
        )
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="Scan record not found."
        )

    if not record.report_path:
        raise HTTPException(
            status_code=404,
            detail="No report is available for this scan."
        )

    report_path = Path(record.report_path)

    if not report_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Saved report file was not found."
        )

    return FileResponse(
        path=str(report_path),
        media_type="application/pdf",
        filename=f"KidneyCare_Report_{record.id}.pdf"
    )


@router.get("/ocr/{ocr_record_id}")
def get_ocr_details(
    ocr_record_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    record = (
        db.query(OCRRecord)
        .filter(
            OCRRecord.id == ocr_record_id,
            OCRRecord.user_id == current_user.id
        )
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="OCR record not found."
        )

    return {
        "ocr_record_id": record.id,
        "filename": record.original_filename,
        "file_type": record.file_type,
        "total_pages": record.total_pages,
        "extraction_method": record.extraction_method,
        "extracted_text": record.extracted_text,
        "pages": record.pages,
        "created_at": record.created_at.isoformat()
    }


@router.delete("/scans/{scan_id}")
def delete_scan_history(
    scan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    record = (
        db.query(ScanRecord)
        .filter(
            ScanRecord.id == scan_id,
            ScanRecord.user_id == current_user.id
        )
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="Scan record not found."
        )

    paths = [
        record.original_image_path,
        record.gradcam_overlay_path,
        record.heatmap_path,
        record.highlighted_region_path,
        record.report_path
    ]

    db.delete(record)
    db.commit()

    storage_roots = [
        Path("D:/KidneyCareAI/uploads/images").resolve(),
        Path("D:/KidneyCareAI/gradcam").resolve(),
        Path("D:/KidneyCareAI/reports").resolve()
    ]

    for file_path in paths:
        if not file_path:
            continue

        candidate = Path(file_path).resolve()

        if any(
            candidate != root and root in candidate.parents
            for root in storage_roots
        ):
            if candidate.is_file():
                candidate.unlink()

    return {
        "status": "success",
        "message": "Scan history deleted successfully."
    }


@router.delete("/ocr/{ocr_record_id}")
def delete_ocr_history(
    ocr_record_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    record = (
        db.query(OCRRecord)
        .filter(
            OCRRecord.id == ocr_record_id,
            OCRRecord.user_id == current_user.id
        )
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="OCR record not found."
        )

    file_path = Path(record.file_path).resolve()
    storage_root = Path("D:/KidneyCareAI/storage/ocr").resolve()

    db.delete(record)
    db.commit()

    if (
        file_path != storage_root
        and storage_root in file_path.parents
        and file_path.is_file()
    ):
        file_path.unlink()

    return {
        "status": "success",
        "message": "OCR history deleted successfully."
    }
