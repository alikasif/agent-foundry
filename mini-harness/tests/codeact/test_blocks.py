import pytest

from mini_harness.codeact.blocks import NOT_MARKED, Block, find_blocks, unmarked_ending


def test_a_block_marked_run_is_found():
    reply = "Look at the data.\n```python run\nprint(1)\nprint(2)\n```\nDone."

    assert find_blocks(reply) == [Block("python", "print(1)\nprint(2)")]


def test_a_block_without_run_is_ignored():
    assert find_blocks("Example:\n```python\nprint(1)\n```") == []


def test_a_reply_without_blocks_has_none():
    assert find_blocks("Just an answer.") == []


def test_blocks_come_in_order():
    reply = "```python run\na = 1\n```\ntext\n```python run\nb = 2\n```"

    assert find_blocks(reply) == [Block("python", "a = 1"), Block("python", "b = 2")]


def test_the_language_is_whatever_precedes_run():
    assert find_blocks("```bash run\nls\n```") == [Block("bash", "ls")]


def test_a_run_block_shown_inside_a_longer_fence_is_not_run():
    reply = "Write it like this:\n````markdown\n```python run\nprint(1)\n```\n````"

    assert find_blocks(reply) == []


def test_a_run_block_shown_inside_a_tilde_fence_is_not_run():
    reply = "~~~\n```python run\nprint(1)\n```\n~~~"

    assert find_blocks(reply) == []


def test_text_after_a_shown_example_is_still_searched():
    reply = "````\n```python run\nx\n```\n````\n```python run\ny\n```"

    assert find_blocks(reply) == [Block("python", "y")]


def test_a_tilde_fence_is_not_closed_by_backticks():
    reply = "~~~python run\nprint('```')\n~~~"

    assert find_blocks(reply) == [Block("python", "print('```')")]


def test_a_block_in_a_list_has_its_indent_removed():
    reply = "1. First step:\n   ```python run\n   if True:\n       print(1)\n   ```"

    assert find_blocks(reply) == [Block("python", "if True:\n    print(1)")]


def test_code_holding_three_backticks_needs_a_longer_fence():
    reply = '````python run\nprint("```")\n````'

    assert find_blocks(reply) == [Block("python", 'print("```")')]


def test_a_fence_written_on_one_line_is_not_a_block():
    assert find_blocks("Use ```python run``` to run code.") == []


def test_a_block_that_is_never_closed_is_a_problem_and_not_run():
    [block] = find_blocks("Here:\n```python run\nprint(1)")

    assert block.language == "python"
    assert block.problem is not None
    assert "not closed" in block.problem


def test_an_unknown_option_is_a_problem_naming_it():
    [block] = find_blocks("```python run speed=fast\nprint(1)\n```")

    assert block.problem is not None
    assert "speed=fast" in block.problem


def test_a_block_has_a_time_limit_of_60_seconds_unless_it_asks_for_another():
    [block] = find_blocks("```bash run\nls\n```")

    assert block.timeout == 60


def test_a_timeout_in_the_fence_is_read():
    assert find_blocks("```bash run timeout=300\nsleep 200\n```") == [
        Block("bash", "sleep 200", timeout=300)
    ]


@pytest.mark.parametrize("value", ["1", "600"])
def test_the_ends_of_the_allowed_timeouts_are_accepted(value: str):
    [block] = find_blocks(f"```python run timeout={value}\npass\n```")

    assert block.problem is None
    assert block.timeout == int(value)


@pytest.mark.parametrize("value", ["0", "601", "x", "", "1.5", "-5", "5s", "9" * 5000])
def test_a_timeout_that_is_not_a_whole_number_from_1_to_600_is_a_problem(value: str):
    [block] = find_blocks(f"```python run timeout={value}\nprint(1)\n```")

    assert block.problem is not None
    assert f"timeout={value}" in block.problem
    assert "1 to 600" in block.problem


def test_a_timeout_with_other_words_after_run_still_names_the_unknown_one():
    [block] = find_blocks("```python run timeout=5 speed=fast\nprint(1)\n```")

    assert block.problem is not None
    assert "speed=fast" in block.problem


