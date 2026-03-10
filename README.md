## Crypto Trading Bot (Spot & Futures, News + Sentiment)

Python-проект для автоматической крипто-торговли на централизованных биржах (Binance/Bybit/OKX и др.) с:
- модульным слоем данных (рынок + новости/сентимент),
- теханализом и многотаймфреймовыми сигналами,
- учётом новостного фона и сентимента,
- риск- и мани-менеджментом,
- возможностью бэктеста на исторических данных.

### Структура проекта

- `config` — конфигурация и параметры.
- `data_provider` — источники рыночных данных и новостей.
- `feature_engineering` — индикаторы и признаки.
- `news_sentiment` — анализ новостей и соцсетей.
- `strategy` — логика принятия решений (BUY/SELL/HOLD/NO_TRADE).
- `risk` — риск- и мани-менеджмент.
- `backtest` — бэктест на исторических данных.
- `execution` — live-исполнение сделок.
- `main.py` — точка входа.

### Быстрый старт (после создания всех файлов)

```bash
cd crypto_trading_bot
pip install -r requirements.txt
python main.py --mode backtest --symbol BTC/USDT --timeframe 5m