# mini-harness call tree

Who calls what, from start-up to exit. Paths are relative to `src/mini_harness/`.
Line numbers were checked on 2026-12-17 and will drift as the code changes.

There are two loops. ReAct (parts 3 and 4) lets the model call tools. CodeAct
(parts 6 to 8) lets it write code that runs in a container. Part 2 shows how a
message reaches one of them.

## 1. Start-up

```
main                            cli.py:197
├─ use_utf8_output              cli.py:43
├─ strip_api_keys               cli.py:54
├─ parse_args                   cli.py:66
├─ Workspace(path)              workspace/paths.py:13
├─ git_problem                  cli.py:115   a message here means exit 1
│  ├─ has_git_part              workspace/paths.py:43
│  └─ find_git                  workspace/paths.py:55
│     ├─ is_git_name            workspace/paths.py:47
│     └─ is_link                workspace/paths.py:72
├─ open_conversation            cli.py:182
│  ├─ AGENT_OPENERS             cli.py:175   --mode auto opens both, else one
│  ├─ react_agent               cli.py:140   (the "react" opener)
│  │  ├─ docker_sandbox         sandbox/docker/container.py:115
│  │  │  ├─ find_docker         sandbox/docker/container.py:66
│  │  │  └─ running_container   sandbox/docker/container.py:89
│  │  │     └─ start_container  sandbox/docker/container.py:124
│  │  ├─ build_tools            tools/registry.py:22
│  │  │  ├─ filesystem_tools    tools/filesystem/tools.py:9
│  │  │  ├─ edit_file_tool      tools/file_edit/tool.py:7
│  │  │  ├─ bash_tool           tools/bash/tool.py:10
│  │  │  └─ web_search_tool     tools/web_search/tool.py:28
│  │  ├─ openrouter_model       model/openrouter.py:10
│  │  ├─ system_prompt          agent/prompt.py:1
│  │  ├─ with_mode_note         cli.py:134   adds OTHER_MODE_NOTE in auto
│  │  └─ build_agent            agent/graph.py:18
│  ├─ codeact_agent             cli.py:156   (the "codeact" opener)
│  │  ├─ docker_code_session    sandbox/docker/session.py:264
│  │  │  ├─ find_docker         sandbox/docker/container.py:66
│  │  │  └─ DockerCodeSession   sandbox/docker/session.py:181   no container yet
│  │  ├─ openrouter_model       model/openrouter.py:10   with the stop sequence
│  │  ├─ CodePrinter            terminal/render.py:148
│  │  ├─ code_prompt            codeact/prompt.py:4
│  │  ├─ with_mode_note         cli.py:134
│  │  └─ build_code_agent       codeact/graph.py:13
│  ├─ openrouter_model          model/openrouter.py:10   the router's model, auto only
│  └─ Conversation              router/conversation.py:22
├─ talk                         cli.py:126
│  ├─ run_turn (one task)       terminal/chat.py:10
│  └─ chat                      terminal/chat.py:50
└─ on the way out               each container is removed with docker rm -f
```

The ReAct container starts here. The CodeAct container starts at the first
block (part 7). `open_conversation` closes what it opened in reverse order.

## 2. One message: choosing the loop

```
chat                        terminal/chat.py:50
└─ run_turn                 terminal/chat.py:10
   ├─ Conversation.pick     router/conversation.py:43
   │  └─ choose_mode        router/choose.py:33   auto only: one model call
   │     └─ task_text       router/choose.py:45   the task, and the last question and answer
   ├─ Renderer.routed       terminal/render.py:99   prints [mode], auto only
   ├─ agent.stream                          LangGraph runs the chosen loop: part 3 or part 6
   ├─ Renderer.model_done   terminal/render.py:74   after each model_step
   ├─ Renderer.tool_result  terminal/render.py:110   after each tool_step (ReAct)
   ├─ Conversation.finish   router/conversation.py:50   copies question and answer to the other loop
   └─ Renderer.turn_done    terminal/render.py:114   once, at the end
```

Without a router (`--mode react` or `codeact`), `pick` returns the only loop and
no model is called.

## 3. The ReAct loop

