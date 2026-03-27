from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

from .chat_session import ChatSession
from .config import resolve_chat_config, resolve_voice_config
from .providers import get_provider
from .session import TerminalSession, default_transcript_dir, resolve_transcript_path
from .stt import GeminiTranscriber, OpenAITranscriber
from .transcript import find_last_event, tail_events
from .voice_chat import VoiceChatSession


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Managed terminal transcript prototype.")
    parser.add_argument(
        "--transcript-dir",
        default=None,
        help="Directory where transcript JSONL files are stored.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    shell_parser = subparsers.add_parser("shell", help="Run an interactive managed terminal session.")
    shell_parser.add_argument(
        "child_command",
        nargs=argparse.REMAINDER,
        help="Command to run after '--'. Defaults to the current shell.",
    )

    chat_parser = subparsers.add_parser("chat", help="Run an interactive provider-backed chat session.")
    chat_parser.add_argument("--provider", choices=["openai", "gemini", "grok"], default=None)
    chat_parser.add_argument("--model", default=None)
    chat_parser.add_argument("--env-file", default=None, help="Optional path to .env file.")

    voice_parser = subparsers.add_parser(
        "voice-chat",
        help="Run a microphone + STT + LLM + playback session toggled by Ctrl-N.",
    )
    voice_parser.add_argument("--provider", choices=["openai", "gemini", "grok"], default=None)
    voice_parser.add_argument("--model", default=None)
    voice_parser.add_argument("--env-file", default=None, help="Optional path to .env file.")

    last_user_parser = subparsers.add_parser("last-user", help="Show the last captured user input.")
    last_user_parser.add_argument("--session-id", default=None)

    last_output_parser = subparsers.add_parser("last-output", help="Show the last captured output chunk.")
    last_output_parser.add_argument("--session-id", default=None)

    last_assistant_parser = subparsers.add_parser(
        "last-assistant",
        help="Show the last captured assistant output from chat mode.",
    )
    last_assistant_parser.add_argument("--session-id", default=None)

    tail_parser = subparsers.add_parser("tail", help="Show the tail of transcript events.")
    tail_parser.add_argument("--session-id", default=None)
    tail_parser.add_argument("--lines", type=int, default=20)
    return parser


def resolve_dir(raw_value: str | None) -> Path:
    if raw_value:
        return Path(raw_value).expanduser().resolve()
    return default_transcript_dir(Path.cwd())


def default_shell_command() -> list[str]:
    shell = os.environ.get("SHELL") or "/bin/zsh"
    return [shell, "-l"]


def render_event(event: dict | None) -> int:
    if not event:
        print("No event found.", file=sys.stderr)
        return 1
    print(json.dumps(event, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    transcript_dir = resolve_dir(args.transcript_dir)

    if args.command == "shell":
        child_command = list(args.child_command)
        if child_command and child_command[0] == "--":
            child_command = child_command[1:]
        if not child_command:
            child_command = default_shell_command()
        session = TerminalSession(child_command, transcript_dir)
        print(f"[terminal-test] session_id={session.session_id}", file=sys.stderr)
        print(f"[terminal-test] transcript={session.transcript_path}", file=sys.stderr)
        return session.run_interactive()

    if args.command == "chat":
        env_path = Path(args.env_file).expanduser().resolve() if args.env_file else (Path.cwd() / ".env")
        try:
            config = resolve_chat_config(
                provider_override=args.provider,
                model_override=args.model,
                env_path=env_path if env_path.exists() else None,
            )
            provider = get_provider(config.provider)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        session = ChatSession(config, transcript_dir, provider)
        print(f"[terminal-test] session_id={session.session_id}", file=sys.stderr)
        print(f"[terminal-test] transcript={session.transcript_path}", file=sys.stderr)
        return session.run_interactive()

    if args.command == "voice-chat":
        env_path = Path(args.env_file).expanduser().resolve() if args.env_file else (Path.cwd() / ".env")
        try:
            chat_config = resolve_chat_config(
                provider_override=args.provider,
                model_override=args.model,
                env_path=env_path if env_path.exists() else None,
            )
            voice_config = resolve_voice_config(env_path=env_path if env_path.exists() else None)
            provider = get_provider(chat_config.provider)
            if voice_config.stt_provider == "openai":
                transcriber = OpenAITranscriber(
                    api_key=voice_config.stt_api_key,
                    model=voice_config.stt_model,
                )
            else:
                transcriber = GeminiTranscriber(
                    api_key=voice_config.stt_api_key,
                    model=voice_config.stt_model,
                )
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        session = VoiceChatSession(
            chat_config=chat_config,
            voice_config=voice_config,
            transcript_dir=transcript_dir,
            chat_provider=provider,
            transcriber=transcriber,
        )
        print(f"[terminal-test] session_id={session.session_id}", file=sys.stderr)
        print(f"[terminal-test] transcript={session.transcript_path}", file=sys.stderr)
        return session.run_hotkey_loop()

    try:
        transcript_path = resolve_transcript_path(transcript_dir, getattr(args, "session_id", None))
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if args.command == "last-user":
        return render_event(find_last_event(transcript_path, "user_input"))
    if args.command == "last-output":
        return render_event(find_last_event(transcript_path, "output"))
    if args.command == "last-assistant":
        return render_event(find_last_event(transcript_path, "assistant_output"))
    if args.command == "tail":
        print(json.dumps(tail_events(transcript_path, args.lines), ensure_ascii=False, indent=2))
        return 0

    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
