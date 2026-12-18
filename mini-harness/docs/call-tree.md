# mini-harness call tree

Who calls what, from start-up to exit. Paths are relative to `src/mini_harness/`.
Line numbers were checked on 2026-12-18 and will drift as the code changes.

There are two loops. ReAct (parts 3 and 4) lets the model call tools. CodeAct
(parts 6 to 8) lets it write code that runs in a container. Part 2 shows how a
message reaches one of them. Part 9 shows how both save long results. Part 10
shows Karen, who inspects the work after a message that changed files.

## 1. Start-up

```
main                            cli.py:234
├─ use_utf8_output              cli.py:50
├─ strip_api_keys               cli.py:61
├─ parse_args                   cli.py:73
├─ Workspace(path)              workspace/paths.py:13
├─ git_problem                  cli.py:128   a message here means exit 1
│  ├─ has_git_part              workspace/paths.py:43
│  └─ find_git                  workspace/paths.py:55
│     ├─ is_git_name            workspace/paths.py:47
│     └─ is_link                workspace/paths.py:72
├─ open_conversation            cli.py:216   an OutputsStartError here means exit 1
│  ├─ saved_outputs             workspace/outputs.py:47   see part 9
│  │  ├─ clear_outputs          workspace/outputs.py:68   leftovers of a crash
│  │  └─ OutputStore            workspace/outputs.py:17   its save goes to both loops
│  ├─ AGENT_OPENERS             cli.py:190   --mode auto opens both, else one
│  ├─ react_agent               cli.py:153   (the "react" opener)
│  │  ├─ docker_sandbox         sandbox/docker/container.py:115
│  │  │  ├─ find_docker         sandbox/docker/container.py:66
│  │  │  └─ running_container   sandbox/docker/container.py:89
│  │  │     └─ start_container  sandbox/docker/container.py:124
│  │  ├─ build_tools            tools/registry.py:22
│  │  │  ├─ filesystem_tools    tools/filesystem/tools.py:18
│  │  │  ├─ edit_file_tool      tools/file_edit/tool.py:7
│  │  │  ├─ bash_tool           tools/bash/tool.py:10
│  │  │  └─ web_search_tool     tools/web_search/tool.py:28
│  │  ├─ openrouter_model       model/openrouter.py:10
│  │  ├─ system_prompt          agent/prompt.py:1
│  │  ├─ with_mode_note         cli.py:147   adds OTHER_MODE_NOTE in auto
│  │  └─ build_agent            agent/graph.py:19   + save, for the tool step
│  ├─ codeact_agent             cli.py:170   (the "codeact" opener)
│  │  ├─ docker_code_session    sandbox/docker/session.py:258
│  │  │  ├─ find_docker         sandbox/docker/container.py:66
│  │  │  └─ DockerCodeSession   sandbox/docker/session.py:175   no container yet
│  │  ├─ openrouter_model       model/openrouter.py:10   with the stop sequence
│  │  ├─ CodePrinter            terminal/render.py:158
│  │  ├─ code_prompt            codeact/prompt.py:4
│  │  ├─ with_mode_note         cli.py:147
│  │  └─ build_code_agent       codeact/graph.py:13   + save, for the code step
│  ├─ openrouter_model          model/openrouter.py:10   the router's model, auto only
│  └─ Conversation              router/conversation.py:22
├─ karen_workbench              cli.py:196   Karen and her printer, in a Workbench
│  ├─ openrouter_model          model/openrouter.py:10   her model, with the stop sequence
│  ├─ KarenPrinter              terminal/render.py:201   shows her verdicts and her searches
│  └─ Karen                     karen/inspect.py:78   no container yet: it starts at an inspection
├─ talk                         cli.py:139
│  ├─ run_turn (one task)       terminal/chat.py:26   see part 2
│  └─ chat                      terminal/chat.py:96
└─ on the way out               each container is removed with docker rm -f,
                                then the outputs are cleared (part 9)
```

The ReAct container starts here. The CodeAct container starts at the first
block (part 7). Karen's container starts at an inspection (part 10) and is gone
when it ends. `open_conversation` closes what it opened in reverse order, so
the outputs are cleared last, after the containers are gone.

## 2. One message: choosing the loop

