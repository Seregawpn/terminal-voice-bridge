from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Protocol
from urllib import error, request

from .config import ChatConfig


class ChatProvider(Protocol):
    def generate_reply(self, messages: list[dict[str, str]], config: ChatConfig) -> str: ...


@dataclass(slots=True)
class HttpChatProvider:
    name: str
    endpoint: str
    headers_factory: callable
    payload_factory: callable
    response_parser: callable

    def generate_reply(self, messages: list[dict[str, str]], config: ChatConfig) -> str:
        payload = self.payload_factory(messages, config)
        headers = self.headers_factory(config)
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            self.endpoint.format(model=config.model, api_key=config.api_key),
            data=body,
            headers=headers,
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=60) as response:
                raw = response.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"{self.name} API HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"{self.name} API request failed: {exc.reason}") from exc
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"{self.name} API returned invalid JSON.") from exc
        text = self.response_parser(parsed)
        if not text:
            raise RuntimeError(f"{self.name} API returned empty content.")
        return text


def _openai_headers(config: ChatConfig) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
    }


def _openai_payload(messages: list[dict[str, str]], config: ChatConfig) -> dict:
    return {"model": config.model, "messages": messages}


def _openai_response(payload: dict) -> str:
    choices = payload.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    return str(message.get("content") or "").strip()


def _gemini_headers(_config: ChatConfig) -> dict[str, str]:
    return {"Content-Type": "application/json"}


def _gemini_payload(messages: list[dict[str, str]], config: ChatConfig) -> dict:
    system_instruction = None
    contents = []
    for item in messages:
        role = item.get("role")
        text = str(item.get("content") or "")
        if not text:
            continue
        if role == "system":
            system_instruction = {"parts": [{"text": text}]}
            continue
        gemini_role = "model" if role == "assistant" else "user"
        contents.append({"role": gemini_role, "parts": [{"text": text}]})
    payload = {"contents": contents}
    if system_instruction:
        payload["systemInstruction"] = system_instruction
    return payload


def _gemini_response(payload: dict) -> str:
    candidates = payload.get("candidates") or []
    if not candidates:
        return ""
    content = candidates[0].get("content") or {}
    parts = content.get("parts") or []
    texts = [str(part.get("text") or "").strip() for part in parts if part.get("text")]
    return "\n".join([item for item in texts if item]).strip()


PROVIDERS: dict[str, ChatProvider] = {
    "openai": HttpChatProvider(
        name="OpenAI",
        endpoint="https://api.openai.com/v1/chat/completions",
        headers_factory=_openai_headers,
        payload_factory=_openai_payload,
        response_parser=_openai_response,
    ),
    "grok": HttpChatProvider(
        name="xAI",
        endpoint="https://api.x.ai/v1/chat/completions",
        headers_factory=_openai_headers,
        payload_factory=_openai_payload,
        response_parser=_openai_response,
    ),
    "gemini": HttpChatProvider(
        name="Gemini",
        endpoint="https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",
        headers_factory=_gemini_headers,
        payload_factory=_gemini_payload,
        response_parser=_gemini_response,
    ),
}


def get_provider(name: str) -> ChatProvider:
    try:
        return PROVIDERS[name]
    except KeyError as exc:
        raise ValueError(f"Unsupported provider '{name}'. Supported: {sorted(PROVIDERS)}") from exc
