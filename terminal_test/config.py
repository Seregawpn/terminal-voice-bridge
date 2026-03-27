from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


DEFAULT_MODELS = {
    "openai": "gpt-4.1-mini",
    "gemini": "gemini-2.5-flash",
    "grok": "grok-3-mini",
}


@dataclass(slots=True)
class ChatConfig:
    provider: str
    model: str
    api_key: str
    system_prompt: str | None = None
    prompt_profile: str = "terminal_action_v1"


@dataclass(slots=True)
class VoiceConfig:
    stt_provider: str
    stt_model: str
    stt_api_key: str
    playback_enabled: bool
    playback_voice: str


def load_dotenv(path: Path | None) -> dict[str, str]:
    values: dict[str, str] = {}
    if path is None or not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, raw_value = line.split("=", 1)
        key = key.strip()
        value = raw_value.strip().strip('"').strip("'")
        if key:
            values[key] = value
    return values


def resolve_chat_config(
    *,
    provider_override: str | None = None,
    model_override: str | None = None,
    env_path: Path | None = None,
) -> ChatConfig:
    dotenv_values = load_dotenv(env_path)

    def _get(name: str) -> str | None:
        return os.environ.get(name) or dotenv_values.get(name)

    provider = (provider_override or _get("LLM_PROVIDER") or "openai").strip().lower()
    if provider not in DEFAULT_MODELS:
        raise ValueError(
            f"Unsupported provider '{provider}'. Supported: {sorted(DEFAULT_MODELS)}"
        )

    model_env_key = f"{provider.upper()}_MODEL"
    model = (model_override or _get(model_env_key) or DEFAULT_MODELS[provider]).strip()
    if not model:
        raise ValueError(f"Missing model for provider '{provider}'.")

    api_key_env = {
        "openai": "OPENAI_API_KEY",
        "gemini": "GEMINI_API_KEY",
        "grok": "XAI_API_KEY",
    }[provider]
    api_key = (_get(api_key_env) or "").strip()
    if not api_key:
        raise ValueError(f"Missing API key: set {api_key_env} in environment or .env.")

    system_prompt = (_get("LLM_SYSTEM_PROMPT") or "").strip() or None
    return ChatConfig(
        provider=provider,
        model=model,
        api_key=api_key,
        system_prompt=system_prompt,
        prompt_profile="terminal_action_v1",
    )


def resolve_voice_config(*, env_path: Path | None = None) -> VoiceConfig:
    dotenv_values = load_dotenv(env_path)

    def _get(name: str) -> str | None:
        return os.environ.get(name) or dotenv_values.get(name)

    stt_provider = (_get("STT_PROVIDER") or "openai").strip().lower()
    if stt_provider not in {"openai", "gemini"}:
        raise ValueError("Supported STT providers: openai, gemini.")
    if stt_provider == "openai":
        stt_model = (_get("OPENAI_STT_MODEL") or "gpt-4o-mini-transcribe").strip()
        stt_api_key = (_get("OPENAI_API_KEY") or "").strip()
        if not stt_api_key:
            raise ValueError("Missing API key: set OPENAI_API_KEY for voice STT.")
    else:
        stt_model = (_get("GEMINI_STT_MODEL") or _get("GEMINI_MODEL") or "gemini-2.5-flash").strip()
        stt_api_key = (_get("GEMINI_API_KEY") or "").strip()
        if not stt_api_key:
            raise ValueError("Missing API key: set GEMINI_API_KEY for voice STT.")

    playback_enabled = (_get("PLAYBACK_ENABLED") or "true").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }
    playback_voice = (_get("PLAYBACK_VOICE") or "Samantha").strip() or "Samantha"
    return VoiceConfig(
        stt_provider=stt_provider,
        stt_model=stt_model,
        stt_api_key=stt_api_key,
        playback_enabled=playback_enabled,
        playback_voice=playback_voice,
    )
