import argparse

from loguru import logger

from backtest.runner import CsvBacktester
from config.settings import AppSettings, get_default_settings
from execution.live_runner import LiveTradingLoop


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Crypto trading bot")
    parser.add_argument(
        "--mode",
        choices=["backtest", "live"],
        default="backtest",
        help="Режим работы бота",
    )
    parser.add_argument(
        "--symbol",
        type=str,
        default="BTC/USDT",
        help="Торговый символ",
    )
    parser.add_argument(
        "--timeframe",
        type=str,
        default="15m",
        help="Таймфрейм свечей",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings: AppSettings = get_default_settings()
    settings.mode = args.mode

    logger.add("logs/trading.log", level=settings.logging_level, rotation="10 MB")

    symbol = args.symbol
    timeframe = args.timeframe

    if settings.mode == "backtest":
        logger.info(f"Running backtest for {symbol} on {timeframe}")
        settings.backtest.enabled = True

        # пока тестируем только один символ из аргумента
        backtester = CsvBacktester(settings)
        stats = backtester.run_for_symbol(symbol=symbol, timeframe=timeframe)
        logger.info(f"Backtest stats: {stats}")

    else:
        logger.info(f"Running LIVE trading for {symbol} on {timeframe}")
        loop = LiveTradingLoop(settings)
        loop.run_symbol(symbol=symbol, timeframe=timeframe)


if __name__ == "__main__":
    main()
