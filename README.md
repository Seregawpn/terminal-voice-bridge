# terminal-test

Standalone macOS-focused Python prototype for:

- `shell`: managed PTY session with transcript logging
- `chat`: provider-backed interactive chat with transcript logging
- `voice-chat`: `Ctrl-N` microphone capture -> STT -> LLM -> audio playback

Supported chat providers:

- OpenAI
- Gemini
- Grok/xAI

Voice/STT v1:

- hotkey: `Ctrl-N`
- capture: local microphone via `sounddevice`
- STT: OpenAI or Gemini
- playback: macOS `say`

Prompt profiles:

- `terminal_action_v1`: strict JSON contract for terminal-control replies

## Features

- writes transcripts in JSONL;
- stores the latest session id;
- can read the latest user input;
- can read the latest shell output;
- can read the latest assistant output;
- can read the active Terminal on voice request;
- can clean noisy terminal UI before speech output;
- can run chat through API keys without integrating into the main product;
- provides a `Ctrl-N` voice loop with STT and spoken playback.

## What It Does

`terminal-test` is a standalone local prototype for one job:

- listen to a user request;
- decide whether it should read or control `Terminal.app`;
- execute the local terminal action;
- speak back only the useful result.

For terminal reading requests it does not treat the terminal dump as final speech output.
It first extracts terminal content, then runs one cleanup stage so noisy terminal UI can be reduced to clean spoken text.

## Why It Helps

This is specifically useful for interactive terminal UIs that are visually rich but noisy to read out loud:

- self-rendered terminal interfaces;
- box drawing and status chrome;
- prompts, spinners, and decorative terminal layout;
- mixed text and code blocks.

Instead of reading the whole screen literally, `terminal-test` tries to speak only the meaningful answer or summary.

## Requirements

- macOS
- Python 3.11+
- API key for:
  - one LLM provider
  - one STT provider for `voice-chat`

## Install

```bash
git clone <your-repo-url>
cd terminal-test
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
cp .env.example .env
```

## Quick Start

```bash
cp .env.example .env
```

Fill in `.env`:

- `LLM_PROVIDER=openai|gemini|grok`
- `PROMPT_PROFILE=terminal_action_v1`
- the required API key:
- `OPENAI_API_KEY`
- `GEMINI_API_KEY`
- `XAI_API_KEY`
- `STT_PROVIDER=openai|gemini`

For a public repository:

- do not commit `.env`
- do not commit `.terminal_sessions/`
- keep only placeholder keys in `.env.example`

### Chat Mode

```bash
python3 -m terminal_test.cli chat
```

Force a specific provider/model:

```bash
python3 -m terminal_test.cli chat --provider openai --model gpt-4.1-mini
python3 -m terminal_test.cli chat --provider gemini --model gemini-2.5-flash
python3 -m terminal_test.cli chat --provider grok --model grok-3-mini
```

### Voice Chat Mode

macOS permissions required:

- Microphone
- Input Monitoring / Accessibility for global hotkey listener

Run:

```bash
python3 -m terminal_test.cli voice-chat
```

Behavior:

- press `Ctrl-N` once -> start recording
- press `Ctrl-N` again -> stop recording
- audio is transcribed
- transcript is sent to the selected LLM provider
- answer is spoken with macOS `say`

Example Gemini-only voice setup:

```bash
LLM_PROVIDER=gemini
STT_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
```

## Prompt Contract

Voice action example:

- say: `Type hello in Terminal`
- model should emit `terminal_send_text_and_enter`
- local runtime executes it in `Terminal.app`
- spoken result comes from the local action outcome

By default `chat` now uses `terminal_action_v1`, which is closer to the main project prompt behavior:

- output must be valid JSON
- terminal control requests should map to:
  - `terminal_read`
  - `terminal_send_text`
  - `terminal_send_text_and_enter`
  - `terminal_send_shell_command`
- `terminal_read` modes:
  - `full_visible_text`
  - `last_user_input`
  - `last_assistant_output`
  - `last_exchange`
- activation is internal to the local runtime:
  - do not add separate commands like `activate_terminal`
  - do not add separate commands like `focus_terminal`
- requests like:
  - `Read the last message from Terminal`
  - `Read the last text from Terminal`
  - `Read the latest Terminal output`
  should map to `terminal_read` with `mode=last_assistant_output`
- ambiguous requests should return text-only clarification JSON
- when the model returns terminal action JSON, `terminal-test` executes that action locally against the active `Terminal.app` tab
- successful `terminal_read` is passed through one cleanup stage before speech output:
  - first choice: a structured cleanup-assistant pass using the same provider
  - fallback: local rule-based cleanup for terminal UI noise
  - goal: speak only clean text, not raw TUI chrome
  - this is aimed at self-rendered terminal apps such as Claude Code-like UIs

### Shell Mode

```bash
python3 -m terminal_test.cli shell
```

Run a CLI app inside the wrapper:

```bash
python3 -m terminal_test.cli shell -- claude
```

## Reading Transcript

```bash
python3 -m terminal_test.cli last-user
python3 -m terminal_test.cli last-output
python3 -m terminal_test.cli last-assistant
python3 -m terminal_test.cli tail --lines 20
```

By default, transcripts are stored in:

```text
terminal-test/.terminal_sessions/
```

JSONL event structure:

- `session_started`
- `user_input`
- `output`
- `assistant_action`
- `action_result`
- `assistant_output`
- `audio_captured`
- `transcription_completed`
- `playback_completed`
- `session_completed`
- `session_failed`

## Repository Files

- [LICENSE](LICENSE)
- [CHANGELOG.md](CHANGELOG.md)
- [CONTRIBUTING.md](CONTRIBUTING.md)
- [SECURITY.md](SECURITY.md)
- [PUBLISHING.md](PUBLISHING.md)
- `.github/workflows/tests.yml`

## Tests

```bash
pytest
```
