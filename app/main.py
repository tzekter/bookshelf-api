import time
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import engine, Base, SessionLocal
from app import models
from app.routers import system, books, collections, analytics

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="API для керування особистою бібліотекою книг, вішлістом та відгуками.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests_middleware(request: Request, call_next):
    """Логує кожен вхідний HTTP-запит у базу даних."""
    start_time = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

    # Не засмічуємо логи технічними запитами браузера до Swagger
    if request.url.path not in ("/docs", "/openapi.json", "/favicon.ico"):
        db = SessionLocal()
        try:
            log_entry = models.RequestLog(
                api_key_id=getattr(request.state, "api_key_id", None),
                method=request.method,
                endpoint=request.url.path,
                status_code=response.status_code,
                response_time_ms=duration_ms,
            )
            db.add(log_entry)
            db.commit()
        finally:
            db.close()

    return response


app.include_router(system.router)
app.include_router(books.router)
app.include_router(collections.router)
app.include_router(analytics.router)