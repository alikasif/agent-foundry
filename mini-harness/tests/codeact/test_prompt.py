import pytest

from mini_harness.codeact.prompt import code_prompt


def test_prompt_says_how_to_run_code():
    prompt = code_prompt(network=False)

    assert "```python run" in prompt
    assert "Only blocks marked run are executed" in prompt
    assert "<execution>" in prompt


def test_prompt_says_python_keeps_its_variables_and_where_code_starts():
    prompt = code_prompt(network=False)

    assert "keeps its variables" in prompt
    assert "/workspace" in prompt


def test_prompt_says_what_can_be_installed_when_the_network_is_on():
    assert "you can install packages" in code_prompt(network=True)


def test_prompt_says_nothing_can_be_downloaded_when_the_network_is_off():
    prompt = code_prompt(network=False)

    assert "nothing can be downloaded" in prompt
    assert "you can install packages" not in prompt


def test_prompt_says_the_model_can_finish_with_final_and_what_the_user_sees():
    prompt = code_prompt(network=False)

    assert "FINAL(answer)" in prompt
    assert "computed the answer" in prompt
    assert "shown to the user above the answer" in prompt


@pytest.mark.parametrize("network", [False, True])
def test_prompt_does_not_name_a_library_or_mention_what_does_not_exist_yet(
    network: bool,
):
    prompt = code_prompt(network).lower()

    for word in ("pandas", "numpy", "requests", "bash", "awk", "search"):
        assert word not in prompt