```
chat                        terminal/chat.py:96
└─ run_turn                 terminal/chat.py:26
   ├─ Conversation.pick     router/conversation.py:43
   │  └─ choose_mode        router/choose.py:33   auto only: one model call
   │     └─ task_text       router/choose.py:45   the task, and the last question and answer
   ├─ Renderer.routed       terminal/render.py:109   prints [mode], auto only
   ├─ take_snapshot         karen/changes.py:56   notes the files before the message: part 10
   ├─ show_turn             terminal/chat.py:53   the first attempt
   │  ├─ send               terminal/chat.py:62   LangGraph runs the chosen loop: part 3 or part 6
   │  │  ├─ Renderer.model_done   terminal/render.py:84   after each model_step
   │  │  └─ Renderer.tool_result  terminal/render.py:120   after each tool_step (ReAct)
   │  └─ Renderer.turn_done    terminal/render.py:124   once, at the end
   ├─ check_work            karen/check.py:25   if files changed: part 10, which may call show_turn again
   └─ Conversation.finish   router/conversation.py:61   copies question and answer to the other loop
```

Without a router (`--mode react` or `codeact`), `pick` returns the only loop and
no model is called.

## 3. The ReAct loop

```
agent.stream                            LangGraph runs the graph from build_agent
├─ model_step                           agent/steps.py:42
│  ├─ model.invoke                      the OpenRouter request
│  │  └─ TokenPrinter.on_llm_new_token  terminal/render.py:142
│  │     └─ Renderer.token              terminal/render.py:72   prints live
│  ├─ fill_in_missing_call_fields       agent/steps.py:50
│  └─ clean_reply                       agent/steps.py:62
│     └─ clean_nested                   agent/steps.py:75
│        └─ clean_text                  agent/text.py:1
├─ after_model                          agent/steps.py:149   tool calls? else end
├─ tool_step                            agent/steps.py:86   see part 4
└─ after_tools                          agent/steps.py:156   step limit? else model_step
```

The loop itself is the two conditional edges in `build_agent`:

```
START -> model_step -> after_model -> tool_step -> after_tools -> model_step ...
                          └-> END                     └-> END
```

## 4. Running the tool calls

```
tool_step                          agent/steps.py:86
├─ reply did not finish properly
│  ├─ unfinished                   agent/steps.py:105
│  └─ error_result for every call  agent/steps.py:142   nothing runs
├─ each valid call, in order
│  └─ run_call                     agent/steps.py:115
│     ├─ call_tool                 agent/steps.py:122
│     │  ├─ tool.invoke            one of the six tools, in part 5
│     │  ├─ unknown tool, ToolError  -> error_result
│     │  └─ bad arguments          -> describe -> error_result
│     │     └─ describe            agent/steps.py:136
│     ├─ clean_text                agent/text.py:1
│     └─ cut                       agent/steps.py:167   over 20,000 characters: see part 9
└─ each malformed call
   └─ error_result                 agent/steps.py:142
```

## 5. Inside each tool

```
read_file               tools/filesystem/tools.py:20
└─ read_part            tools/filesystem/tools.py:77   whole lines from start_line
   └─ cut_line          tools/filesystem/tools.py:108   a line too long to show
write_file              tools/filesystem/tools.py:38
list_files              tools/filesystem/tools.py:58
edit_file               tools/file_edit/tool.py:9
├─ file_errors          tools/errors.py:11   file failure -> ToolError
├─ Workspace.resolve    workspace/paths.py:19   refuses outside paths and .git
│  └─ has_git_part      workspace/paths.py:43
├─ refuse_folder        tools/errors.py:24   not in list_files
└─ replace_once         tools/file_edit/tool.py:30   edit_file only
   └─ with_line_ending  tools/file_edit/tool.py:49

bash                    tools/bash/tool.py:12
└─ DockerSandbox.run    sandbox/docker/container.py:46
   └─ RUN_SCRIPT        sandbox/docker/container.py:23   what docker exec runs

web_search              tools/web_search/tool.py:30
├─ search_web           tools/web_search/tool.py:42
│  └─ TavilyClient.search  the Tavily request
└─ format_results       tools/web_search/tool.py:64
```

## 6. The CodeAct loop

