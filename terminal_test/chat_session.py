from __future__ import annotations

from pathlib import Path

from .action_runtime import TerminalActionRuntime, parse_assistant_decision
from .config import ChatConfig
from .session import create_session_paths
from .transcript import TranscriptWriter


class ChatSession:
    def __init__(
        self,
        config: ChatConfig,
        transcript_dir: Path,
        provider,
        action_runtime: TerminalActionRuntime | None = None,
    ) -> None:
        self.config = config
        self.provider = provider
        self.action_runtime = action_runtime or TerminalActionRuntime(
            cleanup_provider=provider,
            cleanup_config=config,
        )
        self.transcript_dir = transcript_dir
        self.session_id, self.transcript_path = create_session_paths(transcript_dir)
        self.writer = TranscriptWriter(self.transcript_path, self.session_id)
        self.messages: list[dict[str, str]] = []
        if config.system_prompt:
            self.messages.append({"role": "system", "content": config.system_prompt})

    def run_interactive(self) -> int:
        self.writer.append(
            "session_started",
            mode="chat",
            provider=self.config.provider,
            model=self.config.model,
        )
        print(
            f"[terminal-test] chat provider={self.config.provider} model={self.config.model}",
            flush=True,
        )
        try:
            while True:
                try:
                    prompt = input("You> ")
                except EOFError:
                    break
                text = prompt.strip()
                if not text:
                    continue
                if text.lower() in {"exit", "quit", ":q"}:
                    break
                self.writer.append("user_input", text=text, raw=text)
                reply = self.provider.generate_reply(
                    self.messages + [{"role": "user", "content": text}],
                    self.config,
                )
                decision = parse_assistant_decision(reply)
                execution = self.action_runtime.execute(decision)
                self.messages.append({"role": "user", "content": text})
                self.messages.append({"role": "assistant", "content": execution.spoken_text})
                if decision.command:
                    self.writer.append(
                        "assistant_action",
                        raw=decision.raw_text,
                        command=decision.command,
                        args=decision.args or {},
                    )
                    self.writer.append(
                        "action_result",
                        command=decision.command,
                        success=execution.success,
                        message=execution.result.message if execution.result else execution.spoken_text,
                    )
                self.writer.append("assistant_output", text=execution.spoken_text)
                print(f"Assistant> {execution.spoken_text}", flush=True)
        except KeyboardInterrupt:
            print("\n[terminal-test] interrupted", flush=True)
        except Exception as exc:
            self.writer.append("session_failed", error=str(exc))
            print(f"[terminal-test] error: {exc}", flush=True)
            return 1

        self.writer.append("session_completed", mode="chat")
        return 0
