from __future__ import annotations

from pathlib import Path

from terminal_test.session import TerminalSession, resolve_transcript_path
from terminal_test.transcript import find_last_event, load_events, tail_events


def test_scripted_session_captures_user_input_and_output(tmp_path: Path) -> None:
    transcript_dir = tmp_path / "sessions"
    command = [
        "/bin/sh",
        "-lc",
        'printf "ready\\n"; read line; printf "answer:%s\\n" "$line"',
    ]
    session = TerminalSession(command, transcript_dir)

    exit_code = session.run_scripted(["hello terminal"])

    assert exit_code == 0
    transcript_path = resolve_transcript_path(transcript_dir, session.session_id)
    events = load_events(transcript_path)
    event_names = [event["event"] for event in events]
    assert event_names[0] == "session_started"
    assert "user_input" in event_names
    assert "output" in event_names
    assert event_names[-1] == "session_completed"

    last_user = find_last_event(transcript_path, "user_input")
    assert last_user is not None
    assert last_user["data"]["text"] == "hello terminal"

    output_text = "".join(event["data"]["text"] for event in events if event["event"] == "output")
    assert "ready" in output_text
    assert "answer:hello terminal" in output_text


def test_tail_returns_latest_events(tmp_path: Path) -> None:
    transcript_dir = tmp_path / "sessions"
    command = ["/bin/sh", "-lc", 'printf "one\\n"; printf "two\\n"']
    session = TerminalSession(command, transcript_dir)

    exit_code = session.run_scripted([])

    assert exit_code == 0
    transcript_path = resolve_transcript_path(transcript_dir, session.session_id)
    tail = tail_events(transcript_path, 2)
    assert len(tail) == 2
    assert tail[-1]["event"] == "session_completed"
