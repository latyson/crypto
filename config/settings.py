from dataclasses import dataclass, field
from typing import List, Literal


ExchangeType = Literal["binance", "bybit", "okx", "paper"]
MarketType = Literal["spot", "futures"]


@dataclass
class RiskSettings:
    account_currency: str = "USDT"
    risk_per_trade_pct: float = 0.5  # 0.5–2%
    max_daily_loss_pct: float = 1.0
    max_weekly_loss_pct: float = 12.0
    max_open_positions: int = 3
    use_trailing_stop: bool = True
    trailing_stop_atr_multiplier: float = 1.5
    hard_stop_atr_multiplier: float = 2.0


@dataclass
class SymbolConfig:
    symbol: str
    enabled: bool = True
    base_timeframe: str = "5m"
    higher_timeframe: str = "4h"


@dataclass
class StrategySettings:
    name: str = "trend_following_with_sentiment"
    mode: Literal["trend_following", "mean_reversion"] = "mean_reversion"
    timeframes: List[str] = field(default_factory=lambda: ["5m", "15m", "1h", "4h"])
    atr_period: int = 14
    rsi_period: int = 14
    rsi_overbought: int = 70
    rsi_oversold: int = 30
    fast_ema_period: int = 10
    slow_ema_period: int = 30
    enable_news_filter: bool = True
    min_market_sentiment: float = -0.5
    sentiment_long_threshold: float = 0.1
    sentiment_short_threshold: float = -0.1
    extreme_negative_threshold: float = -0.8
    volatility_filter_enabled: bool = True
    max_atr_percent_of_price: float = 2.0


@dataclass
class NewsSettings:
    providers: List[str] = field(default_factory=lambda: ["dummy"])
    languages: List[str] = field(default_factory=lambda: ["en", "ru"])
    lookback_minutes: int = 60


@dataclass
class ExchangeSettings:
    exchange: ExchangeType = "binance"
    market_type: MarketType = "spot"
    api_key: str | None = None
    api_secret: str | None = None
    password: str | None = None
    rate_limit: bool = True
    testnet: bool = False
    symbols: List[SymbolConfig] = field(
        default_factory=lambda: [
            SymbolConfig("BTC/USDT"),
            SymbolConfig("ETH/USDT"),
            SymbolConfig("SOL/USDT"),
            SymbolConfig("BNB/USDT"),
        ]
    )


@dataclass
class BacktestSettings:
    enabled: bool = False
    data_path: str = "data/historical"
    initial_balance: float = 10_000.0
    commission_pct: float = 0.1 / 100


@dataclass
class AppSettings:
    mode: Literal["backtest", "live"] = "backtest"
    logging_level: str = "INFO"
    risk: RiskSettings = field(default_factory=RiskSettings)
    strategy: StrategySettings = field(default_factory=StrategySettings)
    news: NewsSettings = field(default_factory=NewsSettings)
    exchange: ExchangeSettings = field(default_factory=ExchangeSettings)
    backtest: BacktestSettings = field(default_factory=BacktestSettings)


def get_default_settings() -> AppSettings:
    return AppSettings()
