import os
from pathlib import Path


def load_dotenv_file() -> None:
    # Support both layouts:
    # - backend/.env when the whole app lives under backend/
    # - project-root/.env for older setups
    candidate_paths = [
        Path(__file__).resolve().parent.parent / ".env",
        Path(__file__).resolve().parent.parent.parent / ".env",
    ]

    for env_path in candidate_paths:
        if not env_path.exists():
            continue

        for raw_line in env_path.read_text().splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)
        return


load_dotenv_file()


def getenv_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return default if raw is None else int(raw)


# Database
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:password@localhost:5432/aichatbot",
)

# JWT
JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-production")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

# Token lifetimes (minutes)
ACCESS_TOKEN_EXPIRE_MINUTES = getenv_int("ACCESS_TOKEN_EXPIRE_MINUTES", 60)
EMAIL_VERIFY_EXPIRE_MINUTES = getenv_int("EMAIL_VERIFY_EXPIRE_MINUTES", 60 * 24)
PASSWORD_RESET_EXPIRE_MINUTES = getenv_int("PASSWORD_RESET_EXPIRE_MINUTES", 30)

# Password hashing
PASSWORD_PBKDF2_ITERATIONS = getenv_int("PASSWORD_PBKDF2_ITERATIONS", 100000)

# Email / SMTP
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = getenv_int("SMTP_PORT", 587)
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in {"1", "true", "yes", "on"}
EMAIL_FROM = os.getenv("EMAIL_FROM", SMTP_USERNAME)
APP_BASE_URL = os.getenv("APP_BASE_URL", "http://127.0.0.1:8001")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173/")

# CORS
# Use a comma-separated list like:
# https://frontend.example.com,https://www.frontend.example.com
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

# OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
