import time
import httpx
from fastapi import HTTPException, status

OPENLIBRARY_SEARCH_URL = "https://openlibrary.org/search.json"
OPENLIBRARY_WORKS_URL = "https://openlibrary.org"
CACHE_TTL_SECONDS = 3600  # Кешуємо відповіді на 1 годину

# Простий in-memory кеш: {query_key: (timestamp, data)}
_search_cache: dict[str, tuple[float, list[dict]]] = {}


def _build_cover_url(cover_id: int | None) -> str | None:
    if not cover_id:
        return None
    return f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg"


async def search_openlibrary_books(query: str, limit: int = 5) -> dict:
    """
    Шукає книги в OpenLibrary API за назвою чи автором.
    Використовує кешування та fallback на випадок недоступності зовнішнього API.
    """
    cache_key = f"{query.strip().lower()}:{limit}"
    now = time.time()

    # 1. Перевіряємо актуальний кеш
    if cache_key in _search_cache:
        cached_at, cached_items = _search_cache[cache_key]
        if now - cached_at < CACHE_TTL_SECONDS:
            return {
                "source": "openlibrary",
                "cached": True,
                "results": cached_items,
            }

    # 2. Робимо запит до зовнішнього API
    params = {"q": query, "limit": limit}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(OPENLIBRARY_SEARCH_URL, params=params)
            response.raise_for_status()
            payload = response.json()

        docs = payload.get("docs", [])
        results = []
        for item in docs:
            authors = item.get("author_name") or ["Невідомий автор"]
            raw_key = item.get("key", "")  # Наприклад "/works/OL45804W"
            clean_key = raw_key.replace("/works/", "") if raw_key else None

            results.append(
                {
                    "openlibrary_key": clean_key,
                    "title": item.get("title", "Без назви"),
                    "author": ", ".join(authors[:2]),
                    "publish_year": item.get("first_publish_year"),
                    "cover_url": _build_cover_url(item.get("cover_i")),
                }
            )

        _search_cache[cache_key] = (now, results)
        return {
            "source": "openlibrary",
            "cached": False,
            "results": results,
        }

    except (httpx.RequestError, httpx.HTTPStatusError) as exc:
        # 3. Fallback: якщо зовнішнє API впало, але є застарілий кеш — віддаємо його
        if cache_key in _search_cache:
            _, stale_items = _search_cache[cache_key]
            return {
                "source": "openlibrary (stale cache fallback)",
                "cached": True,
                "results": stale_items,
            }

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Зовнішній сервіс OpenLibrary тимчасово недоступний: {type(exc).__name__}",
        )


async def fetch_book_details_by_key(ol_key: str) -> dict | None:
    """Підтягує розширений опис та метадані книги за її ключем OpenLibrary (наприклад, OL45804W)."""
    clean_key = ol_key.strip().replace("/works/", "")
    url = f"{OPENLIBRARY_WORKS_URL}/works/{clean_key}.json"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url)
            if response.status_code != 200:
                return None
            data = response.json()

        raw_desc = data.get("description")
        if isinstance(raw_desc, dict):
            description = raw_desc.get("value")
        elif isinstance(raw_desc, str):
            description = raw_desc
        else:
            description = None

        covers = data.get("covers") or []
        cover_url = _build_cover_url(covers[0]) if covers else None

        return {
            "title": data.get("title"),
            "description": description[:1000] if description else None,
            "cover_url": cover_url,
        }
    except (httpx.RequestError, httpx.HTTPStatusError):
        return None