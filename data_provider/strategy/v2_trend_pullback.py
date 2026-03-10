from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd

from news_sentiment.sentiment import SentimentScore

Signal = Literal["BUY", "SELL", "HOLD", "NO_TRADE"]


@dataclass
class V2Context:
    symbol: str
    candle_ltf: pd.Series          # свеча на младшем ТФ (15m)
    features_ltf: pd.Series        # индикаторы на 15m
    features_htf: pd.Series        # индикаторы на 4h/1h
    market_sentiment: SentimentScore
    asset_sentiment: SentimentScore | None


class TrendPullbackStrategyV2:
    """
    V2: входы по откатам к EMA на 15m по направлению тренда HTF.
    HTF: ema_fast_htf, ema_slow_htf, adx_htf
    LTF: ema_entry, rsi, atr
    """

    def __init__(
        self,
        rsi_oversold: int = 40,
        rsi_overbought: int = 60,
        max_atr_pct: float = 2.0,
    ):
        self.rsi_oversold = rsi_oversold
        self.rsi_overbought = rsi_overbought
        self.max_atr_pct = max_atr_pct

    def _trend_htf(self, f_htf: pd.Series) -> Literal["bullish", "bearish", "flat"]:
        ema_fast = f_htf.get("ema_fast_htf")
        ema_slow = f_htf.get("ema_slow_htf")
        adx = f_htf.get("adx_htf")

        if any(pd.isna(x) for x in (ema_fast, ema_slow, adx)):
            return "flat"

        if adx < 20:
            return "flat"

        if ema_fast > ema_slow:
            return "bullish"
        if ema_fast < ema_slow:
            return "bearish"
        return "flat"

    def _volatility_ok(self, f_ltf: pd.Series) -> bool:
        atr = f_ltf.get("atr")
        close = f_ltf.get("close")
        if pd.isna(atr) or pd.isna(close) or close <= 0:
            return False
        atr_pct = atr / close * 100
        return atr_pct <= self.max_atr_pct

    def generate_signal(self, ctx: V2Context) -> Signal:
        f_ltf = ctx.features_ltf
        f_htf = ctx.features_htf

        trend = self._trend_htf(f_htf)
        if trend == "flat":
            return "NO_TRADE"

        if not self._volatility_ok(f_ltf):
            return "NO_TRADE"

        price = f_ltf.get("close")
        ema_entry = f_ltf.get("ema_entry")
        rsi = f_ltf.get("rsi")

        if any(pd.isna(x) for x in (price, ema_entry, rsi)):
            return "NO_TRADE"

        # ЛОНГ по тренду
        if trend == "bullish":
            # откат вниз к EMA(20) на 15m
            if price < ema_entry and price > ema_entry * 0.98 and rsi <= self.rsi_oversold:
                return "BUY"
            # выход из лонга по перекупленности
            if rsi >= self.rsi_overbought:
                return "SELL"
            return "HOLD"

        # ШОРТ по тренду (для фьючерсов; для спота можно игнорировать SELL как вход)
        if trend == "bearish":
            if price > ema_entry and price < ema_entry * 1.02 and rsi >= self.rsi_overbought:
                return "SELL"
            if rsi <= self.rsi_oversold:
                return "BUY"  # выход из шорта
            return "HOLD"

        return "NO_TRADE"