```
agent.stream                                LangGraph runs the graph from build_agent
├─ model_step                           agent/steps.py:38
│  ├─ model.invoke                          the OpenRouter request
│  │  └─ TokenPrinter.on_llm_new_token  terminal/render.py:132
│  │     └─ Renderer.token              terminal/render.py:62   prints live
│  ├─ fill_in_missing_call_fields       agent/steps.py:46
│  └─ clean_reply                       agent/steps.py:58
│     └─ clean_nested                   agent/steps.py:71
│        └─ clean_text                  agent/text.py:1
├─ after_model                          agent/steps.py:143   tool calls? else end
├─ tool_step                            agent/steps.py:82   see part 4
└─ after_tools                          agent/steps.py:150   step limit? else model_step
```

The loop itself is the two conditional edges in `build_agent`:

```
START -> model_step -> after_model -> tool_step -> after_tools -> model_step ...
                          └-> END                     └-> END
```

## 4. Running the tool calls

```
tool_step                          agent/steps.py:82
├─ reply did not finish properly
│  ├─ unfinished                   agent/steps.py:99
│  └─ error_result for every call  agent/steps.py:136   nothing runs
├─ each valid call, in order
│  └─ run_call                     agent/steps.py:109
│     ├─ call_tool                 agent/steps.py:116
│     │  ├─ tool.invoke                     one of the six tools, in part 5
│     │  ├─ unknown tool or ToolError       -> error_result
│     │  └─ bad arguments                   -> describe -> error_result
│     │     └─ describe            agent/steps.py:130
│     ├─ clean_text                agent/text.py:1
│     └─ shorten                   agent/steps.py:161   at most about 20,000 characters
└─ each malformed call
   └─ error_result                 agent/steps.py:136
```

## 5. Inside each tool

```
read_file               tools/filesystem/tools.py:11
write_file              tools/filesystem/tools.py:19
list_files              tools/filesystem/tools.py:37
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
│  └─ TavilyClient.search                   the Tavily request
└─ format_results       tools/web_search/tool.py:64
```

## 6. The CodeAct loop

```
agent.stream                                LangGraph runs the graph from build_code_agent
├─ model_step                             agent/steps.py:38   the same step as ReAct, no tools
├─ after_model                            codeact/steps.py:128   blocks to run? else end
│  └─ blocks_to_run                       codeact/steps.py:69
│     ├─ find_blocks                      codeact/blocks.py:53
│     │  ├─ split_lines                   codeact/blocks.py:87
│     │  ├─ fenced_blocks                 codeact/blocks.py:92   stops at an invented <execution>
│     │  │  ├─ opening_fence              codeact/blocks.py:114
│     │  │  ├─ read_body                  codeact/blocks.py:124
│     │  │  └─ closes                     codeact/blocks.py:134
│     │  └─ block_from                    codeact/blocks.py:149   only fences marked run
│     │     └─ read_options               codeact/blocks.py:161   timeout=N
│     └─ refused_reply                    codeact/steps.py:82   no block: an empty reply, or a forgotten run
│        ├─ out_of_steps                  codeact/steps.py:143
│        ├─ is_empty                      codeact/blocks.py:64
│        └─ unmarked_ending               codeact/blocks.py:70
│           └─ unmarked                   codeact/blocks.py:108
├─ code_step                              codeact/steps.py:42
│  ├─ unfinished                          agent/steps.py:99   reply cut off: nothing runs
│  ├─ blocks_to_run                       codeact/steps.py:69   again, to get the blocks
│  ├─ run_block, for each block in order  codeact/steps.py:103
│  │  ├─ CodePrinter.refused              terminal/render.py:155   block has a problem: not run
│  │  ├─ CodePrinter.started              terminal/render.py:151
│  │  ├─ BlockSearch                      codeact/search.py:11   a new one for each block
│  │  ├─ CodeSession.run                  sandbox/base.py:44   see part 7
│  │  │  └─ BlockSearch.__call__          codeact/search.py:22   for each web_search in the code
│  │  │     ├─ CodePrinter.searched       terminal/render.py:158
│  │  │     └─ search_web                 tools/web_search/tool.py:42
│  │  └─ CodePrinter.finished             terminal/render.py:161   not shown when FINAL was called
│  ├─ FINAL was called: the rest is skipped
│  │  ├─ answer_text                      codeact/steps.py:118   what the block printed, then the answer
│  │  └─ CodePrinter.answered             terminal/render.py:174
│  └─ observation                         codeact/observation.py:19   one message for all the results
│     └─ show                             codeact/observation.py:30   stdout, stderr, exception, each capped
└─ after_code                             codeact/steps.py:136   answer given or no steps left? else model_step
```

