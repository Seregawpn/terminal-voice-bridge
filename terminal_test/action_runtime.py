from __future__ import annotations

from dataclasses import dataclass, replace
import json
import re
from typing import Any

from .config import ChatConfig
from .terminal_controller import TerminalAppController, TerminalAutomationResult


TERMINAL_ACTION_COMMANDS = frozenset(
    {
        "terminal_read",
        "terminal_send_text",
        "terminal_send_text_and_enter",
        "terminal_send_shell_command",
    }
)

TERMINAL_READ_CLEANUP_PROMPT = (
    "You clean terminal UI dumps for speech output.\n"
    "Return exactly one valid JSON object.\n"
    "Do not use markdown.\n"
    'Shape: {"kind":"plain_text|code|mixed|empty","clean_text":"...","code_block":"...","language":"..."}\n'
    "Rules:\n"
    "- Remove box drawing, borders, status bars, decorative icons, and layout noise.\n"
    "- Preserve only meaningful user-visible content.\n"
    "- If the content is mostly code, put the code into code_block and keep clean_text short.\n"
    "- If both explanation and code are present, use kind=mixed.\n"
    "- If no meaningful content remains, use kind=empty and clean_text=\"\".\n"
    "- Never invent terminal content.\n"
)


@dataclass(slots=True)
class AssistantDecision:
    raw_text: str
    text: str
    command: str | None = None
    args: dict[str, Any] | None = None


@dataclass(slots=True)
class ActionExecutionResult:
    spoken_text: str
    success: bool
    command: str | None = None
    result: TerminalAutomationResult | None = None


def parse_assistant_decision(raw_reply: str) -> AssistantDecision:
    cleaned = str(raw_reply or "").strip()
    if not cleaned:
        return AssistantDecision(raw_text="", text="")
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        return AssistantDecision(raw_text=cleaned, text=cleaned)
    if not isinstance(payload, dict):
        return AssistantDecision(raw_text=cleaned, text=cleaned)
    command = payload.get("command")
    text = str(payload.get("text") or "").strip()
    args = payload.get("args") if isinstance(payload.get("args"), dict) else None
    if isinstance(command, str) and command in TERMINAL_ACTION_COMMANDS and args is not None:
        return AssistantDecision(raw_text=cleaned, text=text, command=command, args=args)
    if text:
        return AssistantDecision(raw_text=cleaned, text=text)
    return AssistantDecision(raw_text=cleaned, text=cleaned)


