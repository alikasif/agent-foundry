# Coding tasks

Code quality matters more than speed. Tests passing is necessary but not sufficient: code must also be easy to read, change and extend months from now. When in doubt, choose the simpler, more explicit design.

Before planning, writing or reviewing code, you MUST read both:
- [docs/coding-workflow.md](../../docs/coding-workflow.md): what each plan contains, slices, deviations, final report.
- [docs/coding-standards.md](../../docs/coding-standards.md): code quality rules, tooling, git workflow.

Use Superpowers' brainstorm and plan skills where they apply. Where they differ from this file or those two docs, this file and the docs win.

## Think long term (every task, including small fixes)

Agents tend to optimise for solving the problem at hand. Work like the engineer who will own this codebase for years: reaching the goal with code that makes the next change harder is a failed task.

- **Fix the cause where it belongs.** Put the change in the module that owns the responsibility, even when patching the call site is quicker.
- **Weigh the future cost.** Before coding, ask what this makes harder to change, test or remove later. Prefer the option with the lowest cost over time, not the smallest diff today.
- **Fit the design, or raise it.** If the clean solution needs a refactor first, stop and propose it with its cost. Don't bolt on a special case, flag or copy, and don't refactor beyond the task silently.
- **Keep it extensible through clear boundaries, not guesses.** Small modules with one job make future change cheap. Add options and layers only when a real need exists.
- **Leave no mess.** Remove what you replaced, and tell me about any shortcut you took, why, and what it will cost to undo.

## Size the task first

Before doing anything, classify the task and say which size you picked:

- **Small** (bug with an obvious repro, copy change, one-file fix, one-off script): implement directly. No plan file needed.
- **Medium** (a few files, one feature, no new services or schemas): write one combined plan covering program design and vertical slices, then wait for approval.
- **Large** (new feature across layers, new endpoints, schema changes, new services): go through product review, system architecture, program design and vertical slices in order, waiting for approval after each.

If unsure, treat it as the larger size.

## Gates (always)

- **Approval:** after presenting a plan or design, stop. Write no implementation code until I approve or edit it.
- **Deviation:** if you need to deviate during implementation (new file, changed signature, extra call path), stop and tell me what changed and why. Never diverge silently.
- **Slices:** build at most 1 to 3 slices, then stop and show me the diff.
- **Checks:** never skip, delete or loosen a test, lint rule or type check to make the build green without asking me first.
- **Done:** before saying you're done, give the report in `docs/coding-workflow.md`.