def test_a_block_that_is_fine_has_no_problem():
    [block] = find_blocks("```python run\nprint(1)\n```")

    assert block.problem is None


def test_unusual_line_breaks_inside_code_are_kept():
    code = 'a = "x\u2028y\x0cz\x85w"'
    reply = f"```python run\n{code}\n```"

    assert find_blocks(reply) == [Block("python", code)]


def test_a_line_break_that_only_looks_like_one_does_not_close_an_example():
    reply = "````\nexample\u2028````\n```python run\nprint(1)\n```\n````"

    assert find_blocks(reply) == []


def test_windows_line_endings_are_removed_from_the_code():
    assert find_blocks("```python run\r\nprint(1)\r\n```\r\n") == [
        Block("python", "print(1)")
    ]


def test_a_fence_line_indented_deeper_inside_code_does_not_end_the_block():
    code = 's = 1\n# see:\n    ```\nprint("after")'

    assert find_blocks(f"```python run\n{code}\n```") == [Block("python", code)]


def test_a_fence_line_inside_a_string_in_the_code_does_not_end_the_block():
    code = 's = """\n    ```\n"""\nprint(s)'

    assert find_blocks(f"```python run\n{code}\n```") == [Block("python", code)]


def test_a_closing_fence_may_be_indented_up_to_three_spaces_more():
    reply = "```python run\nprint(1)\n   ```"

    assert find_blocks(reply) == [Block("python", "print(1)")]


def test_blocks_after_an_invented_result_are_not_returned():
    reply = (
        "```python run\nprint(1)\n```\n"
        "<execution>\n<stdout>1</stdout>\n</execution>\n"
        "```python run\nprint(2)\n```"
    )

    assert find_blocks(reply) == [Block("python", "print(1)")]


def test_execution_text_inside_a_fence_is_ordinary_code():
    reply = "```python run\ntext = '\n<execution>\n'\n```\n```python run\nb\n```"

    assert [block.code for block in find_blocks(reply)] == [
        "text = '\n<execution>\n'",
        "b",
    ]


# --- a block that ends the reply without being marked run ---


@pytest.mark.parametrize("language", ["python", "bash", "awk"])
def test_an_unmarked_block_that_ends_the_reply_is_found_and_refused(language: str):
    reply = f"Here it is.\n```{language}\nls\n```"

    assert unmarked_ending(reply) == Block(language, "ls", problem=NOT_MARKED)


def test_blank_lines_after_the_closing_fence_do_not_matter():
    reply = "```bash\nls\n```\n\n  \n"

    assert unmarked_ending(reply) == Block("bash", "ls", problem=NOT_MARKED)


def test_an_unmarked_block_in_a_list_has_its_indent_removed():
    reply = "1. Try:\n   ```python\n   if x:\n       pass\n   ```"

    block = unmarked_ending(reply)

    assert block == Block("python", "if x:\n    pass", problem=NOT_MARKED)


def test_a_tilde_fence_counts_too():
    assert unmarked_ending("~~~bash\nls\n~~~") == Block(
        "bash", "ls", problem=NOT_MARKED
    )


@pytest.mark.parametrize(
    "reply",
    [
        "```bash\nls\n```\nThat is all.",  # text follows
        "```json\n{}\n```",  # not a language the model can run
        "```\nplain\n```",  # no language
        "```bash\nls",  # never closed
        "```python run\nprint(1)\n```",  # marked: find_blocks has it
        "````markdown\n```bash\nls\n```\n````",  # an example in a longer fence
        "```bash\nls\n```\n```json\n{}\n```",  # the last block is not runnable
        "<execution>\n</execution>\n```bash\nls\n```",  # after an invented result
        "Just an answer.",
    ],
)
def test_other_endings_are_not_an_unmarked_block(reply: str):
    assert unmarked_ending(reply) is None


@pytest.mark.parametrize(
    "info",
    ["python timeout=300 run", "python Run", "bash timeout=5", "awk x run"],
)
def test_a_run_that_is_not_the_second_word_is_refused_as_unmarked(info: str):
    reply = f"Here it is.\n```{info}\nls\n```"

    assert find_blocks(reply) == []
    assert unmarked_ending(reply) == Block(info.split()[0], "ls", problem=NOT_MARKED)
