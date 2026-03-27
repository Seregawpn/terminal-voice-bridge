# Publishing To GitHub

## 1. Prepare

Make sure these files are present:

- `README.md`
- `LICENSE`
- `.env.example`
- `pyproject.toml`
- `.gitignore`
- `CHANGELOG.md`
- `CONTRIBUTING.md`
- `SECURITY.md`

## 2. Clean Local Artifacts

Before publishing, remove local runtime artifacts if they exist:

- `.env`
- `.terminal_sessions/`
- `.pytest_cache/`
- `__pycache__/`

These are local-only files and should not be committed to a public repository.

## 3. Secret And Privacy Check

Before pushing a public repository, verify that no live keys or personal transcripts remain:

```bash
rg -n --hidden --glob '!*.pyc' --glob '!__pycache__/**' --glob '!.venv/**' --glob '!.git/**' "AIza|OPENAI_API_KEY=|GEMINI_API_KEY=|XAI_API_KEY=|sk-|xai-|@gmail|@icloud|@me.com|secret|token"
```

Expected result:

- `.env.example` placeholders only
- no live API keys
- no personal email addresses in runtime artifacts
- no committed transcript dumps

## 4. Verify Locally

```bash
pytest
PYTHONPATH=. python3 -m terminal_test.cli --help
PYTHONPATH=. python3 -m terminal_test.cli chat --help
PYTHONPATH=. python3 -m terminal_test.cli voice-chat --help
```

Prompt contract checks before publish:

- `terminal_action_v1` must mention:
  - `terminal_read`
  - `terminal_send_text`
  - `terminal_send_text_and_enter`
  - `terminal_send_shell_command`
- reading aliases must include requests like:
  - `Read the last message from Terminal`
  - `Read the last text from Terminal`
- prompt must state that Terminal activation is handled by the local runtime, not by a separate LLM command
- successful `terminal_read` must go through the cleanup stage before spoken output

## 5. Publish

```bash
git init
git add .
git commit -m "Initial release"
git branch -M main
git remote add origin <your-repo-url>
git push -u origin main
```

## 6. GitHub Repository Settings

Recommended:

- enable Issues
- enable Discussions if you want community support
- keep Actions enabled for CI
- add repository topics:
  - `python`
  - `terminal`
  - `speech-to-text`
  - `llm`
  - `macos`

## 7. Release Notes

Use `CHANGELOG.md` as the basis for the first GitHub release description.
