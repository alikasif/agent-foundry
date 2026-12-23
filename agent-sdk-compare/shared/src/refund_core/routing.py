"""Which OpenRouter provider serves each model, so every SDK hits the same backend.

OpenRouter spreads a model over many providers, and they differ in which JSON schemas
they accept (one rejected strict/non-strict tool mixes and `anyOf`). Pinning one
provider per model keeps the comparison about the SDKs, not about routing luck.
"""

from typing import Any

_DEEPINFRA: dict[str, Any] = {"order": ["DeepInfra"], "allow_fallbacks": False}
_ANTHROPIC: dict[str, Any] = {"order": ["Anthropic"], "allow_fallbacks": False}

PROVIDER_ROUTING: dict[str, dict[str, Any]] = {
    "deepseek/deepseek-v4.1-flash-1017": _DEEPINFRA,
    # V4 Pro is not used: forced tool choice works there only on Azure, which
    # rejects `anyOf` schemas, so no single provider serves every SDK.
    "deepseek/deepseek-v4.1-flash": _DEEPINFRA,
    "anthropic/claude-sonnet-5.5": _ANTHROPIC,
    "anthropic/claude-haiku-5.5": _ANTHROPIC,
}


def provider_routing(model: str) -> dict[str, Any]:
    """OpenRouter's `provider` request field for this model."""
    return PROVIDER_ROUTING[model]
