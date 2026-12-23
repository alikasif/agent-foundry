import pytest

from refund_core.routing import provider_routing


def test_pins_one_provider_without_fallbacks() -> None:
    routing = provider_routing("deepseek/deepseek-v4.1-flash")
    assert routing == {"order": ["DeepInfra"], "allow_fallbacks": False}


def test_unknown_model_fails_loudly() -> None:
    with pytest.raises(KeyError):
        provider_routing("some/other-model")
