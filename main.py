from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import ALLOWED_ORIGINS
from app.db import init_db
from app.routes_chat import router as chat_router
from app.routes_users import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Lifespan handlers are the recommended replacement for @app.on_event.
    init_db()
    yield


app = FastAPI(title="AI Chatbot API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(user_router)


@app.get("/")
def read_root():
    return {"message": "FastAPI app is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
