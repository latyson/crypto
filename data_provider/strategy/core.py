from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd

from config.settings import StrategySettings
from news_sentiment.sentiment import SentimentScore


Signal = Literal["BUY", "SELL", "HOLD", "NO_TRADE"]


@dataclass
class StrategyContext:
    symbol: str
    candle: pd.Series
    features: pd.Series
    market_sentiment: SentimentScore
    asset_sentiment: SentimentScore | None


class CryptoAlphaStrategy:
    def __init__(self, settings: StrategySettings):
        self.settings = settings

    def _has_trend(self, features: pd.Series) -> Literal["bullish", "bearish", "flat"]:
        fast = features.get(f"ema_{self.settings.fast_ema_period}")
        slow = features.get(f"ema_{self.settings.slow_ema_period}")
        macd = features.get("macd")
        macd_hist = features.get("macd_hist")

        if any(pd.isna(x) for x in (fast, slow, macd, macd_hist)):
            return "flat"

        if fast > slow and macd > 0 and macd_hist > 0:
            return "bullish"
        if fast < slow and macd < 0 and macd_hist < 0:
            return "bearish"
        return "flat"

    def _volatility_ok(self, features: pd.Series) -> bool:
        if not self.settings.volatility_filter_enabled:
            return True
        atr = features.get("atr")
        close = features.get("close")
        if pd.isna(atr) or pd.isna(close) or close == 0:
            return False
        atr_pct = atr / close * 100
        return atr_pct <= self.settings.max_atr_percent_of_price

    def _sentiment_allows_trading(self, ctx: StrategyContext) -> bool:
        if not self.settings.enable_news_filter:
            return True
        if ctx.market_sentiment.score <= self.settings.extreme_negative_threshold:
            return False
        if ctx.market_sentiment.score < self.settings.min_market_sentiment:
            return False
        return True

    def _apply_sentiment_bias(
        self,
        raw_signal: Signal,
        ctx: StrategyContext,
    ) -> Signal:
        if raw_signal not in ("BUY", "SELL"):
            return raw_signal

        asset_score = ctx.asset_sentiment.score if ctx.asset_sentiment else 0.0
        market_score = ctx.market_sentiment.score
        combined = 0.6 * market_score + 0.4 * asset_score

        if raw_signal == "BUY":
            if combined >= self.settings.sentiment_long_threshold:
                return "BUY"
            if combined <= self.settings.sentiment_short_threshold:
                return "NO_TRADE"
        elif raw_signal == "SELL":
            if combined <= self.settings.sentiment_short_threshold:
                return "SELL"
            if combined >= self.settings.sentiment_long_threshold:
                return "NO_TRADE"
        return raw_signal

    def generate_signal(self, ctx: StrategyContext) -> Signal:
        features = ctx.features

        if not self._volatility_ok(features):
            return "NO_TRADE"

        if not self._sentiment_allows_trading(ctx):
            return "NO_TRADE"

        rsi = features.get("rsi")
        if pd.isna(rsi):
            return "NO_TRADE"

        trend = self._has_trend(features)

        raw_signal: Signal = "HOLD"

        if self.settings.mode == "trend_following":
            if trend == "bullish" and rsi > self.settings.rsi_oversold:
                raw_signal = "BUY"
            elif trend == "bearish" and rsi < self.settings.rsi_overbought:
                raw_signal = "SELL"
            else:
                raw_signal = "HOLD"
        else:
            if rsi <= self.settings.rsi_oversold:
                raw_signal = "BUY"
            elif rsi >= self.settings.rsi_overbought:
                raw_signal = "SELL"
            else:
                raw_signal = "HOLD"

        return self._apply_sentiment_bias(raw_signal, ctx)
