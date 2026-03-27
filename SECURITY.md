# Security Policy

## Supported Versions

This repository is currently supported on the latest main branch only.

## Secrets

- Never commit `.env`.
- Never commit API keys.
- Rotate keys immediately if they are exposed.
- Before public pushes, run a repository scan for live keys and personal identifiers.

## Reporting

If you discover a security issue related to API key handling, local transcript leakage, or unsafe shell execution behavior, report it privately before opening a public issue.

## Local Data

Transcript files are written to `.terminal_sessions/` by default. Treat that directory as sensitive local data.
Delete local transcripts before turning a development checkout into a public repository snapshot.
