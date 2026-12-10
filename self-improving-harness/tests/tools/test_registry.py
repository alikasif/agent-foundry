from pathlib import Path

from google.adk.tools.base_tool import BaseTool

from harness.memory.store import MemoryStore
from harness.prompts.load import load_tool_descriptions
from harness.sandbox.container import Container, ContainerSpec
from harness.sandbox.interpreter import Interpreter
from harness.tools.ask.tool import AskState, make_ask_user
from harness.tools.memory.tool import make_memory_tools
from harness.tools.plan.tool import PlanState
from harness.tools.propose.tool import ProposalState, make_propose
from harness.tools.registry import build_look_tools, build_tools
from harness.tools.search.tool import SearchBudget, make_web_search


def tools(
    folder: Path, *, search: bool = False, memory: bool = False, ask: bool = False
) -> dict[str, BaseTool]:
    container = Container(ContainerSpec("image", folder))
    web_search = make_web_search(lambda query: [], SearchBudget()) if search else None
    notes = (
        make_memory_tools(MemoryStore(folder / "memory.db"), "key", str)
        if memory
        else None
    )
    built = build_tools(
        container,
        Interpreter(container),
        PlanState(),
        load_tool_descriptions(),
        web_search,
        notes,
        {"ask_user": make_ask_user(AskState())} if ask else None,
    )
    return {tool.name: tool for tool in built}


def look_tools(folder: Path) -> dict[str, BaseTool]:
    container = Container(ContainerSpec("image", folder))
    built = build_look_tools(
        container,
        Interpreter(container),
        load_tool_descriptions(),
        {"propose": make_propose(ProposalState())},
    )
    return {tool.name: tool for tool in built}


def parameters(tool: BaseTool) -> dict:
    declaration = tool._get_declaration()
    assert declaration is not None
    schema = declaration.parameters_json_schema
    assert isinstance(schema, dict)
    return schema


def test_names(tmp_path: Path) -> None:
    assert list(tools(tmp_path)) == ["plan", "bash", "python"]


def test_without_a_search_function_the_model_has_no_web_search(
    tmp_path: Path,
) -> None:
    assert "web_search" not in tools(tmp_path)


def test_with_a_search_function_web_search_comes_last(tmp_path: Path) -> None:
    assert list(tools(tmp_path, search=True)) == [
        "plan",
        "bash",
        "python",
        "web_search",
    ]


def test_web_search_takes_a_list_of_strings(tmp_path: Path) -> None:
    schema = parameters(tools(tmp_path, search=True)["web_search"])

    assert list(schema["properties"]) == ["queries"]
    assert schema["properties"]["queries"]["type"] == "array"
    assert schema["properties"]["queries"]["items"] == {"type": "string"}
    assert schema["required"] == ["queries"]


def test_declarations_carry_the_toml_descriptions(tmp_path: Path) -> None:
    descriptions = load_tool_descriptions()

    built = tools(tmp_path, search=True, memory=True, ask=True)
    look = look_tools(tmp_path)
    look["look_bash"] = look.pop("bash")
    look["look_python"] = look.pop("python")

    for name, tool in [*built.items(), *look.items()]:
        declaration = tool._get_declaration()
        assert declaration is not None
        assert declaration.description == descriptions[name]


def test_the_look_tools_have_no_plan(tmp_path: Path) -> None:
    assert list(look_tools(tmp_path)) == ["bash", "python", "propose"]


def test_no_look_description_asks_for_a_plan_call(tmp_path: Path) -> None:
    for tool in look_tools(tmp_path).values():
        assert "`plan`" not in tool.description


def test_code_tools_take_one_string(tmp_path: Path) -> None:
    for name, argument in (("bash", "command"), ("python", "code")):
        schema = parameters(tools(tmp_path)[name])

        assert list(schema["properties"]) == [argument]
        assert schema["properties"][argument]["type"] == "string"
        assert schema["required"] == [argument]


def test_plan_parameters(tmp_path: Path) -> None:
    schema = parameters(tools(tmp_path)["plan"])
    properties = schema["properties"]

    assert list(properties) == ["understanding", "steps", "done"]
    assert properties["understanding"]["type"] == "string"
    assert properties["steps"]["type"] == "array"
    assert properties["steps"]["items"] == {"type": "string"}
    assert properties["done"]["type"] == "integer"
    assert schema["required"] == ["understanding", "steps"]


def test_without_a_memory_the_model_has_no_memory_tools(tmp_path: Path) -> None:
    assert not {"remember", "recall", "update", "forget"} & set(tools(tmp_path))


def test_with_a_memory_its_four_tools_come_last(tmp_path: Path) -> None:
    assert list(tools(tmp_path, search=True, memory=True)) == [
        "plan",
        "bash",
        "python",
        "web_search",
        "remember",
        "recall",
        "update",
        "forget",
    ]


def test_memory_tools_come_after_the_code_tools_without_a_search(
    tmp_path: Path,
) -> None:
    assert list(tools(tmp_path, memory=True))[3:] == [
        "remember",
        "recall",
        "update",
        "forget",
    ]


def test_remember_parameters(tmp_path: Path) -> None:
    schema = parameters(tools(tmp_path, memory=True)["remember"])
    properties = schema["properties"]

    assert list(properties) == ["note", "keywords", "scope"]
    assert properties["note"]["type"] == "string"
    assert properties["scope"]["type"] == "string"
    assert schema["required"] == ["note"]
    assert "array" in str(properties["keywords"])


def test_recall_update_and_forget_parameters(tmp_path: Path) -> None:
    built = tools(tmp_path, memory=True)
    recall = parameters(built["recall"])
    update = parameters(built["update"])
    forget = parameters(built["forget"])

    assert list(recall["properties"]) == ["query", "scope", "limit"]
    assert recall["properties"]["limit"]["type"] == "integer"
    assert recall["required"] == ["query"]
    assert list(update["properties"]) == ["id", "note", "keywords"]
    assert update["properties"]["id"]["type"] == "integer"
    assert update["required"] == ["id", "note"]
    assert list(forget["properties"]) == ["id"]
    assert forget["required"] == ["id"]
