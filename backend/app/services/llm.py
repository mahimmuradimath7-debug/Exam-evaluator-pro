"""Multi-provider LLM wrapper (Gemini, OpenRouter, Groq, Ollama, Anthropic) with demo fallback."""
import base64
import json
import re
import time
from functools import lru_cache

from ..config import get_settings

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
OPENAI_ENDPOINTS = {
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
}


class LLMError(Exception):
    pass


def parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise LLMError("Model did not return JSON")
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError as e:
        raise LLMError(f"Invalid JSON from model: {e}")


def _supports_vision(provider: str, model: str) -> bool:
    if provider in ("gemini", "anthropic", "openrouter"):
        return True
    low = model.lower()
    return any(tok in low for tok in ("vision", "-vl", "vl:", "llava", "minicpm", "moondream", "gemma3", "llama-4", "scout", "maverick"))


class LLM:
    def __init__(self):
        s = get_settings()
        self._anthropic_clients: dict[str, object] = {}
        self._ollama_base = (s.ollama_base_url or "").strip().rstrip("/")
        defaults = {
            "anthropic": s.anthropic_model,
            "gemini": s.gemini_model,
            "openrouter": s.openrouter_model,
            "groq": s.groq_model,
            "ollama": s.ollama_model,
        }
        keys = {
            "anthropic": s.anthropic_api_key.strip(),
            "gemini": s.gemini_api_key.strip(),
            "openrouter": s.openrouter_api_key.strip(),
            "groq": s.groq_api_key.strip(),
            "ollama": self._ollama_base,
        }
        pref = (s.llm_provider or "auto").lower().strip()
        if pref == "auto":
            order = ["anthropic", "gemini", "openrouter", "groq", "ollama"]
        elif pref in keys:
            order = [pref]
        else:
            order = []

        self.providers: list[tuple[str, str, str]] = []
        override = (s.llm_model or "").strip()
        for idx, p in enumerate(order):
            if keys[p]:
                model = override if (override and (pref != "auto" or idx == 0 or not self.providers)) else defaults[p]
                self.providers.append((p, keys[p], model))
        self._fallback_model = override or defaults.get(pref, s.gemini_model)

    @property
    def available(self) -> bool:
        return bool(self.providers)

    @property
    def model(self) -> str:
        if not self.providers:
            return self._fallback_model
        p, _, m = self.providers[0]
        return f"{p}:{m}"

    def _post_json(self, url: str, payload: dict, headers: dict[str, str] | None = None,
                   params: dict[str, str] | None = None, timeout: float = 60.0) -> dict:
        import httpx

        delay = 1.0
        for attempt in range(3):
            try:
                resp = httpx.post(url, json=payload, headers=headers, params=params, timeout=timeout)
            except httpx.ConnectError as e:
                raise LLMError(str(e))
            except httpx.HTTPError as e:
                if attempt < 2:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise LLMError(str(e))
            if resp.status_code in (429, 503) and attempt < 2:
                time.sleep(delay)
                delay *= 2
                continue
            if resp.status_code >= 400:
                raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}")
            return resp.json()
        raise LLMError("LLM request retries exhausted")

    def _call_anthropic(self, api_key: str, model: str, system: str, user: str,
                        images_png: list[bytes] | None, max_tokens: int) -> dict:
        if api_key not in self._anthropic_clients:
            import anthropic
            self._anthropic_clients[api_key] = anthropic.Anthropic(api_key=api_key)
        client = self._anthropic_clients[api_key]
        content: list[dict] = []
        for img in images_png or []:
            content.append({"type": "image", "source": {
                "type": "base64", "media_type": "image/png",
                "data": base64.b64encode(img).decode()}})
        content.append({"type": "text", "text": user})
        kwargs = dict(model=model, max_tokens=max_tokens, system=system,
                      messages=[{"role": "user", "content": content}])
        try:
            resp = client.messages.create(temperature=0, **kwargs)
        except Exception as e:  # some models reject sampling params; retry without
            if "temperature" in str(e).lower():
                resp = client.messages.create(**kwargs)
            else:
                raise LLMError(str(e))
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        return parse_json(text)

    def _call_gemini(self, api_key: str, model: str, system: str, user: str,
                     images_png: list[bytes] | None, max_tokens: int) -> dict:
        parts: list[dict] = []
        for img in images_png or []:
            parts.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(img).decode()}})
        parts.append({"text": user})
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json",
            },
        }
        url = GEMINI_URL.format(model=model)
        try:
            data = self._post_json(url, payload, params={"key": api_key})
        except LLMError as e:
            if "responseMimeType" in str(e) or "400" in str(e):
                payload["generationConfig"].pop("responseMimeType", None)
                data = self._post_json(url, payload, params={"key": api_key})
            else:
                raise
        cands = data.get("candidates") or []
        if not cands:
            raise LLMError(f"Gemini returned no candidates: {data}")
        text = "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", []))
        return parse_json(text)

    def _call_openai_compat(self, provider: str, api_key: str, model: str, system: str, user: str,
                            images_png: list[bytes] | None, max_tokens: int) -> dict:
        if images_png:
            user_content: str | list[dict] = [
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64.b64encode(img).decode()}"}}
                for img in images_png
            ] + [{"type": "text", "text": user}]
        else:
            user_content = user
        payload = {
            "model": model,
            "temperature": 0,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
        }
        headers = {"Authorization": f"Bearer {api_key}"} if provider != "ollama" else {}
        url = f"{api_key}/v1/chat/completions" if provider == "ollama" else OPENAI_ENDPOINTS[provider]
        timeout = 180.0 if provider == "ollama" else 60.0
        data = self._post_json(url, payload, headers=headers, timeout=timeout)
        choices = data.get("choices") or []
        if not choices:
            raise LLMError(f"{provider} returned no choices: {data}")
        msg = choices[0].get("message", {}).get("content", "")
        if isinstance(msg, list):
            msg = "".join(p.get("text", "") for p in msg if isinstance(p, dict))
        return parse_json(str(msg))

    def complete_json(self, system: str, user: str, images_png: list[bytes] | None = None,
                      max_tokens: int = 2500) -> dict:
        if not self.providers:
            raise LLMError("No API key configured")
        last_err: Exception | None = None
        for provider, api_key, model in self.providers:
            if images_png and not _supports_vision(provider, model):
                continue
            try:
                if provider == "anthropic":
                    return self._call_anthropic(api_key, model, system, user, images_png, max_tokens)
                if provider == "gemini":
                    return self._call_gemini(api_key, model, system, user, images_png, max_tokens)
                return self._call_openai_compat(provider, api_key, model, system, user, images_png, max_tokens)
            except LLMError as e:
                last_err = e
                continue
            except Exception as e:
                last_err = LLMError(str(e))
                continue
        raise LLMError(str(last_err or "No provider supports this request"))


@lru_cache
def get_llm() -> LLM:
    return LLM()
