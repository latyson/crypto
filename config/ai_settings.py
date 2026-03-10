from dataclasses import dataclass


@dataclass
class AISettings:
    enabled: bool = False
    model: str = "gpt-4.1-mini"   # или нужная тебе модель
    api_key_env_var: str = "OPENAI_API_KEY"   # ВАЖНО: тут ИМЯ переменной, а не сам ключ
    max_news_items: int = 20


def get_ai_settings() -> AISettings:
    return AISettings()