```
agent.stream                              LangGraph runs the graph from build_code_agent
├─ model_step                             agent/steps.py:42   the same step as ReAct, no tools
├─ after_model                            codeact/steps.py:132   blocks to run? else end
│  └─ blocks_to_run                       codeact/steps.py:73
│     ├─ find_blocks                      codeact/blocks.py:53
│     │  ├─ split_lines                   codeact/blocks.py:87
│     │  ├─ fenced_blocks                 codeact/blocks.py:92   stops at an invented <execution>
│     │  │  ├─ opening_fence              codeact/blocks.py:115
│     │  │  ├─ read_body                  codeact/blocks.py:125
│     │  │  └─ closes                     codeact/blocks.py:135
│     │  └─ block_from                    codeact/blocks.py:150   only fences marked run
│     │     └─ read_options               codeact/blocks.py:162   timeout=N
│     └─ refused_reply                    codeact/steps.py:86   no block: an empty reply, or a forgotten run
│        ├─ out_of_steps                  codeact/steps.py:147
│        ├─ is_empty                      codeact/blocks.py:64
│        └─ unmarked_ending               codeact/blocks.py:70
│           └─ unmarked                   codeact/blocks.py:108
├─ code_step                              codeact/steps.py:44
│  ├─ unfinished                          agent/steps.py:105   reply cut off: nothing runs
│  ├─ blocks_to_run                       codeact/steps.py:73   again, to get the blocks
│  ├─ run_block, for each block in order  codeact/steps.py:107
│  │  ├─ CodePrinter.refused              terminal/render.py:165   block has a problem: not run
│  │  ├─ CodePrinter.started              terminal/render.py:161
│  │  ├─ BlockSearch                      codeact/search.py:12   a new one for each block
│  │  ├─ CodeSession.run                  sandbox/base.py:44   see part 7
│  │  │  └─ BlockSearch.__call__          codeact/search.py:23   for each web_search in the code
│  │  │     ├─ CodePrinter.searched       terminal/render.py:168
│  │  │     └─ search_web                 tools/web_search/tool.py:42
│  │  └─ CodePrinter.finished             terminal/render.py:171   not shown when FINAL was called
│  ├─ FINAL was called: the rest is skipped
│  │  ├─ answer_text                      codeact/steps.py:122   what the block printed, then the answer
│  │  ├─ CodePrinter.answered             terminal/render.py:184   the whole answer
│  │  └─ cut                              agent/steps.py:167   the stored answer, over 20,000: part 9
│  └─ observation                         codeact/observation.py:19   one message for all the results
│     └─ show                             codeact/observation.py:33   stdout, stderr, exception, each cut
│        └─ cut                           agent/steps.py:167   over 4,000 characters: see part 9
└─ after_code                             codeact/steps.py:140   answer given or no steps left? else model_step
```

The loop itself:

```
START -> model_step -> after_model -> code_step -> after_code -> model_step ...
                          └-> END                     └-> END
```

`is_observation` (`codeact/observation.py:28`) tells a result message from one the
user typed, so `out_of_steps` counts only model replies since the last message the
user typed.

## 7. Running a block: the host side

```
CodeSession.run                              sandbox/base.py:44   the interface
└─ DockerCodeSession.run                     sandbox/docker/session.py:186
   ├─ DockerCodeSession._start, first block  sandbox/docker/session.py:230
   │  ├─ DockerCodeSession._launch_driver    sandbox/docker/session.py:239
   │  │  ├─ running_container                sandbox/docker/container.py:89
   │  │  │  └─ start_container               sandbox/docker/container.py:124
   │  │  └─ DRIVER_SOURCE                    sandbox/docker/session.py:23   the driver file, run by docker exec -i ... python3 -c
   │  ├─ Link                                sandbox/docker/session.py:73
   │  │  └─ Link._read                       sandbox/docker/session.py:161   reader thread
   │  └─ Link.wait_until_ready               sandbox/docker/session.py:135   waits for "ready"
   ├─ Link.send                              sandbox/docker/session.py:91   language, code, timeout
   ├─ Link.receive                           sandbox/docker/session.py:114
   │  └─ Link._next_line                     sandbox/docker/session.py:166
   ├─ while the reply is a search request
   │  ├─ search(query, max_results)          the BlockSearch from part 6
   │  └─ Link.send                           the results; the time taken is added to the deadline
   ├─ timeout, a bad or missing reply
   │  └─ DockerCodeSession._restart          sandbox/docker/session.py:225
   │     └─ DockerCodeSession.close          sandbox/docker/session.py:220
   │        ├─ Link.close                    sandbox/docker/session.py:150   kills the driver
   │        └─ remove_container              sandbox/docker/container.py:109
   └─ CodeResult from the "done" message     sandbox/base.py:20
```

