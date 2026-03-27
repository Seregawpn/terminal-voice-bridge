# Contributing

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
```

Optional for tests:

```bash
pip install pytest
```

## Local Checks

Run tests before opening a PR:

```bash
pytest
```

Run a secret/privacy scan before opening a public PR:

```bash
rg -n --hidden --glob '!*.pyc' --glob '!__pycache__/**' --glob '!.venv/**' --glob '!.git/**' "AIza|OPENAI_API_KEY=|GEMINI_API_KEY=|XAI_API_KEY=|sk-|xai-|@gmail|@icloud|@me.com|secret|token"
```

## Scope Rules

- Keep `terminal_test/` standalone.
- Do not import runtime layers from the main Nexy client.
- Keep transcript writing centralized through `TranscriptWriter`.
- Do not add silent fallback between providers or STT backends.

## Pull Requests

- Keep changes small and owner-focused.
- Document new env vars in `.env.example` and `README.md`.
- Add or update tests for any public CLI contract change.
