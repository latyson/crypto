import requests
import json


class LocalLLMAssistant:
    def __init__(self, model: str = "llama3"):
        self.model = model
        self.url = "http://localhost:11434/api/generate"

    def analyze_market(self, symbol: str, signals_summary: str, news_summary: str = "") -> str:
        prompt = f"""
Ты помогаешь крипто-трейдеру как аналитик.
Даны:
- инструмент: {symbol}
- краткое описание последних сигналов/индикаторов:
{signals_summary}

- краткое описание новостей/фона (может быть пустым):
{news_summary}

Сделай короткий вывод (2–4 предложения):
- какой сейчас режим рынка для этого актива (тренд/флэт, риск-он/офф),
- насколько разумно усиливать/ослаблять риск,
- чего избегать (например, контртренда, торговли в новости и т.п.).
Пиши по-русски, без воды.
"""
        data = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }
        resp = requests.post(self.url, json=data, timeout=60)
        resp.raise_for_status()
        out = resp.json()
        return out.get("response", "").strip()
