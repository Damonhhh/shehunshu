# AGENTS

This repository builds the `shehunshu` Codex skill.

## Boundaries

- Keep the installable package under `skill/shehunshu`.
- Keep README, CI, examples, and developer tests outside the skill package.
- Never commit local profiles, private media, transcripts, credentials, or user-specific paths.
- Preserve raw evidence separately from corrected transcripts.
- Treat knowledge delivery and generated-skill delivery as separate states.

## Verification

- Run the Python unit suite.
- Validate `skill/shehunshu` with the Codex skill validator when available.
- Run the public privacy scan before every release.