The loop itself:

```
START -> model_step -> after_model -> code_step -> after_code -> model_step ...
                          └-> END                     └-> END
```

`is_observation` (`codeact/observation.py:25`) tells a result message from one the
user typed, so `out_of_steps` counts only model replies since the last message the
user typed.

## 7. Running a block: the host side

```
CodeSession.run                              sandbox/base.py:44   the interface
└─ DockerCodeSession.run                     sandbox/docker/session.py:192
   ├─ DockerCodeSession._start, first block  sandbox/docker/session.py:236
   │  ├─ DockerCodeSession._launch_driver    sandbox/docker/session.py:245
   │  │  ├─ running_container                sandbox/docker/container.py:89
   │  │  │  └─ start_container               sandbox/docker/container.py:124
   │  │  └─ DRIVER_SOURCE                    sandbox/docker/session.py:23   the driver file, run by docker exec -i ... python3 -c
   │  ├─ Link                                sandbox/docker/session.py:81
   │  │  └─ Link._read                       sandbox/docker/session.py:167   reader thread
   │  └─ Link.wait_until_ready               sandbox/docker/session.py:140   waits for "ready"
   ├─ Link.send                              sandbox/docker/session.py:99   language, code, timeout
   ├─ Link.receive                           sandbox/docker/session.py:122
   │  └─ Link._next_line                     sandbox/docker/session.py:172
   ├─ while the reply is a search request
   │  ├─ search(query, max_results)         the BlockSearch from part 6
   │  └─ Link.send                          the results; the time taken is added to the deadline
   ├─ timeout, a bad or missing reply
   │  └─ DockerCodeSession._restart          sandbox/docker/session.py:231
   │     └─ DockerCodeSession.close          sandbox/docker/session.py:226
   │        ├─ Link.close                    sandbox/docker/session.py:156   kills the driver
   │        └─ remove_container              sandbox/docker/container.py:109
   └─ CodeResult from the "done" message     sandbox/base.py:20
```

A restart removes the container, so Python's variables are gone. The next block
starts a new container. `docker_code_session` (`sandbox/docker/session.py:264`)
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

## Where to start reading

1. `agent/graph.py` (33 lines): the shape of the ReAct loop.
2. `agent/steps.py`: what each step does. This is the core of ReAct.
3. `codeact/graph.py`, then `codeact/steps.py`: the same for CodeAct.
4. `codeact/blocks.py`: how code is found in a reply.
5. `router/conversation.py`: how the loops are held together.
6. `sandbox/docker/session.py`, then `sandbox/docker/driver.py`: how a block is
   run and its result comes back.
7. `tools/registry.py`, then `tools/filesystem/tools.py`: how a tool is made and added.
8. `terminal/chat.py`: how a message goes in and what gets printed.
9. `sandbox/docker/container.py`: how `bash` is kept in a container.
10. `cli.py`: how it is all wired together.

To watch the loops run without keys or Docker, read `tests/agent/test_loop.py`
and `tests/codeact/test_loop.py`. They drive the real loops with a scripted model
(`tests/fakes.py`).

## Good places for a breakpoint

| To see | Break at |
|---|---|
| The full history sent to the model | `model_step`, `agent/steps.py:38` |
| Which loop was chosen | `choose_mode`, `router/choose.py:33` |
| What the model asked for (ReAct) | `tool_step`, `agent/steps.py:82` |
| What a tool gave back | `run_call`, `agent/steps.py:109` |
| Why the ReAct loop went on or stopped | `after_tools`, `agent/steps.py:150` |
| Which blocks were found in a reply | `blocks_to_run`, `codeact/steps.py:69` |
| What a block gave back | `run_block`, `codeact/steps.py:103` |
| Why the CodeAct loop went on or stopped | `after_code`, `codeact/steps.py:136` |
| What the host sends and gets back | `DockerCodeSession.run`, `sandbox/docker/session.py:192` |
