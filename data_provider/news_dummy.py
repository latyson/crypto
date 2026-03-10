from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List

from .base import NewsItem, NewsProvider


@dataclass
class SimpleNewsItem:
    timestamp: datetime
    source: str
    title: str
    text: str
    symbols: List[str] | None = None


class DummyNewsProvider(NewsProvider):
    def fetch_news(
        self,
        symbols: list[str] | None,
        since: datetime,
    ) -> list[NewsItem]:
        now = datetime.now(timezone.utc)
        if now - since > timedelta(hours=1):
            since = now - timedelta(minutes=30)

        base_text = "Crypto market is relatively calm. No major regulatory changes announced."
        items: list[NewsItem] = [
            SimpleNewsItem(
                timestamp=now - timedelta(minutes=10),
                source="dummy_feed",
                title="Market update",
                text=base_text,
                symbols=symbols,
            )
        ]
        return items
