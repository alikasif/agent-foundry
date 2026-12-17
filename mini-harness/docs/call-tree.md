# mini-harness call tree

Who calls what, from start-up to exit. Paths are relative to `src/mini_harness/`.
Line numbers were checked on 2026-12-17 and will drift as the code changes.

There are two loops. ReAct (parts 3 and 4) lets the model call tools. CodeAct
(parts 6 to 8) lets it write code that runs in a container. Part 2 shows how a
message reaches one of them. Part 9 shows how both save long results.

## 1. Start-up

```
main                            cli.py:205
├─ use_utf8_output              cli.py:45
├─ strip_api_keys               cli.py:56
├─ parse_args                   cli.py:68
├─ Workspace(path)              workspace/paths.py:13
├─ git_problem                  cli.py:117   a message here means exit 1
│  ├─ has_git_part              workspace/paths.py:43
│  └─ find_git                  workspace/paths.py:55
│     ├─ is_git_name            workspace/paths.py:47
│     └─ is_link                workspace/paths.py:72
├─ open_conversation            cli.py:186   an OutputsStartError here means exit 1
│  ├─ saved_outputs             workspace/outputs.py:45   see part 9
│  │  ├─ clear_outputs          workspace/outputs.py:66   leftovers of a crash
│  │  └─ OutputStore            workspace/outputs.py:17   its save goes to both loops
│  ├─ AGENT_OPENERS             cli.py:179   --mode auto opens both, else one
│  ├─ react_agent               cli.py:142   (the "react" opener)
│  │  ├─ docker_sandbox         sandbox/docker/container.py:115
│  │  │  ├─ find_docker         sandbox/docker/container.py:66
│  │  │  └─ running_container   sandbox/docker/container.py:89
│  │  │     └─ start_container  sandbox/docker/container.py:124
│  │  ├─ build_tools            tools/registry.py:22
│  │  │  ├─ filesystem_tools    tools/filesystem/tools.py:17
│  │  │  ├─ edit_file_tool      tools/file_edit/tool.py:7
│  │  │  ├─ bash_tool           tools/bash/tool.py:10
│  │  │  └─ web_search_tool     tools/web_search/tool.py:28
│  │  ├─ openrouter_model       model/openrouter.py:10
│  │  ├─ system_prompt          agent/prompt.py:1
│  │  ├─ with_mode_note         cli.py:136   adds OTHER_MODE_NOTE in auto
│  │  └─ build_agent            agent/graph.py:19   + save, for the tool step
│  ├─ codeact_agent             cli.py:159   (the "codeact" opener)
│  │  ├─ docker_code_session    sandbox/docker/session.py:258
│  │  │  ├─ find_docker         sandbox/docker/container.py:66
│  │  │  └─ DockerCodeSession   sandbox/docker/session.py:175   no container yet
│  │  ├─ openrouter_model       model/openrouter.py:10   with the stop sequence
│  │  ├─ CodePrinter            terminal/render.py:152
│  │  ├─ code_prompt            codeact/prompt.py:4
│  │  ├─ with_mode_note         cli.py:136
│  │  └─ build_code_agent       codeact/graph.py:13   + save, for the code step
│  ├─ openrouter_model          model/openrouter.py:10   the router's model, auto only
│  └─ Conversation              router/conversation.py:22
├─ talk                         cli.py:128
│  ├─ run_turn (one task)       terminal/chat.py:10
│  └─ chat                      terminal/chat.py:50
└─ on the way out               each container is removed with docker rm -f,
                                then the outputs are cleared (part 9)
```

The ReAct container starts here. The CodeAct container starts at the first
block (part 7). `open_conversation` closes what it opened in reverse order, so
the outputs are cleared last, after the containers are gone.

## 2. One message: choosing the loop

```
chat                        terminal/chat.py:50
└─ run_turn                 terminal/chat.py:10
   ├─ Conversation.pick     router/conversation.py:43
   │  └─ choose_mode        router/choose.py:33   auto only: one model call
   │     └─ task_text       router/choose.py:45   the task, and the last question and answer
   ├─ Renderer.routed       terminal/render.py:103   prints [mode], auto only
   ├─ agent.stream          LangGraph runs the chosen loop: part 3 or part 6
   ├─ Renderer.model_done   terminal/render.py:78   after each model_step
   ├─ Renderer.tool_result  terminal/render.py:114   after each tool_step (ReAct)
   ├─ Conversation.finish   router/conversation.py:50   copies question and answer to the other loop
   └─ Renderer.turn_done    terminal/render.py:118   once, at the end
```

Without a router (`--mode react` or `codeact`), `pick` returns the only loop and
no model is called.

## 3. The ReAct loop

