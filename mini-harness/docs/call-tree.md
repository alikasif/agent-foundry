# mini-harness call tree

Who calls what, from start-up to exit. Paths are relative to `src/mini_harness/`.
Line numbers were checked on 2026-12-15 and will drift as the code changes.

## 1. Start-up

```
main                                        cli.py:109
├─ use_utf8_output                          cli.py:34
├─ strip_api_keys                           cli.py:45
├─ parse_args                               cli.py:57
├─ Workspace(path)                          workspace/paths.py:13
├─ git_problem                              cli.py:98     a message here means exit 1
│  ├─ has_git_part                          workspace/paths.py:43
│  └─ find_git                              workspace/paths.py:55
│     ├─ is_git_name                        workspace/paths.py:47
│     └─ is_link                            workspace/paths.py:72
└─ docker_sandbox                           sandbox/docker/container.py:89
   ├─ find_docker                           sandbox/docker/container.py:66
   ├─ start_container                       sandbox/docker/container.py:102
   ├─ (while the container is up)
   │  ├─ build_tools                        tools/registry.py:22
   │  │  ├─ filesystem_tools                tools/filesystem/tools.py:9
   │  │  ├─ edit_file_tool                  tools/file_edit/tool.py:7
   │  │  ├─ bash_tool                       tools/bash/tool.py:10
   │  │  └─ web_search_tool                 tools/web_search/tool.py:27
   │  ├─ openrouter_model                   model/openrouter.py:10
   │  ├─ system_prompt                      agent/prompt.py:1
   │  ├─ build_agent                        agent/graph.py:18
   │  └─ run_turn (one task) or chat        terminal/chat.py:11, :40
   └─ docker rm -f                          always runs on the way out
```

## 2. One message: the ReAct loop

```
chat                                        terminal/chat.py:40
└─ run_turn                                 terminal/chat.py:11
   ├─ agent.stream                          LangGraph runs the graph from build_agent
   │  ├─ model_step                         agent/steps.py:38
   │  │  ├─ model.invoke                    the OpenRouter request
   │  │  │  └─ on_llm_new_token             terminal/render.py:78
   │  │  │     └─ Renderer.token            terminal/render.py:30   prints live
   │  │  ├─ fill_in_missing_call_fields     agent/steps.py:46
   │  │  └─ clean_reply                     agent/steps.py:58
   │  │     └─ clean_nested                 agent/steps.py:71
   │  │        └─ clean_text                agent/text.py:1
   │  ├─ after_model                        agent/steps.py:137   tool calls? else end
   │  ├─ tool_step                          agent/steps.py:82    see part 3
   │  └─ after_tools                        agent/steps.py:144   step limit? else model_step
   ├─ Renderer.model_done                   terminal/render.py:35   after each model_step
   ├─ Renderer.tool_result                  terminal/render.py:61   after each tool_step
   └─ Renderer.turn_done                    terminal/render.py:65   once, at the end
```

The loop itself is the two conditional edges in `build_agent`:

```
START -> model_step -> after_model -> tool_step -> after_tools -> model_step ...
                          └-> END                     └-> END
```

## 3. Running the tool calls

```
tool_step                                   agent/steps.py:82
├─ reply did not finish properly
│  └─ error_result for every call           agent/steps.py:130   nothing runs
├─ each valid call, in order
│  └─ run_call                              agent/steps.py:103
│     ├─ call_tool                          agent/steps.py:110
│     │  ├─ tool.invoke                     one of the six tools, below
│     │  ├─ unknown tool or ToolError       -> error_result
│     │  └─ bad arguments                   -> describe (agent/steps.py:124) -> error_result
│     ├─ clean_text                         agent/text.py:1
│     └─ shorten                            agent/steps.py:155   at most about 20,000 characters
└─ each malformed call
   └─ error_result                          agent/steps.py:130
```

## 4. Inside each tool

```
read_file                                   tools/filesystem/tools.py:11
write_file                                  tools/filesystem/tools.py:19
list_files                                  tools/filesystem/tools.py:37
edit_file                                   tools/file_edit/tool.py:9
├─ file_errors                              tools/errors.py:11   file failure -> ToolError
├─ Workspace.resolve                        workspace/paths.py:19   refuses outside paths and .git
│  └─ has_git_part                          workspace/paths.py:43
├─ refuse_folder                            tools/errors.py:24   not in list_files
└─ replace_once                             tools/file_edit/tool.py:30   edit_file only
   └─ with_line_ending                      tools/file_edit/tool.py:49

bash                                        tools/bash/tool.py:12
└─ DockerSandbox.run                        sandbox/docker/container.py:46
   └─ docker exec ... RUN_SCRIPT            sandbox/docker/container.py, near the top

web_search                                  tools/web_search/tool.py:29
├─ TavilyClient.search                      the Tavily request
└─ format_results                           tools/web_search/tool.py:50
```

## Where to start reading

1. `agent/graph.py` (31 lines): the shape of the loop.
2. `agent/steps.py`: what each step does. This is the core.
3. `tools/registry.py`, then `tools/filesystem/tools.py`: how a tool is made and added.
4. `terminal/chat.py`: how a message goes in and what gets printed.
5. `sandbox/docker/container.py`: how `bash` is kept in a container.
6. `cli.py`: how it is all wired together.

To watch the loop run without keys or Docker, read `tests/agent/test_loop.py`. It
drives the real loop with a scripted model (`tests/fakes.py`).

## Good places for a breakpoint

| To see | Break at |
|---|---|
| The full history sent to the model | `model_step`, `agent/steps.py:38` |
| What the model asked for | `tool_step`, `agent/steps.py:82` |
| What a tool gave back | the end of `run_call`, `agent/steps.py:103` |
| Why the loop went on or stopped | `after_model` and `after_tools`, `agent/steps.py:137`, `:144` |
