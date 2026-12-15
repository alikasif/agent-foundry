Shared agents, skills, rules and coding standards now live in the Home Repo: D:\GitHub\agent-home (https://github.com/alikasif/agent-home). Read its AGENTS.md. Run agents from there.

## Coding standards

Before planning, writing or reviewing code in any project here, you MUST read and follow:
- [`.claude/rules/coding.md`](rules/coding.md): long-term thinking, task sizing, approval gates.
- [`docs/coding-workflow.md`](../docs/coding-workflow.md): what each plan contains, slices, final report.
- [`docs/coding-standards.md`](../docs/coding-standards.md): code quality rules, tooling, git workflow.

These files and `rules/project-structure.md` are copies. Edit them in `agent-home`, then run its `scripts/sync-standards.ps1`.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues (alikasif/agent-foundry) via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-label vocabulary (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
