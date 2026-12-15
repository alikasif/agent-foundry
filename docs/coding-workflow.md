# Coding Workflow

How to plan, build and report medium and large coding tasks. Task sizes and the approval gates are in [`.claude/rules/coding.md`](../.claude/rules/coding.md); code rules are in [`coding-standards.md`](coding-standards.md). Every plan must contain the sections below that match the task's size.

## Where plans are saved
These paths are in the `agent-home` repo, never only in the implementation repo. From a sibling repo such as `agent-foundry`, that is `../agent-home/docs/superpowers/`.
- Product brief, architecture and UI mockups go in `docs/superpowers/specs/YYYY-MM-DD-<feature>-design.md`, with mockups next to it (`docs/superpowers/specs/YYYY-MM-DD-<feature>/`).
- Program design and the slice plan go in `docs/superpowers/plans/YYYY-MM-DD-<feature>.md`, with the same date as its spec.
- Save the file, give me its path and a bullet summary, then stop for approval. Never leave a plan only in chat.

## Product review (large tasks)

Write a short brief, under a page:
- **Problem:** what user problem this solves.
- **Success:** how we'll know it worked after shipping.
- **Scope:** what's in, and what's explicitly out.
- **Screens:** for any UI, a rough static HTML mockup of the actual screen instead of describing it in prose.

Example:
```
Problem: Users can't undo a bulk delete; support gets ~10 tickets a week.
Success: Bulk deletes can be restored for 30 days; restore tickets drop to near zero.
In scope: soft delete + restore for items. Out of scope: restore for comments.
Screens: docs/superpowers/specs/YYYY-MM-DD-trash-view/mockup.html
```

## System architecture (large tasks)

Describe how the pieces fit, without code-level detail:
- Services and stores involved, and which ones change.
- New or changed endpoints, with request and response shapes.
- Schema changes.
- A sequence of calls for the main flow, as a short numbered list.

Example:
```
POST /items/bulk-delete   {ids: string[]} -> {deletedCount: number}
POST /items/restore       {ids: string[]} -> {restoredCount: number}
Schema: items.deleted_at TIMESTAMP NULL (new), index on deleted_at

Flow:
1. API validates ids belong to caller
2. ItemService.softDelete sets deleted_at
3. Nightly job hard-deletes rows where deleted_at < now - 30d
```

Don't rely on diagrams to show agreement. If you include one, also state the decisions in plain text.

## Program design (medium and large tasks)

Before writing code, show the shape of the code in five parts, in one document. Keep each short. Prefer text trees and stubs over prose.

**Call-stack tree**: mark added calls with `+` and removed calls with `-`.
```
entrypoint
└─ runCommand(args)
   ├─ + handleCreateResource(input)
   │    └─ + ResourceClient.create(input)
   └─ - legacyCreateFlow(args)
```

**File-tree diff**: every file added, modified or deleted, with a reason.
```
src/resources/resource-client.ts        NEW       wraps the create API
src/resources/resource-client.test.ts   NEW       unit tests for create
src/routes/resource-route.ts            MODIFIED  wires in create action
src/routes/legacy-create.ts             DELETED   replaced by ResourceClient
```

**Types and signatures**: stubs only, no bodies.
```ts
interface Item { id: string; label: string; }
interface Cursor { index: number; direction: "up" | "down"; }
// Returns the id of the item the cursor targets, or null if none.
function resolveTarget(items: Item[], cursor: Cursor): string | null;
```

**Pseudocode**: only for non-obvious logic (ordering, retries, error paths).
```
handleCreateResource(input):
  validate input -> on failure return 400 with field errors
  result = ResourceClient.create(input)
  if conflict: return existing id, do not retry
  return 201 with result.id
```

**Long-term cost**: why this design stays cheap to live with.
```
Likely next change: restore for comments -> new CommentStore, no edits to ItemService
Quicker option rejected: is_comment flag in ItemService -> every later type adds a branch
Refactor needed first: none
Debt accepted: none
```

## Vertical slices (medium and large tasks)

Plan the work as thin end-to-end slices, never as horizontal layers.

Bad (horizontal):
```
1. All migrations  2. All service methods  3. All endpoints  4. All UI
```

Good (vertical):
```
Slice 1: soft-delete one item: column + service + endpoint + delete button. Verify with curl.
Slice 2: bulk delete: endpoint + multi-select UI. Verify in browser.
Slice 3: restore from trash view. Verify in browser.
Slice 4: nightly hard-delete job. Verify with a test against a seeded db.
```

Rules for slices:
- Each slice must work end to end and be runnable on its own.
- Each slice states how to verify it (curl command, browser steps or test name), and you run that check before moving on.
- Keep each slice under about 200 lines of change so it can be reviewed.

## Deviation

- If I change the design, update every affected part of the plan file so they stay consistent before you start coding.
- Once I agree to a deviation, update the plan file to match.

## Before you say you're done

Review your own diff and report:
- Whether it matches the approved call tree, file list and signatures, and any differences.
- Any code quality rule from `coding-standards.md` you broke, and why.
- Long-term cost: any shortcut or debt left behind, why, what it costs to undo, and any refactor you recommend.
- How each slice was verified, with the actual command or test run.
- Anything you're unsure about that I should read closely.
- That the final plan docs were copied into the implementation folder.
