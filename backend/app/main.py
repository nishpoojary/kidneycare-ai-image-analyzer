
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.prediction import router as prediction_router
from app.api.ocr import router as ocr_router
from app.api.auth import router as auth_router
from app.api.history import router as history_router

from app.database.connection import Base, engine
from app.database import models


UPLOAD_DIR = Path("D:/KidneyCareAI/uploads/images")
GRADCAM_DIR = Path("D:/KidneyCareAI/generated_reports/gradcam")

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
GRADCAM_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="KidneyCare AI",
    description="AI-Based Kidney CT Analysis and Medical Decision Support System",
    version="1.0.0",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOAD_DIR)),
    name="uploads"
)

app.mount(
    "/gradcam",
    StaticFiles(directory=str(GRADCAM_DIR)),
    name="gradcam"
)


app.include_router(prediction_router)
app.include_router(ocr_router)
app.include_router(auth_router)
app.include_router(history_router)


@app.get("/")
def home():
    return {
        "message": "KidneyCare AI API is running",
        "status": "success"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}
