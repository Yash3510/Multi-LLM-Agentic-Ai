from typing import get_args

from fource.models import (
    ModelContextExceeded,
    ModelError,
    ModelFailed,
    ModelTimeout,
    ModelUnavailable,
    ModelUnsupported,
    Reason,
)


def test_each_error_has_its_code_status_and_a_fixed_message() -> None:
    errors: list[ModelError] = [
        ModelUnavailable("busy"),
        ModelTimeout(),
        ModelFailed("ended"),
        ModelContextExceeded("cut", prompt_tokens=258, context_tokens=512),
        ModelUnsupported("not_served"),
    ]
    assert [(error.code, error.status, error.reason) for error in errors] == [
        ("model_unavailable", 503, "busy"),
        ("model_timeout", 504, "timeout"),
        ("model_failed", 502, "ended"),
        ("model_context_exceeded", 413, "cut"),
        ("model_unsupported", 503, "not_served"),  # an administrator must act: a 5xx
    ]
    exceeded = errors[3]
    assert isinstance(exceeded, ModelContextExceeded)
    assert (exceeded.prompt_tokens, exceeded.context_tokens) == (258, 512)
    messages = [ModelFailed(reason).message for reason in get_args(Reason)]
    assert all(messages) and len(set(messages)) == len(messages)  # one per reason


def test_a_missing_chat_model_has_a_reason_of_its_own() -> None:
    error = ModelUnsupported("no_chat_model")  # not no_chat: that model only embeds
    assert (error.code, error.status, error.reason) == ("model_unsupported", 503, "no_chat_model")
    assert error.message == "No chat model is set: set FOURCE_CHAT_MODEL."
