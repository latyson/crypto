import ccxt
import pandas as pd
from datetime import datetime, timedelta, timezone
from pathlib import Path

EXCHANGE = "binance"
SYMBOLS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT"]
TIMEFRAMES = ["15m", "1h"]       # можно добавить "5m", "4h", "1d"
DAYS_BACK = 60                   # сколько дней истории качать


def fetch_ohlcv_for(symbol: str, timeframe: str, days_back: int) -> pd.DataFrame:
    exchange_cls = getattr(ccxt, EXCHANGE)
    ex = exchange_cls({"enableRateLimit": True})
    since = int((datetime.now(timezone.utc) - timedelta(days=days_back)).timestamp() * 1000)

    all_rows = []
    limit = 1000
    while True:
        ohlcv = ex.fetch_ohlcv(symbol, timeframe=timeframe, since=since, limit=limit)
        if not ohlcv:
            break
        all_rows.extend(ohlcv)
        # ccxt: последний timestamp
        last_ts = ohlcv[-1][0]
        # сдвигаем since вперёд
        since = last_ts + 1
        if len(ohlcv) < limit:
            break

    df = pd.DataFrame(all_rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    return df


def main():
    out_dir = Path("data/historical")
    out_dir.mkdir(parents=True, exist_ok=True)

    for symbol in SYMBOLS:
        for tf in TIMEFRAMES:
            print(f"Downloading {symbol} {tf} for last {DAYS_BACK} days...")
            df = fetch_ohlcv_for(symbol, tf, DAYS_BACK)
            sym_clean = symbol.replace("/", "")
            out_path = out_dir / f"{sym_clean}_{tf}.csv"
            df.to_csv(out_path, index=False)
            print(f"Saved {len(df)} rows to {out_path}")


if __name__ == "__main__":
    main()
