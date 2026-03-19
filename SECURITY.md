# Security Policy

## Scope

`Lim Workspace` is intended for public distribution, so security-sensitive information must be handled carefully.

## Do Not Post Publicly

Never include these in public issues, pull requests, screenshots, or example configs:

- API keys
- access tokens
- private endpoints
- private headers
- personal local paths
- exported user chats that contain sensitive data

## Reporting Guidance

If you discover a security issue:

1. Do not publish secret values in a public issue.
2. Do not post exploit details together with live credentials.
3. Ask the maintainer for a private reporting channel if one is not yet listed publicly.

## Repository Safety Rules

- `.env` is for secret values only.
- Public JSON examples must not contain real credentials.
- Logs and diagnostics should avoid exposing secret headers or tokens.
- Example screenshots should be reviewed before release.

## Maintainer Checklist

Before publishing a release:

- review `.env` handling
- review logs for secret leakage
- review screenshots and assets
- review example config files
- review release notes for sensitive details
