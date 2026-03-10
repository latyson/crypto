from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

from textblob import TextBlob

from data_provider.base import NewsItem, NewsProvider


@dataclass
class SentimentScore:
    symbol: str | None
    score: float  # -1..1
    label: str    # negative / neutral / positive


def _classify(score: float, neg_thr: float = -0.05, pos_thr: float = 0.05) -> str:
    if score <= neg_thr:
        return "negative"
    if score >= pos_thr:
        return "positive"
    return "neutral"


class SimpleSentimentAnalyzer:
    def __init__(self, news_provider: NewsProvider, lookback_minutes: int = 60):
        self.news_provider = news_provider
        self.lookback_minutes = lookback_minutes

    def _analyze_text(self, text: str) -> float:
        blob = TextBlob(text)
        return float(blob.sentiment.polarity)

    def fetch_and_score(
        self,
        symbols: List[str] | None = None,
    ) -> Tuple[SentimentScore, Dict[str, SentimentScore]]:
        since = datetime.now(timezone.utc) - timedelta(minutes=self.lookback_minutes)
        news_items: List[NewsItem] = self.news_provider.fetch_news(symbols=symbols, since=since)

        if not news_items:
            market_score = SentimentScore(symbol=None, score=0.0, label="neutral")
            return market_score, {}

        market_scores: List[float] = []
        per_symbol_scores: Dict[str, List[float]] = defaultdict(list)

        for item in news_items:
            score = self._analyze_text(f"{item.title}. {item.text}")
            market_scores.append(score)
            if item.symbols:
                for s in item.symbols:
                    per_symbol_scores[s].append(score)

        market_avg = sum(market_scores) / len(market_scores)
        market_sentiment = SentimentScore(
            symbol=None,
            score=market_avg,
            label=_classify(market_avg),
        )

        asset_sentiment: Dict[str, SentimentScore] = {}
        for symbol, scores in per_symbol_scores.items():
            if not scores:
                continue
            avg = sum(scores) / len(scores)
            asset_sentiment[symbol] = SentimentScore(
                symbol=symbol,
                score=avg,
                label=_classify(avg),
            )

        return market_sentiment, asset_sentiment
