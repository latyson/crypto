from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import pandas as pd
import ta
from loguru import logger

from config.settings import AppSettings
from feature_engineering.indicators import build_feature_frame
from news_sentiment.sentiment import SentimentScore
from risk.position_sizing import RiskManager
from strategy.v2_trend_pullback import TrendPullbackStrategyV2, V2Context, Signal


@dataclass
class BacktestTrade:
    timestamp: pd.Timestamp
    symbol: str
    side: str
    entry_price: float
    exit_price: float | None
    size: float
    pnl: float | None = None


class CsvBacktester:
    """
    Бэктестер для стратегии V2:
    - LTF (15m): входы по откатам к EMA(20) + RSI;
    - HTF (4h): тренд по EMA(20/50) + ADX(14);
    - лимит дневной просадки по max_daily_loss_pct.
    """

    def __init__(self, settings: AppSettings):
        self.settings = settings
        self.strategy = TrendPullbackStrategyV2(
            rsi_oversold=40,
            rsi_overbought=60,
            max_atr_pct=2.0,
        )
        self.risk_manager = RiskManager(settings.risk)
        self.balance = settings.backtest.initial_balance
        self.equity_peak = self.balance
        self.trades: List[BacktestTrade] = []

    def _load_csv(self, symbol: str, timeframe: str) -> pd.DataFrame:
        sym_clean = symbol.replace("/", "")
        path = Path(self.settings.backtest.data_path) / f"{sym_clean}_{timeframe}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Historical data file not found: {path}")
        df = pd.read_csv(path)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        return df

    def run_for_symbol(self, symbol: str, timeframe: str = "15m") -> Dict[str, float]:
        # 1. Загружаем LTF (15m) и считаем индикаторы
        df_raw = self._load_csv(symbol, timeframe)

        df_ltf = build_feature_frame(
            df_raw,
            fast_ema=self.settings.strategy.fast_ema_period,
            slow_ema=self.settings.strategy.slow_ema_period,
            rsi_period=self.settings.strategy.rsi_period,
            atr_period=self.settings.strategy.atr_period,
        )
        df_ltf["ema_entry"] = df_ltf[f"ema_{self.settings.strategy.fast_ema_period}"]

        # 2. HTF (4h) через ресемплинг 15m → 4h
        df_htf = (
            df_raw
            .set_index("timestamp")
            .resample("4h")
            .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
            .dropna()
            .reset_index()
        )

        df_htf_feat = df_htf.copy()
        df_htf_feat["ema_fast_htf"] = ta.trend.ema_indicator(df_htf_feat["close"], window=20)
        df_htf_feat["ema_slow_htf"] = ta.trend.ema_indicator(df_htf_feat["close"], window=50)
        df_htf_feat["adx_htf"] = ta.trend.adx(
            high=df_htf_feat["high"],
            low=df_htf_feat["low"],
            close=df_htf_feat["close"],
            window=14,
        )

        df_htf_small = df_htf_feat[["timestamp", "ema_fast_htf", "ema_slow_htf", "adx_htf"]].sort_values("timestamp")

        # 3. merge_asof: приклеиваем HTF к LTF по ближайшему прошлому bar'у
        df_ltf_full = pd.merge_asof(
            df_ltf.sort_values("timestamp"),
            df_htf_small,
            on="timestamp",
            direction="backward",
        )

        current_position: BacktestTrade | None = None
        market_sentiment = SentimentScore(symbol=None, score=0.0, label="neutral")

        # трекинг дневного PnL
        daily_pnl: Dict[pd.Timestamp.date, float] = {}
        current_date = None

        # 4. Основной цикл по LTF-бару
        for _, row in df_ltf_full.iterrows():
            ts = row["timestamp"]
            dt = ts.date()
            if current_date is None:
                current_date = dt
            if dt != current_date:
                current_date = dt

            max_daily_loss_abs = self.balance * (
                self.settings.risk.max_daily_loss_pct / 100.0
            )
            day_pnl = daily_pnl.get(dt, 0.0)
            trading_blocked_today = day_pnl <= -max_daily_loss_abs

            features_ltf = row
            features_htf = row[["ema_fast_htf", "ema_slow_htf", "adx_htf"]]

            ctx = V2Context(
                symbol=symbol,
                candle_ltf=row,
                features_ltf=features_ltf,
                features_htf=features_htf,
                market_sentiment=market_sentiment,
                asset_sentiment=None,
            )
            signal: Signal = self.strategy.generate_signal(ctx)

            price = float(row["close"])
            atr = float(row.get("atr", 0.0))

            if signal == "BUY":
                if trading_blocked_today:
                    continue  # дневной лимит убытка — не открываем новые сделки
                if current_position is None:
                    sizing = self.risk_manager.compute_position_size(
                        account_balance=self.balance,
                        entry_price=price,
                        atr=atr,
                        side="buy",
                    )
                    if sizing.size_in_base > 0:
                        current_position = BacktestTrade(
                            timestamp=row["timestamp"],
                            symbol=symbol,
                            side="buy",
                            entry_price=price,
                            exit_price=None,
                            size=sizing.size_in_base,
                        )

            elif signal == "SELL":
                if current_position and current_position.side == "buy":
                    current_position.exit_price = price
                    current_position.pnl = (price - current_position.entry_price) * current_position.size
                    self.balance += current_position.pnl
                    self.trades.append(current_position)

                    day = current_position.timestamp.date()
                    daily_pnl[day] = daily_pnl.get(day, 0.0) + current_position.pnl

                    current_position = None

        # 5. Закрываем незакрытую позицию по последней цене
        if current_position and current_position.exit_price is None:
            current_position.exit_price = float(df_ltf_full.iloc[-1]["close"])
            current_position.pnl = (current_position.exit_price - current_position.entry_price) * current_position.size
            self.balance += current_position.pnl
            self.trades.append(current_position)
            day = current_position.timestamp.date()
            daily_pnl[day] = daily_pnl.get(day, 0.0) + current_position.pnl

        # 6. Статистика
        completed_trades = [t for t in self.trades if t.pnl is not None]
        pnl_total = sum(t.pnl for t in completed_trades)

        wins = [t for t in completed_trades if t.pnl > 0]
        losses = [t for t in completed_trades if t.pnl <= 0]

        winrate = (len(wins) / len(completed_trades) * 100.0) if completed_trades else 0.0
        avg_pnl = (pnl_total / len(completed_trades)) if completed_trades else 0.0
        avg_win = (sum(t.pnl for t in wins) / len(wins)) if wins else 0.0
        avg_loss = (sum(t.pnl for t in losses) / len(losses)) if losses else 0.0

        logger.info(
            f"Backtest finished for {symbol} on {timeframe}: "
            f"PnL={pnl_total:.2f}, balance={self.balance:.2f}, "
            f"trades={len(completed_trades)}, winrate={winrate:.1f}%, "
            f"avg_pnl={avg_pnl:.2f}, avg_win={avg_win:.2f}, avg_loss={avg_loss:.2f}"
        )

        return {
            "pnl_total": pnl_total,
            "final_balance": self.balance,
            "num_trades": len(completed_trades),
            "winrate": winrate,
            "avg_pnl": avg_pnl,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
        }
