from __future__ import annotations

import itertools
from pathlib import Path

from loguru import logger

from backtest.runner import CsvBacktester
from config.settings import get_default_settings


def main() -> None:
    settings = get_default_settings()
    settings.mode = "backtest"
    settings.backtest.enabled = True

    symbol = "BTC/USDT"
    timeframe = "15m"

    # Сетки параметров для перебора
    fast_emas = [10, 20]
    slow_emas = [50, 100]
    rsi_periods = [14]
    rsi_overboughts = [60, 65, 70]
    rsi_oversolds = [30, 35, 40]
    atr_periods = [14]
    max_atr_pcts = [1.5, 2.0, 2.5]

    results_path = Path("opt_results.csv")
    results_path.write_text(
        "fast_ema,slow_ema,rsi_period,rsi_overbought,rsi_oversold,atr_period,max_atr_pct,"
        "pnl_total,final_balance,num_trades,winrate,avg_pnl,avg_win,avg_loss\n",
        encoding="utf-8",
    )

    combo_num = 0
    for fast_ema, slow_ema, rsi_p, rsi_ob, rsi_os, atr_p, max_atr in itertools.product(
        fast_emas,
        slow_emas,
        rsi_periods,
        rsi_overboughts,
        rsi_oversolds,
        atr_periods,
        max_atr_pcts,
    ):
        combo_num += 1
        logger.info(
            f"=== Combo {combo_num}: fast={fast_ema}, slow={slow_ema}, "
            f"rsi_p={rsi_p}, ob={rsi_ob}, os={rsi_os}, atr_p={atr_p}, max_atr={max_atr} ==="
        )

        # применяем параметры к settings.strategy
        s = settings.strategy
        s.fast_ema_period = fast_ema
        s.slow_ema_period = slow_ema
        s.rsi_period = rsi_p
        s.rsi_overbought = rsi_ob
        s.rsi_oversold = rsi_os
        s.atr_period = atr_p

        # max_atr_pct используется внутри стратегии V2
        # в нашем TrendPullbackStrategyV2 он задаётся в конструкторе,
        # поэтому проще каждый раз создавать новый CsvBacktester с новыми настройками
        settings.risk.max_daily_loss_pct = 5.0  # можно крутить отдельно

        backtester = CsvBacktester(settings)
        # перезаписываем max_atr_pct в самой стратегии
        backtester.strategy.max_atr_pct = max_atr

        stats = backtester.run_for_symbol(symbol=symbol, timeframe=timeframe)

        line = (
            f"{fast_ema},{slow_ema},{rsi_p},{rsi_ob},{rsi_os},{atr_p},{max_atr},"
            f"{stats['pnl_total']:.2f},{stats['final_balance']:.2f},{stats['num_trades']},"
            f"{stats['winrate']:.2f},{stats['avg_pnl']:.2f},{stats['avg_win']:.2f},{stats['avg_loss']:.2f}\n"
        )
        with results_path.open("a", encoding="utf-8") as f:
            f.write(line)

    logger.info(f"Optimization finished. Results saved to {results_path}")


if __name__ == "__main__":
    main()
