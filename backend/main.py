import asyncio
import contextlib
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from database import engine
from services.asterisk_ari import ari_consumer
from telephony.router import router as telephony_router
from presence.router import router as presence_router
from contacts.router import router as contacts_router
from admin.router import router as admin_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ari_task = asyncio.create_task(ari_consumer())

    yield

    ari_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await ari_task

    await engine.dispose()


app = FastAPI(
    title="KITmunicator API",
    version="0.1.0",
    lifespan=lifespan,
    # API-Doku nur in der Entwicklung
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(telephony_router, prefix="/telephony", tags=["Telefonie"])
app.include_router(presence_router, prefix="/presence", tags=["Presence"])
app.include_router(contacts_router, prefix="/contacts", tags=["Kontakte"])
app.include_router(admin_router, prefix="/admin", tags=["Verwaltung"])


@app.get("/health", tags=["System"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
