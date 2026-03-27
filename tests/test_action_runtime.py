from terminal_test.action_runtime import TerminalActionRuntime, parse_assistant_decision
from terminal_test.config import ChatConfig
from terminal_test.terminal_controller import TerminalAutomationResult


class _FakeController:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def read_front_tab(self, *, mode: str):
        self.calls.append(("terminal_read", {"mode": mode}))
        return TerminalAutomationResult(True, "ok", extracted_text="terminal reply")

    def send_text(self, *, text: str, submit: bool):
        self.calls.append(("send_text", {"text": text, "submit": submit}))
        return TerminalAutomationResult(True, "ok", extracted_text=text)

    def send_shell_command(self, *, command: str):
        self.calls.append(("send_shell_command", {"command": command}))
        return TerminalAutomationResult(True, "ok", extracted_text=command)


def test_parse_assistant_decision_handles_action_json() -> None:
    decision = parse_assistant_decision(
        '{"command":"terminal_read","args":{"target":"terminal_front_tab","mode":"last_assistant_output"},"text":"Reading the latest terminal reply."}'
    )
    assert decision.command == "terminal_read"
    assert decision.args["mode"] == "last_assistant_output"


def test_terminal_action_runtime_executes_read_and_prefers_extracted_text() -> None:
    runtime = TerminalActionRuntime(controller=_FakeController())
    decision = parse_assistant_decision(
        '{"command":"terminal_read","args":{"target":"terminal_front_tab","mode":"last_assistant_output"},"text":"Reading the latest terminal reply."}'
    )
    result = runtime.execute(decision)
    assert result.success is True
    assert result.spoken_text == "terminal reply"


def test_terminal_action_runtime_cleans_terminal_read_via_cleanup_provider() -> None:
    class _CleanupProvider:
        def __init__(self) -> None:
            self.calls: list[list[dict[str, str]]] = []

        def generate_reply(self, messages, config) -> str:
            self.calls.append(messages)
            assert config.system_prompt is not None
            return '{"kind":"plain_text","clean_text":"Clean terminal answer","code_block":"","language":""}'

    runtime = TerminalActionRuntime(
        controller=_FakeController(),
        cleanup_provider=_CleanupProvider(),
        cleanup_config=ChatConfig(provider="openai", model="m", api_key="k"),
    )
    decision = parse_assistant_decision(
        '{"command":"terminal_read","args":{"target":"terminal_front_tab","mode":"last_assistant_output"},"text":"Read Terminal."}'
    )

    result = runtime.execute(decision)

    assert result.success is True
    assert result.spoken_text == "Clean terminal answer"


def test_terminal_action_runtime_falls_back_to_rule_based_cleanup() -> None:
    class _NoisyController(_FakeController):
        def read_front_tab(self, *, mode: str):
            self.calls.append(("terminal_read", {"mode": mode}))
            return TerminalAutomationResult(
                True,
                "ok",
                content="╭────\n│ No recent activity\n❯ ls\n⏺ main.py\n╰────",
                extracted_text="⏺ main.py",
            )

    class _BrokenCleanupProvider:
        def generate_reply(self, messages, config) -> str:
            _ = messages, config
            return "not-json"

    runtime = TerminalActionRuntime(
        controller=_NoisyController(),
        cleanup_provider=_BrokenCleanupProvider(),
        cleanup_config=ChatConfig(provider="openai", model="m", api_key="k"),
    )
    decision = parse_assistant_decision(
        '{"command":"terminal_read","args":{"target":"terminal_front_tab","mode":"full_visible_text"},"text":"Read Terminal."}'
    )

    result = runtime.execute(decision)

    assert result.success is True
    assert result.spoken_text == "ls\nmain.py"
