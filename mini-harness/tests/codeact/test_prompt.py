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


def test_prompt_names_the_three_languages_and_how_to_start_each_block():
    prompt = code_prompt(network=False)

    for language in ("python", "bash", "awk"):
        assert f"```{language} run" in prompt


def test_prompt_says_bash_and_awk_start_fresh_and_bash_jobs_are_stopped():
    prompt = code_prompt(network=False)

    assert "bash and awk start fresh each time" in prompt
    assert "files stay" in prompt
    assert "bash background jobs are stopped" in prompt


def test_prompt_says_output_over_the_container_limit_loses_its_middle():
    prompt = code_prompt(network=False)

    assert "over 200,000 characters per stream loses its middle" in prompt
    assert "even in the saved file" in prompt
    assert "write to a file itself" in prompt


def test_prompt_says_how_awk_gets_its_input():
    prompt = code_prompt(network=False)

    assert "# input: data.txt" in prompt
    assert "without it awk gets no input" in prompt


def test_prompt_says_the_time_limit_and_what_a_python_block_over_it_loses():
    prompt = code_prompt(network=False)

    assert "60 seconds" in prompt
    assert "timeout=N" in prompt
    assert "600" in prompt
    assert "Python block over its limit loses all its variables" in prompt


@pytest.mark.parametrize("network", [False, True])
def test_prompt_says_what_web_search_returns_and_how_it_can_fail(network: bool):
    prompt = code_prompt(network)

    assert "web_search(query, max_results=5)" in prompt
    assert "list of dicts with title, url and content" in prompt
    assert "works with the network on or off" in prompt
    assert "raises SearchError" in prompt
    assert "at most 20 searches per block" in prompt
    assert "can be called from threads" in prompt


def test_prompt_says_what_can_be_installed_when_the_network_is_on():
    prompt = code_prompt(network=True)

    assert "Use whatever the task needs; you can install packages." in prompt
    assert "no network access" not in prompt


def test_prompt_says_code_has_no_network_when_the_network_is_off():
    prompt = code_prompt(network=False)

    assert (
        "Code has no network access, so it cannot reach the internet or install "
        "packages: use what is installed."
    ) in prompt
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

    for word in ("pandas", "numpy", "requests"):
        assert word not in prompt
