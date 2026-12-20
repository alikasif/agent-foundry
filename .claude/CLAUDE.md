Shared agents, skills, rules and coding standards now live in the Home Repo: D:\GitHub\agent-home (https://github.com/alikasif/agent-home). Read its AGENTS.md. Run agents from there.

## Coding standards

Before planning, writing or reviewing code in any project here, you MUST read and follow these files in `agent-home` (the control tower; no copies are kept here, to avoid drift):
- `D:\GitHub\agent-home\.claude\rules\coding.md`: long-term thinking, task sizing, approval gates (including FinOps sign-off).
- `D:\GitHub\agent-home\docs\coding-workflow.md`: what each plan contains, slices, final report.
- `D:\GitHub\agent-home\docs\coding-standards.md`: code quality rules, tooling, git workflow.
- `D:\GitHub\agent-home\rules\project-structure.md`: project layout.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues (alikasif/agent-foundry) via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-label vocabulary (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
