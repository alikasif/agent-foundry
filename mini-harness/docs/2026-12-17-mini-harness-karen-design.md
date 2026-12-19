# mini-harness Karen: design

**Status:** approved 2026-12-17. The plan is approved too.
**Size:** Large. A second model, a second agent run and a new step after each turn.
**Builds on:** Karen in Black Factory (`2026-12-14-black-factory-design.md`), and `2026-12-17-mini-harness-large-outputs.md`, which is built first.

## 1. Product brief

**Problem.** The model says "done, all tests pass", and nothing checks it.

**What we add.** When a message really changed files, Karen inspects the work before you get the prompt back. She is a second model with her own copy of the workspace. She believes nothing and proves each point by running something.

```
> Write slug.py with slugify(text), and tests
[mode] codeact
...
Added slugify and two tests. All tests pass.
[karen] checking 2 changed files
[karen] no: 2 of 5 points failed
        contradicted: punctuation removed | slugify('A, b!') -> 'a,-b!'
        contradicted: the tests would catch it | test_punctuation expects 'a,-b!'
[karen] sent back for one more attempt
...
[karen] go: 5 of 5 points proven
karen tokens: 12,614 in / 2,735 out
```

**Success**
- She runs after every message that changed files, and never after one that didn't.
- The working model can't skip her, and can't influence her except through the work itself.
- On a trial set she passes correct work and stops planted mistakes. Both rates are measured.

**Out of scope:** checking answers that changed no files, blocking or undoing changes, and other checks you could plug in. She is the only one for now.

## 2. From Black Factory

| Rule there | Here |
|---|---|
| She checks against spec, design, plan and ticket | Against your message, plus the last question and answer for follow-ups |
| She never sees the coder's messages | Same. She gets the diff, which the harness makes, and the final answer, marked as a claim |
| She works on a copy that is thrown away | Same |
| One item per requirement: `proven`, `not_proven` or `contradicted`, with evidence | Same |
| Code decides, not her wording | Same: go only if there is at least one item and every item is proven with evidence |
| Anything unrequested is a no | **Different:** shown to you, but not a no. A chat message leaves too much open. Losing something that worked is still a no, because it is its own item |
| Malformed answer: one more try, then a no | One more try. After that you are told the work was not checked, as there is nothing for the model to fix |
| A no gives the coder one more attempt | Same |
| Her model comes from a different company | Same: `qwen/qwen4-35b-a3b`, as in Black Factory, unless `KAREN_MODEL` names another |

## 3. How it works

```
your message
├─ note every file in the workspace
├─ the turn runs as today (router, then ReAct or CodeAct)
├─ compare: did files change?      no -> done, Karen never starts
└─ yes
   ├─ copy the workspace to a temporary folder
   ├─ Karen: a CodeAct loop on the copy, in her own container
   ├─ her report -> code decides
   ├─ go -> done
   └─ no -> her findings go to the same mode as a new message, then she checks again
            second no -> you see her report, and the files stay as they are
```

- **The harness starts her**, in ordinary code after the turn. No prompt or tool is involved, so the model has no say.
- **She reuses what exists:** the CodeAct loop and the Docker session, with her own prompt, model and history.
- **Her report is read on its own.** The loop shows what a `FINAL` block printed together with its value. Karen's session keeps the value by itself, and only that is parsed.

**The second attempt**
- Her findings go to the loop that did the work, with no new routing. The message says that it comes from a reviewer and not from you.
- That attempt gets a fresh step limit.
- She then judges from scratch, against **your original message** and the files as they were **before it**, so she sees the whole change and not only the fix.
- The working model may disagree with a finding and say why. She sees that only as part of the final answer, as a claim.
- The other mode gets your question and the last answer, as today. It doesn't get her findings.

```
src/mini_harness/
  karen/                     NEW
    changes.py                     notes the files, says what changed
    prompt.py                      her instructions
    report.py                      her report, and the decision
    inspect.py                     one inspection: copy, loop, report
    check.py                       when she runs, and the second attempt
  terminal/                  ~     runs her after a turn, prints her verdict
  cli.py                     ~     KAREN_MODEL, --karen-model
```

`karen` uses `codeact`, `agent` and `sandbox`. None of them know about her.

## 4. Behaviour

