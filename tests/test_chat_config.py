from __future__ import annotations

from pathlib import Path

from terminal_test.config import resolve_chat_config


def test_resolve_chat_config_from_env_file(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "LLM_PROVIDER=gemini\nGEMINI_API_KEY=test-key\nGEMINI_MODEL=gemini-test\n",
        encoding="utf-8",
    )

    config = resolve_chat_config(env_path=env_path)

    assert config.provider == "gemini"
    assert config.api_key == "test-key"
    assert config.model == "gemini-test"
    assert config.prompt_profile == "terminal_action_v1"


def test_resolve_chat_config_rejects_missing_provider_key(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("LLM_PROVIDER=grok\n", encoding="utf-8")

    try:
        resolve_chat_config(env_path=env_path)
    except ValueError as exc:
        assert "XAI_API_KEY" in str(exc)
    else:
        raise AssertionError("Expected missing API key validation error.")


def test_resolve_voice_config_accepts_gemini_provider(tmp_path: Path) -> None:
    from terminal_test.config import resolve_voice_config

    env_path = tmp_path / ".env"
    env_path.write_text(
        "STT_PROVIDER=gemini\nGEMINI_API_KEY=test-key\nGEMINI_STT_MODEL=gemini-stt\n",
        encoding="utf-8",
    )

    config = resolve_voice_config(env_path=env_path)

    assert config.stt_provider == "gemini"
    assert config.stt_api_key == "test-key"
    assert config.stt_model == "gemini-stt"
