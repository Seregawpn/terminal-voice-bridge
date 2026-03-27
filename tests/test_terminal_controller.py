from terminal_test.terminal_controller import TerminalAppController


def test_read_front_tab_activates_terminal_before_read(monkeypatch) -> None:
    captured: list[str] = []

    def _fake_run(_self, lines: list[str]) -> str:
        captured.extend(lines)
        return "⏺ terminal reply"

    monkeypatch.setattr(TerminalAppController, "_run_osascript", _fake_run)

    result = TerminalAppController().read_front_tab(mode="last_assistant_output")

    assert result.success is True
    assert result.extracted_text == "terminal reply"
    assert captured[0] == 'tell application "Terminal" to activate'


def test_send_shell_command_activates_terminal_before_dispatch(monkeypatch) -> None:
    captured: list[str] = []

    def _fake_run(_self, lines: list[str]) -> str:
        captured.extend(lines)
        return ""

    monkeypatch.setattr(TerminalAppController, "_run_osascript", _fake_run)

    result = TerminalAppController().send_shell_command(command="pwd")

    assert result.success is True
    assert captured[0] == 'tell application "Terminal" to activate'
    assert "do script" in captured[-1]
