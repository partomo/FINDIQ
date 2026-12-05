# Test Instructions

- Organize tests around observable behavior and project terminology from `GLOSSARY.md`.
- Prefer deterministic tests of domain and application behavior without audio hardware, network access, model downloads, or live AI providers.
- Use focused adapter tests for provider and transport integration. Mark hardware-dependent checks clearly and keep them separate from the default local test run.
- Keep test names, fixtures, comments, and diagnostic messages in English.
- Update tests when behavior changes. Do not add a test that only duplicates a type checker or a straightforward constant declaration.
