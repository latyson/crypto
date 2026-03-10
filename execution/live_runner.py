from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
from loguru import logger

from config.settings import AppSettings
from data_provider.base import MarketDataProvider
from data_provider.ccxt_provider import CcxtMarketDataProvider, CcxtTradeExecutionProvider
from data_provider.news_dummy import DummyNewsProvider
from feature_engineering.indicators import build_feature_frame
from news_sentiment.sentiment import SimpleSentimentAnalyzer
from config.ai_settings import get_ai_settings
from risk.position_sizing import RiskManager
from strategy.core import CryptoAlphaStrategy, StrategyContext


class LiveTradingLoop:
    """
    Live-цикл:
    - опрашивает свечи с биржи;
    - считает индикаторы и сентимент;
    - генерирует сигналы BUY/SELL/HOLD/NO_TRADE;
    - ведёт виртуальную позицию (ENTRY/EXIT + PnL) и ЛОГИРУЕТ сигналы.
    Реальных ордеров НЕ ставит.
    """

    def __init__(self, settings: AppSettings):
        self.settings = settings
        self.market_data: MarketDataProvider = CcxtMarketDataProvider(settings.exchange)
        # объект для реального трейдинга есть, но сейчас не используем place_order
        self.execution = CcxtTradeExecutionProvider(settings.exchange)
        self.strategy = CryptoAlphaStrategy(settings.strategy)
        self.risk_manager = RiskManager(settings.risk)

        news_provider = DummyNewsProvider()
        ai_settings = get_ai_settings()

        # LLM сейчас отключён через ai_settings.enabled=False,
        # поэтому используем простой анализатор (TextBlob).
        self.sentiment_analyzer = SimpleSentimentAnalyzer(
            news_provider=news_provider,
            lookback_minutes=settings.news.lookback_minutes,
        )

    def run_symbol(self, symbol: str, timeframe: str = "5m") -> None:
        logger.info(f"Starting live loop for {symbol} on {timeframe}")

        # 1. История для индикаторов
        history = self.market_data.get_historical_ohlcv(
            symbol=symbol,
            timeframe=timeframe,
            since=datetime.now(timezone.utc) - timedelta(hours=24),
            limit=500,
        )
        history = build_feature_frame(
            history,
            fast_ema=self.settings.strategy.fast_ema_period,
            slow_ema=self.settings.strategy.slow_ema_period,
            rsi_period=self.settings.strategy.rsi_period,
            atr_period=self.settings.strategy.atr_period,
        )

        # 2. Сентимент (пока простой)
        market_sentiment, asset_sentiment_map = self.sentiment_analyzer.fetch_and_score(symbols=[symbol])
        asset_sentiment = asset_sentiment_map.get(symbol)

        # 3. Виртуальная позиция
        current_position_side = "flat"   # "flat" или "long"
        entry_price: float | None = None
        position_size: float = 0.0

        # 4. Основной цикл по новым свечам
        for candle in self.market_data.stream_ohlcv(symbol, timeframe):
            # добавляем новую свечу в историю
            new_row = candle.to_frame().T
            history = pd.concat([history, new_row], ignore_index=True)
            history = build_feature_frame(
                history,
                fast_ema=self.settings.strategy.fast_ema_period,
                slow_ema=self.settings.strategy.slow_ema_period,
                rsi_period=self.settings.strategy.rsi_period,
                atr_period=self.settings.strategy.atr_period,
            )
            last = history.iloc[-1]

            ctx = StrategyContext(
                symbol=symbol,
                candle=last,
                features=last,
                market_sentiment=market_sentiment,
                asset_sentiment=asset_sentiment,
            )
            signal = self.strategy.generate_signal(ctx)

            price = float(last["close"])
            atr = float(last.get("atr", 0.0))

            # Логируем сырой сигнал
            logger.info(f"{symbol} {timeframe} RAW SIGNAL => {signal} @ price={price:.2f}")

            # Логика виртуальной позиции
            if signal == "BUY":
                if current_position_side == "flat":
                    # ВХОД В ЛОНГ
                    balance = self.execution.get_balance(self.settings.risk.account_currency)
                    sizing = self.risk_manager.compute_position_size(
                        account_balance=balance,
                        entry_price=price,
                        atr=atr,
                        side="buy",
                    )
                    if sizing.size_in_base <= 0:
                        logger.info(f"ENTRY LONG {symbol} skipped: size is zero")
                        continue

                    current_position_side = "long"
                    entry_price = price
                    position_size = sizing.size_in_base

                    logger.info(
                        f"ENTRY LONG {symbol} {timeframe}: "
                        f"qty={position_size:.6f}, entry={entry_price:.2f}, "
                        f"SL={sizing.stop_loss_price:.2f}, TP={sizing.take_profit_price:.2f}"
                    )

                    # ВАЖНО: реальный ордер НЕ ставим.
                    # Если захочешь включить автоторговлю — здесь можно вызвать self.execution.place_order(...).

                else:
                    # уже в лонге — просто держим
                    logger.info(f"{symbol} {timeframe}: BUY, но уже в LONG — держим позицию")

            elif signal == "SELL":
                if current_position_side == "long":
                    # ВЫХОД ИЗ ЛОНГА
                    pnl = (price - entry_price) * position_size
                    logger.info(
                        f"EXIT LONG {symbol} {timeframe}: "
                        f"exit={price:.2f}, entry={entry_price:.2f}, "
                        f"qty={position_size:.6f}, PnL={pnl:.2f}"
                    )

                    # Здесь тоже можно было бы поставить реальный ордер на продажу:
                    # self.execution.place_order(symbol=symbol, side="sell", quantity=position_size, order_type="market")

                    current_position_side = "flat"
                    entry_price = None
                    position_size = 0.0
                else:
                    logger.info(f"{symbol} {timeframe}: SELL, но мы FLAT — выхода нет")

            else:
                # HOLD / NO_TRADE
                logger.info(f"{symbol} {timeframe}: SIGNAL => {signal} (без действий по позиции)")