```
agent.stream                            LangGraph runs the graph from build_agent
├─ model_step                           agent/steps.py:42
│  ├─ model.invoke                      the OpenRouter request
│  │  └─ TokenPrinter.on_llm_new_token  terminal/render.py:136
│  │     └─ Renderer.token              terminal/render.py:66   prints live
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
read_file               tools/filesystem/tools.py:19
└─ read_part            tools/filesystem/tools.py:74   whole lines from start_line
   └─ cut_line          tools/filesystem/tools.py:104   a line too long to show
write_file              tools/filesystem/tools.py:37
list_files              tools/filesystem/tools.py:55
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
├─ after_model                            codeact/steps.py:137   blocks to run? else end
│  └─ blocks_to_run                       codeact/steps.py:78
│     ├─ find_blocks                      codeact/blocks.py:53
│     │  ├─ split_lines                   codeact/blocks.py:87
│     │  ├─ fenced_blocks                 codeact/blocks.py:92   stops at an invented <execution>
│     │  │  ├─ opening_fence              codeact/blocks.py:115
│     │  │  ├─ read_body                  codeact/blocks.py:125
│     │  │  └─ closes                     codeact/blocks.py:135
│     │  └─ block_from                    codeact/blocks.py:150   only fences marked run
│     │     └─ read_options               codeact/blocks.py:162   timeout=N
│     └─ refused_reply                    codeact/steps.py:91   no block: an empty reply, or a forgotten run
│        ├─ out_of_steps                  codeact/steps.py:152
│        ├─ is_empty                      codeact/blocks.py:64
│        └─ unmarked_ending               codeact/blocks.py:70
│           └─ unmarked                   codeact/blocks.py:108
├─ code_step                              codeact/steps.py:49
│  ├─ unfinished                          agent/steps.py:105   reply cut off: nothing runs
│  ├─ blocks_to_run                       codeact/steps.py:78   again, to get the blocks
│  ├─ run_block, for each block in order  codeact/steps.py:112
│  │  ├─ CodePrinter.refused              terminal/render.py:159   block has a problem: not run
│  │  ├─ CodePrinter.started              terminal/render.py:155
│  │  ├─ BlockSearch                      codeact/search.py:12   a new one for each block
│  │  ├─ CodeSession.run                  sandbox/base.py:44   see part 7
│  │  │  └─ BlockSearch.__call__          codeact/search.py:23   for each web_search in the code
│  │  │     ├─ CodePrinter.searched       terminal/render.py:162
│  │  │     └─ search_web                 tools/web_search/tool.py:42
│  │  └─ CodePrinter.finished             terminal/render.py:165   not shown when FINAL was called
│  ├─ FINAL was called: the rest is skipped
│  │  ├─ answer_text                      codeact/steps.py:127   what the block printed, then the answer
│  │  ├─ CodePrinter.answered             terminal/render.py:178   the whole answer
│  │  └─ cut                              agent/steps.py:167   the stored answer, over 20,000: part 9
│  └─ observation                         codeact/observation.py:19   one message for all the results
│     └─ show                             codeact/observation.py:33   stdout, stderr, exception, each cut
│        └─ cut                           agent/steps.py:167   over 4,000 characters: see part 9
└─ after_code                             codeact/steps.py:145   answer given or no steps left? else model_step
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
│  └─ real_path              workspace/outputs.py:80   refuses a link on the way
│     └─ Workspace.resolve   workspace/paths.py:19
├─ shorten                   agent/steps.py:182   if save raised OSError: cut as before, no path
├─ keep_ends                 agent/steps.py:187   the start, a note naming the file, the end

saved_outputs                workspace/outputs.py:45   opened first in open_conversation
├─ clear_outputs             workspace/outputs.py:66   at start-up; failure: OutputsStartError
│  └─ real_path              workspace/outputs.py:80
├─ OutputStore               workspace/outputs.py:17   the store yielded to the loops
└─ clear_outputs             workspace/outputs.py:66   at exit; failure: only printed
```

`clear_outputs` deletes `.mini-harness/outputs` with `shutil.rmtree`, which does
not follow links inside it, then `.mini-harness` if it is empty. If `real_path`
finds a link on the way, nothing is deleted. Both loops read the files: ReAct
with `read_file`, CodeAct code and `bash` by the path in the note.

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
11. `cli.py`: how it is all wired together.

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
| Which blocks were found in a reply | `blocks_to_run`, `codeact/steps.py:78` |
| What a block gave back | `run_block`, `codeact/steps.py:112` |
| Why the CodeAct loop went on or stopped | `after_code`, `codeact/steps.py:145` |
| What the host sends and gets back | `DockerCodeSession.run`, `sandbox/docker/session.py:186` |
