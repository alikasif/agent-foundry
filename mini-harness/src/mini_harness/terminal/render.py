from langchain_core.messages import AIMessage


class Renderer:
    """Prints one turn: streamed text, notices and token totals."""

    def __init__(self) -> None:
        self._input_tokens = 0
        self._output_tokens = 0
        self._usage_reported = False

    def token(self, text: str) -> None:
        print(text, end="", flush=True)

    def model_done(self, message: AIMessage) -> None:
        if message.text:
            print()
        else:
            print("(no reply)")
        if message.usage_metadata:
            self._usage_reported = True
            self._input_tokens += message.usage_metadata["input_tokens"]
            self._output_tokens += message.usage_metadata["output_tokens"]

    def turn_done(self) -> None:
        if self._usage_reported:
            print(f"[tokens: {self._input_tokens} in, {self._output_tokens} out]")