A restart removes the container, so Python's variables are gone. The next block
starts a new container. `docker_code_session` (`sandbox/docker/session.py:258`)
calls `close` when the program ends.

## 8. Running a block: inside the container

`sandbox/docker/driver.py` is sent to `python3 -c` and uses only the standard
library.

```
main                                         sandbox/docker/driver.py:143
├─ HostLink.send                             sandbox/docker/driver.py:85   {"type": "ready"}
└─ run_request, for each line from the host  sandbox/docker/driver.py:152
   ├─ redirect                               sandbox/docker/driver.py:303   fd 1 and 2 to files in /output
   ├─ open_stream                            sandbox/docker/driver.py:176
   ├─ run_code                               sandbox/docker/driver.py:197
   │  └─ RUNNERS                             sandbox/docker/driver.py:296   unknown language -> error
   │     ├─ run_python                       sandbox/docker/driver.py:212   exec in the kept variables
   │     ├─ run_bash                         sandbox/docker/driver.py:232
   │     │  ├─ write_script                  sandbox/docker/driver.py:246
   │     │  └─ run_program                   sandbox/docker/driver.py:257   limit, then kill_session
   │     │     └─ kill_session               sandbox/docker/driver.py:277
   │     └─ run_awk                          sandbox/docker/driver.py:237   adds the "# input:" file
   │        └─ INPUT_LINE                    sandbox/docker/driver.py:33
   ├─ HostLink.end_block                     sandbox/docker/driver.py:112
   ├─ read_text                              sandbox/docker/driver.py:311   what the code printed
   └─ keep_ends                              sandbox/docker/driver.py:322   cuts a field over 200,000 characters

web_search, called by the code               sandbox/docker/driver.py:125
└─ HostLink.search                           sandbox/docker/driver.py:90
   └─ HostLink._exchange                     sandbox/docker/driver.py:105   sends the request, waits for the reply

FINAL, called by the code                    sandbox/docker/driver.py:64   raises FinalCalled, caught in run_python
```

## 9. Saving long results

Both loops call `cut` with the `save` that `cli.py` took from the one store.

```
cut                          agent/steps.py:167   text, limit, save; short text is returned as it is
├─ OutputStore.save          workspace/outputs.py:27   writes N.txt, never over a file there
│  └─ real_path              workspace/outputs.py:84   refuses a link on the way
│     └─ Workspace.resolve   workspace/paths.py:19
└─ shorten                   agent/steps.py:182   the start, a note (naming the file if saved), the end

saved_outputs                workspace/outputs.py:47   opened first in open_conversation
├─ clear_outputs             workspace/outputs.py:68   at start-up; failure: OutputsStartError
│  └─ real_path              workspace/outputs.py:84
├─ OutputStore               workspace/outputs.py:17   the store yielded to the loops
└─ clear_outputs             workspace/outputs.py:68   at exit; failure: only printed
```

`clear_outputs` deletes `.mini-harness/outputs` with `shutil.rmtree`, which does
not follow links inside it, then `.mini-harness` if it is empty. If `real_path`
finds a link on the way, nothing is deleted. Both loops read the files: ReAct
with `read_file`, CodeAct code and `bash` by the path in the note.

## 10. Karen: inspecting the work

`run_turn` calls `check_work` after the first attempt. Everything below happens in
ordinary code, so the working model cannot skip or influence it.

