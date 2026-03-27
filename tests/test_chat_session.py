from __future__ import annotations

from pathlib import Path

from terminal_test.action_runtime import ActionExecutionResult
from terminal_test.chat_session import ChatSession
from terminal_test.config import ChatConfig
from terminal_test.session import resolve_transcript_path
from terminal_test.transcript import find_last_event, load_events


class _FakeProvider:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    def generate_reply(self, messages, config) -> str:
        self.calls.append(list(messages))
        assert config.provider == "openai"
        return "Mocked answer"


def test_chat_session_writes_assistant_output(tmp_path: Path, monkeypatch) -> None:
    transcript_dir = tmp_path / "sessions"
    provider = _FakeProvider()
    config = ChatConfig(provider="openai", model="fake-model", api_key="key")
    session = ChatSession(config, transcript_dir, provider)

    inputs = iter(["Hello", "quit"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))

    exit_code = session.run_interactive()

    assert exit_code == 0
    transcript_path = resolve_transcript_path(transcript_dir, session.session_id)
    events = load_events(transcript_path)
    assert [event["event"] for event in events] == [
        "session_started",
        "user_input",
        "assistant_output",
        "session_completed",
    ]
    last_assistant = find_last_event(transcript_path, "assistant_output")
    assert last_assistant is not None
    assert last_assistant["data"]["text"] == "Mocked answer"


class _ActionProvider:
    def generate_reply(self, messages, config) -> str:
        _ = messages, config
        return '{"command":"terminal_send_text_and_enter","args":{"target":"terminal_front_tab","text":"Hi"},"text":"Sending that in Terminal."}'


class _FakeActionRuntime:
    def __init__(self) -> None:
        self.commands: list[str] = []

    def execute(self, decision):
        self.commands.append(str(decision.command))
        return ActionExecutionResult(
            spoken_text="Sending that in Terminal.",
            success=True,
            command=decision.command,
            result=None,
        )


def test_chat_session_executes_terminal_action_json(tmp_path: Path, monkeypatch) -> None:
    transcript_dir = tmp_path / "sessions"
    runtime = _FakeActionRuntime()
    session = ChatSession(
        ChatConfig(provider="openai", model="m", api_key="k"),
        transcript_dir,
        _ActionProvider(),
        action_runtime=runtime,
    )

    inputs = iter(["Send hi", "quit"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))

    exit_code = session.run_interactive()

    assert exit_code == 0
    transcript_path = resolve_transcript_path(transcript_dir, session.session_id)
    events = load_events(transcript_path)
    assert any(event["event"] == "assistant_action" for event in events)
    assert any(event["event"] == "action_result" for event in events)
    assert runtime.commands == ["terminal_send_text_and_enter"]
