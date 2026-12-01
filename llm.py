"""Tiny LLM client. Supports Anthropic (Claude) and Google Gemini via plain REST.
Retries automatically on 'high demand' errors and falls back to other models."""
import time
import requests

DEFAULT_MODELS = {
    "Anthropic (Claude)": "claude-sonnet-5-5",
    "Google Gemini": "gemini-2.5-flash",
}
# Tried in order if the chosen model is overloaded
FALLBACKS = {
    "Anthropic (Claude)": ["claude-haiku-5-5"],
    "Google Gemini": [],  # filled automatically from your account (see _gemini_models)
}
RETRY_CODES = {429, 500, 502, 503, 504}
TRIES_PER_MODEL = 2


class LLMError(Exception):
    pass


_SKIP = ("image", "tts", "live", "audio", "embedding", "robotics", "computer", "vision")
_cache = {}


def _gemini_models(api_key):
    """Ask Google which models this key can really use (names change often)."""
    if api_key in _cache:
        return _cache[api_key]
    names = []
    try:
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                         params={"key": api_key, "pageSize": 200}, timeout=30)
        if r.status_code == 200:
            for m in r.json().get("models", []):
                n = m["name"].replace("models/", "")
                if ("generateContent" in m.get("supportedGenerationMethods", [])
                        and "flash" in n and not any(x in n for x in _SKIP)):
                    names.append(n)
    except requests.RequestException:
        pass
    # stable names first (no preview/exp), newest first
    names.sort(key=lambda n: (("preview" in n) or ("exp" in n), n), reverse=False)
    stable = [n for n in names if "preview" not in n and "exp" not in n]
    rest = [n for n in names if n not in stable]
    stable.sort(reverse=True)
    rest.sort(reverse=True)
    _cache[api_key] = stable + rest
    return _cache[api_key]


def _request(prompt, system, provider, api_key, model):
    """Returns (status_code, text_or_error)."""
    if provider == "Anthropic (Claude)":
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": model, "max_tokens": 8000, "system": system,
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=120,
        )
        if r.status_code != 200:
            return r.status_code, r.text[:300]
        return 200, "".join(b.get("text", "") for b in r.json()["content"])

    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key": api_key},
        json={"systemInstruction": {"parts": [{"text": system}]},
              "contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json"}},
        timeout=120,
    )
    if r.status_code != 200:
        return r.status_code, r.text[:300]
    return 200, r.json()["candidates"][0]["content"]["parts"][0]["text"]


def call_llm(prompt: str, system: str, provider: str, api_key: str, model: str = "") -> str:
    if not api_key:
        raise LLMError("API key is missing. Add it in the sidebar or in the .env file.")
    models = [model or DEFAULT_MODELS[provider]]
    extra = _gemini_models(api_key) if provider == "Google Gemini" else FALLBACKS[provider]
    models += [m for m in extra if m not in models][:5]

    last = ""
    for m in models:
        for attempt in range(TRIES_PER_MODEL):
            try:
                status, out = _request(prompt, system, provider, api_key, m)
            except requests.RequestException as e:
                status, out = 0, f"Network error: {e}"
            if status == 200:
                return out
            last = f"{provider} error {status} ({m}): {out}"
            if status not in RETRY_CODES and status != 0:
                # 400/401/403/404 etc: a different model may exist, but a wrong key will not fix itself
                if status in (401, 403):
                    raise LLMError(last)
                break  # try next model (e.g. model name not found)
            time.sleep(2 * (attempt + 1))  # 2s, 4s, 6s
    raise LLMError("All models are busy or unavailable right now. Please try again in a minute.\n\n" + last)