```
check_work                           karen/check.py:25   WORK_ATTEMPTS = 2 times at most
├─ take_snapshot                     karen/changes.py:56   the files now, without following links
│  └─ note_file                      karen/changes.py:77   size, time and text of one file
│     └─ read_text                   karen/changes.py:92   None if binary, over 200,000 characters or unreadable
├─ find_changes                      karen/changes.py:111   against the snapshot from before the message
│  ├─ same                           karen/changes.py:123   text by content, big and binary files by size and time
│  └─ diff_of                        karen/changes.py:136   a unified diff, or None if a text is not known
│     no changes: stop, and on the second attempt say it was not checked
├─ Conversation.answer               router/conversation.py:55   the loop's last answer; none or blank: not checked
├─ KarenPrinter.checking             terminal/render.py:208   Verdicts: told each step, to show it
├─ Karen.inspect                     karen/inspect.py:101   a Job: request, last exchange, answer, changes
│  ├─ Karen._try_once                karen/inspect.py:114   twice at most if she gives no usable report
│  │  ├─ copy_workspace              karen/inspect.py:157   a temporary folder, removed when she is done
│  │  │  ├─ skip_names               karen/inspect.py:187   links and .mini-harness are not copied
│  │  │  └─ name_failures            karen/inspect.py:180   what could not be copied, to tell her and you
│  │  ├─ docker_code_session         sandbox/docker/session.py:258   her own container, on the copy
│  │  ├─ inspection_message          karen/prompt.py:49   what she is sent, every text in a code fence
│  │  │  ├─ show_changes             karen/prompt.py:81   diffs up to DIFF_BUDGET (50,000 characters)
│  │  │  │  └─ show_change           karen/prompt.py:96   a diff, or why there is none
│  │  │  └─ fenced                   karen/prompt.py:106
│  │  ├─ karen_prompt                karen/prompt.py:44   the CodeAct prompt, then her instructions
│  │  ├─ build_code_agent            codeact/graph.py:13   the loop of part 6, with MAX_STEPS = 20
│  │  │  └─ Recorder.run             karen/inspect.py:71   keeps what FINAL was given, on its own
│  │  └─ read_report                 karen/report.py:19   a Report, or None if it is not valid
│  └─ tokens_used                    karen/inspect.py:146   her tokens, over the replies of both tries
├─ KarenPrinter.judged               terminal/render.py:212   her verdict and her tokens
│  └─ print_verdict                  terminal/render.py:250   go or no, each point that failed
├─ is_go                             karen/report.py:35   the decision: a point or more, all proven with evidence
│  └─ is_proven                      karen/report.py:30
└─ no, and the first attempt
   ├─ KarenPrinter.sent_back         terminal/render.py:228
   ├─ findings                       karen/report.py:49   a message that says it is from Karen
   └─ show_turn                      terminal/chat.py:53   the same loop, no routing, a fresh step limit
```

After the second attempt the loop starts again from `take_snapshot`: she judges
the files against the snapshot from before your message, and your original
message. A second no, a go, a report with no points, or no report ends it.

## Where to start reading

1. `agent/graph.py` (40 lines): the shape of the ReAct loop.
2. `agent/steps.py`: what each step does. This is the core of ReAct.
3. `codeact/graph.py`, then `codeact/steps.py`: the same for CodeAct.
4. `codeact/blocks.py`: how code is found in a reply.
5. `router/conversation.py`: how the loops are held together.
6. `sandbox/docker/session.py`, then `sandbox/docker/driver.py`: how a block is
   run and its result comes back.
7. `tools/registry.py`, then `tools/filesystem/tools.py`: how a tool is made and added.
8. `terminal/chat.py`: how a message goes in and what gets printed.
9. `sandbox/docker/container.py`: how `bash` is kept in a container.
10. `workspace/outputs.py`: where long results are saved and when they are deleted.
11. `karen/check.py`, then `karen/inspect.py`: when she runs, and how one
    inspection goes. `karen/prompt.py` is what she is told and sent.
12. `cli.py`: how it is all wired together.

To watch the loops run without keys or Docker, read `tests/agent/test_loop.py`
and `tests/codeact/test_loop.py`. They drive the real loops with a scripted model
(`tests/fakes.py`).

## Good places for a breakpoint

| To see | Break at |
|---|---|
| The full history sent to the model | `model_step`, `agent/steps.py:42` |
| Which loop was chosen | `choose_mode`, `router/choose.py:33` |
| What the model asked for (ReAct) | `tool_step`, `agent/steps.py:86` |
| What a tool gave back | `run_call`, `agent/steps.py:115` |
| What was cut, and where it was saved | `cut`, `agent/steps.py:167` |
| Why the ReAct loop went on or stopped | `after_tools`, `agent/steps.py:156` |
| Which blocks were found in a reply | `blocks_to_run`, `codeact/steps.py:73` |
| What a block gave back | `run_block`, `codeact/steps.py:107` |
| Why the CodeAct loop went on or stopped | `after_code`, `codeact/steps.py:140` |
| What Karen is sent | `inspection_message`, `karen/prompt.py:49` |
| Her report, and whether it passes | `check_work`, `karen/check.py:25`, after `inspect` |
| What the host sends and gets back | `DockerCodeSession.run`, `sandbox/docker/session.py:186` |
