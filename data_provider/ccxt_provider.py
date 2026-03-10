from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable
import time  # <--- важно

import ccxt
import pandas as pd
from loguru import logger

from .base import MarketDataProvider, OrderBookSnapshot, TradeExecutionProvider, Side
from config.settings import ExchangeSettings


class CcxtMarketDataProvider(MarketDataProvider):
    def __init__(self, settings: ExchangeSettings):
        exchange_cls = getattr(ccxt, settings.exchange)
        self.exchange = exchange_cls(
            {
                "apiKey": settings.api_key,
                "secret": settings.api_secret,
                "password": settings.password,
                "enableRateLimit": settings.rate_limit,
                "options": {"defaultType": settings.market_type},
            }
        )
        if settings.testnet and hasattr(self.exchange, "set_sandbox_mode"):
            self.exchange.set_sandbox_mode(True)

    def get_historical_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        since: datetime | None = None,
        limit: int | None = None,
    ) -> pd.DataFrame:
        since_ms = int(since.replace(tzinfo=timezone.utc).timestamp() * 1000) if since else None
        logger.debug(f"Fetching OHLCV {symbol} {timeframe}, since={since_ms}, limit={limit}")
        ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe=timeframe, since=since_ms, limit=limit)
        df = pd.DataFrame(
            ohlcv,
            columns=["timestamp", "open", "high", "low", "close", "volume"],
        )
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        return df

    def stream_ohlcv(
        self,
        symbol: str,
        timeframe: str,
    ) -> Iterable[pd.Series]:
        last_ts: datetime | None = None
        while True:
            df = self.get_historical_ohlcv(symbol, timeframe, limit=2)
            if not df.empty:
                latest = df.iloc[-1]
                ts = latest["timestamp"].to_pydatetime()
                if last_ts is None or ts > last_ts:
                    last_ts = ts
                    yield latest
            time.sleep(5)  # опрос раз в 5 секунд

    def get_order_book(self, symbol: str, depth: int = 20) -> OrderBookSnapshot | None:
        try:
            ob = self.exchange.fetch_order_book(symbol, limit=depth)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Failed to fetch order book for {symbol}: {e}")
            return None

        bids = [(float(p), float(v)) for p, v in ob.get("bids", [])[:depth]]
        asks = [(float(p), float(v)) for p, v in ob.get("asks", [])[:depth]]
        ts = datetime.fromtimestamp(ob["timestamp"] / 1000, tz=timezone.utc) if ob.get("timestamp") else datetime.now(tz=timezone.utc)
        return OrderBookSnapshot(timestamp=ts, bids=bids, asks=asks)


class CcxtTradeExecutionProvider(TradeExecutionProvider):
    def __init__(self, settings: ExchangeSettings):
        exchange_cls = getattr(ccxt, settings.exchange)
        self.exchange = exchange_cls(
            {
                "apiKey": settings.api_key,
                "secret": settings.api_secret,
                "password": settings.password,
                "enableRateLimit": settings.rate_limit,
                "options": {"defaultType": settings.market_type},
            }
        )
        if settings.testnet and hasattr(self.exchange, "set_sandbox_mode"):
            self.exchange.set_sandbox_mode(True)

    def get_balance(self, currency: str) -> float:
        balances = self.exchange.fetch_balance()
        return float(balances.get(currency, {}).get("free", 0.0))

    def get_position_size(self, symbol: str) -> float:
        market = self.exchange.market(symbol)
        base = market["base"]
        balances = self.exchange.fetch_balance()
        return float(balances.get(base, {}).get("free", 0.0))

    def place_order(
        self,
        symbol: str,
        side: Side,
        quantity: float,
        order_type: str = "market",
        price: float | None = None,
        stop_loss: float | None = None,
        take_profit: float | None = None,
    ) -> dict:
        params = {}
        if stop_loss is not None or take_profit is not None:
            params["stopLoss"] = stop_loss
            params["takeProfit"] = take_profit

        order = self.exchange.create_order(
            symbol=symbol,
            type=order_type,
            side=side,
            amount=quantity,
            price=price,
            params=params,
        )
        return order
