from terminal_test.config import ChatConfig
from terminal_test.prompts import build_chat_messages, build_system_prompt


def test_terminal_action_profile_includes_terminal_commands() -> None:
    config = ChatConfig(
        provider="openai",
        model="m",
        api_key="k",
        prompt_profile="terminal_action_v1",
    )

    prompt = build_system_prompt(config)

    assert "terminal_send_text_and_enter" in prompt
    assert "terminal_read" in prompt
    assert "Read the last message from Terminal" in prompt
    assert "activate_terminal" in prompt
    assert "exactly one valid JSON object" in prompt


def test_build_chat_messages_always_uses_terminal_action_prompt() -> None:
    config = ChatConfig(
        provider="openai",
        model="m",
        api_key="k",
        prompt_profile="terminal_action_v1",
    )

    messages = build_chat_messages(history=[], user_text="hello", config=config)

    assert "terminal_read" in messages[0]["content"]
    assert messages[-1]["content"] == "hello"