class TerminalActionRuntime:
    def __init__(
        self,
        controller: TerminalAppController | None = None,
        *,
        cleanup_provider=None,
        cleanup_config: ChatConfig | None = None,
    ) -> None:
        self.controller = controller or TerminalAppController()
        self.cleanup_provider = cleanup_provider
        self.cleanup_config = cleanup_config

    def execute(self, decision: AssistantDecision) -> ActionExecutionResult:
        if not decision.command:
            return ActionExecutionResult(spoken_text=decision.text, success=True)
        result = self._execute_terminal_command(decision.command, decision.args or {})
        if result.success:
            spoken_text = result.extracted_text or decision.text or result.message
            if decision.command == "terminal_read":
                spoken_text = self._build_terminal_read_spoken_text(decision, result)
            else:
                spoken_text = decision.text or result.message
            return ActionExecutionResult(
                spoken_text=spoken_text,
                success=True,
                command=decision.command,
                result=result,
            )
        return ActionExecutionResult(
            spoken_text=result.message,
            success=False,
            command=decision.command,
            result=result,
        )

    def _execute_terminal_command(self, command: str, args: dict[str, Any]) -> TerminalAutomationResult:
        if args.get("target") != "terminal_front_tab":
            return TerminalAutomationResult(
                success=False,
                message="Unsupported terminal target.",
                error="unsupported_target",
            )
        if command == "terminal_read":
            return self.controller.read_front_tab(mode=str(args.get("mode") or "").strip())
        if command == "terminal_send_text":
            return self.controller.send_text(text=str(args.get("text") or ""), submit=False)
        if command == "terminal_send_text_and_enter":
            return self.controller.send_text(text=str(args.get("text") or ""), submit=True)
        if command == "terminal_send_shell_command":
            return self.controller.send_shell_command(command=str(args.get("command") or ""))
        return TerminalAutomationResult(
            success=False,
            message=f"Unsupported command: {command}",
            error="unsupported_command",
        )

    def _build_terminal_read_spoken_text(
        self,
        decision: AssistantDecision,
        result: TerminalAutomationResult,
    ) -> str:
        raw_content = (result.content or result.extracted_text or "").strip()
        fallback_text = self._basic_terminal_cleanup(raw_content or result.extracted_text or "")
        cleaned = self._cleanup_with_assistant(
            user_request=decision.text,
            mode=str((decision.args or {}).get("mode") or ""),
            raw_content=raw_content,
        )
        if cleaned:
            return cleaned
        if fallback_text:
            return fallback_text
        return result.extracted_text or decision.text or result.message

    def _cleanup_with_assistant(self, *, user_request: str, mode: str, raw_content: str) -> str:
        if not self.cleanup_provider or not self.cleanup_config or not raw_content:
            return ""
        cleanup_config = replace(
            self.cleanup_config,
            system_prompt=TERMINAL_READ_CLEANUP_PROMPT,
            prompt_profile="terminal_action_v1",
        )
        payload = json.dumps(
            {
                "mode": mode,
                "user_request": user_request,
                "raw_content": raw_content[:12000],
            },
            ensure_ascii=False,
        )
        raw_reply = self.cleanup_provider.generate_reply(
            [
                {"role": "system", "content": TERMINAL_READ_CLEANUP_PROMPT},
                {"role": "user", "content": payload},
            ],
            cleanup_config,
        )
        return self._parse_cleanup_reply(raw_reply)

    @staticmethod
    def _parse_cleanup_reply(raw_reply: str) -> str:
        cleaned = str(raw_reply or "").strip()
        if not cleaned:
            return ""
        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError:
            return ""
        if not isinstance(payload, dict):
            return ""
        kind = str(payload.get("kind") or "").strip()
        clean_text = str(payload.get("clean_text") or "").strip()
        code_block = str(payload.get("code_block") or "").strip()
        if kind == "code" and code_block:
            return clean_text or "I found code in Terminal."
        if kind == "mixed":
            return clean_text or "I found text and code in Terminal."
        if kind == "plain_text":
            return clean_text
        if kind == "empty":
            return ""
        return clean_text

    @staticmethod
    def _basic_terminal_cleanup(content: str) -> str:
        text = str(content or "").replace("\r", "\n")
        lines: list[str] = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if _is_terminal_ui_noise(line):
                continue
            normalized = _strip_terminal_ui_prefixes(line)
            if normalized:
                lines.append(normalized)
        if not lines:
            return ""
        compact = "\n".join(lines)
        compact = re.sub(r"\n{3,}", "\n\n", compact)
        return compact[:4000].strip()


def _is_terminal_ui_noise(line: str) -> bool:
    if re.fullmatch(r"[─━│┃┄┅┆┇┈┉┊┋┌┐└┘├┤┬┴┼╭╮╰╯═║╔╗╚╝╠╣╦╩╬\s]+", line):
        return True
    lowered = line.lower()
    return any(
        marker in lowered
        for marker in (
            "? for shortcuts",
            "hold space to speak",
            "no recent activity",
            "organization",
        )
    )


def _strip_terminal_ui_prefixes(line: str) -> str:
    cleaned = re.sub(r"^[│┃╎╏]+\s*", "", line).strip()
    cleaned = re.sub(r"^[❯>]\s*", "", cleaned).strip()
    cleaned = re.sub(r"^⏺\s*", "", cleaned).strip()
    return cleaned
