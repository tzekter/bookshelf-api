from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Book, Review, Collection, ApiKey, RequestLog
from app.security import verify_api_key

router = APIRouter(tags=["Analytics & Logs (Статистика та логи)"])


@router.get("/stats", summary="Загальна статистика бібліотеки")
def get_library_stats(
    db: Session = Depends(get_db),
    _: ApiKey = Depends(verify_api_key),
):
    total_books = db.query(func.count(Book.id)).scalar() or 0
    total_reviews = db.query(func.count(Review.id)).scalar() or 0
    total_collections = db.query(func.count(Collection.id)).scalar() or 0
    avg_rating = db.query(func.avg(Book.rating)).filter(Book.rating.isnot(None)).scalar()

    # Розподіл книг за статусами
    status_rows = db.query(Book.status, func.count(Book.id)).group_by(Book.status).all()
    by_status = {status_name: count for status_name, count in status_rows}

    # Топ-5 авторів у бібліотеці
    top_authors_rows = (
        db.query(Book.author, func.count(Book.id).label("cnt"))
        .group_by(Book.author)
        .order_by(func.count(Book.id).desc())
        .limit(5)
        .all()
    )
    top_authors = [{"author": a, "books_count": c} for a, c in top_authors_rows]

    return {
        "total_books": total_books,
        "total_reviews": total_reviews,
        "total_collections": total_collections,
        "average_rating": round(float(avg_rating), 2) if avg_rating else None,
        "books_by_status": by_status,
        "top_authors": top_authors,
    }


@router.get("/logs/me", summary="Історія останніх запитів поточного API-ключа")
def get_my_request_logs(
    limit: int = 20,
    db: Session = Depends(get_db),
    current_key: ApiKey = Depends(verify_api_key),
):
    logs = (
        db.query(RequestLog)
        .filter(RequestLog.api_key_id == current_key.id)
        .order_by(RequestLog.timestamp.desc())
        .limit(min(limit, 100))
        .all()
    )
    return {
        "owner": current_key.owner_name,
        "rate_limit_per_min": current_key.rate_limit_per_min,
        "recent_requests": [
            {
                "id": log.id,
                "method": log.method,
                "endpoint": log.endpoint,
                "status_code": log.status_code,
                "response_time_ms": log.response_time_ms,
                "timestamp": log.timestamp,
            }
            for log in logs
        ],
    }