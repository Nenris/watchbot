import os
import aiohttp
import logging
from typing import Optional

logger = logging.getLogger(__name__)

TMDB_API_KEY = os.environ.get("TMDB_API_KEY", "")
TMDB_BASE    = "https://api.themoviedb.org/3"

# Жанры, которые TMDB классифицирует как анимацию
ANIMATION_GENRE_ID = 16


async def search_tmdb(query: str) -> Optional[dict]:
    """
    Ищет фильм/сериал в TMDB.
    Возвращает dict с ключами: title, media_type, year, tmdb_id
    или None при ошибке / отсутствии ключа.
    """
    if not TMDB_API_KEY:
        logger.warning("TMDB_API_KEY не задан — тип определить не удастся.")
        return None

    params = {
        "api_key": TMDB_API_KEY,
        "query": query,
        "language": "ru-RU",
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{TMDB_BASE}/search/multi",
                params=params,
                timeout=aiohttp.ClientTimeout(total=8),
            ) as resp:
                if resp.status != 200:
                    logger.error("TMDB вернул %s", resp.status)
                    return None
                data = await resp.json()
    except Exception as e:
        logger.error("Ошибка запроса TMDB: %s", e)
        return None

    results = data.get("results", [])
    # Берём только фильмы и сериалы, пропускаем людей
    results = [r for r in results if r.get("media_type") in ("movie", "tv")]
    if not results:
        return None

    best = results[0]
    raw_type = best["media_type"]  # "movie" или "tv"
    genre_ids = best.get("genre_ids", [])

    # Определяем тип
    if ANIMATION_GENRE_ID in genre_ids:
        media_type = "animation"
    elif raw_type == "movie":
        media_type = "movie"
    else:
        media_type = "tv"

    # Заголовок
    title = best.get("title") or best.get("name") or query

    # Год
    date_str = best.get("release_date") or best.get("first_air_date") or ""
    year = int(date_str[:4]) if date_str and date_str[:4].isdigit() else None

    return {
        "title":      title,
        "media_type": media_type,
        "year":       year,
        "tmdb_id":    best.get("id"),
    }
