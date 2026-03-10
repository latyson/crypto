from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

from openai import OpenAI

from config.ai_settings import AISettings, get_ai_settings
from data_provider.base import NewsItem, NewsProvider
from .sentiment import SentimentScore  # переиспользуем dataclass из simple-модуля


@dataclass
class LLMContext:
    ai_settings: AISettings
    client: OpenAI


class LLMSentimentAnalyzer:
    """
    ИИ-сентимент: отправляем новости в LLM, просим вернуть JSON с оценками.
    """

    def __init__(self, news_provider: NewsProvider, lookback_minutes: int = 60, ai_settings: AISettings | None = None):
        self.news_provider = news_provider
        self.lookback_minutes = lookback_minutes
        self.ai_settings = ai_settings or get_ai_settings()

        api_key = os.getenv(self.ai_settings.api_key_env_var)
        if not api_key:
            raise RuntimeError(
                f"AI API key is not set. Define env var {self.ai_settings.api_key_env_var}"
            )
        self.client = OpenAI(api_key=api_key)

    def _build_prompt(self, news_items: List[NewsItem], symbols: List[str] | None) -> str:
        lines = []
        for item in news_items[: self.ai_settings.max_news_items]:
            syms = ",".join(item.symbols or []) if getattr(item, "symbols", None) else ""
            ts = item.timestamp.isoformat()
            lines.append(f"[{ts}] ({syms}) {item.title} --- {item.text}")

        symbols_str = ", ".join(symbols or [])
        news_block = "\n".join(lines)

        prompt = f"""
Ты — аналитик крипторынка. На вход — новости (регуляторика, биржи, хакеры, апдейты сетей и т.п.).
Твоя задача — оценить настроения рынка.

Дай ответ строго в JSON без комментариев и текста вокруг, формат:

{{
  "market_score": -1.0..1.0,
  "per_symbol": {{
    "BTC/USDT": -1.0..1.0,
    "ETH/USDT": -1.0..1.0
  }}
}}

Где:
- значения > 0 — бычий сентимент, < 0 — медвежий, около 0 — нейтральный.
- если по символу мало информации, ставь 0.0.

Список интересующих символов: {symbols_str}

Новости:

{news_block}
"""
        return prompt.strip()

    def fetch_and_score(
        self,
        symbols: List[str] | None = None,
    ) -> Tuple[SentimentScore, Dict[str, SentimentScore]]:
        since = datetime.now(timezone.utc) - timedelta(minutes=self.lookback_minutes)
        news_items: List[NewsItem] = self.news_provider.fetch_news(symbols=symbols, since=since)

        if not news_items:
            market_score = SentimentScore(symbol=None, score=0.0, label="neutral")
            return market_score, {}

        prompt = self._build_prompt(news_items, symbols)

        resp = self.client.chat.completions.create(
            model=self.ai_settings.model,
            messages=[
                {"role": "system", "content": "Ты помощник по крипто-трейдингу."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )

        content = resp.choices[0].message.content.strip()
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            # fallback: нейтральный настрой, если LLM дал что-то неформатное
            market_score = SentimentScore(symbol=None, score=0.0, label="neutral")
            return market_score, {}

        m_score = float(data.get("market_score", 0.0))
        market_sentiment = SentimentScore(
            symbol=None,
            score=m_score,
            label="positive" if m_score > 0.05 else "negative" if m_score < -0.05 else "neutral",
        )

        per_symbol_scores: Dict[str, SentimentScore] = {}
        per_raw: Dict[str, float] = data.get("per_symbol", {}) or {}
        for sym, val in per_raw.items():
            v = float(val)
            per_symbol_scores[sym] = SentimentScore(
                symbol=sym,
                score=v,
                label="positive" if v > 0.05 else "negative" if v < -0.05 else "neutral",
            )

        return market_sentiment, per_symbol_scores
