from __future__ import annotations

from dataclasses import dataclass
import re
import subprocess


@dataclass(slots=True)
class TerminalAutomationResult:
    success: bool
    message: str
    error: str | None = None
    content: str | None = None
    extracted_text: str | None = None


class TerminalAppController:
    _ALLOWED_READ_MODES = {
        "full_visible_text",
        "last_user_input",
        "last_assistant_output",
        "last_exchange",
    }

    def read_front_tab(self, *, mode: str) -> TerminalAutomationResult:
        if mode not in self._ALLOWED_READ_MODES:
            return TerminalAutomationResult(
                success=False,
                error="unsupported_mode",
                message=f"Unsupported terminal read mode: {mode}",
            )
        try:
            content = self._run_osascript(
                [
                    'tell application "Terminal" to activate',
                    'tell application "Terminal" to if not (exists front window) then error "No Terminal window."',
                    'tell application "Terminal" to contents of selected tab of front window',
                ]
            )
        except RuntimeError as exc:
            return TerminalAutomationResult(success=False, error="automation_failed", message=str(exc))
        extracted = self._extract_mode(content, mode)
        if not extracted:
            return TerminalAutomationResult(
                success=False,
                error="empty_terminal_content",
                message="No readable content was found in Terminal.app.",
                content=content,
            )
        return TerminalAutomationResult(
            success=True,
            message="Terminal content read successfully.",
            content=content,
            extracted_text=extracted,
        )

    def send_text(self, *, text: str, submit: bool) -> TerminalAutomationResult:
        normalized = str(text or "").strip()
        if not normalized:
            return TerminalAutomationResult(success=False, error="missing_text", message="Missing terminal text.")
        try:
            scripts = [
                'tell application "Terminal" to activate',
                f'tell application "System Events" to keystroke {self._to_applescript_string(text)}',
            ]
            if submit:
                scripts.append('tell application "System Events" to key code 36')
            self._run_osascript(scripts)
        except RuntimeError as exc:
            return TerminalAutomationResult(success=False, error="automation_failed", message=str(exc))
        return TerminalAutomationResult(
            success=True,
            message="Terminal text sent successfully." if submit else "Terminal text inserted successfully.",
            extracted_text=normalized,
        )

    def send_shell_command(self, *, command: str) -> TerminalAutomationResult:
        normalized = str(command or "").strip()
        if not normalized:
            return TerminalAutomationResult(
                success=False,
                error="missing_command",
                message="Missing terminal shell command.",
            )
        try:
            self._run_osascript(
                [
                    'tell application "Terminal" to activate',
                    'tell application "Terminal" to if not (exists front window) then error "No Terminal window."',
                    f'tell application "Terminal" to do script {self._to_applescript_string(normalized)} in selected tab of front window',
                ]
            )
        except RuntimeError as exc:
            return TerminalAutomationResult(success=False, error="automation_failed", message=str(exc))
        return TerminalAutomationResult(
            success=True,
            message="Terminal shell command dispatched successfully.",
            extracted_text=normalized,
        )

    def _extract_mode(self, content: str, mode: str) -> str:
        normalized = self._normalize_content(content)
        if mode == "full_visible_text":
            return normalized[:4000].strip()

        lines = [line.strip() for line in normalized.splitlines() if line.strip()]
        if not lines:
            return ""

        user_prompts = [self._strip_terminal_prompt(line) for line in lines if self._is_user_prompt(line)]
        assistant_lines = [self._strip_assistant_prefix(line) for line in lines if self._is_assistant_line(line)]

        if mode == "last_user_input":
            return user_prompts[-1] if user_prompts else ""
        if mode == "last_assistant_output":
            return assistant_lines[-1] if assistant_lines else ""
        if mode == "last_exchange":
            parts: list[str] = []
            if user_prompts:
                parts.append(f"User: {user_prompts[-1]}")
            if assistant_lines:
                parts.append(f"Assistant: {assistant_lines[-1]}")
            if parts:
                return "\n".join(parts)
            return lines[-1]
        return normalized[:4000].strip()

    @staticmethod
    def _normalize_content(content: str) -> str:
        cleaned = (content or "").replace("\xa0", " ").replace("\r", "\n")
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip()

    @staticmethod
    def _is_user_prompt(line: str) -> bool:
        stripped = line.strip()
        return stripped.startswith("❯") or stripped.startswith("> ")

    @staticmethod
    def _strip_terminal_prompt(line: str) -> str:
        stripped = line.strip()
        stripped = re.sub(r"^[❯>]\s*", "", stripped)
        return stripped.strip()

    @staticmethod
    def _is_assistant_line(line: str) -> bool:
        return line.strip().startswith("⏺")

    @staticmethod
    def _strip_assistant_prefix(line: str) -> str:
        return re.sub(r"^⏺\s*", "", line.strip()).strip()

    @staticmethod
    def _to_applescript_string(text: str) -> str:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'

    @staticmethod
    def _run_osascript(lines: list[str]) -> str:
        cmd = ["/usr/bin/osascript"]
        for line in lines:
            cmd.extend(["-e", line])
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if completed.returncode != 0:
            stderr = (completed.stderr or "").strip()
            stdout = (completed.stdout or "").strip()
            raise RuntimeError(stderr or stdout or f"osascript failed with exit={completed.returncode}")
        return completed.stdout
