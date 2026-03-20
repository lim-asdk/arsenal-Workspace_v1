# Security Policy

`Lim Workspace` is designed to stay safe for public GitHub publication.

## What Not To Publish

- API keys
- bearer tokens
- private endpoint URLs
- machine-specific personal paths
- logs that include sensitive headers or payloads

## Reporting A Problem

If you find a vulnerability or accidental secret exposure, do not open a public issue with the full details.

Use GitHub's private security disclosure flow if it is available for this repository.
If that is not available, open a minimal public issue that asks for a secure contact path without including the sensitive details themselves.

## Safe Defaults

- keep example JSON files secret-free
- keep local runtime data under `user_data/`
- keep internal planning notes in `docs_internal/`
- prefer relative links and readable documentation in public files
