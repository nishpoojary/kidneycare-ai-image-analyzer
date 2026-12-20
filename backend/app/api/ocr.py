from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends

from app.api.auth import get_current_user
from app.database.models import User

from app.ocr.ocr_service import extract_document_text


router = APIRouter(
    prefix="/api/ocr",
    tags=["Medical Report OCR"]
)

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_FILE_SIZE = 15 * 1024 * 1024


@router.post("/extract")
async def extract_report(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, JPG, JPEG and PNG files are supported."
        )

    try:
        file_bytes = await file.read()

        if not file_bytes:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty."
            )

        if len(file_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size must not exceed 15 MB."
            )

        result = extract_document_text(
            file_bytes,
            extension
        )

        return {
            "status": "success",
            "filename": file.filename,
            "file_type": extension.replace(".", "").upper(),
            **result
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"OCR processing failed: {str(error)}"
        )

    finally:
        await file.close()
