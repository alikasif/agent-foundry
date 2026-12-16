# agent-foundry CI checks

**Status:** approved 2026-12-16, with one change: checks apply to a project from its next change, with no up-front cleanup. `mini-harness` goes first, at Kasif's suggestion. **Size:** medium (one workflow, no new services).

**Goal:** a PR in `agent-foundry` that leaves a project it touches failing linting, formatting, types or tests can't be merged.

**In scope:** one GitHub Actions workflow and one required check on `main`.
**Out of scope:** changes to any existing project except `mini-harness`, design quality (the `pr-reviewer` long-term checks cover that), the standards drift check, and Docker and live tests.

## From the next change

- A project is checked only when a PR touches it. Untouched projects are never run, fixed or reported.
- There is no enrolment list. Any touched top-level folder with a `pyproject.toml` is checked, so new projects are covered automatically.
- The whole project is checked, not only the changed lines, because type errors and broken tests often appear in files the PR didn't edit.
- If a touched project already fails, bring it up to standard first, in its own PR, so the cleanup doesn't hide the real change.

## What to expect when each project is next touched

Measured on `origin/main` (`b5ed613`) on Windows, with API keys removed. CI uses Linux, so results may differ.

| Project | ruff check | ruff format | Types | Tests |
|---|---|---|---|---|
| self-improving-harness | pass | pass | pyrefly: 0 errors | 1152 pass without Docker tests, 53 s |
| mini-harness | pass | 1 file to format | pyright: 0 errors, pyrefly: 1 error | 204 pass, 13 s |
| tiny-transformer | pass | pass | pyrefly: 0 errors | 148 pass, 53 s |
| newsletter_digest | pass | pass | pyrefly: 0 errors with `--python-platform linux`, 6 on Windows | not confirmed, the run crashed on Windows |
| mcp-code-exec | pass | pass | pyrefly: 0 errors | not confirmed, over 170 s |
| harness-builder | pass | pass | pyrefly: 0 errors | not confirmed, over 170 s (about 2,500 tests) |
| codeact_agent, recursive_language_model | pass | fail | not run | not run |
| chat_repo, shared-context, skillful_agent, claude_agent_sdk_poc | fail | fail | not run | not run |

All 12 lockfiles were up to date. Known first-touch work:
- `self-improving-harness`, `harness-builder`: skip Docker and live tests by default through `addopts`.
- `mcp-code-exec`: skip live tests by default through `addopts`.
- `mini-harness`: done in slice 1.
- `shared-context`, `skillful_agent`, `claude_agent_sdk_poc`: add pyrefly, and fix lint and formatting. `shared-context` is the largest, with 37 files to format.
- `tiny-transformer`: its lockfile includes 15 `nvidia` packages, so the Linux install may be slow.

## Program design

### Call tree

```
pull_request
└─ + .github/workflows/checks.yml
     ├─ + changes         which projects does this PR touch?
     ├─ + check           one parallel job per touched project
     │    ├─ uv sync --locked
     │    ├─ uv run ruff check .
     │    ├─ uv run ruff format --check .
     │    ├─ uv run pyrefly check
     │    └─ uv run pytest
     └─ + checks-passed   always runs; the only check that branch protection requires
```

### File tree

```
.github/workflows/checks.yml                  NEW       the workflow above
mini-harness/pyproject.toml, uv.lock          MODIFIED  pyrefly replaces pyright
mini-harness/src/mini_harness/agent/graph.py  MODIFIED  one commented pyrefly suppression
mini-harness/src/mini_harness/cli.py          MODIFIED  drop a pyright suppression
mini-harness/tests/junctions.py               NEW       one Windows junction helper, replaces six copies
mini-harness/tests/{test_cli,model/test_openrouter,workspace/test_paths,sandbox/docker/test_container}.py  MODIFIED  use the helper, drop a pyright suppression
mini-harness/README.md                        MODIFIED  check commands
mini-harness/docs/2026-12-14-mini-harness.md  MODIFIED  ruff format only
```

### Interface: what a touched project must provide

- A top-level folder with `pyproject.toml` and an up-to-date `uv.lock`.
- `ruff`, `pyrefly` and `pytest` in its dev dependencies.
- Plain `uv run pytest` passes on Linux with no Docker, network services or API keys.

### Pseudocode

```
changes:        check out the PR merge commit and its parent
                projects = top-level folders in `git diff --name-only HEAD^1 HEAD`
                           that contain a pyproject.toml, as a JSON list
check:          if projects != []
                matrix: project in projects, fail-fast: false
                permissions: contents: read; no secrets
                steps run in working-directory: <project>
checks-passed:  if: always()
                fail unless changes succeeded and check is success or skipped
```

`checks-passed` exists because GitHub leaves a required check pending forever when its workflow is skipped by a path filter. Actions are pinned by commit: `actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.2.

### Long-term cost

```
Likely next change: a new project -> no workflow edit
Quicker option rejected: one workflow per project -> 12 near-copies, and path-filtered ones can't be required checks
Refactor needed first: none
Debt accepted: untouched projects can keep failing until someone changes them
Debt accepted: the first change to an old project may need a cleanup PR first
```

## Slices

**Slice 1: the workflow, proven on `mini-harness`.** Two stacked PRs: agent-foundry #25 (workflow) and #26 (`mini-harness`).
- Verify the skip: the workflow's own PR touches no project, so `checks-passed` is green and `check` is skipped.
- Verify it runs and can fail: the first `mini-harness` commit is red, and the last one is green.
- **Stop and show the diff.**

**Slice 2: make it block.** Add `checks-passed` as a required check on `main`. This changes repo settings, so I ask again before doing it.
- Verify: `gh api` lists `checks-passed` as required.
- Done 2026-12-16. All other protection settings are unchanged.
