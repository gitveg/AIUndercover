import os
import json
import time
from openai import OpenAI, RateLimitError, AuthenticationError, APIConnectionError


PROVIDERS = {
    "deepseek": {
        "api_key_env": "DEEPSEEK_API_KEY",
        "base_url_env": "DEEPSEEK_API_URL",
        "model_env": "DEEPSEEK_MODEL",
        "temperature_env": "DEEPSEEK_TEMPERATURE",
        "default_base_url": "https://api.deepseek.com",
        "default_model": "deepseek-chat",
    },
    "kimi": {
        "api_key_env": "KIMI_API_KEY",
        "base_url_env": "KIMI_BASE_URL",
        "model_env": "KIMI_MODEL",
        "temperature_env": "KIMI_TEMPERATURE",
        "default_base_url": "https://api.moonshot.cn/v1",
        "default_model": "kimi-k2.6",
    },
}

_clients: dict[str, OpenAI] = {}

# Don't retry these — they won't succeed
_NO_RETRY = (RateLimitError, AuthenticationError)


def _load_env():
    from dotenv import load_dotenv
    env_path = os.path.join(os.path.dirname(__file__), '..', '..', '.env')
    load_dotenv(env_path)


def get_client(provider: str = "deepseek") -> OpenAI:
    if provider not in PROVIDERS:
        provider = "deepseek"

    if provider not in _clients:
        _load_env()
        cfg = PROVIDERS[provider]
        _clients[provider] = OpenAI(
            api_key=os.getenv(cfg["api_key_env"], ''),
            base_url=os.getenv(cfg["base_url_env"], cfg["default_base_url"]),
        )
    return _clients[provider]


def get_model(provider: str = "deepseek") -> str:
    if provider not in PROVIDERS:
        provider = "deepseek"
    cfg = PROVIDERS[provider]
    return os.getenv(cfg["model_env"], cfg["default_model"])


def get_temperature(provider: str, temperature: float) -> float:
    if provider not in PROVIDERS:
        provider = "deepseek"
    cfg = PROVIDERS[provider]
    fixed = os.getenv(cfg["temperature_env"], '')
    if fixed:
        return float(fixed)
    if provider == "kimi":
        return 1.0
    return temperature


def _call_api(provider: str, messages: list[dict], temperature: float,
              max_tokens: int) -> str:
    """Call API with 1 retry on transient errors only. Non-retryable errors fail fast."""
    client = get_client(provider)
    model = get_model(provider)
    temp = get_temperature(provider, temperature)

    for attempt in range(2):
        try:
            if attempt > 0:
                time.sleep(2)
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temp,
                max_tokens=max_tokens,
                timeout=60,
            )
            content = response.choices[0].message.content
            return (content or "").strip()
        except _NO_RETRY:
            raise
        except (APIConnectionError, TimeoutError) as e:
            if attempt == 0:
                print(f"[API] Transient error, retrying: {e}")
                continue
            raise


def chat(messages: list[dict], temperature: float = 0.7,
         max_tokens: int = 4000, provider: str = "deepseek") -> str:
    return _call_api(provider, messages, temperature, max_tokens)


def chat_json(messages: list[dict], temperature: float = 0.5,
              provider: str = "deepseek") -> dict:
    text = _call_api(provider, messages, temperature, 4000)
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0].strip()
    elif "```" in text:
        text = text.split("```")[1].split("```")[0].strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"raw": text}
