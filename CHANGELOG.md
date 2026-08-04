# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Initial release: `oaim` CLI with add / recall / list / show / update /
  delete / search / extract / export / import / stats / doctor /
  agent-config commands.
- Two storage backends: SQLite (default) and portable JSON, both backed by
  the Python standard library only.
- Ranked recall with term overlap scoring, 30-day exponential recency
  decay, importance and access-frequency boosting, and a CJK-aware
  tokenizer.
- LLM-powered transcript extraction (`oaim extract`) supporting
  OpenAI-compatible endpoints, Anthropic and local Ollama.
- Integration snippets for Claude Code, Cursor and shell users via
  `oaim agent-config`.
- CI on Python 3.9-3.12 (ruff + pytest + coverage) and a package build job.
