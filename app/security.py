import hashlib
import time
from collections import defaultdict
from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import ApiKey

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


_rate_limit_buckets: dict[int, list[float]] = defaultdict(list)


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def verify_api_key(
    request: Request,
    api_key: str | None = Security(api_key_header),
    db: Session = Depends(get_db),
) -> ApiKey:

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header",
        )

    key_hash = hash_api_key(api_key)
    db_key = (
        db.query(ApiKey)
        .filter(ApiKey.key_hash == key_hash, ApiKey.is_active.is_(True))
        .first()
    )

    if not db_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive API key",
        )


    request.state.api_key_id = db_key.id

    now = time.time()
    window_start = now - 60.0
    timestamps = [ts for ts in _rate_limit_buckets[db_key.id] if ts > window_start]

    if len(timestamps) >= db_key.rate_limit_per_min:
        retry_after = max(1, int(60 - (now - timestamps[0])))
        _rate_limit_buckets[db_key.id] = timestamps
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded ({db_key.rate_limit_per_min} req/min). Try again in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )

    timestamps.append(now)
    _rate_limit_buckets[db_key.id] = timestamps

    return db_key