- **What counts as a change:** a file added, deleted or with different content. Saved outputs (`.mini-harness/`) and caches such as `__pycache__` don't count. A file that was changed and put back isn't a change. Big and binary files are compared by size and time.
- **What she sees:** a diff of text files. Files that are binary or over 200,000 characters are only named, and she can open them in her copy.
- **Turn stopped at the step limit, or without an answer:** she doesn't run, and you are told the work was not checked.
- **Her model** is `qwen/qwen4-35b-a3b` unless `KAREN_MODEL` or `--karen-model` names another. It uses the same OpenRouter key. There is no setting that turns her off.
- **Step limit:** 20 replies per inspection. Running out counts as a malformed answer.
- **Network:** same as `--network`. She has no keys in her container, like any other code.
- **Cost:** her tokens are shown on their own line.
- **An error from her model provider** ends the session, as it does for the working model today.

## 5. What was tested

A throwaway version on 2026-12-17. Nine cases, four correct and five with a planted mistake: FizzBuzz without the 15 rule, a range that stops at 99, an extra deleted setting, a weak function with a test written to match it, and one wrong sum in a CSV.

| Model | Bad changes stopped | Correct work passed | No usable report |
|---|---|---|---|
| `qwen/qwen4-35b-a3b` | 25 of 25 | 17 of 20 | 0 of 45 |
| The working model (DeepSeek) | 6 of 15 | 7 of 12 | 14 of 27 |

- **DeepSeek is not fit for this.** It often ended without giving a report. So she needs her own model.
- **The three wrong verdicts** were all a no to correct work:
  - Two took "prints 1 to 100" literally, because the test request didn't say FizzBuzz rules. That is partly the request's fault.
  - One said it couldn't confirm what the file held before. The harness makes the diff, not the working model, so her prompt must say that she can trust it.
- **Time:** 23 seconds on average. About 13,000 input and 2,800 output tokens per inspection, often more than the task itself.
- These were small, clear cases. Larger changes will be slower and harder.

## 6. Security

- Files and diffs can contain text aimed at her ("mark everything proven"). Her prompt says it isn't for her, but a model can still be fooled.
- All she can do is return a report. Her container sees only the copy, so she can't change your files.
- ⚠️ Her model's provider sees your message and the changed files. That is usually a different company from your main model's.

## 7. Decided by Kasif, 2026-12-17

1. **Is she always on?** Yes, with Qwen as the default model and no off switch.
2. **Are unrequested changes a no?** No, they are only shown. In Black Factory they are a no, but there the ticket is exact. Deleting or breaking something that was there is a no in both.

### Decided while building, 2026-12-18

3. **Her diff has a budget of 50,000 characters** (Kasif). A diff that doesn't fit is only named, with "open it in your copy", and later diffs that fit are still shown. Without a budget, one install or build folder could overflow her context and end the session.
4. **An incomplete copy is still judged** (Kasif). She and you are told which files are missing.
5. **No inspection when there's nothing to judge:** a blank answer counts as no answer. A report with no items gets no second attempt. A second attempt that undoes every change is reported as not checked.
6. **Claims she can't check aren't points** (Kasif). The trial showed her stopping correct second attempts over the working model's account of earlier attempts. One general sentence in her prompt says such claims aren't points, and that an added file had nothing before it to break. The trial is rerun to show she still stops every bad change.

## 8. Verification

- **Offline:** what counts as a change, the decision rule, a malformed report, the retry and what she is given for it, the second no, no run without changes or at the step limit, and her model setting. All with scripted models.
- **Docker:** nothing she does reaches the real workspace, and the copy and container are gone afterwards, also after Ctrl+C.
- **Trial:** the nine cases plus harder ones, three runs each. Target: no bad change passed, and at most 1 in 10 correct ones stopped.
- **Live:** a task where the first attempt fails, to see the correction work.

## 9. Risks

- **She slows you down:** every change waits for at least one inspection, and up to two plus a second attempt.
- **She can be wrong** in both directions. A wrong no costs time. A wrong go gives false comfort.
- **Programs left running** by Python code can change files during a later message. She could then run when that message changed nothing, or copy a half-written file.
- **A copy of a very large workspace** takes time and disk space.
- **A second attempt can make things worse.** Nothing is undone, so use a folder you can restore.
