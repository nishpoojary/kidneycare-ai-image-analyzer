from pathlib import Path
import os
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE, encoding="utf-8-sig")

DATABASE_URL = os.getenv("DATABASE_URL", "")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

if not DATABASE_URL or "YOUR_POSTGRES_PASSWORD" in DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing or contains a placeholder.")

if not JWT_SECRET_KEY or "REPLACE_WITH_A_RANDOM_SECRET" in JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing or contains a placeholder.")

if len(JWT_SECRET_KEY) < 32:
    raise RuntimeError("JWT_SECRET_KEY must contain at least 32 characters.")
