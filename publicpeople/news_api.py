import hashlib
import logging
import os
from urllib.parse import parse_qs, urlparse

import requests
from django.core.cache import cache


logger = logging.getLogger(__name__)

NEWS_API_URL = os.environ.get(
    "NEWS_API_URL", "https://news.publicpeople.org.za/api/articles/"
)
NEWS_API_TIMEOUT = float(os.environ.get("NEWS_API_TIMEOUT", "10"))
NEWS_API_CACHE_SECONDS = int(os.environ.get("NEWS_API_CACHE_SECONDS", "300"))


class NewsSearch:
    default_days = 100
    max_days = 100

    @classmethod
    def search(cls, query, before=None, days=None):
        days = cls._parse_days(days)
        cache_key = cls._cache_key(query, before, days)
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            response = requests.get(
                NEWS_API_URL,
                params={
                    "basic_web_search": f'"{query}"',
                    "before": before,
                    "days": days,
                },
                timeout=NEWS_API_TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
            next_before, next_days = cls._parse_next(payload.get("next"), days)
            result = {
                "items": payload["results"],
                "next_before": next_before,
                "next_days": next_days,
                "days": days,
                "error": False,
            }
        except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
            logger.warning("News search failed for %r: %s", query, exc)
            return {
                "items": [],
                "next_before": None,
                "next_days": None,
                "days": days,
                "error": True,
            }

        cache.set(cache_key, result, NEWS_API_CACHE_SECONDS)
        return result

    @classmethod
    def _parse_days(cls, value):
        if value is None:
            return cls.default_days
        try:
            days = int(value)
        except (TypeError, ValueError):
            return cls.default_days
        return max(1, min(days, cls.max_days))

    @staticmethod
    def _parse_next(next_url, current_days):
        if not next_url:
            return None, None
        params = parse_qs(urlparse(next_url).query)
        before = params.get("before", [None])[0]
        try:
            days = int(params.get("days", [current_days])[0])
        except (TypeError, ValueError):
            days = current_days
        return before, days

    @staticmethod
    def _cache_key(query, before, days):
        value = repr((NEWS_API_URL, query, before, days)).encode()
        return f"news-search:{hashlib.sha256(value).hexdigest()}"
