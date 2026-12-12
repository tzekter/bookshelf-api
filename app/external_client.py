import time
import httpx
from fastapi import HTTPException, status

APPLE_BOOKS_URL = "https://itunes.apple.com/search"
OPENLIBRARY_SEARCH_URL = "https://openlibrary.org/search.json"
OPENLIBRARY_WORKS_URL = "https://openlibrary.org"
CACHE_TTL_SECONDS = 3600
HEADERS = {"User-Agent": "BookShelfAPI/1.0 (StudentCoursework; Python/httpx)"}

_search_cache: dict[str, tuple[float, list[dict], str]] = {}


def _build_ol_cover(cover_id: int | None) -> str | None:
    if not cover_id:
        return None
    return f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg"


async def _query_apple_books(client: httpx.AsyncClient, query: str, limit: int) -> list[dict]:
    params = {
        "term": query,
        "media": "ebook",
        "limit": min(limit, 20),
    }
    response = await client.get(APPLE_BOOKS_URL, params=params, headers=HEADERS)
    if response.status_code != 200:
        return []
    payload = response.json()

    results = []
    for item in payload.get("results", []):
        release = item.get("releaseDate", "")
        year = int(release[:4]) if release and release[:4].isdigit() else None
        artwork = item.get("artworkUrl100", "")
        high_res_cover = artwork.replace("100x100bb", "600x600bb") if artwork else None
        raw_desc = item.get("description")

        results.append(
            {
                "openlibrary_key": f"ab:{item.get('trackId')}",
                "title": item.get("trackName", "Без назви"),
                "author": item.get("artistName", "Невідомий автор"),
                "publish_year": year,
                "cover_url": high_res_cover,
                "description": raw_desc[:1000] if raw_desc else None,
            }
        )
    return results


async def _query_openlibrary(client: httpx.AsyncClient, query: str, limit: int) -> list[dict]:
    params = {"q": query, "limit": limit}
    response = await client.get(OPENLIBRARY_SEARCH_URL, params=params, headers=HEADERS)
    response.raise_for_status()
    payload = response.json()

    results = []
    for item in payload.get("docs", []):
        authors = item.get("author_name") or ["Невідомий автор"]
        raw_key = item.get("key", "")
        clean_key = raw_key.replace("/works/", "") if raw_key else None

        results.append(
            {
                "openlibrary_key": clean_key,
                "title": item.get("title", "Без назви"),
                "author": ", ".join(authors[:2]),
                "publish_year": item.get("first_publish_year"),
                "cover_url": _build_ol_cover(item.get("cover_i")),
                "description": None,
            }
        )
    return results


async def search_openlibrary_books(query: str, limit: int = 5) -> dict:
    cache_key = f"{query.strip().lower()}:{limit}"
    now = time.time()

    if cache_key in _search_cache:
        cached_at, cached_items, cached_source = _search_cache[cache_key]
        if now - cached_at < CACHE_TTL_SECONDS:
            return {
                "source": cached_source,
                "cached": True,
                "results": cached_items,
            }

    async with httpx.AsyncClient(timeout=7.0) as client:
        results = []
        source = "apple_books"

        try:
            results = await _query_apple_books(client, query, limit)
        except (httpx.RequestError, httpx.HTTPStatusError):
            results = []

        if not results:
            try:
                results = await _query_openlibrary(client, query, limit)
                source = "openlibrary"
            except (httpx.RequestError, httpx.HTTPStatusError) as exc:
                if cache_key in _search_cache:
                    _, stale_items, stale_source = _search_cache[cache_key]
                    return {
                        "source": f"{stale_source} (stale cache fallback)",
                        "cached": True,
                        "results": stale_items,
                    }
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Зовнішні книжкові сервіси тимчасово недоступні: {type(exc).__name__}",
                )

    _search_cache[cache_key] = (now, results, source)
    return {
        "source": source,
        "cached": False,
        "results": results,
    }


async def fetch_book_details_by_key(ol_key: str) -> dict | None:
    clean_key = ol_key.strip()
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            if clean_key.startswith("ab:"):
                track_id = clean_key.replace("ab:", "")
                response = await client.get(
                    "https://itunes.apple.com/lookup",
                    params={"id": track_id},
                    headers=HEADERS,
                )
                if response.status_code != 200:
                    return None
                items = response.json().get("results", [])
                if not items:
                    return None
                info = items[0]
                artwork = info.get("artworkUrl100", "")
                raw_desc = info.get("description")
                return {
                    "title": info.get("trackName"),
                    "description": raw_desc[:1000] if raw_desc else None,
                    "cover_url": artwork.replace("100x100bb", "600x600bb") if artwork else None,
                }

            work_id = clean_key.replace("/works/", "")
            response = await client.get(f"{OPENLIBRARY_WORKS_URL}/works/{work_id}.json", headers=HEADERS)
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
            cover_url = _build_ol_cover(covers[0]) if covers else None

            return {
                "title": data.get("title"),
                "description": description[:1000] if description else None,
                "cover_url": cover_url,
            }
    except (httpx.RequestError, httpx.HTTPStatusError):
        return None