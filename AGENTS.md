# Project Instructions

Read `docs/ARCHITECTURE.md` before changing application structure, module boundaries, data ownership, or runtime integrations. Read `GLOSSARY.md` when naming or changing voice-agent and device concepts. Record a significant, hard-to-reverse architectural choice in `docs/adr/`.

## Working Rules

- Keep source code, identifiers, comments, docstrings, logs, CLI text, and test fixtures in English. Use English-only text in code. Keep user-facing documentation in English unless the user requests another language.
- Preserve the modular-monolith boundary. Add a module only for a distinct capability with clear ownership. Keep business behavior independent of FastAPI, Pipecat, audio libraries, model SDKs, and hardware drivers.
- Keep dependencies pointed inward. Use application ports for external capabilities and implement them in infrastructure. Assemble concrete dependencies at the application entry point.
- Apply DDD to real voice-agent and device rules. Keep domain terms consistent with `GLOSSARY.md` and update it when a term is resolved or changes meaning.
- Use CQRS only when read and write needs differ. Use domain events for meaningful state changes and pipeline events; keep delivery in-process until reliability or scaling requirements justify infrastructure.
- Keep each change focused on one feature or maintenance concern. Every code change must include a review of the related Markdown files and update the relevant source of truth in the same change so documentation stays aligned with the code. Keep behavior, architecture, setup, interfaces, and accepted decisions documented where relevant. Do not copy environment facts that are discoverable from the code or CLI.
- Review the complete diff, run the checks relevant to the change, then create one focused commit and push it to the configured remote. Do not combine unrelated features in one commit.
- Never commit credentials, local models, audio captures, or machine-specific state.

## Scoped Instructions

- Python backend changes: read [`backend/AGENTS.md`](backend/AGENTS.md).
- Test changes: read [`tests/AGENTS.md`](tests/AGENTS.md).

## Agent skills

### Issue tracker

Track work in GitHub Issues. For tickets, dependencies and sub-issues, read [the tracker guide](docs/agents/issue-tracker.md).

### Triage labels

When triaging an issue, use [the five project labels](docs/agents/triage-labels.md).

### Domain docs

The host and robot share one glossary. When naming concepts or reviewing decisions, read [the domain guide](docs/agents/domain.md).
