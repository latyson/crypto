from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Literal, Protocol

import pandas as pd

Side = Literal["buy", "sell"]
Timeframe = str


@dataclass
class OrderBookSnapshot:
    timestamp: datetime
    bids: List[tuple[float, float]]  # (price, volume)
    asks: List[tuple[float, float]]


class MarketDataProvider(ABC):
    @abstractmethod
    def get_historical_ohlcv(
        self,
        symbol: str,
        timeframe: Timeframe,
        since: datetime | None = None,
        limit: int | None = None,
    ) -> pd.DataFrame:
        ...

    @abstractmethod
    def stream_ohlcv(
        self,
        symbol: str,
        timeframe: Timeframe,
    ) -> Iterable[pd.Series]:
        ...

    @abstractmethod
    def get_order_book(self, symbol: str, depth: int = 20) -> OrderBookSnapshot | None:
        ...


class TradeExecutionProvider(ABC):
    @abstractmethod
    def get_balance(self, currency: str) -> float:
        ...

    @abstractmethod
    def get_position_size(self, symbol: str) -> float:
        ...

    @abstractmethod
    def place_order(
        self,
        symbol: str,
        side: Side,
        quantity: float,
        order_type: Literal["market", "limit"] = "market",
        price: float | None = None,
        stop_loss: float | None = None,
        take_profit: float | None = None,
    ) -> dict:
        ...


class NewsItem(Protocol):
    timestamp: datetime
    source: str
    title: str
    text: str
    symbols: list[str] | None


class NewsProvider(ABC):
    @abstractmethod
    def fetch_news(
        self,
        symbols: list[str] | None,
        since: datetime,
    ) -> list[NewsItem]:
        ...
