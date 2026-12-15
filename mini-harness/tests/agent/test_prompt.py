from mini_harness.agent.prompt import system_prompt


def test_prompt_explains_where_commands_run_and_what_persists():
    prompt = system_prompt(network=False)

    assert "/workspace" in prompt
    assert "cd" in prompt
    assert "files do" in prompt


def test_prompt_says_web_search_works_without_the_network():
    prompt = system_prompt(network=False)

    assert "web_search" in prompt
    assert "either way" in prompt


def test_prompt_says_whether_the_network_is_on():
    assert "network is off" in system_prompt(network=False)
    assert "network is on" in system_prompt(network=True)
