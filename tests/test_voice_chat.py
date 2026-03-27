from __future__ import annotations

from pathlib import Path

from terminal_test.action_runtime import ActionExecutionResult
from terminal_test.config import ChatConfig, VoiceConfig
from terminal_test.session import resolve_transcript_path
from terminal_test.transcript import load_events
from terminal_test.voice_chat import VoiceChatSession


class _FakeProvider:
    def generate_reply(self, messages, config) -> str:
        assert config.provider == "openai"
        assert messages[-1]["content"] == "hello from audio"
        return '{"command":"terminal_send_text_and_enter","args":{"target":"terminal_front_tab","text":"Hi"},"text":"Sending that in Terminal."}'


class _FakeTranscriber:
    def transcribe_wav(self, wav_bytes: bytes) -> str:
        assert wav_bytes == b"wav-bytes"
        return "hello from audio"


def test_voice_chat_process_audio_writes_transcript(tmp_path: Path) -> None:
    playback_calls: list[tuple[str, str]] = []
    executed_commands: list[str] = []

    class _FakeActionRuntime:
        def execute(self, decision):
            executed_commands.append(str(decision.command))
            return ActionExecutionResult(
                spoken_text="Sending that in Terminal.",
                success=True,
                command=decision.command,
                result=None,
            )

    session = VoiceChatSession(
        chat_config=ChatConfig(provider="openai", model="m", api_key="k"),
        voice_config=VoiceConfig(
            stt_provider="gemini",
            stt_model="stt",
            stt_api_key="k",
            playback_enabled=True,
            playback_voice="Samantha",
        ),
        transcript_dir=tmp_path / "sessions",
        chat_provider=_FakeProvider(),
        transcriber=_FakeTranscriber(),
        playback_fn=lambda text, cfg: playback_calls.append((text, cfg.playback_voice)),
        action_runtime=_FakeActionRuntime(),
    )
    session.writer.append("session_started", mode="voice_chat")

    session._process_audio_bytes(b"wav-bytes")

    transcript_path = resolve_transcript_path(tmp_path / "sessions", session.session_id)
    events = load_events(transcript_path)
    event_names = [event["event"] for event in events]
    assert "audio_captured" in event_names
    assert "transcription_completed" in event_names
    assert "user_input" in event_names
    assert "assistant_action" in event_names
    assert "action_result" in event_names
    assert "assistant_output" in event_names
    assert "playback_completed" in event_names
    assert playback_calls == [("Sending that in Terminal.", "Samantha")]
    assert executed_commands == ["terminal_send_text_and_enter"]
