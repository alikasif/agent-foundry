from pathlib import Path

from google.adk.tools.base_tool import BaseTool

from harness.prompts.load import load_tool_descriptions
from harness.sandbox.container import Container, ContainerSpec
from harness.sandbox.interpreter import Interpreter
from harness.tools.plan.tool import PlanState
from harness.tools.registry import build_tools
from harness.tools.search.tool import SearchBudget, make_web_search


def tools(folder: Path, *, search: bool = False) -> dict[str, BaseTool]:
    container = Container(ContainerSpec("image", folder))
    web_search = make_web_search(lambda query: [], SearchBudget()) if search else None
    built = build_tools(
        container,
        Interpreter(container),
        PlanState(),
        load_tool_descriptions(),
        web_search,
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

    for name, tool in tools(tmp_path, search=True).items():
        declaration = tool._get_declaration()
        assert declaration is not None
        assert declaration.description == descriptions[name]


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
